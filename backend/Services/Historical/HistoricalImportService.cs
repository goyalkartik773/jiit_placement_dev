using System.Diagnostics;
using System.Text.Json;
using JIITPlacement.Models.Historical;
using Npgsql;

namespace JIITPlacement.Services.Historical
{
    /// <summary>
    /// Imports a 2025-26 (or any) historical placement snapshot into the isolated
    /// <c>hist</c> schema.
    ///
    /// SAFETY.  Every statement targets <c>hist.*</c> only.  The live <c>public.*</c>
    /// tables — and therefore the Gmail/IMAP ingestion, Superset sync and
    /// <c>fn_api_sync_offer_students_v2()</c> — are never read or written, so the
    /// 2026-27 season is structurally untouched.  The whole run is one
    /// transaction: either the season loads completely or nothing is written.
    ///
    /// IDEMPOTENCY.  For each detail table the season's existing rows are deleted
    /// and re-inserted in the same transaction, so re-running produces the same
    /// result.  All inserts are parameterized (student names contain apostrophes).
    ///
    /// HONESTY.  The source's own <c>stats_summary</c> is stored as the
    /// authoritative headline.  Detailed <c>placed_students</c> rows may name more
    /// students (multi-offer / broader offer documents); the two are stored side
    /// by side and intentionally NOT reconciled.  No emails are fabricated — the
    /// historical offers table is email-less by design.
    /// </summary>
    public class HistoricalImportService : IHistoricalImportService
    {
        private readonly string _connectionString;
        private readonly ILogger<HistoricalImportService> _logger;

        // Per-season defaults (the only season we have data for today).
        private static readonly Dictionary<string, (string Label, int BatchYear, string Source)> SeasonDefaults =
            new(StringComparer.OrdinalIgnoreCase)
            {
                ["202526"] = ("2025-26", 2026,
                    "jiit-placement-updates.tashif.codes snapshot (fetch_placement_data.py, 2026-10-20)")
            };

        public HistoricalImportService(IConfiguration configuration, ILogger<HistoricalImportService> logger)
        {
            _connectionString = configuration.GetConnectionString("PostgreSQL")
                ?? configuration.GetConnectionString("DefaultConnection")
                ?? throw new ArgumentNullException("PostgreSQL connection string not found");
            _logger = logger;
        }

