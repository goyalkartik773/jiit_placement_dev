using JIITPlacement.Services.Eligibility;
using Xunit;

namespace JIITPlacement.Eligibility.Tests;

/// <summary>
/// Contract tests for the server-side verdict engine.
///
/// These pin the site's ESTABLISHED business rules (never redefined here):
/// inclusive cutoff, &gt;10 = percentage / &lt;=10 = CGPA, 0 = no bar, missing
/// input stays Unresolved, deadline expiry closes the window, and the verdict
/// precedence not-open → Ineligible, Fail → Ineligible, blocking → Unresolved.
/// </summary>
public class EligibilityEvaluatorTests
{
    /// <summary>Fixed clock so deadline assertions never depend on "today".</summary>
    private static readonly DateTimeOffset Now = new(2026, 6, 15, 12, 0, 0, TimeSpan.Zero);

    private static EligibilityJobRow Row(
        decimal? cgpaCutoff = 6m,
        DateTimeOffset? deadline = null,
        string status = "Active",
        string profile = "Software Engineer",
        string category = "",
        decimal? package = 400_000m,
        string packageInfo = "",
        (string Level, string Criteria)[]? marks = null,
        string[]? courses = null)
    {
        var effectiveMarks = marks ?? (cgpaCutoff is null
            ? Array.Empty<(string, string)>()
            : new[] { ("UG", cgpaCutoff.Value.ToString(System.Globalization.CultureInfo.InvariantCulture)) });

        return new EligibilityJobRow
        {
            Id = "00000000-0000-0000-0000-000000000001",
            Company = "Acme Corp",
            JobProfile = profile,
            Package = package,
            PackageInfo = packageInfo,
            Deadline = deadline,
            Status = status,
            PlacementCategory = category,
            Marks = effectiveMarks,
            Courses = courses ?? new[] { "B.Tech - CSE" },
        };
    }

    private static EligibleJob Run(
        EligibilityJobRow row,
        decimal? cgpa = 8m,
        string? course = "CSE",
        string? program = null) =>
        EligibilityEvaluator.Evaluate(row, cgpa, course, program, Now);

    // ------------------------------------------------------------------
    // CGPA validity and the cutoff comparison itself
    // ------------------------------------------------------------------

    [Fact]
    public void ExactCutoff_IsEligible_ComparisonIsInclusive()
    {
        // cutoff 6, student exactly 6 → must PASS (>=), never a strict >.
        var job = Run(Row(cgpaCutoff: 6m), cgpa: 6m);

        Assert.Equal("Eligible", job.Verdict);
        Assert.Contains(job.Criteria, c => c.State == "Pass" && c.Detail.Contains("6 ≥ required 6"));
    }

    [Fact]
    public void BelowCutoff_IsIneligible_WithExplainedReason()
    {
        var job = Run(Row(cgpaCutoff: 6m), cgpa: 5.9m);

        Assert.Equal("Ineligible", job.Verdict);
        Assert.Contains(job.Reasons, r => r.Detail.Contains("5.9 < required 6"));
    }

    [Fact]
    public void MissingCgpa_IsUnresolved_NeverGuessedEitherWay()
    {
        var job = Run(Row(cgpaCutoff: 6m), cgpa: null);

        // The verdict is what must never be guessed: with the CGPA axis
        // unverifiable the job stays Unresolved even though the branch axis
        // (fully known) legitimately passes below.
        Assert.Equal("Unresolved", job.Verdict);
        Assert.Contains(job.Criteria, c => c.State == "MissingInput" && c.Dimension == "eligibility marks");
        Assert.DoesNotContain(job.Reasons, r => r.Detail.Contains("≥ required"));
    }

    [Fact]
    public void CutoffZero_MeansNoBar_PassesWithoutTheStudentsCgpaMattering()
    {
        var job = Run(Row(cgpaCutoff: 0m), cgpa: null, course: null);

        Assert.Contains(job.Criteria, c => c.State == "Pass" && c.Detail.Contains("no minimum bar"));
        // The branch axis is still unverified, so the WHOLE job stays Unresolved.
        Assert.Equal("Unresolved", job.Verdict);
    }

    [Fact]
    public void PercentageScaleUgCriterion_IsReportedUnresolved_BecauseOnlyCgpaIsCollected()
    {
        // > 10 = percentage under the site's unit rule; a CGPA cannot satisfy it.
        var row = Row(marks: new[] { ("UG", "75") });

        var job = Run(row, cgpa: 9.5m);

        Assert.Equal("Unresolved", job.Verdict);
        Assert.Contains(job.Criteria, c => c.State == "Unevaluable" && c.Detail.Contains("collects CGPA"));
    }

