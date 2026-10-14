using JIITPlacement.Services.Eligibility;
using Xunit;

namespace JIITPlacement.Eligibility.Tests;

/// <summary>
/// Branch/course matching against the VERBATIM recorded course names.
/// Canonical JIIT branches (CSE / ECE / ECE-CS / EC-ACT / EE-VLSI / IT / BT)
/// plus the recorded M.Tech codes (AI&amp;DS / R&amp;AI / VLSI); anything else is an
/// exact normalised equality or a program-level match (MCA) — never a guess.
/// </summary>
public class EligibilityCourseMatcherTests
{
    [Theory]
    [InlineData("B.Tech - CSE", "CSE", true)]
    [InlineData("B.Tech - Computer Science", "CSE", true)]
    [InlineData("B.Tech - Computer Science & Engineering", "CSE", true)]
    [InlineData("B.Tech - CSE & Honors in AI/ML", "CSE", true)]
    [InlineData("B.Tech - Information Security", "CSE", true)] // recorded CSE specialisation
    [InlineData("B.Tech - Computer Science - Information Security", "CSE", true)]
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
    [InlineData("B.Tech - Bio Technology Engineering", "BT", true)]
    public void CanonicalBranch_MatchesItsOwnCourseRows(string courseName, string branch, bool expected)
    {
        Assert.Equal(expected, EligibilityCourseMatcher.Matches(courseName, branch, program: null));
    }

    [Theory]
    // Normalize() turns "&" into a space, so the recorded long-form names must
    // be matched without the literal "and" as well — regression guards for a
    // bug where "Electronics & Communication Engineering" matched NOTHING.
    [InlineData("B.Tech - Electronics & Communication Engineering", "ECE", true)]
    [InlineData("B.Tech - Electronics and Communication Engineering", "ECE", true)]
    [InlineData("B.Tech - Electronics And Communication And Engineering (Data Science)", "ECE", true)]
    [InlineData("B.Tech - Electronics & Telecommunication Engineering", "ECE", true)]
    [InlineData("B.Tech - Electronics and Telecommunication Engineering", "ECE", true)]
    [InlineData("B.Tech - Electronics & Electrical Communication Engineering", "ECE", true)]
    // …while the specialised communication row stays with EC-ACT only.
    [InlineData("B.Tech - Electronics - Advanced Communication Systems", "ECE", false)]
    [InlineData("B.Tech - Electronics - Advanced Communication Systems", "EC-ACT", true)]
    // A CS specialisation row is still a CSE row, never plain ECE.
    [InlineData("B.Tech - Electronics And Communication And Engineering (Data Science)", "ECE-CS", false)]
    public void LongFormElectronicsNames_MatchTheRightBranch(string courseName, string branch, bool expected)
    {
        Assert.Equal(expected, EligibilityCourseMatcher.Matches(courseName, branch, program: null));
    }

    [Theory]
    [InlineData("M.Tech. - AI&DS", "AI&DS", true)]
    [InlineData("M.Tech. - Artificial Intelligence, Data Science", "AI&DS", true)]
    [InlineData("M.Tech. - R&AI", "R&AI", true)]
    [InlineData("M.Tech. - VLSI", "VLSI", true)]
    [InlineData("M.Tech. - VLSI", "EE-VLSI", true)]
    [InlineData("M.Tech. - CSE", "CSE", true)]
    [InlineData("M.Tech. - ECE", "ECE", true)]
    [InlineData("M.Tech. - Machine Learning", "AI&DS", false)] // never a guess on a sibling row
    public void MTechBranchCodes_MatchTheirRecordedRows(string courseName, string branch, bool expected)
    {
        Assert.Equal(expected, EligibilityCourseMatcher.Matches(courseName, branch, program: "MTech"));
    }

    [Fact]
    public void McaProgram_MatchesEveryMcaRow_WithoutABranch()
    {
        // MCA has no branch dimension: the form sends course="MCA" and the
        // matcher matches on the program recorded in the course name itself.
        Assert.True(EligibilityCourseMatcher.Matches("MCA (2 Year) - MCA", "MCA", program: "MCA"));
        Assert.False(EligibilityCourseMatcher.Matches("B.Tech - CSE", "MCA", program: "MCA"));
        Assert.False(EligibilityCourseMatcher.Matches("MCA (2 Year) - MCA", "MCA", program: "B.Tech"));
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
    [InlineData("MCA (2 Year) - MCA", "MCA")]
    public void ProgramLevel_IsDerivedFromTheCourseName(string courseName, string expected)
    {
        Assert.Equal(expected, EligibilityCourseMatcher.ProgramOf(courseName));
    }

    [Fact]
    public void Normalize_CollapsesPunctuationAndCase()
    {
        Assert.Equal("b tech ece cs", EligibilityCourseMatcher.Normalize("B.Tech - ECE-CS"));
        Assert.Equal("b tech cse ai ml", EligibilityCourseMatcher.Normalize("B.Tech - CSE & AI/ML"));
        Assert.Equal("b tech electronics communication engineering",
            EligibilityCourseMatcher.Normalize("B.Tech - Electronics & Communication Engineering"));
    }
}