        public async Task<HistoricalImportResult> ImportAsync(HistoricalImportRequest request, CancellationToken ct = default)
        {
            await Task.Yield();
            var sw = Stopwatch.StartNew();
            var season = (request.SeasonId ?? "202526").Trim();
            var result = new HistoricalImportResult { SeasonId = season };
            var startedAt = DateTimeOffset.UtcNow;

            if (string.IsNullOrWhiteSpace(season) || !season.All(char.IsLetterOrDigit))
                return Fail(result, startedAt, sw, "Season id must be alphanumeric (e.g. 202526).");

            var root = (request.SourcePath ?? string.Empty).Trim();
            if (root.Length == 0 || !Directory.Exists(root))
                return Fail(result, startedAt, sw, $"Source path not found: '{root}'");

            string csvDir = Path.Combine(root, "csv");
            string rawDir = Path.Combine(root, "raw");

            try
            {
                // ---------- 1. Parse the snapshot fully BEFORE touching the DB ----------
                var jobs = ParseJobs(Path.Combine(csvDir, "jobs.csv"), season, result);
                var offers = ParseOffers(Path.Combine(csvDir, "placement_offers.csv"), season, result);
                var placed = ParsePlacedStudents(Path.Combine(csvDir, "students_placed.csv"), season, result);
                var companies = ParseCompanies(Path.Combine(csvDir, "stats_companies.csv"), season, result);
                var timeline = ParseTimeline(Path.Combine(csvDir, "stats_timeline.csv"), season, result);
                var (summaryRow, branches) = ParseStats(rawDir, season, result);
                var manifest = ReadManifest(root);

                // Cross-check parsed counts against the source's own manifest (warnings only).
                WarnIfManifestDiffers(result, manifest, "jobs", jobs.Count);
                WarnIfManifestDiffers(result, manifest, "placement_offers", offers.Count);
                WarnIfManifestDiffers(result, manifest, "students_placed", ParsePlacedRawCount);
                WarnIfManifestDiffers(result, manifest, "stats_companies", companies.Count);
                WarnIfManifestDiffers(result, manifest, "stats_timeline", timeline.Count);

                // ---------- 2. Load inside ONE transaction ----------
                var (defLabel, defBatchYear, defSource) = SeasonDefaults.TryGetValue(season, out var d)
                    ? d
                    : (request.Label ?? season, request.BatchYear ?? 0, request.Source ?? "historical snapshot");
                string label = request.Label ?? defLabel;
                int batchYear = request.BatchYear ?? defBatchYear;
                string source = request.Source ?? defSource;

                await using var conn = new NpgsqlConnection(_connectionString);
                await conn.OpenAsync(ct);
                await using var tx = await conn.BeginTransactionAsync(ct);

                // Guard: the hist schema must already exist (run the migration first).
                if (!await SchemaExistsAsync(conn, tx, "hist", ct))
                {
                    await tx.RollbackAsync(ct);
                    return Fail(result, startedAt, sw,
                        "Schema 'hist' does not exist. Apply backend/SQL/migration_hist_202526.sql first.");
                }

                // Upsert the season registry row.
                await ExecAsync(conn, tx, ct,
                    "INSERT INTO hist.seasons (season_id, label, batch_year, source) VALUES (@p0,@p1,@p2,@p3) " +
                    "ON CONFLICT (season_id) DO UPDATE SET label=EXCLUDED.label, batch_year=EXCLUDED.batch_year, source=EXCLUDED.source",
                    new object?[] { season, label, batchYear == 0 ? DBNull.Value : batchYear, source });

                // Detail tables: delete this season, then insert (idempotent replace).
                result.Inserted["jobs"] = await ReplaceAsync(conn, tx, ct,
                    "DELETE FROM hist.jobs WHERE season_id=@s",
                    "INSERT INTO hist.jobs (season_id,job_id,company,job_profile,placement_category,placement_category_code,created_at,deadline,location,package_rupees,annum_months) " +
                    "VALUES (@p0,@p1,@p2,@p3,@p4,@p5,@p6,@p7,@p8,@p9,@p10)",
                    jobs.Select(j => j.Values), season);

                result.Inserted["job_eligibility"] = await ReplaceAsync(conn, tx, ct,
                    "DELETE FROM hist.job_eligibility WHERE season_id=@s",
                    "INSERT INTO hist.job_eligibility (season_id,job_id,level,criteria) VALUES (@p0,@p1,@p2,@p3)",
                    jobs.SelectMany(j => j.EligibilityRows), season);

                result.Inserted["job_eligibility_courses"] = await ReplaceAsync(conn, tx, ct,
                    "DELETE FROM hist.job_eligibility_courses WHERE season_id=@s",
                    "INSERT INTO hist.job_eligibility_courses (season_id,job_id,course_name) VALUES (@p0,@p1,@p2)",
                    jobs.SelectMany(j => j.CourseRows), season);

                result.Inserted["offers"] = await ReplaceAsync(conn, tx, ct,
                    "DELETE FROM hist.offers WHERE season_id=@s",
                    "INSERT INTO hist.offers (season_id,offer_id,company,roles,packages_lpa,job_location,number_of_offers,students_selected_count,likely_on_campus,on_campus_confidence,on_campus_ppo,matched_job_id,joining_date) " +
                    "VALUES (@p0,@p1,@p2,@p3,@p4,@p5,@p6,@p7,@p8,@p9,@p10,@p11,@p12)",
                    offers.Select(o => o.Values), season);

                result.Inserted["placed_students"] = await ReplaceAsync(conn, tx, ct,
                    "DELETE FROM hist.placed_students WHERE season_id=@s",
                    "INSERT INTO hist.placed_students (season_id,company,student_name,enrollment_number,role,package_lpa,package_rupees,likely_on_campus,on_campus_confidence) " +
                    "VALUES (@p0,@p1,@p2,@p3,@p4,@p5,@p6,@p7,@p8)",
                    placed.Select(p => p.Values), season);

                result.Inserted["companies"] = await ReplaceAsync(conn, tx, ct,
                    "DELETE FROM hist.companies WHERE season_id=@s",
                    "INSERT INTO hist.companies (season_id,company_key,name,students_count,avg_package,fallback_package,on_campus_confidence,campus_route,campus_intern,campus_json) " +
                    "VALUES (@p0,@p1,@p2,@p3,@p4,@p5,@p6,@p7,@p8,@p9)",
                    companies.Select(c => c.Values), season);

                result.Inserted["stats_timeline"] = await ReplaceAsync(conn, tx, ct,
                    "DELETE FROM hist.stats_timeline WHERE season_id=@s",
                    "INSERT INTO hist.stats_timeline (season_id,seq,date_label,tstamp,unique_students,total_offers,avg_package,median_package) " +
                    "VALUES (@p0,@p1,@p2,@p3,@p4,@p5,@p6,@p7)",
                    timeline.Select(t => t.Values), season);

                // Authoritative headline (single row) + branch aggregates.
                result.Inserted["stats_summary"] = await ReplaceAsync(conn, tx, ct,
                    "DELETE FROM hist.stats_summary WHERE season_id=@s",
                    "INSERT INTO hist.stats_summary (season_id,placed,batch_total,pct,avg_package,median_package,highest_package,total_offers,unique_students,companies_total,companies_with_data,campus_likely_offers,campus_pct,raw_json) " +
                    "VALUES (@p0,@p1,@p2,@p3,@p4,@p5,@p6,@p7,@p8,@p9,@p10,@p11,@p12,@p13)",
                    summaryRow is null ? Enumerable.Empty<object?[]>() : new[] { summaryRow.Values }, season);

                result.Inserted["stats_branches"] = await ReplaceAsync(conn, tx, ct,
                    "DELETE FROM hist.stats_branches WHERE season_id=@s",
                    "INSERT INTO hist.stats_branches (season_id,branch,offers,placed,avg_package,highest,median,strength,pct) " +
                    "VALUES (@p0,@p1,@p2,@p3,@p4,@p5,@p6,@p7,@p8)",
                    branches.Select(b => b.Values), season);

                // ---------- 3. Validate (source -> database row counts) ----------
                result.SourceCounts["jobs"] = jobs.Count;
                result.SourceCounts["placement_offers"] = offers.Count;
                result.SourceCounts["students_placed"] = ParsePlacedRawCount;
                result.SourceCounts["stats_companies"] = companies.Count;
                result.SourceCounts["stats_timeline"] = timeline.Count;

                result.Validation["jobs"] = result.Inserted["jobs"] == jobs.Count;
                result.Validation["offers"] = result.Inserted["offers"] == offers.Count;
                result.Validation["placed_students"] =
                    result.Inserted["placed_students"] == placed.Count;      // placed.Count is post-dedup
                result.Validation["companies"] = result.Inserted["companies"] == companies.Count;
                result.Validation["stats_timeline"] = result.Inserted["stats_timeline"] == timeline.Count;
                result.Validation["stats_summary"] = result.Inserted["stats_summary"] == (summaryRow is null ? 0 : 1);
                result.Validation["stats_branches"] = result.Inserted["stats_branches"] == branches.Count;

                result.Headline = BuildHeadline(summaryRow);
                result.DuplicatesRemoved["placed_students"] = ParsePlacedRawCount - placed.Count;
                result.DuplicatesRemoved["companies"] = ParseCompanyRawCount - companies.Count;

                bool allValid = result.Validation.Values.All(v => v);

                // ---------- 4. Audit log (counts only — never student PII) ----------
                // The four json payload columns are ::json-cast in SQL (a plain
                // string parameter would arrive as `text` and be rejected).
                long logId = await InsertImportLogAsync(conn, tx, ct,
                    season, root, startedAt, DateTimeOffset.UtcNow,
                    allValid ? "SUCCESS" : "VALIDATION_FAILED",
                    ToJson(result.SourceCounts), ToJson(result.Inserted),
                    ToJson(result.DuplicatesRemoved), ToJson(result.Validation));

                await tx.CommitAsync(ct);

                result.ImportLogId = logId;
                result.Success = allValid;
                result.Message = allValid
                    ? $"Season {season} imported — {result.Inserted["placed_students"]} placed rows, " +
                      $"{result.Inserted["offers"]} offers, {result.Inserted["jobs"]} jobs, " +
                      $"{result.Inserted["companies"]} companies."
                    : $"Season {season} imported but some row-count checks failed — see Validation.";
                sw.Stop();
                result.DurationMs = sw.ElapsedMilliseconds;
                _logger.LogInformation("Historical import {Season} finished in {Ms}ms: {Msg}",
                    season, result.DurationMs, result.Message);
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Historical import for {Season} failed", season);
                return Fail(result, startedAt, sw, ex.Message);
            }
        }

