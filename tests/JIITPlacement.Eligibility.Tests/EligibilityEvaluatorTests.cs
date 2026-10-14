using JIITPlacement.Services.Eligibility;
using Xunit;

namespace JIITPlacement.Eligibility.Tests;

/// <summary>
/// Contract tests for the server-side verdict engine.
///
/// These pin the dashboard's business rules (never redefined here): exactly
/// two verdicts (Eligible / Ineligible), inclusive cutoff, the &gt;10 =
/// percentage / &lt;=10 = CGPA unit rule with the 10-point parallel scale
/// (CGPA × 10 = %), level-to-input mapping, 0 = no bar, other-track lines
/// (ITI) as NotApplicable, and ALL failing reasons surfaced.
/// </summary>
public class EligibilityEvaluatorTests
{
    private static EligibilityJobRow Row(
        string profile = "Software Engineer",
        string category = "",
        decimal? package = 400_000m,
        string packageInfo = "",
        (string Level, string Criteria)[]? marks = null,
        string[]? courses = null)
    {
        return new EligibilityJobRow
        {
            Id = "00000000-0000-0000-0000-000000000001",
            Company = "Acme Corp",
            JobProfile = profile,
            Package = package,
            PackageInfo = packageInfo,
            PlacementCategory = category,
            Marks = marks ?? new[] { ("UG", "6") },
            Courses = courses ?? new[] { "B.Tech - CSE" },
        };
    }

    private static EligibilityQuery Query(
        decimal cgpa = 8m,
        string course = "CSE",
        string program = "B.Tech",
        decimal classx = 85m,
        decimal classxii = 82m,
        bool gapYear = false) =>
        new()
        {
            Cgpa = cgpa,
            Course = course,
            Program = program,
            ClassX = classx,
            ClassXII = classxii,
            GapYear = gapYear,
        };

    private static EligibleJob Run(EligibilityJobRow row, EligibilityQuery? query = null) =>
        EligibilityEvaluator.Evaluate(row, query ?? Query());

    // ------------------------------------------------------------------
    // The headline rule: cutoff > your value → Ineligible, else Eligible
    // ------------------------------------------------------------------

    [Fact]
    public void ExactCutoff_IsEligible_ComparisonIsInclusive()
    {
        // cutoff 6, student exactly 6 → must PASS (>=), never a strict >.
        var job = Run(Row(marks: new[] { ("UG", "6") }), Query(cgpa: 6m));

        Assert.Equal("Eligible", job.Verdict);
        Assert.Contains(job.Criteria, c => c.State == "Pass" && c.Detail.Contains("6 ≥ required 6"));
    }

    [Fact]
    public void BelowCutoff_IsIneligible_WithExplainedReason()
    {
        var job = Run(Row(marks: new[] { ("UG", "7") }), Query(cgpa: 6.9m));

        Assert.Equal("Ineligible", job.Verdict);
        Assert.Contains(job.Reasons, r => r.Detail.Contains("6.9 < required 7"));
    }

    [Fact]
    public void CutoffZero_MeansNoBar_AndPasses()
    {
        var job = Run(Row(marks: new[] { ("UG", "0") }));

        Assert.Contains(job.Criteria, c => c.State == "Pass" && c.Detail.Contains("no minimum bar"));
        Assert.Equal("Eligible", job.Verdict);
    }

    [Fact]
    public void EveryFailingRequirement_IsSurfaced_NotJustTheFirst()
    {
        // CGPA 5.5 fails UG 6 AND Class X 80: BOTH reasons must be present.
        var row = Row(marks: new[] { ("UG", "6"), ("CLASS_X", "80") });
        var job = Run(row, Query(cgpa: 5.5m, classx: 75m));

        Assert.Equal("Ineligible", job.Verdict);
        Assert.Equal(2, job.Reasons.Count);
        Assert.Contains(job.Reasons, r => r.Detail.Contains("Your CGPA 5.5 < required 6"));
        Assert.Contains(job.Reasons, r => r.Detail.Contains("Your Class X 75% < required 80%"));
    }

    // ------------------------------------------------------------------
    // The site's unit rule + the 10-point parallel scale (CGPA × 10 = %)
    // ------------------------------------------------------------------

    [Theory]
    [InlineData("65", 6.4, false)] // 65% ⇔ 6.5 CGPA — just below
    [InlineData("65", 6.5, true)]  // exactly at the converted cutoff
    [InlineData("85", 8.5, true)]
    [InlineData("85", 8.4, false)]
    public void PercentageScaleUgCriterion_IsComparedViaTheTenPointScale(string criteria, decimal cgpa, bool pass)
    {
        // > 10 = percentage under the unit rule (tiers.ts); CGPA × 10 = %.
        var job = Run(Row(marks: new[] { ("UG", criteria) }), Query(cgpa: cgpa));

        Assert.Equal(pass, job.Verdict == "Eligible");
        Assert.Contains(job.Criteria, c =>
            c.Dimension == "eligibility marks" &&
            c.State == (pass ? "Pass" : "Fail") &&
            c.Detail.Contains("required " + criteria + "%"));
    }

