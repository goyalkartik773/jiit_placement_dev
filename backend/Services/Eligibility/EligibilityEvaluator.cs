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
        public DateTimeOffset? Deadline { get; init; }
        public string Status { get; init; } = "";
        public string PlacementCategory { get; init; } = "";
        public string JobDescription { get; init; } = "";

        /// <summary>Deduplicated (level, criteria) eligibility marks.</summary>
        public IReadOnlyList<(string Level, string Criteria)> Marks { get; init; } = [];

        /// <summary>Deduplicated eligible course names.</summary>
        public IReadOnlyList<string> Courses { get; init; } = [];
    }

    /// <summary>
    /// Deterministic CGPA/eligibility evaluator for the dashboard.
    ///
    /// This is an INDEPENDENT implementation of the site's established business
    /// rules (documented once, applied identically here and in the chatbot):
    ///   * criteria &gt; 10 read as a percentage, &lt;= 10 as a CGPA; 0 = no bar.
    ///   * cutoff comparison is INCLUSIVE: actual &gt;= cutoff.
    ///   * level UG uses the student CGPA (or UG percentage for %-unit values);
    ///     CLASS_X / CLASS_XII use the corresponding percentage inputs.
    ///   * a missing criterion is UNRESOLVED, never silently satisfied.
    ///   * verdict precedence: not open -&gt; Ineligible; any Fail -&gt; Ineligible;
    ///     any blocking (missing input/data, unevaluable) -&gt; Unresolved; else Eligible.
    ///
    /// No chatbot service, parser or LLM is referenced.
    /// </summary>
    public static class EligibilityEvaluator
    {
        /// <summary>
        /// Evaluates one job for the given student profile.
        /// The verdict is one of "Eligible" / "Ineligible" / "Unresolved".
        /// </summary>
        public static EligibleJob Evaluate(
            EligibilityJobRow job,
            decimal? cgpa,
            string? course,
            string? program,
            DateTimeOffset now)
        {
            var criteria = new List<EligibilityCriterion>();
            var reasons = new List<EligibilityReason>();

            // ---- 1. Openness (status + deadline) ----------------------------
            bool isOpen;
            string openDetail;
            if (!string.Equals(job.Status, "Active", StringComparison.OrdinalIgnoreCase))
            {
                isOpen = false;
                openDetail = $"status is '{job.Status}', not 'Active'";
            }
            else if (job.Deadline.HasValue && job.Deadline.Value <= now)
            {
                isOpen = false;
                openDetail = $"application deadline {job.Deadline.Value:yyyy-MM-dd} has passed";
            }
            else if (job.Deadline.HasValue)
            {
                isOpen = true;
                openDetail = $"open — deadline {job.Deadline.Value:yyyy-MM-dd}";
            }
            else
            {
                isOpen = true;
                openDetail = "open — no application deadline recorded";
            }

            // ---- 2. Eligibility marks --------------------------------------
            decimal? ugCgpaCutoff = null;
            if (job.Marks.Count == 0)
            {
                criteria.Add(new EligibilityCriterion
                {
                    Dimension = "eligibility marks",
                    Description = "Recorded eligibility criteria",
                    State = "MissingData",
                    Detail = "No eligibility criteria are recorded for this job — eligibility cannot be verified.",
                });
            }
            else
            {
                foreach (var (level, rawCriteria) in job.Marks)
                {
                    var eval = EvaluateMark(level, rawCriteria, cgpa);
                    criteria.Add(eval);

                    // Surface the UG CGPA cutoff for the results table.
                    if (string.Equals(level?.Trim(), "UG", StringComparison.OrdinalIgnoreCase) &&
                        decimal.TryParse(rawCriteria, NumberStyles.Float, CultureInfo.InvariantCulture, out decimal v) &&
                        v > 0 && v <= 10 && ugCgpaCutoff is null)
                    {
                        ugCgpaCutoff = v;
                    }
                }
            }

            // ---- 3. Eligible courses ---------------------------------------
            criteria.Add(EvaluateCourses(job, course, program));

            // ---- 4. Verdict -------------------------------------------------
            bool hasFail = criteria.Any(c => c.State == "Fail");
            bool hasBlocking = criteria.Any(c =>
                c.State is "MissingInput" or "MissingData" or "Unevaluable");

            string verdict;
            if (!isOpen)
            {
                verdict = "Ineligible";
                reasons.Add(new EligibilityReason
                {
                    Dimension = "Application window",
                    Detail = $"Not open: {openDetail}.",
                });
            }
            else if (hasFail)
            {
                verdict = "Ineligible";
            }
            else if (hasBlocking)
            {
                verdict = "Unresolved";
            }
            else
            {
                verdict = "Eligible";
            }

            foreach (var c in criteria)
            {
                if (c.State is "Fail" or "MissingInput" or "MissingData" or "Unevaluable")
                    reasons.Add(new EligibilityReason { Dimension = c.Description, Detail = c.Detail });
            }

            string? cutoffDisplay = ugCgpaCutoff.HasValue
                ? $"≥ {ugCgpaCutoff.Value.ToString(CultureInfo.InvariantCulture)} CGPA"
                : null;

            return new EligibleJob
            {
                Id = job.Id,
                Company = job.Company,
                JobProfile = job.JobProfile,
                Package = job.Package,
                PackageInfo = job.PackageInfo,
                Location = job.Location,
                Deadline = job.Deadline,
                Status = job.Status,
                JobType = DeriveJobType(job.PlacementCategory, job.JobProfile),
                Verdict = verdict,
                IsOpen = isOpen,
                OpenDetail = openDetail,
                CgpaCutoff = ugCgpaCutoff,
                CutoffDisplay = cutoffDisplay,
                Reasons = reasons,
                Criteria = criteria,
            };
        }

        /// <summary>
        /// One eligibility mark: unit rule (&gt;10 = %, &lt;=10 = CGPA), 0 = no bar,
        /// inclusive comparison, and level-to-input mapping.
        /// </summary>
        internal static EligibilityCriterion EvaluateMark(string level, string rawCriteria, decimal? cgpa)
        {
            string lvl = (level ?? string.Empty).Trim().ToUpperInvariant();
            string desc = $"{LevelLabel(lvl)} ≥ {rawCriteria}";

            if (!decimal.TryParse(rawCriteria, NumberStyles.Float, CultureInfo.InvariantCulture, out decimal value))
            {
                return new EligibilityCriterion
                {
                    Dimension = "eligibility marks",
                    Description = desc,
                    State = "Unevaluable",
                    Detail = $"Recorded criteria '{rawCriteria}' is not a number — cannot be evaluated.",
                };
            }

            if (value == 0)
            {
                return new EligibilityCriterion
                {
                    Dimension = "eligibility marks",
                    Description = desc,
                    State = "Pass",
                    Detail = "Recorded as 0 = no minimum bar.",
                };
            }

            bool isPercent = value > 10; // the site's unit rule

            switch (lvl)
            {
                case "UG":
                    if (!isPercent)
                    {
                        if (cgpa is null)
                            return Missing(desc, "UG CGPA required — your CGPA was not provided.");
                        return Compare(desc, cgpa.Value, value, "CGPA");
                    }
                    // A percentage-scale UG criterion needs a UG percentage the
                    // dashboard does not collect — reported as unresolved.
                    return new EligibilityCriterion
                    {
                        Dimension = "eligibility marks",
                        Description = desc,
                        State = "Unevaluable",
                        Detail = "UG percentage criterion — this dashboard collects CGPA, not UG percentage, so it cannot be verified.",
                    };

                case "PG":
                case "CLASS_X":
                case "CLASS_XII":
                case "ITI":
                default:
                    // These levels need Class X / XII / ITI marks the dashboard
                    // does not collect. Reported as unresolved, never satisfied.
                    return new EligibilityCriterion
                    {
                        Dimension = "eligibility marks",
                        Description = desc,
                        State = "Unevaluable",
                        Detail = $"{LevelLabel(lvl)} criterion — this dashboard collects CGPA only, so it cannot be verified.",
                    };
            }
        }

        /// <summary>The eligible-course (branch) criterion.</summary>
        internal static EligibilityCriterion EvaluateCourses(EligibilityJobRow job, string? course, string? program)
        {
            const string desc = "Eligible degree disciplines";
            if (job.Courses.Count == 0)
            {
                return new EligibilityCriterion
                {
                    Dimension = "eligible courses",
                    Description = desc,
                    State = "MissingData",
                    Detail = "No eligible-course list is recorded for this job — branch eligibility cannot be verified.",
                };
            }

            // Branch-specific eligibility requires a BRANCH. A program alone
            // (e.g. "B.Tech") cannot confirm the student belongs to the job's
            // eligible disciplines — an ECE-only job would otherwise be called
            // a match for every B.Tech student — so it stays UNRESOLVED rather
            // than being guessed either way.
            if (string.IsNullOrWhiteSpace(course))
            {
                return new EligibilityCriterion
                {
                    Dimension = "eligible courses",
                    Description = desc,
                    State = "MissingInput",
                    Detail = $"Your branch was not provided (the job lists {job.Courses.Count} eligible disciplines), so branch eligibility cannot be verified.",
                };
            }

            // Branch given: the program (when supplied) narrows which recorded
            // disciplines are relevant; without it every level for that branch counts.
            bool match = job.Courses.Any(c => EligibilityCourseMatcher.Matches(c, course, program));
            return match
                ? new EligibilityCriterion
                {
                    Dimension = "eligible courses",
                    Description = desc,
                    State = "Pass",
                    Detail = $"Branch {course} is one of the job's {job.Courses.Count} eligible disciplines.",
                }
                : new EligibilityCriterion
                {
                    Dimension = "eligible courses",
                    Description = desc,
                    State = "Fail",
                    Detail = $"Branch {course} is not among the job's {job.Courses.Count} eligible disciplines.",
                };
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
            System.Text.RegularExpressions.Regex.IsMatch(text, @"\bintern(?:ship)?\b", RegexOptions.IgnoreCase);

        private static EligibilityCriterion Compare(string desc, decimal actual, decimal cutoff, string unit) =>
            actual >= cutoff
                ? new EligibilityCriterion
                {
                    Dimension = "eligibility marks",
                    Description = desc,
                    State = "Pass",
                    Detail = $"Your {unit} {actual.ToString(CultureInfo.InvariantCulture)} ≥ required {cutoff.ToString(CultureInfo.InvariantCulture)}.",
                }
                : new EligibilityCriterion
                {
                    Dimension = "eligibility marks",
                    Description = desc,
                    State = "Fail",
                    Detail = $"Your {unit} {actual.ToString(CultureInfo.InvariantCulture)} < required {cutoff.ToString(CultureInfo.InvariantCulture)}.",
                };

        private static EligibilityCriterion Missing(string desc, string detail) => new()
        {
            Dimension = "eligibility marks",
            Description = desc,
            State = "MissingInput",
            Detail = detail,
        };

        private static string LevelLabel(string level) => level switch
        {
            "UG" => "UG CGPA",
            "PG" => "PG CGPA",
            "CLASS_X" => "Class X",
            "CLASS_XII" => "Class XII",
            "ITI" => "ITI",
            _ => level,
        };
    }
}