        public async Task<IReadOnlyList<HistoricalImportLogRow>> GetImportLogAsync(string? seasonId = null, int limit = 20)
        {
            var rows = new List<HistoricalImportLogRow>();
            await using var conn = new NpgsqlConnection(_connectionString);
            await conn.OpenAsync();
            var sql =
                "SELECT id,season_id,source_path,started_at,finished_at,status,source_counts,inserted,duplicates,validation,error " +
                "FROM hist.import_log " +
                // @s must be explicitly ::text-typed: with a NULL argument the
                // server cannot infer the parameter's type from `@s IS NULL`
                // alone (error 42P08).
                "WHERE (@s::text IS NULL OR season_id=@s) ORDER BY id DESC LIMIT @n";
            await using var cmd = new NpgsqlCommand(sql, conn);
            cmd.Parameters.AddWithValue("@s", (object?)seasonId ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@n", Math.Max(1, Math.Min(limit, 200)));
            await using var reader = await cmd.ExecuteReaderAsync();
            while (await reader.ReadAsync())
            {
                rows.Add(new HistoricalImportLogRow
                {
                    Id = reader.GetInt64(0),
                    SeasonId = reader.GetString(1),
                    SourcePath = reader.IsDBNull(2) ? null : reader.GetString(2),
                    StartedAt = reader.GetFieldValue<DateTimeOffset>(3),
                    FinishedAt = reader.IsDBNull(4) ? null : reader.GetFieldValue<DateTimeOffset>(4),
                    Status = reader.GetString(5),
                    SourceCounts = reader.IsDBNull(6) ? null : reader.GetString(6),
                    Inserted = reader.IsDBNull(7) ? null : reader.GetString(7),
                    Duplicates = reader.IsDBNull(8) ? null : reader.GetString(8),
                    Validation = reader.IsDBNull(9) ? null : reader.GetString(9),
                    Error = reader.IsDBNull(10) ? null : reader.GetString(10)
                });
            }
            return rows;
        }

        // ======================================================================
        //  Parsing / transformation
        // ======================================================================
        private int ParsePlacedRawCount;    // rows in students_placed.csv before dedup
        private int ParseCompanyRawCount;   // rows in stats_companies.csv before dedup

        private sealed class Row
        {
            public object?[] Values = Array.Empty<object?[]>();
        }

        private sealed class JobRow
        {
            public object?[] Values = Array.Empty<object?[]>();
            public List<object?[]> EligibilityRows = new();
            public List<object?[]> CourseRows = new();
        }

        private List<JobRow> ParseJobs(string path, string season, HistoricalImportResult result)
        {
            var records = HistoricalCsv.ReadFile(path);
            if (records.Count == 0) return new List<JobRow>();
            var map = HistoricalCsv.HeaderMap(records[0]);
            var rows = new List<JobRow>();
            var seen = new HashSet<string>(StringComparer.Ordinal);

            for (int r = 1; r < records.Count; r++)
            {
                var rec = records[r];
                string? id = HistoricalCsv.Field(rec, map, "id");
                if (id is null) continue;
                if (!seen.Add(id)) continue;                       // duplicate job id

                var job = new JobRow
                {
                    Values = new object?[]
                    {
                        season, id,
                        HistoricalCsv.Field(rec, map, "company") ?? "",
                        HistoricalCsv.Field(rec, map, "job_profile") ?? "",
                        HistoricalCsv.Field(rec, map, "placement_category"),
                        HistoricalCsv.Field(rec, map, "placement_category_code"),
                        EpochMs(HistoricalCsv.Field(rec, map, "createdAt")),
                        EpochMs(HistoricalCsv.Field(rec, map, "deadline")),
                        HistoricalCsv.Field(rec, map, "location"),
                        ToDec(HistoricalCsv.Field(rec, map, "package")),
                        HistoricalCsv.Field(rec, map, "annum_months")
                    }
                };

                // eligibility_marks = [{"level":"CLASS_XII","criteria":60}, ...]
                var marksJson = HistoricalCsv.Field(rec, map, "eligibility_marks") ?? "[]";
                var eligSeen = new HashSet<string>(StringComparer.Ordinal);
                foreach (var (level, criteria) in ParseEligibilityMarks(marksJson))
                {
                    if (eligSeen.Add(level + "|" + criteria))
                        job.EligibilityRows.Add(new object?[] { season, id, level, criteria });
                }

                // eligibility_courses = ["B.Tech - CSE", ...]
                var coursesJson = HistoricalCsv.Field(rec, map, "eligibility_courses") ?? "[]";
                var courseSeen = new HashSet<string>(StringComparer.Ordinal);
                foreach (var course in ParseStringArray(coursesJson))
                {
                    if (courseSeen.Add(course))
                        job.CourseRows.Add(new object?[] { season, id, course });
                }

                rows.Add(job);
            }
            return rows;
        }

        private List<Row> ParseOffers(string path, string season, HistoricalImportResult result)
        {
            var records = HistoricalCsv.ReadFile(path);
            if (records.Count == 0) return new List<Row>();
            var map = HistoricalCsv.HeaderMap(records[0]);
            var rows = new List<Row>();
            var seen = new HashSet<string>(StringComparer.Ordinal);

            for (int r = 1; r < records.Count; r++)
            {
                var rec = records[r];
                string? id = HistoricalCsv.Field(rec, map, "offer_id");
                if (id is null) continue;
                if (!seen.Add(id)) continue;
                rows.Add(new Row
                {
                    Values = new object?[]
                    {
                        season, id,
                        HistoricalCsv.Field(rec, map, "company") ?? "",
                        HistoricalCsv.Field(rec, map, "roles"),
                        HistoricalCsv.Field(rec, map, "packages"),
                        HistoricalCsv.Field(rec, map, "job_location"),
                        ToInt(HistoricalCsv.Field(rec, map, "number_of_offers")),
                        ToInt(HistoricalCsv.Field(rec, map, "students_selected_count")),
                        ToBool(HistoricalCsv.Field(rec, map, "likely_on_campus")),
                        ToDec(HistoricalCsv.Field(rec, map, "on_campus_confidence")),
                        ToBool(HistoricalCsv.Field(rec, map, "on_campus_ppo")),
                        HistoricalCsv.Field(rec, map, "matched_job_id"),
                        HistoricalCsv.Field(rec, map, "joining_date")
                    }
                });
            }
            return rows;
        }

        private List<Row> ParsePlacedStudents(string path, string season, HistoricalImportResult result)
        {
            var records = HistoricalCsv.ReadFile(path);
            if (records.Count == 0) return new List<Row>();
            var map = HistoricalCsv.HeaderMap(records[0]);
            var rows = new List<Row>();
            // Dedup on the full natural key (company|roll|name|role|package) so a
            // blank roll never collapses two distinct students, and a student with
            // two DIFFERENT offers is kept twice (legitimate).
            var seen = new HashSet<string>(StringComparer.Ordinal);
            int blankRolls = 0;

            for (int r = 1; r < records.Count; r++)
            {
                var rec = records[r];
                string company = HistoricalCsv.Field(rec, map, "company") ?? "";
                string? roll = HistoricalCsv.Field(rec, map, "enrollment_number");
                string? name = HistoricalCsv.Field(rec, map, "name");
                string? role = HistoricalCsv.Field(rec, map, "role");
                var pkgLpa = ToDec(HistoricalCsv.Field(rec, map, "package"));

                if (company.Length == 0 && roll is null && name is null) continue;   // stray row
                if (roll is null) blankRolls++;

                string key = Norm(company) + "|" + (roll ?? "") + "|" + (name ?? "") + "|" +
                             (role ?? "") + "|" + (pkgLpa?.ToString() ?? "");
                if (!seen.Add(key)) continue;                                        // exact duplicate

                decimal? rupees = pkgLpa is null ? null : Math.Round(pkgLpa.Value * 100000m, 2);
                rows.Add(new Row
                {
                    Values = new object?[]
                    {
                        season, company, name, roll, role,
                        (object?)pkgLpa ?? DBNull.Value, (object?)rupees ?? DBNull.Value,
                        ToBool(HistoricalCsv.Field(rec, map, "likely_on_campus")),
                        ToDec(HistoricalCsv.Field(rec, map, "on_campus_confidence"))
                    }
                });
            }
            ParsePlacedRawCount = records.Count - 1;
            if (blankRolls > 0)
                result.Warnings.Add($"{blankRolls} placed-student rows have a blank enrollment number (kept as NULL).");
            return rows;
        }

        private List<Row> ParseCompanies(string path, string season, HistoricalImportResult result)
        {
            var records = HistoricalCsv.ReadFile(path);
            if (records.Count == 0) return new List<Row>();
            var map = HistoricalCsv.HeaderMap(records[0]);
            var rows = new List<Row>();
            var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            int dupes = 0;

            for (int r = 1; r < records.Count; r++)
            {
                var rec = records[r];
                string name = HistoricalCsv.Field(rec, map, "company") ?? "";
                if (name.Length == 0) continue;
                string key = Norm(name);
                if (!seen.Add(key)) { dupes++; continue; }                           // same normalised company
                rows.Add(new Row
                {
                    Values = new object?[]
                    {
                        season, key, name,
                        ToInt(HistoricalCsv.Field(rec, map, "studentsCount")),
                        ToDec(HistoricalCsv.Field(rec, map, "avgPackage")),
                        ToDec(HistoricalCsv.Field(rec, map, "fallbackPackage")),
                        ToDec(HistoricalCsv.Field(rec, map, "onCampusConfidence")),
                        HistoricalCsv.Field(rec, map, "campusRoute"),
                        ToBool(HistoricalCsv.Field(rec, map, "campusIntern")),
                        HistoricalCsv.Field(rec, map, "campus")                      // nested blob, verbatim
                    }
                });
            }
            ParseCompanyRawCount = records.Count - 1;
            if (dupes > 0)
                result.Warnings.Add($"{dupes} stats_companies rows normalised to an existing company (merged).");
            return rows;
        }

        private List<Row> ParseTimeline(string path, string season, HistoricalImportResult result)
        {
            var records = HistoricalCsv.ReadFile(path);
            if (records.Count == 0) return new List<Row>();
            var map = HistoricalCsv.HeaderMap(records[0]);
            var rows = new List<Row>();
            int seq = 0;

            for (int r = 1; r < records.Count; r++)
            {
                var rec = records[r];
                string? date = HistoricalCsv.Field(rec, map, "date");
                var ts = EpochMs(HistoricalCsv.Field(rec, map, "timestamp"));
                if (date is null && ts is null) continue;
                seq++;
                rows.Add(new Row
                {
                    Values = new object?[]
                    {
                        season, seq, date, (object?)ts ?? DBNull.Value,
                        ToInt(HistoricalCsv.Field(rec, map, "uniqueStudents")),
                        ToInt(HistoricalCsv.Field(rec, map, "totalOffers")),
                        ToDec(HistoricalCsv.Field(rec, map, "avgPackage")),
                        ToDec(HistoricalCsv.Field(rec, map, "medianPackage"))
                    }
                });
            }
            return rows;
        }

        private (Row? summary, List<Row> branches) ParseStats(string rawDir, string season, HistoricalImportResult result)
        {
            Row? summary = null;
            var branches = new List<Row>();

            string summaryPath = Path.Combine(rawDir, "stats_summary.json");
            if (File.Exists(summaryPath))
            {
                var doc = JsonDocument.Parse(File.ReadAllText(summaryPath)).RootElement;
                summary = new Row
                {
                    Values = new object?[]
                    {
                        season,
                        GetInt(doc, "placement", "placed"),
                        GetInt(doc, "placement", "total"),
                        GetDec(doc, "placement", "pct"),
                        GetDec(doc, "packages", "avg"),
                        GetDec(doc, "packages", "median"),
                        GetDec(doc, "packages", "highest"),
                        GetInt(doc, "offers", "totalOffers"),
                        GetInt(doc, "offers", "totalUniqueStudents"),
                        GetInt(doc, "companies", "total"),
                        GetInt(doc, "companies", "filtered"),
                        GetInt(doc, "campus", "likelyOffers"),
                        GetDec(doc, "campus", "pct"),
                        doc.GetRawText()
                    }
                };
            }
            else
            {
                result.Warnings.Add("raw/stats_summary.json missing — no authoritative headline stored.");
            }

            string statsPath = Path.Combine(rawDir, "stats.json");
            if (File.Exists(statsPath))
            {
                var root = JsonDocument.Parse(File.ReadAllText(statsPath)).RootElement;
                if (root.TryGetProperty("branches", out var br) &&
                    br.TryGetProperty("data", out var data) &&
                    data.TryGetProperty("branches", out var branchesObj) &&
                    branchesObj.ValueKind == JsonValueKind.Object)
                {
                    foreach (var prop in branchesObj.EnumerateObject())
                    {
                        var v = prop.Value;
                        branches.Add(new Row
                        {
                            Values = new object?[]
                            {
                                season, prop.Name,
                                GetIntProp(v, "count"),          // offers
                                GetIntProp(v, "uniqueCount"),    // placed
                                GetDecProp(v, "avgPackage"),
                                GetDecProp(v, "highest"),
                                GetDecProp(v, "median"),
                                GetIntProp(v, "total"),          // strength
                                GetDecProp(v, "pct")
                            }
                        });
                    }
                }
            }
            return (summary, branches);
        }

        private Dictionary<string, int> ReadManifest(string root)
        {
            var counts = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);
            string path = Path.Combine(root, "manifest.json");
            if (!File.Exists(path)) return counts;
            try
            {
                var doc = JsonDocument.Parse(File.ReadAllText(path)).RootElement;
                if (doc.TryGetProperty("files", out var files) && files.ValueKind == JsonValueKind.Object)
                    foreach (var p in files.EnumerateObject())
                        if (p.Value.ValueKind == JsonValueKind.Number) counts[p.Name] = p.Value.GetInt32();
            }
            catch { /* manifest is advisory only */ }
            return counts;
        }

