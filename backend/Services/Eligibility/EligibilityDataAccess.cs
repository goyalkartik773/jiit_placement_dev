using System.Data;
using System.Text.Json;
using Npgsql;

namespace JIITPlacement.Services.Eligibility
{
    /// <summary>
    /// Read-only data access for the eligibility dashboard.
    ///
    /// The dashboard needs each job together with its deduplicated eligibility
    /// marks AND its deduplicated eligible courses. The existing list endpoint
    /// (fn_api_select_jobs_v1) omits courses, and the detail endpoint returns
    /// them heavily duplicated (the sync writes one row per course per source:
    /// ~197k rows for 929 distinct pairs). Rather than N slow detail calls, this
    /// issues ONE plain, read-only SELECT that aggregates
    /// DISTINCT marks and courses per job. It creates no tables, runs no
    /// migration, and never writes.
    ///
    /// Two catalogues, one reader: the live tables (LoadJobs) or the archived
    /// 2025-26 snapshot in the isolated `hist` schema (LoadHistoricalJobs) —
    /// same column set, same row type, so the evaluator is season-blind. The
    /// season value is a bound parameter, never spliced into the SQL, so there
    /// is no injection surface. The connection string is resolved from
    /// configuration exactly as DataEntity does.
    /// </summary>
    public sealed class EligibilityDataAccess
    {
        // Read-only projection over the three authoritative tables. The DISTINCT
        // sub-selects collapse the duplicated child rows. Status, deadline and
        // the job description are deliberately NOT selected: the dashboard's
        // verdicts depend only on the recorded criteria, never on the
        // application window (the product decision for this screen).
        private const string Sql = """
            SELECT j.id,
                   COALESCE(j.company, '')            AS company,
                   COALESCE(j.jobprofile, '')         AS jobprofile,
                   j.package,
                   COALESCE(j.packageinfo, '')        AS packageinfo,
                   COALESCE(j.location, '')           AS location,
                   COALESCE(j.placementcategory, '')  AS placementcategory,
                   j.updateddatetime,
                   COALESCE(m.marks, '[]')            AS marks,
                   COALESCE(c.courses, '[]')          AS courses
            FROM jobs j
            LEFT JOIN LATERAL (
                SELECT json_agg(json_build_object('level', e.level, 'criteria', e.criteria)) AS marks
                FROM (SELECT DISTINCT e2.level, e2.criteria
                      FROM jobeligibilities e2
                      WHERE e2.sysjobuuid = j.id) e
            ) m ON TRUE
            LEFT JOIN LATERAL (
                SELECT json_agg(DISTINCT c2.coursename) AS courses
                FROM jobeligibilitycourses c2
                WHERE c2.sysjobuuid = j.id
            ) c ON TRUE
            ORDER BY j.createdat DESC NULLS LAST;
            """;

        private readonly string _connectionString;

        public EligibilityDataAccess(IConfiguration configuration)
        {
            _connectionString = configuration.GetConnectionString("PostgreSQL")
                ?? configuration.GetConnectionString("DefaultConnection")
                ?? throw new ArgumentNullException("PostgreSQL connection string not found");
        }

        /// <summary>
        /// Loads every job with deduplicated marks and courses, plus the newest
        /// updateddatetime (the dashboard's "data as of" freshness). Returns an
        /// empty list when the table is empty.
        /// </summary>
        public (IReadOnlyList<EligibilityJobRow> Jobs, DateTimeOffset? DataAsOf) LoadJobs()
            => LoadFromSql(Sql, null);

        // ---- Historical (2025-26) catalogue --------------------------------
        //
        // Same output columns as the live SQL above, read ONLY from the
        // isolated `hist` schema, so the SAME evaluator computes the verdicts
        // over last season's recorded rules — the business rules never change,
        // only the data source. The hist criteria column is numeric; it is cast
        // to text (trailing zeros trimmed) because the live column is text and
        // the evaluator/UI expect the same textual form ("60", "7.5").
        // `updateddatetime` is mapped to the newest archived created_at, so the
        // dashboard's "criteria as of" line states when the archived postings
        // were recorded — not a fabricated freshness. packageinfo is '' (the
        // snapshot keeps none), matching the live COALESCE.
        private const string HistoricalSql = """
            SELECT j.job_id                    AS id,
                   COALESCE(j.company, '')     AS company,
                   COALESCE(j.job_profile, '') AS jobprofile,
                   j.package_rupees            AS package,
                   ''::text                    AS packageinfo,
                   COALESCE(j.location, '')    AS location,
                   COALESCE(j.placement_category, '') AS placementcategory,
                   j.created_at                AS updateddatetime,
                   (SELECT json_agg(json_build_object('level', m.level, 'criteria', m.criteria))
                      FROM (SELECT DISTINCT e2.level,
                                   trim(trailing '.' from trim(trailing '0' from e2.criteria::text)) AS criteria
                              FROM hist.job_eligibility e2
                             WHERE e2.season_id = @season AND e2.job_id = j.job_id) m) AS marks,
                   (SELECT json_agg(DISTINCT c2.course_name)
                      FROM hist.job_eligibility_courses c2
                     WHERE c2.season_id = @season AND c2.job_id = j.job_id) AS courses
            FROM hist.jobs j
            WHERE j.season_id = @season
            ORDER BY j.created_at DESC NULLS LAST;
            """;

