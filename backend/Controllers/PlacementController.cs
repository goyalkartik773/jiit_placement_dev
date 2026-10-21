using System.Data;
using System.Text.Json;
using JIITPlacement.Models;
using JIITPlacement.Models.App_Code;
using Microsoft.AspNetCore.Mvc;

namespace JIITPlacement.Controllers
{
    /// <summary>
    /// Public, read-only dashboard APIs (same { status, Message, Data } envelope
    /// as the job APIs):
    ///   GET /api/placements/company-wise?season=&amp;page&amp;pageSize&amp;search
    ///   GET /api/placements/students?season=&amp;page&amp;pageSize&amp;search
    ///   GET /api/placements/branch-stats?season=
    ///   GET /api/placements/jobs/{jobId}/placed-students
    ///   GET /api/placements/companies/{company}/placed-students?season=  (historical)
    ///
    /// SEASONS. Every read except the job-roster accepts an optional `season`
    /// query param. Absent or "202627" (the live season) keeps the ORIGINAL
    /// behaviour — the same live fn over the live tables, unchanged. "202526"
    /// routes to the hist-backed `fn_api_hist_*` functions, which read only the
    /// isolated `hist` schema and return the SAME envelope. Any other value is
    /// a 400. The live data is never mixed with historical data.
    ///
    /// Both read job_placed_students, which is only ever written by the
    /// admin-triggered POST /api/admin/jobs/sync-offer-students.
    /// </summary>
    [ApiController]
    [Route("api")]
    public class PlacementController : ControllerBase
    {
        private readonly DataEntity _dataEntity;
        private readonly ILogger<PlacementController> _logger;

        public PlacementController(DataEntity dataEntity, ILogger<PlacementController> logger)
        {
            _dataEntity = dataEntity;
            _logger = logger;
        }

        /// <summary>
        /// Rejects any season other than the live or historical id. Returns false
        /// (and populates <paramref name="error"/>) for an unknown value so the
        /// caller can short-circuit with a 400 before touching the database.
        /// </summary>
        private bool TryValidateSeason(string? season, Common.ReturnResponse response, out ActionResult? error)
        {
            if (PlacementSeason.IsValid(season))
            {
                error = null;
                return true;
            }

            response.status = false;
            response.Message =
                $"Invalid season '{season}'. Allowed: '{PlacementSeason.Live}' (live) or '{PlacementSeason.Historical}' (archived).";
            error = BadRequest(response);
            return false;
        }

        /// <summary>GET /api/placements/company-wise - one row per company that has a job.</summary>
        [HttpGet("placements/company-wise")]
        public ActionResult GetCompanyWise(
            [FromQuery] int page = 1,
            [FromQuery] int pageSize = 20,
            [FromQuery] string search = "",
            [FromQuery] string season = "")
        {
            var response = new Common.ReturnResponse();
            if (!TryValidateSeason(season, response, out var invalid)) return invalid!;
            bool historical = PlacementSeason.IsHistorical(season);
            try
            {
                page = Math.Max(page, 1);
                pageSize = Math.Min(Math.Max(pageSize, 1), 100);
                search = (search ?? string.Empty).Trim();

                DataTable dt = historical
                    ? _dataEntity.ExecuteDataTableFNParam("fn_api_hist_company_v1",
                        ("season", PlacementSeason.Historical), ("page", page), ("pagesize", pageSize), ("search", search))
                    : _dataEntity.ExecuteDataTableFN("fn_api_select_company_placements_v1", page, pageSize, search);

                if (dt.Rows.Count > 0)
                {
                    string json = dt.Rows[0][0].ToString();
                    var result = Common.ParseJson(json);
                    response.status = true;
                    response.Message = "Company-wise placements fetched successfully";
                    response.Data = result;
                    return Ok(response);
                }

                response.status = true;
                response.Message = "No placements found";
                response.Data = null;
                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to load company-wise placements");
                response.status = false;
                response.Message = "Error: " + ex.Message;
                return StatusCode(500, response);
            }
        }

        /// <summary>
        /// GET /api/placements/students - the student directory. One row per
        /// STUDENT (their offers ride along as an array) so a name / roll /
        /// email search can never split one person across two pages.
        /// </summary>
        [HttpGet("placements/students")]
        public ActionResult SearchStudents(
            [FromQuery] int page = 1,
            [FromQuery] int pageSize = 20,
            [FromQuery] string search = "",
            [FromQuery] string season = "")
        {
            var response = new Common.ReturnResponse();
            if (!TryValidateSeason(season, response, out var invalid)) return invalid!;
            bool historical = PlacementSeason.IsHistorical(season);
            try
            {
                page = Math.Max(page, 1);
                pageSize = Math.Min(Math.Max(pageSize, 1), 100);
                search = (search ?? string.Empty).Trim();

                DataTable dt = historical
                    ? _dataEntity.ExecuteDataTableFNParam("fn_api_hist_students_v1",
                        ("season", PlacementSeason.Historical), ("page", page), ("pagesize", pageSize), ("search", search))
                    : _dataEntity.ExecuteDataTableFN("fn_api_select_student_search_v1", page, pageSize, search);

                if (dt.Rows.Count > 0)
                {
                    string json = dt.Rows[0][0].ToString();
                    var result = Common.ParseJson(json);
                    response.status = true;
                    response.Message = "Students fetched successfully";
                    response.Data = result;
                    return Ok(response);
                }

                response.status = true;
                response.Message = "No students found";
                response.Data = null;
                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to search students");
                response.status = false;
                response.Message = "Error: " + ex.Message;
                return StatusCode(500, response);
            }
        }

