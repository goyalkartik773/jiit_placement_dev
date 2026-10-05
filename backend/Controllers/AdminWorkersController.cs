using System.Text.Json;
using System.Threading.Channels;
using JIITPlacement.Models;
using JIITPlacement.Models.App_Code;
using JIITPlacement.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Net.Http.Headers;

namespace JIITPlacement.Controllers
{
    /// <summary>
    /// Read-and-control surface for the three background workers.
    ///
    /// Everything here reports what the backend actually observed — the state
    /// written by the process that owns a worker, its real counters and its
    /// real log lines. There is no synthetic progress, no client-side state and
    /// no way for a browser tab to keep a worker alive: the SSE stream is
    /// read-only, and closing it changes nothing on the server.
    ///
    /// The verbs are fixed (start, stop, run-now, automatic). No endpoint
    /// accepts a command, a path or a script name from the caller.
    /// </summary>
    [ApiController]
    [Route("api/admin/workers")]
    [Authorize]
    public class AdminWorkersController : ControllerBase
    {
        /// <summary>SSE comment interval; also the gap-recheck interval.</summary>
        private static readonly TimeSpan Heartbeat = TimeSpan.FromSeconds(15);

        private const int CatchUpPageSize = 500;
        private const int MaxCatchUpPages = 10;
        private const int RecentWindow = 200;

        private readonly IWorkerSupervisor _supervisor;
        private readonly IWorkerStore _store;
        private readonly DataEntity _dataEntity;
        private readonly ILogger<AdminWorkersController> _logger;

        public AdminWorkersController(
            IWorkerSupervisor supervisor,
            IWorkerStore store,
            DataEntity dataEntity,
            ILogger<AdminWorkersController> logger)
        {
            _supervisor = supervisor;
            _store = store;
            _dataEntity = dataEntity;
            _logger = logger;
        }

        private string Username => User.Identity?.Name ?? "unknown";

        // ------------------------------------------------------------- reads

