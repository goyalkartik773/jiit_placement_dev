using JIITPlacement.Controllers;
using JIITPlacement.Models.App_Code;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Xunit;

namespace JIITPlacement.Eligibility.Tests;

/// <summary>
/// The API's input contract: CGPA must be 0–10 and is NEVER silently coerced.
///
/// Validation runs before any database access, so these tests are deterministic
/// and need no database — the out-of-range branch returns 400 immediately.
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

    private static Common.ReturnResponse? ErrorBody(BadRequestObjectResult result) => result.Value as Common.ReturnResponse;

    [Theory]
    [InlineData(10.1)]
    [InlineData(15)]
    [InlineData(100)]
    public void CgpaAboveTen_IsRejectedWithA400_NotClamped(double cgpa)
    {
        var result = CreateController().Get((decimal)cgpa, null, null);

        var badRequest = Assert.IsType<BadRequestObjectResult>(result);
        var body = ErrorBody(badRequest);
        Assert.NotNull(body);
        Assert.False(body!.status);
        Assert.Equal("CGPA must be between 0 and 10.", body.Message);
    }

    [Theory]
    [InlineData(-0.1)]
    [InlineData(-1)]
    [InlineData(-100)]
    public void CgpaBelowZero_IsRejectedWithA400_NotClamped(double cgpa)
    {
        var result = CreateController().Get((decimal)cgpa, null, null);

        Assert.IsType<BadRequestObjectResult>(result);
    }

    [Theory]
    [InlineData(0)]
    [InlineData(10)]
    [InlineData(7.5)]
    public void CgpaInScope_PassesValidation_AndProceedsToEvaluation(decimal cgpa)
    {
        // An in-range CGPA must NOT be rejected as a bad request. The request
        // then continues to data loading (which cannot reach the placeholder
        // host in this test), so we only assert that INPUT validation accepted
        // it — the boundary itself is what this guards.
        var result = CreateController().Get(cgpa, null, null);

        Assert.IsNotType<BadRequestObjectResult>(result);
    }

    [Fact]
    public void MissingCgpa_IsAllowed_AndProceeds()
    {
        // CGPA is optional: absent input must never be treated as a 400.
        var result = CreateController().Get(null, "CSE", null);

        Assert.IsNotType<BadRequestObjectResult>(result);
    }
}