        private static void WarnIfManifestDiffers(HistoricalImportResult result,
            Dictionary<string, int> manifest, string key, int parsed)
        {
            if (manifest.TryGetValue(key, out int expected) && expected != parsed)
                result.Warnings.Add($"Parsed {parsed} rows from '{key}' but manifest.json says {expected}.");
        }

        private static Dictionary<string, object?> BuildHeadline(Row? summary)
        {
            if (summary is null) return new Dictionary<string, object?>();
            var v = summary.Values;
            return new Dictionary<string, object?>
            {
                ["placed"] = v[1], ["batchTotal"] = v[2], ["pct"] = v[3],
                ["avgPackage"] = v[4], ["medianPackage"] = v[5], ["highestPackage"] = v[6],
                ["totalOffers"] = v[7], ["uniqueStudents"] = v[8],
                ["companiesTotal"] = v[9], ["companiesWithData"] = v[10],
                ["campusLikelyOffers"] = v[11], ["campusPct"] = v[12]
            };
        }

        // ======================================================================
        //  Small parsing / conversion helpers
        // ======================================================================
        private static IEnumerable<(string level, decimal? criteria)> ParseEligibilityMarks(string json)
        {
            if (string.IsNullOrWhiteSpace(json)) yield break;
            JsonDocument doc;
            try { doc = JsonDocument.Parse(json); } catch { yield break; }
            using (doc)
            {
                if (doc.RootElement.ValueKind != JsonValueKind.Array) yield break;
                foreach (var el in doc.RootElement.EnumerateArray())
                {
                    string level = el.TryGetProperty("level", out var l) ? l.GetString() ?? "" : "";
                    decimal? criteria = el.TryGetProperty("criteria", out var c) && c.ValueKind == JsonValueKind.Number
                        ? c.GetDecimal() : null;
                    if (level.Length > 0) yield return (level, criteria);
                }
            }
        }

