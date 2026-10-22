using JIITPlacement.Models;
using JIITPlacement.Models.App_Code;
using JIITPlacement.Services.Eligibility;
using Microsoft.AspNetCore.Mvc;

namespace JIITPlacement.Controllers
{
    /// <summary>
    /// CGPA Eligibility Dashboard API.
    ///
    /// GET /api/eligibility?cgpa=8.2&course=CSE&program=B.Tech&classx=85&classxii=82&gapyear=false
    ///
    /// ALL SIX inputs are mandatory — a profile is either complete or the
    /// request is a 400. Evaluates every job against that one profile using the
    /// site's established, deterministic business rules (inclusive cutoff, the
    /// &gt;10 = percentage / &lt;=10 = CGPA unit rule with the 10-point parallel
    /// scale, level-to-input mapping and branch matching). No chatbot service,
    /// parser or LLM is used, and no database migration is performed — the
    /// query is a read-only SELECT over the existing job tables.
    ///
    /// The response marks each job Eligible or Ineligible (two buckets, no
    /// window/deadline logic) and carries every recorded requirement and the
    /// reason for each verdict, so the UI never has to guess.
    ///
    /// This controller is deliberately self-wiring: it builds its read-only data
    /// accessor from IConfiguration, so the feature requires NO Program.cs
    /// registration and stays fully independent of any other in-flight work.
    /// ASP.NET Core discovers the controller automatically.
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
        /// Each mandatory input is validated before any database access:
        ///   cgpa     0-10    classx 0-100    classxii 0-100    gapyear true|false
        ///   course / program non-empty
        /// Anything missing or out of range is a 400 — never silently coerced.
        ///
        /// SEASONS. An optional `season` query param selects the job catalogue
        /// the verdicts are computed over. Absent or "202627" (live) keeps the
        /// ORIGINAL behaviour — the live tables, unchanged. "202526" evaluates
        /// the archived snapshot's rules (hist.jobs + hist.job_eligibility +
        /// hist.job_eligibility_courses) with the SAME evaluator — only the
        /// data source changes, never the business rules. Any other value is a
        /// 400. The seasons never mix.
        /// </summary>
        [HttpGet("eligibility")]
        public ActionResult Get(
            [FromQuery] decimal? cgpa,
            [FromQuery] string? course,
            [FromQuery] string? program,
            [FromQuery] decimal? classx,
            [FromQuery] decimal? classxii,
            [FromQuery] bool? gapyear,
            [FromQuery] string season = "")
        {
            var response = new Common.ReturnResponse();

            // ---- Season: rejected before any database access (same 400 as the
            // placement + jobs endpoints, wording from PlacementSeason) ----
            if (!PlacementSeason.IsValid(season))
            {
                response.status = false;
                response.Message = PlacementSeason.InvalidSeasonMessage(season);
                return BadRequest(response);
            }
            bool historical = PlacementSeason.IsHistorical(season);

            // ---- Mandatory profile: validated before any database access ----
            if (!cgpa.HasValue)
            {
                response.status = false;
                response.Message = "CGPA is required (0-10).";
                return BadRequest(response);
            }
            if (cgpa < 0 || cgpa > 10)
            {
                response.status = false;
                response.Message = "CGPA must be between 0 and 10.";
                return BadRequest(response);
            }

            if (string.IsNullOrWhiteSpace(course))
            {
                response.status = false;
                response.Message = "Branch (course) is required.";
                return BadRequest(response);
            }

            if (string.IsNullOrWhiteSpace(program))
            {
                response.status = false;
                response.Message = "Program is required.";
                return BadRequest(response);
            }

            if (!classx.HasValue)
            {
                response.status = false;
                response.Message = "Class X percentage is required (0-100).";
                return BadRequest(response);
            }
            if (classx < 0 || classx > 100)
            {
                response.status = false;
                response.Message = "Class X must be between 0 and 100.";
                return BadRequest(response);
            }

            if (!classxii.HasValue)
            {
                response.status = false;
                response.Message = "Class XII percentage is required (0-100).";
                return BadRequest(response);
            }
            if (classxii < 0 || classxii > 100)
            {
                response.status = false;
                response.Message = "Class XII must be between 0 and 100.";
                return BadRequest(response);
            }

            if (!gapyear.HasValue)
            {
                response.status = false;
                response.Message = "Gap year is required (true or false).";
                return BadRequest(response);
            }

            var query = new EligibilityQuery
            {
                Cgpa = cgpa.Value,
                Course = course.Trim(),
                Program = program.Trim(),
                ClassX = classx.Value,
                ClassXII = classxii.Value,
                GapYear = gapyear.Value,
            };

            try
            {
                var (rows, dataAsOf) = historical
                    ? _dataAccess.LoadHistoricalJobs(PlacementSeason.Historical)
                    : _dataAccess.LoadJobs();
                DateTimeOffset now = DateTimeOffset.UtcNow;

                var evaluated = new List<EligibleJob>(rows.Count);
                foreach (var row in rows)
                {
                    evaluated.Add(EligibilityEvaluator.Evaluate(row, query));
                }

                var result = new EligibilityResult
                {
                    Cgpa = query.Cgpa,
                    Course = query.Course,
                    Program = query.Program,
                    ClassX = query.ClassX,
                    ClassXII = query.ClassXII,
                    GapYear = query.GapYear,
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