        /// <summary>
        /// Loads the archived (2025-26) job catalogue for the eligibility
        /// dashboard: hist.jobs joined with the snapshot's recorded eligibility
        /// rules and eligible courses. Read-only SELECT over the hist schema
        /// only; returns an empty list when the snapshot has no jobs.
        /// </summary>
        public (IReadOnlyList<EligibilityJobRow> Jobs, DateTimeOffset? DataAsOf) LoadHistoricalJobs(string season)
            => LoadFromSql(HistoricalSql, season);

        /// <summary>
        /// The one reader both catalogues share: runs <paramref name="sql"/>
        /// (optionally with a single season parameter) and maps the uniform
        /// column set to <see cref="EligibilityJobRow"/> rows.
        /// </summary>
        private (IReadOnlyList<EligibilityJobRow> Jobs, DateTimeOffset? DataAsOf) LoadFromSql(string sql, string? season)
        {
            var jobs = new List<EligibilityJobRow>();
            DateTimeOffset? dataAsOf = null;

            using var conn = new NpgsqlConnection(_connectionString);
            conn.Open();
            using var cmd = new NpgsqlCommand(sql, conn) { CommandTimeout = 120 };
            if (season != null) cmd.Parameters.AddWithValue("@season", season);
            using var reader = cmd.ExecuteReader();

            int ordId = reader.GetOrdinal("id");
            int ordCompany = reader.GetOrdinal("company");
            int ordProfile = reader.GetOrdinal("jobprofile");
            int ordPackage = reader.GetOrdinal("package");
            int ordPackageInfo = reader.GetOrdinal("packageinfo");
            int ordLocation = reader.GetOrdinal("location");
            int ordCategory = reader.GetOrdinal("placementcategory");
            int ordUpdated = reader.GetOrdinal("updateddatetime");
            int ordMarks = reader.GetOrdinal("marks");
            int ordCourses = reader.GetOrdinal("courses");

            while (reader.Read())
            {
                string id = reader.IsDBNull(ordId) ? "" : reader.GetString(ordId);
                if (string.IsNullOrWhiteSpace(id)) continue;

                decimal? package = reader.IsDBNull(ordPackage) ? null : Convert.ToDecimal(reader.GetValue(ordPackage));
                DateTimeOffset? updated = reader.IsDBNull(ordUpdated) ? null : reader.GetFieldValue<DateTimeOffset>(ordUpdated);

                if (updated.HasValue && updated.Value > (dataAsOf ?? DateTimeOffset.MinValue))
                    dataAsOf = updated;

                jobs.Add(new EligibilityJobRow
                {
                    Id = id,
                    Company = reader.IsDBNull(ordCompany) ? "" : reader.GetString(ordCompany),
                    JobProfile = reader.IsDBNull(ordProfile) ? "" : reader.GetString(ordProfile),
                    Package = package,
                    PackageInfo = reader.IsDBNull(ordPackageInfo) ? "" : reader.GetString(ordPackageInfo),
                    Location = reader.IsDBNull(ordLocation) ? "" : reader.GetString(ordLocation),
                    PlacementCategory = reader.IsDBNull(ordCategory) ? "" : reader.GetString(ordCategory),
                    Marks = ParseMarks(reader.IsDBNull(ordMarks) ? null : reader.GetString(ordMarks)),
                    Courses = ParseCourses(reader.IsDBNull(ordCourses) ? null : reader.GetString(ordCourses)),
                });
            }

            return (jobs, dataAsOf);
        }

        internal static IReadOnlyList<(string Level, string Criteria)> ParseMarks(string? json)
        {
            if (string.IsNullOrWhiteSpace(json)) return [];
            try
            {
                using var doc = JsonDocument.Parse(json);
                if (doc.RootElement.ValueKind != JsonValueKind.Array) return [];
                var list = new List<(string, string)>();
                foreach (var el in doc.RootElement.EnumerateArray())
                {
                    string level = el.TryGetProperty("level", out var lv) ? lv.GetString() ?? "" : "";
                    string criteria = el.TryGetProperty("criteria", out var cr) ? cr.GetString() ?? "" : "";
                    list.Add((level, criteria));
                }
                return list;
            }
            catch (JsonException)
            {
                return [];
            }
        }

        internal static IReadOnlyList<string> ParseCourses(string? json)
        {
            if (string.IsNullOrWhiteSpace(json)) return [];
            try
            {
                using var doc = JsonDocument.Parse(json);
                if (doc.RootElement.ValueKind != JsonValueKind.Array) return [];
                var list = new List<string>();
                foreach (var el in doc.RootElement.EnumerateArray())
                {
                    string? name = el.ValueKind == JsonValueKind.String ? el.GetString() : null;
                    if (!string.IsNullOrWhiteSpace(name)) list.Add(name);
                }
                return list;
            }
            catch (JsonException)
            {
                return [];
            }
        }
    }
}