        private static IEnumerable<string> ParseStringArray(string json)
        {
            if (string.IsNullOrWhiteSpace(json)) yield break;
            JsonDocument doc;
            try { doc = JsonDocument.Parse(json); } catch { yield break; }
            using (doc)
            {
                if (doc.RootElement.ValueKind != JsonValueKind.Array) yield break;
                foreach (var el in doc.RootElement.EnumerateArray())
                    if (el.ValueKind == JsonValueKind.String)
                    {
                        var s = el.GetString();
                        if (!string.IsNullOrWhiteSpace(s)) yield return s.Trim();
                    }
            }
        }

        /// <summary>Epoch milliseconds -> UTC DateTimeOffset (Npgsql requires UTC for timestamptz).</summary>
        private static object? EpochMs(string? ms)
        {
            if (string.IsNullOrWhiteSpace(ms)) return null;
            if (!long.TryParse(ms.Trim(), out long v)) return null;
            try { return DateTimeOffset.FromUnixTimeMilliseconds(v).ToUniversalTime(); }
            catch { return null; }
        }

        private static bool? ToBool(string? s)
            => s is null ? null : (s.Equals("true", StringComparison.OrdinalIgnoreCase) ||
                                   s.Equals("1", StringComparison.OrdinalIgnoreCase) ||
                                   s.Equals("yes", StringComparison.OrdinalIgnoreCase));

