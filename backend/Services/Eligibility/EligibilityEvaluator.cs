using System.Globalization;
using System.Text.RegularExpressions;

namespace JIITPlacement.Services.Eligibility
{
    /// <summary>Raw rows read from the job tables for one job.</summary>
    public sealed class EligibilityJobRow
    {
        public required string Id { get; init; }
        public required string Company { get; init; }
        public required string JobProfile { get; init; }
        public decimal? Package { get; init; }
        public string PackageInfo { get; init; } = "";
        public string Location { get; init; } = "";
        public string PlacementCategory { get; init; } = "";

        /// <summary>Deduplicated (level, criteria) eligibility marks.</summary>
        public IReadOnlyList<(string Level, string Criteria)> Marks { get; init; } = [];

        /// <summary>Deduplicated eligible course names.</summary>
        public IReadOnlyList<string> Courses { get; init; } = [];
    }

    /// <summary>
    /// Deterministic eligibility evaluator for the dashboard — the ONLY place a
    /// verdict is decided. Independent re-implementation of the site's
    /// established business rules against the recorded job tables:
    ///
    ///   * TWO verdicts only: "Eligible" / "Ineligible". Any recorded criterion
    ///     whose cutoff exceeds the student's value → Ineligible; everything
    ///     else → Eligible. No third bucket, no window/deadline/status logic.
    ///   * Unit rule (documented once, also in frontend/src/utils/tiers.ts):
    ///     criteria &gt; 10 are percentages, ≤ 10 are on the 10-point CGPA scale,
    ///     0 = no bar. The two scales run in parallel (CGPA × 10 = %), which the
    ///     data itself confirms: Servosys records CLASS_XII "7" with the
    ///     description "Minimum 70% marks throughout academics".
    ///   * Level mapping: UG/PG compare against the student's CGPA (a %-unit UG
    ///     criterion is compared as CGPA × 10); CLASS_X against the Class X
    ///     percentage; CLASS_XII against the Class XII percentage (a ≤10 value
    ///     there is read on the 10-point scale and multiplied by 10).
    ///     ITI / DUAL / unknown levels are other qualification tracks:
    ///     recorded as NotApplicable notes, never compared and never a verdict.
    ///   * Comparison is inclusive: actual &gt;= cutoff passes.
    ///   * Missing course list = no branch restriction (Pass). 0 criteria
    ///     recorded = no bar (Pass) — absence of a rule is not a rule.
    ///
    /// Gap year is a mandatory PROFILE field only: the structured criteria hold
    /// no gap-year rules, so it deliberately never appears in any comparison
    /// (documented in the UI). No chatbot service, parser or LLM is referenced.
    /// </summary>
    public static class EligibilityEvaluator
    {
        /// <summary>Evaluates one job for the given (validated) student profile.</summary>
        public static EligibleJob Evaluate(EligibilityJobRow job, EligibilityQuery query)
        {
            var criteria = new List<EligibilityCriterion>();
            var reasons = new List<EligibilityReason>();

            // ---- 1. Every recorded eligibility mark ----------------------
            foreach (var (level, rawCriteria) in job.Marks)
            {
                criteria.Add(EvaluateMark(level, rawCriteria, query));
            }

            // ---- 2. Eligible courses (branch + program) -------------------
            criteria.Add(EvaluateCourses(job, query.Course, query.Program));

            // ---- 3. Verdict: one failing recorded criterion is enough -----
            bool hasFail = criteria.Any(c => c.State == "Fail");
            string verdict = hasFail ? "Ineligible" : "Eligible";

            foreach (var c in criteria)
            {
                if (c.State == "Fail")
                    reasons.Add(new EligibilityReason { Dimension = c.Description, Detail = c.Detail });
            }

            // ---- 4. Surface the UG cutoff for the results table ----------
            decimal? ugCgpaCutoff = null;
            string? cutoffDisplay = null;
            foreach (var (level, rawCriteria) in job.Marks)
            {
                if (!string.Equals(level?.Trim(), "UG", StringComparison.OrdinalIgnoreCase)) continue;
                if (!decimal.TryParse(rawCriteria, NumberStyles.Float, CultureInfo.InvariantCulture, out decimal v)) continue;
                if (v == 0 || cutoffDisplay != null) continue; // 0 = no bar; first recorded cutoff wins

                if (v <= 10)
                {
                    ugCgpaCutoff = v;
                    cutoffDisplay = $"≥ {Num(v)} CGPA";
                }
                else
                {
                    // %-unit UG criterion on the site's 10-point parallel scale.
                    ugCgpaCutoff = v / 10m;
                    cutoffDisplay = $"≥ {Num(v)}% (≈ {Num(v / 10m)} CGPA)";
                }
            }

            // ---- 5. Requirements line: applicable recorded marks ---------
            // (NotApplicable lines — other qualification tracks — and the
            //  branch criterion are excluded; the branch has its own reason.)
            var requirements = criteria
                .Where(c => c.Dimension == "eligibility marks" && c.State != "NotApplicable")
                .Select(c => c.Description)
                .Distinct()
                .ToList();

            return new EligibleJob
            {
                Id = job.Id,
                Company = job.Company,
                JobProfile = job.JobProfile,
                Package = job.Package,
                PackageInfo = job.PackageInfo,
                Location = job.Location,
                JobType = DeriveJobType(job.PlacementCategory, job.JobProfile),
                Verdict = verdict,
                CgpaCutoff = ugCgpaCutoff,
                CutoffDisplay = cutoffDisplay,
                Requirements = requirements,
                Reasons = reasons,
                Criteria = criteria,
            };
        }

