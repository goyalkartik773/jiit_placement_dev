using JIITPlacement.Services.Eligibility;
using Xunit;

namespace JIITPlacement.Eligibility.Tests;

/// <summary>
/// Branch/course matching against the VERBATIM recorded course names.
/// Canonical JIIT branches only (CSE / ECE / ECE-CS / EC-ACT / EE-VLSI / IT /
/// BT); anything else is an exact normalised equality, never a guess.
/// </summary>
public class EligibilityCourseMatcherTests
{
    [Theory]
    [InlineData("B.Tech - CSE", "CSE", true)]
    [InlineData("B.Tech - Computer Science", "CSE", true)]
    [InlineData("B.Tech - CSE & Honors in AI/ML", "CSE", true)]
    [InlineData("B.Tech - ECE", "CSE", false)]
    [InlineData("B.Tech - ECE", "ECE", true)]
    [InlineData("B.Tech - ECE-CS", "ECE", false)] // specialised rows are their own branch
    [InlineData("B.Tech - ECE-CS", "ECE-CS", true)]
    [InlineData("B.Tech - EC-ACT", "EC-ACT", true)]
    [InlineData("B.Tech - EE-VLSI", "EE-VLSI", true)]
    [InlineData("M.Tech (Integrated) - CSE", "CSE", true)]
    [InlineData("B.Tech - Information Technology", "IT", true)]
    [InlineData("B.Tech - IT", "IT", true)]
    [InlineData("B.Tech - Biotechnology", "BT", true)]
    [InlineData("B.Tech - BT", "BT", true)]
    public void CanonicalBranch_MatchesItsOwnCourseRows(string courseName, string branch, bool expected)
    {
        Assert.Equal(expected, EligibilityCourseMatcher.Matches(courseName, branch, program: null));
    }

    [Fact]
    public void ItBranch_DoesNotMatchElectricalViaSubstring()
    {
        // "it" must be a whole token: "Electrical" contains "it" but is not IT.
        Assert.False(EligibilityCourseMatcher.Matches("B.Tech - Electrical", "IT", null));
    }

    [Fact]
    public void UnknownBranch_OnlyMatchesExactNormalisedEquality()
    {
        // The branch string itself must normalise to the whole course name:
        // passing a bare "Chemical" never matches a full "B.Tech - Chemical"
        // row, and never fuzzy-matches a sibling discipline either.
        Assert.True(EligibilityCourseMatcher.Matches("Chemical", "Chemical", null));
        Assert.False(EligibilityCourseMatcher.Matches("B.Tech - Chemical", "Chemical", null));
        Assert.False(EligibilityCourseMatcher.Matches("B.Tech - Chemical Engineering", "Chemical", null));
    }

    [Fact]
    public void ProgramMismatch_Fails_BeforeBranchMatching()
    {
        Assert.False(EligibilityCourseMatcher.Matches("B.Tech - CSE", "CSE", program: "MTech"));
        Assert.True(EligibilityCourseMatcher.Matches("B.Tech - CSE", "CSE", program: "B.Tech"));
    }

    [Theory]
    [InlineData("B.Tech - CSE", "B.Tech")]
    [InlineData("M.Tech (Integrated) - ECE", "Integrated")]
    [InlineData("M.Tech. - R&AI", "MTech")]
    [InlineData("MCA", "MCA")]
    public void ProgramLevel_IsDerivedFromTheCourseName(string courseName, string expected)
    {
        Assert.Equal(expected, EligibilityCourseMatcher.ProgramOf(courseName));
    }

    [Fact]
    public void Normalize_CollapsesPunctuationAndCase()
    {
        Assert.Equal("b tech ece cs", EligibilityCourseMatcher.Normalize("B.Tech - ECE-CS"));
        Assert.Equal("b tech cse ai ml", EligibilityCourseMatcher.Normalize("B.Tech - CSE & AI/ML"));
    }
}