        private static int? ToInt(string? s)
            => int.TryParse(s?.Trim(), out int v) ? v : null;

        private static decimal? ToDec(string? s)
            => decimal.TryParse(s?.Trim(), System.Globalization.NumberStyles.Any,
                System.Globalization.CultureInfo.InvariantCulture, out decimal v) ? v : null;

        private static string Norm(string s)
            => System.Text.RegularExpressions.Regex.Replace(s.Trim(), @"\s+", " ").ToLowerInvariant();

        private static int? GetInt(JsonElement root, string parent, string name)
            => root.TryGetProperty(parent, out var g) ? GetIntProp(g, name) : null;

        private static decimal? GetDec(JsonElement root, string parent, string name)
            => root.TryGetProperty(parent, out var g) ? GetDecProp(g, name) : null;

        private static int? GetIntProp(JsonElement el, string name)
            => el.ValueKind == JsonValueKind.Object && el.TryGetProperty(name, out var v) && v.ValueKind == JsonValueKind.Number
                ? v.GetInt32() : null;

        private static decimal? GetDecProp(JsonElement el, string name)
            => el.ValueKind == JsonValueKind.Object && el.TryGetProperty(name, out var v) && v.ValueKind == JsonValueKind.Number
                ? v.GetDecimal() : null;