        /// <summary>
        /// GET /api/placements/branch-stats - branch-wise statistics for the
        /// graduating batch (placement rate, package quartiles, distribution,
        /// monthly timeline). Read-only; the whole payload is computed by
        /// fn_api_select_branch_stats_v1, which hardcodes the head-count
        /// denominators taken from the reference repo's BATCH_CONFIGS.
        /// </summary>
        [HttpGet("placements/branch-stats")]
        public ActionResult GetBranchStats([FromQuery] string season = "")
        {
            var response = new Common.ReturnResponse();
            if (!TryValidateSeason(season, response, out var invalid)) return invalid!;
            bool historical = PlacementSeason.IsHistorical(season);
            try
            {
                DataTable dt = historical
                    ? _dataEntity.ExecuteDataTableFNParam("fn_api_hist_branchstats_v1",
                        ("season", PlacementSeason.Historical))
                    : _dataEntity.ExecuteDataTableFN("fn_api_select_branch_stats_v1");

                if (dt.Rows.Count > 0)
                {
                    string json = dt.Rows[0][0].ToString();
                    var result = Common.ParseJson(json);
                    response.status = true;
                    response.Message = "Branch statistics fetched successfully";
                    response.Data = result;
                    return Ok(response);
                }

                response.status = true;
                response.Message = "No statistics found";
                response.Data = null;
                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to load branch statistics");
                response.status = false;
                response.Message = "Error: " + ex.Message;
                return StatusCode(500, response);
            }
        }

        /// <summary>
        /// GET /api/placements/jobs/{jobId}/placed-students - student-level detail
        /// for one job (job id or Superset job identifier).
        /// </summary>
        [HttpGet("placements/jobs/{jobId}/placed-students")]
        public ActionResult GetPlacedStudents(string jobId)
        {
            var response = new Common.ReturnResponse();
            try
            {
                DataTable dt = _dataEntity.ExecuteDataTableFNParam(
                    "fn_api_select_placed_students_v1", ("jobid", jobId));

                if (dt.Rows.Count == 0)
                {
                    response.status = false;
                    response.Message = "Job not found";
                    return NotFound(response);
                }

                var result = Common.ParseJson(dt.Rows[0][0].ToString());
                if (!IsSuccess(result, out string message))
                {
                    response.status = false;
                    response.Message = message;
                    return NotFound(response);
                }

                response.status = true;
                response.Message = "Placed students fetched successfully";
                response.Data = new
                {
                    job = GetProperty(result, "job"),
                    placedCount = GetInt32(result, "placedCount"),
                    students = GetProperty(result, "students")
                };
                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to load placed students for job {JobId}", jobId);
                response.status = false;
                response.Message = "Error: " + ex.Message;
                return StatusCode(500, response);
            }
        }

        /// <summary>
        /// GET /api/placements/companies/{company}/placed-students?season=202526 -
        /// placed-student roster for ONE COMPANY of the ARCHIVED season. The live
        /// roster is keyed by jobId (its rows are rebuilt by the offer-student sync),
        /// but the 2025-26 snapshot has no live job postings — so the historical
        /// roster is addressed by company name. Returns the same { job, placedCount,
        /// students } payload shape; posting/dates/branch/campus/email fields are
        /// honest nulls. A live-season call is rejected with guidance to use the
        /// job-keyed endpoint instead.
        /// </summary>
        [HttpGet("placements/companies/{company}/placed-students")]
        public ActionResult GetCompanyPlacedStudents(string company, [FromQuery] string season = "")
        {
            var response = new Common.ReturnResponse();
            if (!TryValidateSeason(season, response, out var invalid)) return invalid!;

            if (!PlacementSeason.IsHistorical(season))
            {
                response.status = false;
                response.Message =
                    "This endpoint serves the archived season. For the live season use /api/placements/jobs/{jobId}/placed-students.";
                return BadRequest(response);
            }

            if (string.IsNullOrWhiteSpace(company))
            {
                response.status = false;
                response.Message = "Company is required";
                return BadRequest(response);
            }

            try
            {
                DataTable dt = _dataEntity.ExecuteDataTableFNParam(
                    "fn_api_hist_roster_v1", ("company", company.Trim()), ("season", PlacementSeason.Historical));

                if (dt.Rows.Count == 0)
                {
                    response.status = false;
                    response.Message = "Company not found";
                    return NotFound(response);
                }

                var result = Common.ParseJson(dt.Rows[0][0].ToString());
                if (!IsSuccess(result, out string message))
                {
                    response.status = false;
                    response.Message = message;
                    return NotFound(response);
                }

                response.status = true;
                response.Message = "Placed students fetched successfully";
                response.Data = new
                {
                    job = GetProperty(result, "job"),
                    placedCount = GetInt32(result, "placedCount"),
                    students = GetProperty(result, "students")
                };
                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to load historical roster for company {Company}", company);
                response.status = false;
                response.Message = "Error: " + ex.Message;
                return StatusCode(500, response);
            }
        }

        internal static bool IsSuccess(JsonElement result, out string message)
        {
            message = string.Empty;
            if (result.ValueKind != JsonValueKind.Object) return false;
            if (result.TryGetProperty("message", out var m) && m.ValueKind == JsonValueKind.String)
                message = m.GetString() ?? string.Empty;
            return result.TryGetProperty("status", out var s)
                   && s.ValueKind == JsonValueKind.String
                   && s.GetString() == "SUCCESS";
        }

        internal static JsonElement GetProperty(JsonElement element, string name)
        {
            return element.TryGetProperty(name, out var value) ? value : default;
        }

        internal static int GetInt32(JsonElement element, string name)
        {
            return element.TryGetProperty(name, out var value)
                   && value.ValueKind == JsonValueKind.Number
                   && value.TryGetInt32(out int parsed)
                ? parsed
                : 0;
        }
    }
}
