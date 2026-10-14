using JIITPlacement.Controllers;
using JIITPlacement.Models.App_Code;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Xunit;

namespace JIITPlacement.Eligibility.Tests;

/// <summary>
/// The API's input contract: ALL SIX profile fields are mandatory and are
/// NEVER silently coerced — cgpa 0–10, classx/classxii 0–100, gapyear a real
/// boolean, course/program non-empty.
///
/// Validation runs before any database access, so these tests are
/// deterministic and need no database — every 400 branch returns immediately.
/// </summary>
public class EligibilityControllerTests
{
    /// <summary>
    /// The controller resolves a connection string in its constructor (before
    /// any request is handled), so a placeholder satisfies construction. The
    /// 400 branches under test return before the database is ever opened.
    /// </summary>
    private static EligibilityController CreateController()
    {
        var config = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["ConnectionStrings:PostgreSQL"] = "Host=localhost;Database=placeholder",
            })
            .Build();

        return new EligibilityController(config);
    }

    /// <summary>A complete, valid profile — each test breaks exactly ONE field.</summary>
    private static ActionResult Call(
        decimal? cgpa = 8.2m,
        string? course = "CSE",
        string? program = "B.Tech",
        decimal? classx = 85m,
        decimal? classxii = 82m,
        bool? gapyear = false) =>
        CreateController().Get(cgpa, course, program, classx, classxii, gapyear);

    private static Common.ReturnResponse? ErrorBody(BadRequestObjectResult result) => result.Value as Common.ReturnResponse;

    private static string? MessageOf(ActionResult result)
    {
        var badRequest = Assert.IsType<BadRequestObjectResult>(result);
        return ErrorBody(badRequest)?.Message;
    }

    // ------------------------------------------------------------------
    // Missing fields → 400 (a profile is either complete or rejected)
    // ------------------------------------------------------------------

    [Fact]
    public void MissingCgpa_IsRejectedWithA400()
    {
        Assert.Equal("CGPA is required (0-10).", MessageOf(Call(cgpa: null)));
    }

    [Theory]
    [InlineData("")]
    [InlineData("   ")]
    public void MissingBranch_IsRejectedWithA400(string course)
    {
        Assert.Equal("Branch (course) is required.", MessageOf(Call(course: course)));
    }

    [Theory]
    [InlineData("")]
    [InlineData(null)]
    public void MissingProgram_IsRejectedWithA400(string? program)
    {
        Assert.Equal("Program is required.", MessageOf(Call(program: program)));
    }

    [Fact]
    public void MissingClassX_IsRejectedWithA400()
    {
        Assert.Equal("Class X percentage is required (0-100).", MessageOf(Call(classx: null)));
    }

    [Fact]
    public void MissingClassXii_IsRejectedWithA400()
    {
        Assert.Equal("Class XII percentage is required (0-100).", MessageOf(Call(classxii: null)));
    }

    [Fact]
    public void MissingGapYear_IsRejectedWithA400()
    {
        Assert.Equal("Gap year is required (true or false).", MessageOf(Call(gapyear: null)));
    }

    // ------------------------------------------------------------------
    // Out-of-range values → 400, never clamped
    // ------------------------------------------------------------------

    [Theory]
    [InlineData(10.1)]
    [InlineData(15)]
    [InlineData(100)]
    public void CgpaOutOfRange_IsRejectedWithA400_NotClamped(double cgpa)
    {
        var result = Call(cgpa: (decimal)cgpa);

        var badRequest = Assert.IsType<BadRequestObjectResult>(result);
        var body = ErrorBody(badRequest);
        Assert.NotNull(body);
        Assert.False(body!.status);
        Assert.Equal("CGPA must be between 0 and 10.", body.Message);
    }

    [Fact]
    public void NegativeCgpa_IsRejectedWithA400()
    {
        Assert.IsType<BadRequestObjectResult>(Call(cgpa: -0.1m));
    }

    [Theory]
    [InlineData(100.1)]
    [InlineData(-1)]
    public void ClassXOutOfRange_IsRejectedWithA400(double classx)
    {
        Assert.Equal("Class X must be between 0 and 100.", MessageOf(Call(classx: (decimal)classx)));
    }

    [Theory]
    [InlineData(101)]
    [InlineData(-5)]
    public void ClassXiiOutOfRange_IsRejectedWithA400(double classxii)
    {
        Assert.Equal("Class XII must be between 0 and 100.", MessageOf(Call(classxii: (decimal)classxii)));
    }

    // ------------------------------------------------------------------
    // A complete profile passes INPUT validation
    // ------------------------------------------------------------------

    [Theory]
    [InlineData(0, 0, 0)]
    [InlineData(10, 100, 100)]
    [InlineData(7.5, 60, 70.5)]
    public void CompleteProfile_PassesValidation_AndProceedsToEvaluation(decimal cgpa, decimal classx, decimal classxii)
    {
        // An in-range complete profile must NOT be rejected as a bad request.
        // The request then continues to data loading (which cannot reach the
        // placeholder host in this test), so we only assert that INPUT
        // validation accepted it — the boundaries themselves are what this
        // guards.
        var result = Call(cgpa: cgpa, classx: classx, classxii: classxii, gapyear: true);

        Assert.IsNotType<BadRequestObjectResult>(result);
    }
}