        /// <summary>
        /// One recorded eligibility mark against the matching profile input.
        /// Pass = met, Fail = not met (drives Ineligible), NotApplicable =
        /// different qualification track / not comparable (informational).
        /// </summary>
        internal static EligibilityCriterion EvaluateMark(string level, string rawCriteria, EligibilityQuery query)
        {
            string lvl = (level ?? string.Empty).Trim().ToUpperInvariant();
            string label = LevelLabel(lvl);

            if (!decimal.TryParse(rawCriteria, NumberStyles.Float, CultureInfo.InvariantCulture, out decimal value))
            {
                return Mark(
                    $"{label} criteria '{rawCriteria}'",
                    "NotApplicable",
                    "Recorded criteria is not a number — recorded as a note, never treated as met or unmet.");
            }

            if (value == 0)
            {
                return Mark(
                    $"{label} — no minimum bar",
                    "Pass",
                    "Recorded as 0 = no minimum bar.");
            }

            switch (lvl)
            {
                case "UG":
                case "PG":
                {
                    if (value <= 10)
                    {
                        string desc = $"{label} ≥ {Num(value)}";
                        return query.Cgpa >= value
                            ? Mark(desc, "Pass", $"Your CGPA {Num(query.Cgpa)} ≥ required {Num(value)}.")
                            : Mark(desc, "Fail", $"Your CGPA {Num(query.Cgpa)} < required {Num(value)}.");
                    }

                    // %-unit criterion: compared on the site's 10-point
                    // parallel scale (CGPA × 10 = %), documented in tiers.ts.
                    decimal pct = query.Cgpa * 10m;
                    string descPct = $"{label} ≥ {Num(value / 10m)} (≥ {Num(value)}%)";
                    return pct >= value
                        ? Mark(descPct, "Pass", $"Your CGPA {Num(query.Cgpa)} (≈ {Num(pct)}%) ≥ required {Num(value)}%.")
                        : Mark(descPct, "Fail", $"Your CGPA {Num(query.Cgpa)} (≈ {Num(pct)}%) < required {Num(value)}%.");
                }

                case "CLASS_X":
                case "CLASS_XII":
                {
                    bool isX = lvl == "CLASS_X";
                    string school = isX ? "Class X" : "Class XII";
                    decimal actual = isX ? query.ClassX : query.ClassXII;

                    if (value > 10)
                    {
                        string desc = $"{school} ≥ {Num(value)}%";
                        return actual >= value
                            ? Mark(desc, "Pass", $"Your {school} {Num(actual)}% ≥ required {Num(value)}%.")
                            : Mark(desc, "Fail", $"Your {school} {Num(actual)}% < required {Num(value)}%.");
                    }

                    // ≤10 on a percentage level: read on the 10-point scale and
                    // multiplied by 10 (confirmed by Servosys: criteria "7" with
                    // description "Minimum 70% marks throughout academics").
                    decimal converted = value * 10m;
                    string descConv = $"{school} ≥ {Num(converted)}%";
                    string note = $" Recorded as {Num(value)} on the 10-point scale.";
                    return actual >= converted
                        ? Mark(descConv, "Pass", $"Your {school} {Num(actual)}% ≥ required {Num(converted)}%." + note)
                        : Mark(descConv, "Fail", $"Your {school} {Num(actual)}% < required {Num(converted)}%." + note);
                }

                default:
                    // ITI / DUAL / unknown — a qualification track this profile
                    // does not sit on. Recorded, shown, never compared, never a
                    // verdict (the branch/campus criteria still apply normally).
                    return Mark(
                        $"{label} ≥ {Num(value)}",
                        "NotApplicable",
                        $"Recorded for the {label} qualification track — this profile is evaluated on its own degree and schooling inputs, so this line is not compared.");
            }
        }

