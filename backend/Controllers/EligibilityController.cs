using JIITPlacement.Models.App_Code;
using JIITPlacement.Services.Eligibility;
using Microsoft.AspNetCore.Mvc;

namespace JIITPlacement.Controllers
{
    /// <summary>
    /// CGPA Eligibility Dashboard API.
    ///
    /// GET /api/eligibility?cgpa=8.2&course=CSE&program=B.Tech
    ///
    /// Evaluates every job against one student profile using the site's
    /// established, deterministic business rules (inclusive cutoff, the &gt;10 =
    /// percentage / &lt;=10 = CGPA unit rule, level-to-input mapping, branch
    /// matching and deadline expiry). No chatbot service, parser or LLM is used,
    /// and no database migration is performed — the query is a read-only SELECT
    /// over the existing job tables.
    ///
    /// The response marks each job Eligible / Ineligible / Unresolved and carries
    /// the reason for every verdict, so the UI never has to guess.
    ///
    /// This controller is deliberately self-wiring: it builds its read-only data
    /// accessor from IConfiguration and reads the clock directly, so the feature
    /// requires NO Program.cs registration and stays fully independent of any
    /// other in-flight work. ASP.NET Core discovers the controller automatically.
    /// </summary>
    [ApiController]
    [Route("api")]
    public class EligibilityController : ControllerBase
    {
        private readonly EligibilityDataAccess _dataAccess;

        public EligibilityController(IConfiguration configuration)
        {
            _dataAccess = new EligibilityDataAccess(configuration);
        }

        /// <summary>
        /// Returns every job with an eligibility verdict for the given profile.
        /// cgpa is optional (0–10); course/program are optional branch filters.
        /// Missing inputs produce "Unresolved" verdicts rather than guesses.
        /// </summary>
        [HttpGet("eligibility")]
        public ActionResult Get([FromQuery] decimal? cgpa, [FromQuery] string? course, [FromQuery] string? program)
        {
            var response = new Common.ReturnResponse();

            // Validate CGPA against the supported 0–10 scale. Never silently
            // coerce an out-of-range value.
            if (cgpa.HasValue && (cgpa < 0 || cgpa > 10))
            {
                response.status = false;
                response.Message = "CGPA must be between 0 and 10.";
                return BadRequest(response);
            }

            var normalizedCourse = string.IsNullOrWhiteSpace(course) ? null : course.Trim();
            var normalizedProgram = string.IsNullOrWhiteSpace(program) ? null : program.Trim();

            try
            {
                var (rows, dataAsOf) = _dataAccess.LoadJobs();
                DateTimeOffset now = DateTimeOffset.UtcNow;

                var evaluated = new List<EligibleJob>(rows.Count);
                foreach (var row in rows)
                {
                    evaluated.Add(EligibilityEvaluator.Evaluate(row, cgpa, normalizedCourse, normalizedProgram, now));
                }

                var result = new EligibilityResult
                {
                    Cgpa = cgpa,
                    Course = normalizedCourse,
                    GeneratedAt = now,
                    DataAsOf = dataAsOf,
                    Jobs = evaluated,
                };

                response.status = true;
                response.Message = "Eligibility computed successfully";
                response.Data = result;
                return Ok(response);
            }
            catch (Exception ex)
            {
                response.status = false;
                response.Message = "Error: " + ex.Message;
                return StatusCode(500, response);
            }
        }
    }
}