        private static string ToJson(object obj) => JsonSerializer.Serialize(obj);

        // ======================================================================
        //  DB helpers (hist schema only)
        // ======================================================================
        private static async Task<bool> SchemaExistsAsync(NpgsqlConnection conn, NpgsqlTransaction tx, string schema, CancellationToken ct)
        {
            await using var cmd = new NpgsqlCommand(
                "SELECT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname=@s)", conn, tx);
            cmd.Parameters.AddWithValue("@s", schema);
            var o = await cmd.ExecuteScalarAsync(ct);
            return o is bool b && b;
        }

        /// <summary>Delete the season's rows from a hist table, then insert each row (parameterized).</summary>
        private static async Task<int> ReplaceAsync(NpgsqlConnection conn, NpgsqlTransaction tx, CancellationToken ct,
            string deleteSql, string insertSql, IEnumerable<object?[]> rows, string season)
        {
            int inserted = 0;
            await using (var del = new NpgsqlCommand(deleteSql, conn, tx))
            {
                del.Parameters.AddWithValue("@s", season);
                await del.ExecuteNonQueryAsync(ct);
            }
            await using var ins = new NpgsqlCommand(insertSql, conn, tx) { CommandTimeout = 600 };
            foreach (var values in rows)
            {
                ins.Parameters.Clear();
                for (int i = 0; i < values.Length; i++)
                    ins.Parameters.AddWithValue($"@p{i}", values[i] ?? DBNull.Value);
                inserted += await ins.ExecuteNonQueryAsync(ct);
            }
            return inserted;
        }

