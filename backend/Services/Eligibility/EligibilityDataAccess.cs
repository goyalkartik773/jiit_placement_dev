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
    /// issues ONE plain, parameterless, read-only SELECT that aggregates
    /// DISTINCT marks and courses per job. It creates no tables, runs no
    /// migration, and never writes.
    ///
    /// The SQL string is a compile-time constant with no user input spliced in,
    /// so there is no injection surface. The connection string is resolved from
    /// configuration exactly as DataEntity does.
    /// </summary>
    public sealed class EligibilityDataAccess
    {
        // Read-only projection over the three authoritative tables. The DISTINCT
        // sub-selects collapse the duplicated child rows.
        private const string Sql = """
            SELECT j.id,
                   COALESCE(j.company, '')            AS company,
                   COALESCE(j.jobprofile, '')         AS jobprofile,
                   j.package,
                   COALESCE(j.packageinfo, '')        AS packageinfo,
                   COALESCE(j.location, '')           AS location,
                   j.deadline,
                   COALESCE(j.status, '')             AS status,
                   COALESCE(j.placementcategory, '')  AS placementcategory,
                   COALESCE(j.jobdescription, '')     AS jobdescription,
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
        {
            var jobs = new List<EligibilityJobRow>();
            DateTimeOffset? dataAsOf = null;

            using var conn = new NpgsqlConnection(_connectionString);
            conn.Open();
            using var cmd = new NpgsqlCommand(Sql, conn) { CommandTimeout = 120 };
            using var reader = cmd.ExecuteReader();

            int ordId = reader.GetOrdinal("id");
            int ordCompany = reader.GetOrdinal("company");
            int ordProfile = reader.GetOrdinal("jobprofile");
            int ordPackage = reader.GetOrdinal("package");
            int ordPackageInfo = reader.GetOrdinal("packageinfo");
            int ordLocation = reader.GetOrdinal("location");
            int ordDeadline = reader.GetOrdinal("deadline");
            int ordStatus = reader.GetOrdinal("status");
            int ordCategory = reader.GetOrdinal("placementcategory");
            int ordDescription = reader.GetOrdinal("jobdescription");
            int ordUpdated = reader.GetOrdinal("updateddatetime");
            int ordMarks = reader.GetOrdinal("marks");
            int ordCourses = reader.GetOrdinal("courses");

            while (reader.Read())
            {
                string id = reader.IsDBNull(ordId) ? "" : reader.GetString(ordId);
                if (string.IsNullOrWhiteSpace(id)) continue;

                decimal? package = reader.IsDBNull(ordPackage) ? null : Convert.ToDecimal(reader.GetValue(ordPackage));
                DateTimeOffset? deadline = reader.IsDBNull(ordDeadline) ? null : reader.GetFieldValue<DateTimeOffset>(ordDeadline);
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
                    Deadline = deadline,
                    Status = reader.IsDBNull(ordStatus) ? "" : reader.GetString(ordStatus),
                    PlacementCategory = reader.IsDBNull(ordCategory) ? "" : reader.GetString(ordCategory),
                    JobDescription = reader.IsDBNull(ordDescription) ? "" : reader.GetString(ordDescription),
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