        /// <summary>GET /api/admin/workers — health banner + the three cards.</summary>
        [HttpGet]
        public async Task<ActionResult> GetAll(CancellationToken ct)
        {
            try
            {
                var overview = await _supervisor.GetOverviewAsync(ct);
                return Ok(new
                {
                    success = true,
                    message = overview.Health,
                    data = overview
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to read the worker overview");
                return StatusCode(500, new { success = false, message = "Error: " + ex.Message });
            }
        }

        /// <summary>GET /api/admin/workers/{worker}/status — one card in detail.</summary>
        [HttpGet("{worker}/status")]
        public async Task<ActionResult> GetStatus(string worker, CancellationToken ct)
        {
            var host = _supervisor.Resolve(worker);
            if (host is null) return UnknownWorker();

            try
            {
                var status = await _supervisor.GetStatusAsync(worker, ct);
                return Ok(new { success = true, message = "Status fetched", data = status });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to read the status of {Worker}", worker);
                return StatusCode(500, new { success = false, message = "Error: " + ex.Message });
            }
        }

        /// <summary>
        /// GET /api/admin/workers/{worker}/runs — execution history, served by
        /// the existing <c>admin_script_runs</c> query (never a second store).
        /// </summary>
        [HttpGet("{worker}/runs")]
        public ActionResult GetRuns(
            string worker,
            [FromQuery] int page = 1,
            [FromQuery] int pageSize = 20)
        {
            var host = _supervisor.Resolve(worker);
            if (host is null) return UnknownWorker();

            try
            {
                page = page < 1 ? 1 : page;
                pageSize = pageSize < 1 ? 20 : Math.Min(pageSize, 100);

                var dt = _dataEntity.ExecuteDataTableFNParam(
                    "fn_api_select_script_runs_v1",
                    ("page", page),
                    ("pagesize", pageSize),
                    ("script", host.HistoryScript));

                if (dt.Rows.Count == 0)
                    return StatusCode(500, new { success = false, message = "History query failed" });

                return Ok(new
                {
                    success = true,
                    message = "Runs fetched",
                    data = Common.ParseJson(dt.Rows[0][0].ToString() ?? "")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to read the runs of {Worker}", worker);
                return StatusCode(500, new { success = false, message = "Error: " + ex.Message });
            }
        }

        /// <summary>
        /// GET /api/admin/workers/{worker}/logs — one bounded page for the
        /// console's history/search, newest window by default.
        /// </summary>
        [HttpGet("{worker}/logs")]
        public async Task<ActionResult> GetLogs(
            string worker,
            [FromQuery] long afterId = 0,
            [FromQuery] int limit = 200,
            CancellationToken ct = default)
        {
            if (_supervisor.Resolve(worker) is null) return UnknownWorker();

            try
            {
                limit = limit < 1 ? 200 : Math.Min(limit, 1000);
                var page = await _store.GetLogsAsync(worker, afterId, limit, ct);
                return Ok(new { success = true, message = "Logs fetched", data = page });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to read the logs of {Worker}", worker);
                return StatusCode(500, new { success = false, message = "Error: " + ex.Message });
            }
        }

        // ------------------------------------------------------------ writes

        /// <summary>POST /api/admin/workers/{worker}/start — idempotent.</summary>
        [HttpPost("{worker}/start")]
        public async Task<ActionResult> Start(string worker, CancellationToken ct)
        {
            if (_supervisor.Resolve(worker) is null) return UnknownWorker();

            try
            {
                var (accepted, message, status) =
                    await _supervisor.StartAsync(worker, Username, ct);
                return Ok(new { success = accepted, message, data = status });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Start for {Worker} failed", worker);
                return StatusCode(500, new { success = false, message = "Error: " + ex.Message });
            }
        }

        /// <summary>POST /api/admin/workers/{worker}/stop — graceful.</summary>
        [HttpPost("{worker}/stop")]
        public async Task<ActionResult> Stop(string worker, CancellationToken ct)
        {
            if (_supervisor.Resolve(worker) is null) return UnknownWorker();

            try
            {
                var (accepted, message, status) =
                    await _supervisor.StopAsync(worker, Username, ct);
                return Ok(new { success = accepted, message, data = status });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Stop for {Worker} failed", worker);
                return StatusCode(500, new { success = false, message = "Error: " + ex.Message });
            }
        }

        /// <summary>POST /api/admin/workers/{worker}/run-now — reconcile first.</summary>
        [HttpPost("{worker}/run-now")]
        public async Task<ActionResult> RunNow(string worker, CancellationToken ct)
        {
            if (_supervisor.Resolve(worker) is null) return UnknownWorker();

            try
            {
                var (accepted, message, status) =
                    await _supervisor.RunNowAsync(worker, Username, ct);
                return Ok(new { success = accepted, message, data = status });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Run Now for {Worker} failed", worker);
                return StatusCode(500, new { success = false, message = "Error: " + ex.Message });
            }
        }

        /// <summary>
        /// POST /api/admin/workers/{worker}/automatic — the ON/OFF intent.
        /// Turning it OFF stops a live worker; turning it ON only declares the
        /// intent — the watchdog decides when to actually start it.
        /// </summary>
        [HttpPost("{worker}/automatic")]
        public async Task<ActionResult> SetAutomatic(
            string worker, [FromBody] AutomaticRequest? request, CancellationToken ct)
        {
            if (_supervisor.Resolve(worker) is null) return UnknownWorker();
            if (request is null)
                return BadRequest(new { success = false, message = "automatic is required" });

            try
            {
                var (accepted, message, status) = await _supervisor.SetAutomaticAsync(
                    worker, request.Automatic, Username, ct);
                return Ok(new { success = accepted, message, data = status });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Changing Automatic for {Worker} failed", worker);
                return StatusCode(500, new { success = false, message = "Error: " + ex.Message });
            }
        }

        public sealed record AutomaticRequest(bool Automatic);

        // --------------------------------------------------------------- SSE

        /// <summary>
        /// GET /api/admin/workers/{worker}/logs/stream — Server-Sent Events.
        ///
        /// Order of operations is what makes it correct on reconnect:
        ///
        ///   1. subscribe FIRST, so nothing written during the catch-up query is
        ///      lost;
        ///   2. read the durable window from PostgreSQL (from
        ///      <c>Last-Event-ID</c> when resuming, otherwise the most recent
        ///      lines);
        ///   3. tail the subscription, skipping any id already sent.
        ///
        /// The result: no gap and no duplicate line, for any number of viewers
        /// at once. A comment is emitted every <see cref="Heartbeat"/> together
        /// with a re-read of the durable window, so a dropped line is repaired
        /// instead of silently lost.
        /// </summary>
        [HttpGet("{worker}/logs/stream")]
        public async Task StreamLogs(string worker, [FromQuery] long lastEventId = 0)
        {
            if (_supervisor.Resolve(worker) is null)
            {
                Response.StatusCode = StatusCodes.Status404NotFound;
                Response.ContentType = "application/json; charset=utf-8";
                await Response.WriteAsync(
                    "{\"success\":false,\"message\":\"Unknown worker\"}");
                return;
            }

            var aborted = HttpContext.RequestAborted;

            long resumeFrom = lastEventId;
            if (resumeFrom <= 0 &&
                Request.Headers.TryGetValue("Last-Event-ID", out var header) &&
                long.TryParse(header, out var parsed))
            {
                resumeFrom = parsed;
            }

            Response.StatusCode = StatusCodes.Status200OK;
            Response.ContentType = "text/event-stream; charset=utf-8";
            Response.Headers[HeaderNames.CacheControl] = "no-cache";
            Response.Headers["X-Accel-Buffering"] = "no";
            HttpContext.Features.Get<Microsoft.AspNetCore.Http.Features.IHttpResponseBodyFeature>()
                ?.DisableBuffering();

            // Subscribe before reading the database: a line written while the
            // catch-up query runs lands in this channel and is sent right after.
            using var subscription = _store.Subscribe(worker);

            long lastSent = 0;
            try
            {
                if (resumeFrom > 0)
                {
                    lastSent = resumeFrom;
                    for (var page = 0; page < MaxCatchUpPages; page++)
                    {
                        var chunk = await _store.GetLogsAsync(
                            worker, lastSent, CatchUpPageSize, aborted);
                        if (chunk.Items.Count == 0) break;

                        foreach (var line in chunk.Items)
                        {
                            if (line.Id <= lastSent) continue;
                            await SendEventAsync(line, aborted);
                            lastSent = line.Id;
                        }

                        if (chunk.Items.Count < CatchUpPageSize) break;
                    }
                }
                else
                {
                    var recent = await _store.GetLogsAsync(worker, 0, RecentWindow, aborted);
                    foreach (var line in recent.Items)
                    {
                        if (line.Id <= lastSent) continue;
                        await SendEventAsync(line, aborted);
                        lastSent = line.Id;
                    }
                    lastSent = Math.Max(lastSent, recent.Cursor);
                }

                await Response.Body.FlushAsync(aborted);
            }
            catch (OperationCanceledException) when (aborted.IsCancellationRequested)
            {
                return;
            }

            while (!aborted.IsCancellationRequested)
            {
                var wait = CancellationTokenSource.CreateLinkedTokenSource(aborted);
                wait.CancelAfter(Heartbeat);
                var sentSomething = false;

                try
                {
                    if (await subscription.Reader.WaitToReadAsync(wait.Token))
                    {
                        while (subscription.Reader.TryRead(out var line))
                        {
                            if (line.Id <= lastSent) continue; // already delivered
                            await SendEventAsync(line, aborted);
                            lastSent = line.Id;
                            sentSomething = true;
                        }
                    }
                    else
                    {
                        break; // subscription completed — nothing more to push
                    }
                }
                catch (OperationCanceledException)
                {
                    if (aborted.IsCancellationRequested) break;
                }
                finally
                {
                    wait.Dispose();
                }

                if (sentSomething) continue;

                // Idle window: prove liveness and repair any line the bounded
                // in-memory channel had to drop. Cheap: one indexed query.
                try
                {
                    var missed = await _store.GetLogsAsync(worker, lastSent, CatchUpPageSize, aborted);
                    foreach (var line in missed.Items)
                    {
                        if (line.Id <= lastSent) continue;
                        await SendEventAsync(line, aborted);
                        lastSent = line.Id;
                        sentSomething = true;
                    }
                }
                catch (OperationCanceledException)
                {
                    break;
                }

                if (sentSomething) continue;

                await Response.WriteAsync(
                    $": keep-alive {DateTimeOffset.UtcNow.ToUnixTimeSeconds()}\n\n",
                    CancellationToken.None);
                await Response.Body.FlushAsync(CancellationToken.None);
            }
        }

        private async Task SendEventAsync(WorkerLogLine line, CancellationToken ct)
        {
            // No `event:` field, so the browser dispatches a plain "message"
            // and the console needs no custom listener type.
            await Response.WriteAsync($"id: {line.Id}\n", ct);
            await Response.WriteAsync(
                $"data: {JsonSerializer.Serialize(line)}\n\n", ct);
        }

        // ------------------------------------------------------------ helpers

        private ActionResult UnknownWorker() =>
            NotFound(new
            {
                success = false,
                message = "Unknown worker. Valid ids: " + string.Join(", ", Workers.All)
            });
    }
}