    // ------------------------------------------------------------------
    // Missing data (cutoff / criteria / courses) stays Unresolved
    // ------------------------------------------------------------------

    [Fact]
    public void NoRecordedCriteria_IsUnresolved()
    {
        var job = Run(Row(cgpaCutoff: null), cgpa: 9m);

        Assert.Equal("Unresolved", job.Verdict);
        Assert.Contains(job.Criteria, c => c.State == "MissingData" && c.Detail.Contains("No eligibility criteria"));
        Assert.Null(job.CgpaCutoff);
        Assert.Null(job.CutoffDisplay);
    }

    [Fact]
    public void NonUgCriterion_AlongsidePassingCgpa_IsStillUnresolved()
    {
        // Class X marks the dashboard does not collect: a passing CGPA must NOT
        // be enough to call the job eligible ("never eligible on CGPA alone").
        var row = Row(marks: new[] { ("UG", "6"), ("CLASS_X", "75") });

        var job = Run(row, cgpa: 9m);

        Assert.Equal("Unresolved", job.Verdict);
        Assert.Contains(job.Criteria, c => c.State == "Unevaluable" && c.Description.StartsWith("Class X"));
    }

    [Fact]
    public void NoCourseList_IsUnresolved_EvenWithPassingCgpa()
    {
        var job = Run(Row(courses: Array.Empty<string>()), cgpa: 9m);

        Assert.Equal("Unresolved", job.Verdict);
        Assert.Contains(job.Criteria, c => c.State == "MissingData" && c.Dimension == "eligible courses");
    }

    // ------------------------------------------------------------------
    // Branch-specific evaluation (the dashboard's core axis)
    // ------------------------------------------------------------------

    [Fact]
    public void BranchProvidedAndListed_IsEligible()
    {
        var job = Run(Row(courses: new[] { "B.Tech - CSE", "B.Tech - IT" }), cgpa: 8m, course: "CSE");

        Assert.Equal("Eligible", job.Verdict);
    }

    [Fact]
    public void BranchProvidedButNotListed_IsIneligible_WithReason()
    {
        var job = Run(Row(courses: new[] { "B.Tech - ECE" }), cgpa: 8m, course: "CSE");

        Assert.Equal("Ineligible", job.Verdict);
        Assert.Contains(job.Reasons, r => r.Detail.Contains("not among the job's"));
    }

    [Fact]
    public void BranchMissing_IsUnresolved_NotProgramOnly()
    {
        // Regression guard: a program alone ("B.Tech") once Passed this axis and
        // would have called a student eligible for a branch-restricted job.
        var job = Run(Row(courses: new[] { "B.Tech - ECE" }), cgpa: 8m, course: null, program: "B.Tech");

        Assert.Equal("Unresolved", job.Verdict);
        Assert.Contains(job.Criteria, c => c.Dimension == "eligible courses" && c.State == "MissingInput");
        Assert.DoesNotContain(job.Criteria, c => c.Dimension == "eligible courses" && c.State == "Pass");
    }

    [Fact]
    public void ProgramMismatch_ShortCircuits_WithoutGuessingTheBranch()
    {
        var job = Run(Row(courses: new[] { "MCA - Master of Computer Applications" }), cgpa: 8m, course: null, program: "B.Tech");

        Assert.Equal("Unresolved", job.Verdict);
    }

    // ------------------------------------------------------------------
    // Drive window (status + deadline) — the established deadline rule
    // ------------------------------------------------------------------

    [Fact]
    public void DeadlinePassed_IsIneligible_EvenWhenEveryCriteriaPasses()
    {
        var row = Row(cgpaCutoff: 6m, deadline: Now.AddDays(-1));

        var job = Run(row, cgpa: 9m);

        Assert.Equal("Ineligible", job.Verdict);
        Assert.False(job.IsOpen);
        Assert.Contains(job.Reasons, r => r.Dimension == "Application window" && r.Detail.Contains("has passed"));
    }

    [Fact]
    public void DeadlineInFuture_IsOpen()
    {
        var job = Run(Row(deadline: Now.AddDays(7)), cgpa: 9m);

        Assert.True(job.IsOpen);
        Assert.Contains("deadline", job.OpenDetail);
    }

