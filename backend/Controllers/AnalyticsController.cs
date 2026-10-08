using JIITPlacement.Models;
using JIITPlacement.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Caching.Memory;
using Microsoft.Extensions.Options;

namespace JIITPlacement.Controllers
{
    /// <summary>
    /// Read-only GA4 metrics for the Admin → Analytics dashboard.
    ///
    /// Every endpoint answers in exactly one of three shapes:
    ///
    ///   * not configured (no enabled flag, property id, or service account
    ///     file on disk) → 200 with <c>enabled: false</c> and no payload, so
    ///     the frontend renders its setup state instead of an error;
    ///   * GA4 refused, timed out, or was unreachable → 502 with a short safe
    ///     message (never a GA4 response body);
    ///   * success → 200 with the shaped payload.
    ///
    /// Successful reads are cached in memory keyed by the endpoint plus the
    /// full query string — <c>Analytics:CacheSeconds</c> (default 60 s) for
    /// overview/timeseries/breakdown, 15 s for realtime — so a dashboard of
    /// several widgets cannot turn into a flood of GA4 calls. Failures are
    /// never cached. The service account key lives on the server as a config
    /// path only; nothing here logs credentials, tokens, or GA4 bodies.
    /// </summary>
    [ApiController]
    [Route("api/admin/analytics")]
    [Authorize]
    public class AnalyticsController : ControllerBase
    {
        /// <summary>
        /// Realtime cache window. GA4's realtime view is itself a trailing
        /// 30-minute window refreshed about every 30 seconds, so 15 s keeps
        /// the poll honest without paying for every browser tick.
        /// </summary>
        private const int RealtimeCacheSeconds = 15;

        private readonly IGaAnalyticsService _analytics;
        private readonly AnalyticsOptions _options;
        private readonly IMemoryCache _cache;
        private readonly ILogger<AnalyticsController> _logger;

        public AnalyticsController(
            IGaAnalyticsService analytics,
            IOptions<AnalyticsOptions> options,
            IMemoryCache cache,
            ILogger<AnalyticsController> logger)
        {
            _analytics = analytics;
            _options = options.Value;
            _cache = cache;
            _logger = logger;
        }

        /// <summary>GET /api/admin/analytics/overview — six KPIs vs the previous period.</summary>
        [HttpGet("overview")]
        public async Task<ActionResult> GetOverview(
            [FromQuery] string? from,
            [FromQuery] string? to,
            [FromQuery] string? device,
            [FromQuery] string? country,
            [FromQuery] string? source,
            [FromQuery] string? page,
            CancellationToken cancellationToken)
        {
            if (!_analytics.IsConfigured)
                return Ok(NotConfigured(new AnalyticsOverviewResponse()));

            var query = AnalyticsQuery.Create(from, to, device, country, source, page);

            try
            {
                var overview = await ReadCachedAsync(
                    "overview", _options.CacheSeconds, cancellationToken,
                    ct => _analytics.GetOverviewAsync(query, ct));
                return Ok(overview);
            }
            catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
            {
                throw; // the browser went away mid-query — not an analytics failure
            }
            catch (GaAnalyticsException ex)
            {
                return Ga4Failure(ex);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Unexpected failure reading the analytics overview");
                return InternalFailure();
            }
        }

        /// <summary>
        /// GET /api/admin/analytics/timeseries — one point per calendar day.
        /// <c>metric</c> is users | sessions | pageviews (default users).
        /// </summary>
        [HttpGet("timeseries")]
        public async Task<ActionResult> GetTimeseries(
            [FromQuery] string? from,
            [FromQuery] string? to,
            [FromQuery] string? device,
            [FromQuery] string? country,
            [FromQuery] string? source,
            [FromQuery] string? page,
            [FromQuery] string? metric,
            CancellationToken cancellationToken)
        {
            if (!_analytics.IsConfigured)
                return Ok(NotConfigured(new AnalyticsTimeseriesResponse()));

            var query = AnalyticsQuery.Create(from, to, device, country, source, page);

            try
            {
                var series = await ReadCachedAsync(
                    "timeseries", _options.CacheSeconds, cancellationToken,
                    ct => _analytics.GetTimeseriesAsync(query, metric, ct));
                return Ok(series);
            }
            catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
            {
                throw;
            }
            catch (ArgumentException ex)
            {
                return BadRequest(new { success = false, message = ex.Message });
            }
            catch (GaAnalyticsException ex)
            {
                return Ga4Failure(ex);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Unexpected failure reading the analytics timeseries");
                return InternalFailure();
            }
        }