    [Fact]
    public void ClassXiiCriteriaOnTheTenPointScale_IsMultipliedByTen()
    {
        // Servosys records CLASS_XII "7" with the description "Minimum 70%
        // marks throughout academics" — 7 on the 10-point scale = 70%.
        var row = Row(marks: new[] { ("CLASS_XII", "7") });

        var below = Run(row, Query(classxii: 69m));
        Assert.Equal("Ineligible", below.Verdict);
        Assert.Contains(below.Reasons, r => r.Detail.Contains("< required 70%") && r.Detail.Contains("Recorded as 7"));

        var at = Run(row, Query(classxii: 70m));
        Assert.Equal("Eligible", at.Verdict);
        Assert.Contains(at.Criteria, c => c.Description == "Class XII ≥ 70%" && c.State == "Pass");
    }

    // ------------------------------------------------------------------
    // Level mapping: CLASS_X / CLASS_XII compare the school percentages
    // ------------------------------------------------------------------

    [Theory]
    [InlineData("CLASS_X", 60, 60, true)]
    [InlineData("CLASS_X", 60, 59, false)]
    [InlineData("CLASS_XII", 75, 80, true)]
    [InlineData("CLASS_XII", 75, 74, false)]
    public void SchoolLevelCriteria_CompareTheMatchingPercentageInput(string level, decimal criteria, decimal actual, bool pass)
    {
        var row = Row(marks: new[] { (level, criteria.ToString(System.Globalization.CultureInfo.InvariantCulture)) });
        var job = Run(row, Query(classx: level == "CLASS_X" ? actual : 85m, classxii: level == "CLASS_XII" ? actual : 85m));

        Assert.Equal(pass, job.Verdict == "Eligible");
    }

    // ------------------------------------------------------------------
    // Other qualification tracks & non-numeric lines: recorded, never a verdict
    // ------------------------------------------------------------------

    [Fact]
    public void ItiLine_IsNotApplicable_AndNeverFailsTheVerdict()
    {
        // Cognizant's on-campus drive records only an ITI line — a degree
        // student is simply not on that track, so it must not be a verdict.
        var job = Run(Row(marks: new[] { ("ITI", "60") }));

        Assert.Contains(job.Criteria, c => c.State == "NotApplicable" && c.Detail.Contains("ITI qualification track"));
        Assert.Equal("Eligible", job.Verdict);
        Assert.Empty(job.Reasons);
    }

    [Fact]
    public void NonNumericCriteria_IsNotApplicable_NeverSilentlyMetOrFailed()
    {
        var job = Run(Row(marks: new[] { ("UG", "N/A") }));

        Assert.Contains(job.Criteria, c => c.State == "NotApplicable" && c.Detail.Contains("not a number"));
        Assert.Equal("Eligible", job.Verdict);
    }

    // ------------------------------------------------------------------
    // Absence of a rule is not a rule
    // ------------------------------------------------------------------

    [Fact]
    public void NoRecordedCriteria_IsEligible_NotInvented()
    {
        var job = Run(Row(marks: Array.Empty<(string, string)>()));

        Assert.Equal("Eligible", job.Verdict);
        Assert.Null(job.CgpaCutoff);
        Assert.Null(job.CutoffDisplay);
        Assert.Empty(job.Requirements);
    }

    [Fact]
    public void NoCourseList_MeansNoBranchRestriction_AndPasses()
    {
        var job = Run(Row(courses: Array.Empty<string>()));

        Assert.Contains(job.Criteria, c =>
            c.Dimension == "eligible courses" && c.State == "Pass" &&
            c.Detail.Contains("no branch restriction"));
        Assert.Equal("Eligible", job.Verdict);
    }

    // ------------------------------------------------------------------
    // Branch matching (branch + program are mandatory inputs)
    // ------------------------------------------------------------------

    [Fact]
    public void BranchListed_IsEligible()
    {
        var job = Run(Row(courses: new[] { "B.Tech - ECE", "B.Tech - IT" }), Query(course: "ECE"));

        Assert.Equal("Eligible", job.Verdict);
    }

    [Fact]
    public void BranchNotListed_IsIneligible_WithReason()
    {
        var job = Run(Row(courses: new[] { "B.Tech - ECE" }));

        Assert.Equal("Ineligible", job.Verdict);
        Assert.Contains(job.Reasons, r => r.Detail.Contains("not among the job's"));
    }

    [Fact]
    public void ProgramMismatch_FailsTheBranchAxis()
    {
        var job = Run(
            Row(courses: new[] { "M.Tech (Integrated) - CSE" }),
            Query(course: "CSE", program: "B.Tech"));

        Assert.Equal("Ineligible", job.Verdict);
    }