        /// <summary>The eligible-course (branch + program) criterion.</summary>
        internal static EligibilityCriterion EvaluateCourses(EligibilityJobRow job, string course, string program)
        {
            const string desc = "Eligible disciplines";

            if (job.Courses.Count == 0)
            {
                return Course(desc, "Pass", "No eligible-course list is recorded — no branch restriction to enforce.");
            }

            // Defensive: the API contract makes branch + program mandatory, so
            // an empty branch can only arrive from a direct call — fail closed
            // rather than assume a branch-restricted job matches everyone.
            if (string.IsNullOrWhiteSpace(course))
            {
                return Course(desc, "Fail", "Your branch was not provided, so the job's branch restriction cannot be satisfied.");
            }

            bool match = job.Courses.Any(c => EligibilityCourseMatcher.Matches(c, course, program));
            return match
                ? Course(desc, "Pass", $"Branch {course} ({program}) is one of the job's {job.Courses.Count} eligible disciplines.")
                : Course(desc, "Fail", $"Branch {course} ({program}) is not among the job's {job.Courses.Count} eligible disciplines.");
        }

        /// <summary>
        /// Job type derived from the two free-text columns that carry the signal.
        /// There is no authoritative placementtype column (it is empty for every
        /// row), so this is a documented derivation — not a database fact.
        /// </summary>
        internal static string DeriveJobType(string placementCategory, string jobProfile)
        {
            bool intern =
                ContainsIntern(placementCategory) || ContainsIntern(jobProfile);
            return intern ? "Internship" : "Full-time";
        }

        private static bool ContainsIntern(string? text) =>
            !string.IsNullOrWhiteSpace(text) &&
            Regex.IsMatch(text, @"\bintern(?:ship)?\b", RegexOptions.IgnoreCase);

        /// <summary>10-point formatting: 7 → "7", 6.5 → "6.5", 82.0 → "82".</summary>
        private static string Num(decimal value) =>
            value.ToString("0.##", CultureInfo.InvariantCulture);

        private static EligibilityCriterion Mark(string desc, string state, string detail) => new()
        {
            Dimension = "eligibility marks",
            Description = desc,
            State = state,
            Detail = detail,
        };

        private static EligibilityCriterion Course(string desc, string state, string detail) => new()
        {
            Dimension = "eligible courses",
            Description = desc,
            State = state,
            Detail = detail,
        };

        /// <summary>Requirement label per level ("UG CGPA" criteria show as "CGPA").</summary>
        private static string LevelLabel(string level) => level switch
        {
            "UG" => "CGPA",
            "PG" => "PG CGPA",
            "CLASS_X" => "Class X",
            "CLASS_XII" => "Class XII",
            _ => level,
        };
    }
}