    [Fact]
    public void DeadlineTodayAtMidnight_PassedByNoon_IsClosed()
    {
        // Boundary: a deadline of 2026-06-15 00:00 with now = 12:00 same day
        // is <= now, i.e. closed.
        var job = Run(Row(deadline: new DateTimeOffset(2026, 6, 15, 0, 0, 0, TimeSpan.Zero)), cgpa: 9m);

        Assert.False(job.IsOpen);
        Assert.Equal("Ineligible", job.Verdict);
    }

    [Fact]
    public void NonActiveStatus_IsClosed()
    {
        var job = Run(Row(status: "Closed"), cgpa: 9m);

        Assert.False(job.IsOpen);
        Assert.Equal("Ineligible", job.Verdict);
        Assert.Contains("not 'Active'", job.OpenDetail);
    }

    [Fact]
    public void NoDeadline_IsOpen()
    {
        var job = Run(Row(deadline: null), cgpa: 9m);

        Assert.True(job.IsOpen);
        Assert.Contains("no application deadline", job.OpenDetail);
    }

    // ------------------------------------------------------------------
    // Missing package + job type derivation (documented, not fabricated)
    // ------------------------------------------------------------------

    [Fact]
    public void MissingPackage_IsCarriedThroughAsNull_NotZero()
    {
        var job = Run(Row(package: null, packageInfo: "Competitive"), cgpa: 9m);

        Assert.Equal("Eligible", job.Verdict);
        Assert.Null(job.Package);
        Assert.Equal("Competitive", job.PackageInfo);
    }

    [Theory]
    [InlineData("Software Engineering Intern", "Internship")]
    [InlineData("Software Engineer Intern (Summer)", "Internship")]
    [InlineData("Graduate Engineer Trainee", "Full-time")]
    [InlineData("Associate Software Engineer", "Full-time")]
    public void JobType_IsDerivedFromRecordedText(string profile, string expected)
    {
        var job = Run(Row(profile: profile), cgpa: 9m);

        Assert.Equal(expected, job.JobType);
    }

    // ------------------------------------------------------------------
    // Display surfacing + the invariant the summary cards depend on
    // ------------------------------------------------------------------

    [Fact]
    public void UgCutoff_IsSurfacedForTheCutoffColumn()
    {
        var job = Run(Row(cgpaCutoff: 7.5m), cgpa: 9m);

        Assert.Equal(7.5m, job.CgpaCutoff);
        Assert.Equal("≥ 7.5 CGPA", job.CutoffDisplay);
    }

    [Fact]
    public void Verdict_IsAlwaysOneOfTheThreeBuckets()
    {
        // The summary cards partition results into exactly these three, so a
        // fourth value would silently break every count on screen.
        var samples = new[]
        {
            Run(Row(cgpaCutoff: 6m), cgpa: 9m),                      // eligible
            Run(Row(cgpaCutoff: 6m), cgpa: 3m),                      // below cutoff
            Run(Row(cgpaCutoff: 6m), cgpa: null),                    // missing input
            Run(Row(cgpaCutoff: null), cgpa: 9m),                    // missing data
            Run(Row(deadline: Now.AddDays(-3)), cgpa: 9m),           // closed window
            Run(Row(courses: Array.Empty<string>()), cgpa: 9m),      // missing courses
        };

        var allowed = new[] { "Eligible", "Ineligible", "Unresolved" };
        Assert.All(samples, job => Assert.Contains(job.Verdict, allowed));
        Assert.Contains(samples, job => job.Verdict == "Eligible");
        Assert.Contains(samples, job => job.Verdict == "Ineligible");
        Assert.Contains(samples, job => job.Verdict == "Unresolved");
    }

    [Fact]
    public void EveryNonEligibleVerdict_ExplainsItself()
    {
        // "Verdicts explain met/unmet/other-criteria/missing/closed" — a bucket
        // with no reason would render an unexplained row in the UI.
        var closed = Run(Row(deadline: Now.AddDays(-1)), cgpa: 9m);
        var failed = Run(Row(cgpaCutoff: 6m), cgpa: 4m);
        var blocked = Run(Row(cgpaCutoff: 6m), cgpa: null);

        Assert.All(new[] { closed, failed, blocked }, job => Assert.NotEmpty(job.Reasons));
        Assert.Contains(blocked.Reasons, r => r.Detail.Contains("was not provided"));
    }
}