        /// <summary>
        /// GET /api/admin/analytics/breakdown — ranked rows.
        /// <c>dimension</c> is device | source | country | city | page | event;
        /// <c>limit</c> defaults to 20 and caps at 100.
        /// </summary>
        [HttpGet("breakdown")]
        public async Task<ActionResult> GetBreakdown(
            [FromQuery] string? from,
            [FromQuery] string? to,
            [FromQuery] string? device,
            [FromQuery] string? country,
            [FromQuery] string? source,
            [FromQuery] string? page,
            [FromQuery] string? dimension,
            [FromQuery] int limit = 20,
            CancellationToken cancellationToken = default)
        {
            if (!_analytics.IsConfigured)
                return Ok(NotConfigured(new AnalyticsBreakdownResponse()));

            limit = limit < 1 ? 20 : Math.Min(limit, 100);

            var query = AnalyticsQuery.Create(from, to, device, country, source, page);

            try
            {
                var breakdown = await ReadCachedAsync(
                    "breakdown", _options.CacheSeconds, cancellationToken,
                    ct => _analytics.GetBreakdownAsync(query, dimension, limit, ct));
                return Ok(breakdown);
            }
            catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
            {
                throw;
            }
            catch (ArgumentException ex)
            {
                return BadRequest(new { success = false, message = ex.Message });
            }
            catch (GaAnalyticsException ex)
            {
                return Ga4Failure(ex);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Unexpected failure reading the analytics breakdown");
                return InternalFailure();
            }
        }

        /// <summary>
        /// GET /api/admin/analytics/realtime — GA4's trailing 30-minute
        /// window (labelled as such in the payload; never "connected users").
        /// </summary>
        [HttpGet("realtime")]
        public async Task<ActionResult> GetRealtime(CancellationToken cancellationToken)
        {
            if (!_analytics.IsConfigured)
                return Ok(NotConfigured(new AnalyticsRealtimeResponse()));

            try
            {
                var realtime = await ReadCachedAsync(
                    "realtime", RealtimeCacheSeconds, cancellationToken,
                    ct => _analytics.GetRealtimeAsync(ct));
                return Ok(realtime);
            }
            catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
            {
                throw;
            }
            catch (GaAnalyticsException ex)
            {
                return Ga4Failure(ex);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Unexpected failure reading realtime analytics");
                return InternalFailure();
            }
        }

        // ------------------------------------------------------------ helpers

        /// <summary>
        /// The 200 "not connected" envelope: success, enabled false, and a
        /// timestamp — every payload property stays null and is omitted from
        /// the JSON, which is exactly the shape the setup state renders from.
        /// </summary>
        private static T NotConfigured<T>(T response) where T : AnalyticsEnvelope
        {
            response.Success = true;
            response.Enabled = false;
            response.GeneratedAt = AnalyticsTimestamp.UtcNow();
            return response;
        }

        /// <summary>
        /// Serves a successful read from the in-memory cache keyed by the
        /// endpoint plus the full query string, or runs it once and stores the
        /// result. Failures never reach the cache, so a transient GA4 error is
        /// retried on the next request instead of sticking for a minute.
        /// </summary>
        private async Task<T> ReadCachedAsync<T>(
            string endpoint,
            int cacheSeconds,
            CancellationToken cancellationToken,
            Func<CancellationToken, Task<T>> read)
            where T : AnalyticsEnvelope
        {
            var key = $"analytics:{endpoint}{Request.QueryString.Value}";
            if (cacheSeconds > 0 && _cache.TryGetValue(key, out T? cached) && cached != null)
                return cached;

            var fresh = await read(cancellationToken);
            if (cacheSeconds > 0)
                _cache.Set(key, fresh, TimeSpan.FromSeconds(cacheSeconds));
            return fresh;
        }

        /// <summary>
        /// 502 for a GA4 failure. The message is the service's fixed
        /// classification, already logged there with endpoint, status and
        /// elapsed ms — no GA4 body ever leaves the server.
        /// </summary>
        private ActionResult Ga4Failure(GaAnalyticsException ex) =>
            StatusCode(StatusCodes.Status502BadGateway, new { success = false, message = ex.SafeMessage });

        /// <summary>500 for a server-side bug the service did not classify (logged as an error).</summary>
        private ActionResult InternalFailure() =>
            StatusCode(StatusCodes.Status500InternalServerError, new { success = false, message = "The analytics request could not be completed." });
    }
}
