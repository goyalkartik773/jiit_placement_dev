using System.Data;
using System.Text.Json;
using JIITPlacement.Models;
using JIITPlacement.Models.App_Code;
using JIITPlacement.Models.Historical;
using JIITPlacement.Services.Historical;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace JIITPlacement.Controllers
{
    /// <summary>
    /// Historical placement seasons (2025-26 and any future archived season).
    ///
    /// The one public READ here — <c>GET /api/placements/hist/overview</c> — is
    /// season-scoped and returns the authoritative season headline (the live
    /// season has no equivalent endpoint). It queries the isolated <c>hist</c>
    /// schema only, so it can never mix with the live 2026-27 data. The other
    /// historical reads (company-wise, branch-stats, rosters) are served by the
    /// season-param endpoints on PlacementController.
    ///
    /// WRITE endpoints under <c>/api/admin/hist/*</c> require an admin JWT and
    /// only ever write to <c>hist.*</c> — the live tables and the Gmail/Superset
    /// ingestion are never touched.
    /// </summary>
    [ApiController]
    [Route("api")]
    public class HistoricalController : ControllerBase
    {
        private readonly DataEntity _dataEntity;
        private readonly IHistoricalImportService _importService;
        private readonly ILogger<HistoricalController> _logger;

        public HistoricalController(
            DataEntity dataEntity,
            IHistoricalImportService importService,
            ILogger<HistoricalController> logger)
        {
            _dataEntity = dataEntity;
            _importService = importService;
            _logger = logger;
        }

        // ==================================================================
        //  Admin — import + audit log (JWT required)
        // ==================================================================

        /// <summary>POST /api/admin/hist/import — import a season snapshot into hist.*.</summary>
        [Authorize]
        [HttpPost("admin/hist/import")]
        public async Task<ActionResult> Import([FromBody] HistoricalImportRequest? request)
        {
            var response = new Common.ReturnResponse();
            if (request is null || string.IsNullOrWhiteSpace(request.SourcePath))
            {
                response.status = false;
                response.Message = "sourcePath is required (server-local folder containing csv/ and raw/).";
                return BadRequest(response);
            }

            try
            {
                var result = await _importService.ImportAsync(request);
                response.status = result.Success;
                response.Message = result.Message;
                response.Data = result;
                return result.Success ? Ok(response) : UnprocessableEntity(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Historical import failed for {Season}", request.SeasonId);
                response.status = false;
                response.Message = "Error: " + ex.Message;
                return StatusCode(500, response);
            }
        }

        /// <summary>GET /api/admin/hist/imports?season=&amp;limit= — recent import runs (counts only, no PII).</summary>
        [Authorize]
        [HttpGet("admin/hist/imports")]
        public async Task<ActionResult> GetImports([FromQuery] string? season = null, [FromQuery] int limit = 20)
        {
            var response = new Common.ReturnResponse();
            try
            {
                var rows = await _importService.GetImportLogAsync(season, limit);
                response.status = true;
                response.Message = "Import log fetched successfully";
                response.Data = rows;
                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to read historical import log");
                response.status = false;
                response.Message = "Error: " + ex.Message;
                return StatusCode(500, response);
            }
        }

        // ==================================================================
        //  Public — season-scoped reads
        //
        //  Only the OVERVIEW lives here: it is the sole source of the
        //  authoritative season headline (734 placed / 946 offers) that the
        //  Dashboard shows, and the live season has no equivalent endpoint to
        //  hang a `season` param on. Company-wise, branch-stats and rosters are
        //  served by the season-param endpoints on PlacementController
        //  (`/api/placements/company-wise?season=202526`, etc.), which return
        //  the SAME envelope as live — one canonical read path per view.
        // ==================================================================

        /// <summary>GET /api/placements/hist/overview?season=202526 — authoritative headline + detail counts.</summary>
        [HttpGet("placements/hist/overview")]
        public ActionResult GetOverview([FromQuery] string season = "202526")
            => ReadFn("fn_hist_overview_v1", "Historical overview fetched successfully", ("season", season));

        /// <summary>
        /// GET /api/placements/hist/hired-no-posting?season=202526 — companies with a placement
        /// record for the season that have NO archived job posting (the "Also hired" list).
        /// Historical-only by design: the live feed has no equivalent. Returns honest outcome
        /// fields only (company, students placed, package, roles) — never a fabricated posting.
        /// </summary>
        [HttpGet("placements/hist/hired-no-posting")]
        public ActionResult GetHiredWithoutPosting([FromQuery] string season = "202526")
            => ReadFn("fn_hist_hired_no_posting_v1", "Hired-without-posting list fetched successfully", ("season", season));

        /// <summary>
        /// GET /api/placements/hist/company-names?season=202526 — the plain list of company
        /// names with a placement record for the season. Historical-only. The LIVE Placements
        /// screen cross-references this lightweight list to badge a live company that also
        /// appears in the archived season ("this firm hired last year too") — a read-only
        /// annotation that never mixes the two seasons' figures.
        /// </summary>
        [HttpGet("placements/hist/company-names")]
        public ActionResult GetCompanyNames([FromQuery] string season = "202526")
            => ReadFn("fn_hist_company_names_v1", "Company names fetched successfully", ("season", season));

        // ==================================================================
        //  Shared read helper — calls a fn_hist_* function and unwraps JSON.
        // ==================================================================
        private ActionResult ReadFn(string fn, string okMessage, params (string name, object? value)[] args)
        {
            var response = new Common.ReturnResponse();
            try
            {
                DataTable dt = _dataEntity.ExecuteDataTableFNParam(fn, args);

                if (dt.Rows.Count == 0)
                {
                    // ExecuteDataTableFNParam swallows DB errors and returns empty,
                    // so an empty result usually means the function raised.
                    response.status = false;
                    response.Message = "No data returned (check that the season exists and the hist schema is populated).";
                    return NotFound(response);
                }

                var result = Common.ParseJson(dt.Rows[0][0].ToString());

                // fn_hist_* return status=ERROR for an unknown season.
                if (result.ValueKind == JsonValueKind.Object &&
                    result.TryGetProperty("status", out var st) &&
                    st.ValueKind == JsonValueKind.String && st.GetString() == "ERROR")
                {
                    string msg = result.TryGetProperty("message", out var m) && m.ValueKind == JsonValueKind.String
                        ? m.GetString() ?? "Unknown season" : "Unknown season";
                    response.status = false;
                    response.Message = msg;
                    return NotFound(response);
                }

                response.status = true;
                response.Message = okMessage;
                response.Data = result;
                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to read {Fn}", fn);
                response.status = false;
                response.Message = "Error: " + ex.Message;
                return StatusCode(500, response);
            }
        }
    }
}