    [Fact]
    public void EmptyBranch_FailsClosed_NeverAssumesAMatch()
    {
        // The API contract makes branch mandatory; a direct call with none
        // must not silently pass a branch-restricted job.
        var job = Run(Row(courses: new[] { "B.Tech - CSE" }), Query(course: ""));

        Assert.Equal("Ineligible", job.Verdict);
        Assert.Contains(job.Reasons, r => r.Detail.Contains("branch was not provided"));
    }

    // ------------------------------------------------------------------
    // Gap year: a mandatory profile field with NO recorded verdict effect
    // ------------------------------------------------------------------

    [Fact]
    public void GapYear_NeverChangesAVerdict()
    {
        var row = Row(marks: new[] { ("UG", "7") });

        var noGap = Run(row, Query(cgpa: 6.5m, gapYear: false));
        var withGap = Run(row, Query(cgpa: 6.5m, gapYear: true));

        Assert.Equal(noGap.Verdict, withGap.Verdict);
        Assert.Equal(noGap.Reasons.Count, withGap.Reasons.Count);
    }

    // ------------------------------------------------------------------
    // Display surfacing: cutoff, requirements, job type, package
    // ------------------------------------------------------------------

    [Fact]
    public void UgCgpaCutoff_IsSurfacedForTheCutoffColumn()
    {
        var job = Run(Row(marks: new[] { ("UG", "7.5") }));

        Assert.Equal(7.5m, job.CgpaCutoff);
        Assert.Equal("≥ 7.5 CGPA", job.CutoffDisplay);
    }

    [Fact]
    public void PercentageUgCutoff_IsConvertedForTheCutoffColumn()
    {
        var job = Run(Row(marks: new[] { ("UG", "85") }));

        Assert.Equal(8.5m, job.CgpaCutoff);
        Assert.Equal("≥ 85% (≈ 8.5 CGPA)", job.CutoffDisplay);
    }

    [Fact]
    public void RequirementsList_OnlyApplicableRecordedMarks()
    {
        var row = Row(marks: new[] { ("UG", "7"), ("CLASS_X", "60"), ("ITI", "60") });
        var job = Run(row);

        Assert.Equal(new[] { "CGPA ≥ 7", "Class X ≥ 60%" }, job.Requirements);
    }

    [Theory]
    [InlineData("Software Engineering Intern", "Internship")]
    [InlineData("Software Engineer Intern (Summer)", "Internship")]
    [InlineData("Graduate Engineer Trainee", "Full-time")]
    [InlineData("Associate Software Engineer", "Full-time")]
    public void JobType_IsDerivedFromRecordedText(string profile, string expected)
    {
        var job = Run(Row(profile: profile));

        Assert.Equal(expected, job.JobType);
    }

    [Fact]
    public void MissingPackage_IsCarriedThroughAsNull_NotZero()
    {
        var job = Run(Row(package: null, packageInfo: "Competitive"));

        Assert.Equal("Eligible", job.Verdict);
        Assert.Null(job.Package);
        Assert.Equal("Competitive", job.PackageInfo);
    }

    // ------------------------------------------------------------------
    // The invariant the summary cards and tabs depend on
    // ------------------------------------------------------------------

    [Fact]
    public void Verdict_IsAlwaysOneOfTheTwoBuckets()
    {
        var samples = new[]
        {
            Run(Row(marks: new[] { ("UG", "6") }), Query(cgpa: 9m)),          // eligible
            Run(Row(marks: new[] { ("UG", "6") }), Query(cgpa: 3m)),          // below cutoff
            Run(Row(marks: new[] { ("UG", "0") })),                           // no bar
            Run(Row(marks: Array.Empty<(string, string)>())),                 // nothing recorded
            Run(Row(courses: new[] { "B.Tech - ECE" })),                      // branch mismatch
        };

        var allowed = new[] { "Eligible", "Ineligible" };
        Assert.All(samples, job => Assert.Contains(job.Verdict, allowed));
        Assert.Contains(samples, job => job.Verdict == "Eligible");
        Assert.Contains(samples, job => job.Verdict == "Ineligible");
    }

    [Fact]
    public void EveryIneligibleJob_ExplainsItself()
    {
        var failedCgpa = Run(Row(marks: new[] { ("UG", "6") }), Query(cgpa: 4m));
        var failedBranch = Run(Row(courses: new[] { "B.Tech - ECE" }));

        Assert.All(new[] { failedCgpa, failedBranch }, job => Assert.NotEmpty(job.Reasons));
        Assert.All(new[] { failedCgpa, failedBranch }, job => Assert.All(job.Reasons, r => Assert.False(string.IsNullOrWhiteSpace(r.Detail))));
    }
}