        private static async Task<long> ExecAsync(NpgsqlConnection conn, NpgsqlTransaction tx, CancellationToken ct,
            string sql, object?[] values)
        {
            await using var cmd = new NpgsqlCommand(sql, conn, tx);
            for (int i = 0; i < values.Length; i++)
                cmd.Parameters.AddWithValue($"@p{i}", values[i] ?? DBNull.Value);
            var o = await cmd.ExecuteScalarAsync(ct);
            return o is long l ? l : (o is int i3 ? i3 : 0);
        }

        /// <summary>Write one audit row. The four json payload columns are
        /// explicitly `::json`-cast in SQL so they reach the json columns as json
        /// (a bare string parameter arrives as `text`, which PostgreSQL rejects
        /// for a json column).</summary>
        private static async Task<long> InsertImportLogAsync(NpgsqlConnection conn, NpgsqlTransaction tx,
            CancellationToken ct, string season, string? sourcePath, DateTimeOffset startedAt,
            DateTimeOffset finishedAt, string status, string sourceCounts, string inserted,
            string duplicates, string validation)
        {
            // The four payloads are bound as strings and explicitly `::json`-cast
            // in SQL: a bare parameter arrives as `text`, which PostgreSQL refuses
            // to store in a `json` column (error 42804).
            const string sql =
                "INSERT INTO hist.import_log (season_id,source_path,started_at,finished_at,status,source_counts,inserted,duplicates,validation,error) " +
                "VALUES (@p0,@p1,@p2,@p3,@p4,@p5::json,@p6::json,@p7::json,@p8::json,NULL) RETURNING id";
            await using var cmd = new NpgsqlCommand(sql, conn, tx);
            cmd.Parameters.AddWithValue("@p0", season);
            cmd.Parameters.AddWithValue("@p1", (object?)sourcePath ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@p2", startedAt);
            cmd.Parameters.AddWithValue("@p3", finishedAt);
            cmd.Parameters.AddWithValue("@p4", status);
            cmd.Parameters.AddWithValue("@p5", sourceCounts);
            cmd.Parameters.AddWithValue("@p6", inserted);
            cmd.Parameters.AddWithValue("@p7", duplicates);
            cmd.Parameters.AddWithValue("@p8", validation);
            var o = await cmd.ExecuteScalarAsync(ct);
            return o is long l ? l : (o is int i3 ? i3 : 0);
        }

        private static HistoricalImportResult Fail(HistoricalImportResult result,
            DateTimeOffset startedAt, Stopwatch sw, string message)
        {
            result.Success = false;
            result.Message = message;
            sw.Stop();
            result.DurationMs = sw.ElapsedMilliseconds;
            _ = startedAt;
            return result;
        }
    }
}
