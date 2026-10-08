using JIITPlacement.Models;

namespace JIITPlacement.Services
{
    /// <summary>
    /// Read-only access to the Google Analytics 4 Data API for the
    /// Admin → Analytics dashboard.
    ///
    /// The service owns authentication (one service-account credential loaded
    /// once per process from a config path, short-lived tokens minted per
    /// request and never logged), the report calls themselves, and the shaping
    /// of GA4's wire format into the camelCase DTOs the frontend consumes.
    /// It can never write to GA4.
    ///
    /// Failures surface as <see cref="GaAnalyticsException"/> whose
    /// <see cref="GaAnalyticsException.SafeMessage"/> is written by this
    /// backend and safe to return to the browser verbatim; an
    /// <see cref="ArgumentException"/> means the caller passed an unknown
    /// metric or dimension id (the controller answers 400 with its message).
    /// </summary>
    public interface IGaAnalyticsService
    {
        /// <summary>
        /// True when analytics is switched on, a property id is set and the
        /// service account file exists on disk. When false, the controller
        /// answers 200 with <c>enabled: false</c> and no payload so the
        /// dashboard can render its setup state instead of an error.
        /// </summary>
        bool IsConfigured { get; }

        /// <summary>
        /// Six KPIs for <paramref name="query"/>'s window, each compared
        /// against the equal-length period before it. The comparison is
        /// best-effort: when GA4 refuses it, the KPIs still come back with
        /// <c>previous</c>/<c>delta</c> omitted rather than failing.
        /// </summary>
        Task<AnalyticsOverviewResponse> GetOverviewAsync(
            AnalyticsQuery query, CancellationToken cancellationToken);

        /// <summary>
        /// One metric per calendar day across the window. Every day from
        /// <c>From</c> to <c>To</c> appears exactly once — days GA4 omitted
        /// carry value 0 so the chart has no holes. Unknown ids throw
        /// <see cref="ArgumentException"/>; a missing id means <c>users</c>.
        /// </summary>
        Task<AnalyticsTimeseriesResponse> GetTimeseriesAsync(
            AnalyticsQuery query, string? metric, CancellationToken cancellationToken);

        /// <summary>
        /// Rows ranked by active users for one breakdown dimension, limited to
        /// <paramref name="limit"/> entries (1..100). Unknown ids throw
        /// <see cref="ArgumentException"/>.
        /// </summary>
        Task<AnalyticsBreakdownResponse> GetBreakdownAsync(
            AnalyticsQuery query, string? dimension, int limit, CancellationToken cancellationToken);

        /// <summary>
        /// GA4's trailing 30-minute window via three verified request shapes:
        /// the headline <c>activeUsers</c> and <c>screenPageViews</c> counts
        /// from a totals row, plus the <c>countries</c> and <c>devices</c>
        /// breakdowns ranked by active users (capped at 10 countries and
        /// 3 devices in the payload). <c>windowMinutes</c> is always 30 —
        /// GA4 realtime is a trailing half hour, not connected-presence —
        /// and <c>label</c> is the exact wording the UI prints verbatim:
        /// "Users active in the last 30 minutes".
        ///
        /// <c>pagePath</c> is not a realtime dimension (GA4 rejects it
        /// there), so no page list can be produced and none is invented.
        /// A GA4 400 here is a real bug — these shapes are verified — so it
        /// surfaces as an error instead of being retried away.
        /// </summary>
        Task<AnalyticsRealtimeResponse> GetRealtimeAsync(CancellationToken cancellationToken);
    }

    /// <summary>
    /// A GA4 call failed. <see cref="SafeMessage"/> is the only part that may
    /// leave the server: a fixed classification written by this backend —
    /// never a GA4 response body, credential, or access token.
    /// </summary>
    public sealed class GaAnalyticsException : Exception
    {
        public GaAnalyticsException(
            string safeMessage, string endpoint, int? statusCode, Exception? innerException = null)
            : base(safeMessage, innerException)
        {
            SafeMessage = safeMessage;
            Endpoint = endpoint;
            StatusCode = statusCode;
        }

        /// <summary>Short operator-safe message the controller may return as-is.</summary>
        public string SafeMessage { get; }

        /// <summary>GA4 endpoint that failed, e.g. <c>runReport:overview</c>.</summary>
        public string Endpoint { get; }

        /// <summary>HTTP status when GA4 answered; null for transport or auth failures.</summary>
        public int? StatusCode { get; }
    }
}
