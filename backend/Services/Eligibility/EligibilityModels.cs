using System.Text.Json.Serialization;

namespace JIITPlacement.Services.Eligibility
{
    /// <summary>
    /// Request/response contract for the CGPA Eligibility Dashboard.
    ///
    /// This feature is deliberately INDEPENDENT of the chatbot: it re-implements
    /// the same documented business rules against the authoritative job tables
    /// and exposes them through a plain JSON endpoint. No chatbot service,
    /// parser or LLM is used.
    ///
    /// The contract is built around ONE mandatory student profile:
    ///   cgpa (0-10), course (branch), program, classx (0-100),
    ///   classxii (0-100), gapyear (true|false).
    ///
    /// Every job gets exactly ONE of TWO verdicts — "Eligible" / "Ineligible":
    /// any recorded criterion the profile fails (cutoff &gt; your value) puts the
    /// job in Ineligible; when every recorded criterion passes (or is not
    /// applicable to this profile's track, or nothing is recorded at all) it is
    /// Eligible. There is no third bucket and no deadline/window logic.
    /// </summary>

    /// <summary>Why a job landed in its verdict bucket — shown verbatim in the UI.</summary>
    public sealed class EligibilityReason
    {
        [JsonPropertyName("dimension")] public string Dimension { get; init; } = "";
        [JsonPropertyName("detail")] public string Detail { get; init; } = "";
    }

    /// <summary>One evaluated criterion (a single eligibility mark, the course list, …).</summary>
    public sealed class EligibilityCriterion
    {
        /// <summary>"eligibility marks" | "eligible courses".</summary>
        [JsonPropertyName("dimension")] public string Dimension { get; init; } = "";

        /// <summary>Requirement label, e.g. "CGPA ≥ 6", "Class X ≥ 60%".</summary>
        [JsonPropertyName("description")] public string Description { get; init; } = "";

        /// <summary>
        /// Pass    — recorded requirement met by this profile.
        /// Fail    — recorded requirement NOT met (drives Ineligible).
        /// NotApplicable — recorded for a different qualification track (e.g. ITI)
        ///                 or not comparable; informational only, never a verdict.
        /// </summary>
        [JsonPropertyName("state")] public string State { get; init; } = "";

        [JsonPropertyName("detail")] public string Detail { get; init; } = "";
    }

    /// <summary>A job with its eligibility verdict computed for one student profile.</summary>
    public sealed class EligibleJob
    {
        /// <summary>Job UUID — used only to build the /jobs/{id} details link.</summary>
        [JsonPropertyName("id")] public string Id { get; init; } = "";

        [JsonPropertyName("company")] public string Company { get; init; } = "";
        [JsonPropertyName("jobProfile")] public string JobProfile { get; init; } = "";

        /// <summary>Annual CTC in INR (rupees). 0 / null = not disclosed.</summary>
        [JsonPropertyName("package")] public decimal? Package { get; init; }

        [JsonPropertyName("packageInfo")] public string PackageInfo { get; init; } = "";
        [JsonPropertyName("location")] public string Location { get; init; } = "";

        /// <summary>Derived from placementcategory / jobprofile text (no authoritative
        /// placementtype column exists). "Internship" | "Full-time".</summary>
        [JsonPropertyName("jobType")] public string JobType { get; init; } = "Full-time";

        /// <summary>"Eligible" | "Ineligible" — the only two verdicts.</summary>
        [JsonPropertyName("verdict")] public string Verdict { get; init; } = "Ineligible";

        /// <summary>The job's UG CGPA cutoff for display (null when none recorded).
        /// Percentage-scale UG criteria are converted via the site's 10-point
        /// parallel scale (CGPA × 10 = %) so the column stays comparable.</summary>
        [JsonPropertyName("cgpaCutoff")] public decimal? CgpaCutoff { get; init; }

        /// <summary>Display form, e.g. "≥ 6 CGPA" / "≥ 85% (≈ 8.5 CGPA)".</summary>
        [JsonPropertyName("cutoffDisplay")] public string? CutoffDisplay { get; init; }

        /// <summary>
        /// The job's recorded marks requirements that APPLY to this profile,
        /// e.g. ["CGPA ≥ 7", "Class X ≥ 60%"]. Not-applicable lines (ITI track)
        /// and the branch list are excluded — the branch check has its own
        /// reason/detail. Empty = no applicable marks criteria recorded.
        /// </summary>
        [JsonPropertyName("requirements")] public IReadOnlyList<string> Requirements { get; init; } = [];

        [JsonPropertyName("reasons")] public IReadOnlyList<EligibilityReason> Reasons { get; init; } = [];
        [JsonPropertyName("criteria")] public IReadOnlyList<EligibilityCriterion> Criteria { get; init; } = [];
    }

    /// <summary>GET /api/eligibility -> Data.</summary>
    public sealed class EligibilityResult
    {
        [JsonPropertyName("cgpa")] public decimal Cgpa { get; init; }
        [JsonPropertyName("course")] public string Course { get; init; } = "";
        [JsonPropertyName("program")] public string Program { get; init; } = "";
        [JsonPropertyName("classX")] public decimal ClassX { get; init; }
        [JsonPropertyName("classXII")] public decimal ClassXII { get; init; }

        /// <summary>Profile field only: the recorded criteria contain no structured
        /// gap-year rules, so this never changes a verdict (stated in the UI).</summary>
        [JsonPropertyName("gapYear")] public bool GapYear { get; init; }

        /// <summary>Server clock at the moment verdicts were computed.</summary>
        [JsonPropertyName("generatedAt")] public DateTimeOffset GeneratedAt { get; init; }

        /// <summary>Freshness: the newest updateddatetime across the evaluated jobs.</summary>
        [JsonPropertyName("dataAsOf")] public DateTimeOffset? DataAsOf { get; init; }

        [JsonPropertyName("jobs")] public IReadOnlyList<EligibleJob> Jobs { get; init; } = [];
    }

    /// <summary>
    /// Normalised, fully-validated query for the evaluator. The controller only
    /// builds this after every mandatory input has passed validation, so the
    /// evaluator never sees null/absent input and never has to guess.
    /// </summary>
    public sealed class EligibilityQuery
    {
        public decimal Cgpa { get; init; }

        /// <summary>Canonical branch code (CSE / ECE / …), or the program itself
        /// for programs without branches (MCA).</summary>
        public string Course { get; init; } = "";

        /// <summary>B.Tech | Integrated | MTech | MCA.</summary>
        public string Program { get; init; } = "";

        /// <summary>Class X percentage (0-100).</summary>
        public decimal ClassX { get; init; }

        /// <summary>Class XII percentage (0-100).</summary>
        public decimal ClassXII { get; init; }

        /// <summary>Profile field only — no recorded verdict effect (see above).</summary>
        public bool GapYear { get; init; }
    }
}
