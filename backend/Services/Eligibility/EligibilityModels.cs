using System.Text.Json.Serialization;

namespace JIITPlacement.Services.Eligibility
{
    /// <summary>
    /// Request/response contract for the CGPA Eligibility Dashboard.
    ///
    /// This feature is deliberately INDEPENDENT of the chatbot: it re-implements
    /// the same documented business rules (inclusive cutoff, the &gt;10 = percentage
    /// / &lt;=10 = CGPA unit rule, level-to-input mapping, course matching and
    /// deadline expiry) against the authoritative job tables, and exposes them
    /// through a plain JSON endpoint. No chatbot service, parser or LLM is used.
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

        /// <summary>Human label, e.g. "UG CGPA ≥ 6".</summary>
        [JsonPropertyName("description")] public string Description { get; init; } = "";

        /// <summary>Pass | Fail | MissingInput | MissingData | Unevaluable | NotApplicable.</summary>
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
        [JsonPropertyName("deadline")] public DateTimeOffset? Deadline { get; init; }
        [JsonPropertyName("status")] public string Status { get; init; } = "";

        /// <summary>Derived from placementcategory / jobprofile text (no authoritative
        /// placementtype column exists). "Internship" | "Full-time".</summary>
        [JsonPropertyName("jobType")] public string JobType { get; init; } = "Full-time";

        /// <summary>Eligible | Ineligible | Unresolved — mutually exclusive.</summary>
        [JsonPropertyName("verdict")] public string Verdict { get; init; } = "Unresolved";

        /// <summary>Whether the application is still open (status + deadline).</summary>
        [JsonPropertyName("isOpen")] public bool IsOpen { get; init; }

        [JsonPropertyName("openDetail")] public string OpenDetail { get; init; } = "";

        /// <summary>The job's UG CGPA cutoff for display (null when none recorded).</summary>
        [JsonPropertyName("cgpaCutoff")] public decimal? CgpaCutoff { get; init; }

        /// <summary>Display form of the cutoff, e.g. "≥ 6 CGPA" (null when none).</summary>
        [JsonPropertyName("cutoffDisplay")] public string? CutoffDisplay { get; init; }

        [JsonPropertyName("reasons")] public IReadOnlyList<EligibilityReason> Reasons { get; init; } = [];
        [JsonPropertyName("criteria")] public IReadOnlyList<EligibilityCriterion> Criteria { get; init; } = [];
    }

    /// <summary>GET /api/eligibility -> Data.</summary>
    public sealed class EligibilityResult
    {
        [JsonPropertyName("cgpa")] public decimal? Cgpa { get; init; }
        [JsonPropertyName("course")] public string? Course { get; init; }

        /// <summary>Server clock at the moment verdicts were computed.</summary>
        [JsonPropertyName("generatedAt")] public DateTimeOffset GeneratedAt { get; init; }

        /// <summary>Freshness: the newest updateddatetime across the evaluated jobs.</summary>
        [JsonPropertyName("dataAsOf")] public DateTimeOffset? DataAsOf { get; init; }

        [JsonPropertyName("jobs")] public IReadOnlyList<EligibleJob> Jobs { get; init; } = [];
    }

    /// <summary>Normalised query for the evaluator (parsed + validated input).</summary>
    public sealed class EligibilityQuery
    {
        public decimal? Cgpa { get; init; }
        /// <summary>Canonical branch/course code (CSE / ECE / IT / …) or a verbatim course.</summary>
        public string? Course { get; init; }
        public string? Program { get; init; }
    }
}
