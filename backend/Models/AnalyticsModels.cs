using System.Globalization;
using System.Text.Json.Serialization;

namespace JIITPlacement.Models
{
    /// <summary>
    /// The envelope every analytics endpoint returns.
    ///
    /// <c>generatedAt</c> is always present — including on the
    /// "not connected" answer — while the payload properties of the
    /// subclasses stay null when there is no data to show, and
    /// <c>Program.cs</c>'s <c>WhenWritingNull</c> policy then omits them from
    /// the JSON entirely. The frontend treats an absent field and a null the
    /// same way, so "not measured" never turns into a fabricated 0.
    /// </summary>
    public abstract class AnalyticsEnvelope
    {
        /// <summary>False only when the request itself failed; the frontend throws on it.</summary>
        [JsonPropertyName("success")]
        public bool Success { get; set; }

        /// <summary>
        /// false → GA4 is not configured on this server; the frontend renders
        /// its setup state instead of an error.
        /// </summary>
        [JsonPropertyName("enabled")]
        public bool Enabled { get; set; }

        /// <summary>ISO 8601 UTC time this answer was produced.</summary>
        [JsonPropertyName("generatedAt")]
        public string GeneratedAt { get; set; } = "";
    }

    /// <summary>
    /// The measured window: the requested period plus the equal-length period
    /// immediately before it, which is what every "previous" value and
    /// <c>delta</c> is compared against.
    /// </summary>
    public class AnalyticsRange
    {
        [JsonPropertyName("from")]
        public string From { get; set; } = "";

        [JsonPropertyName("to")]
        public string To { get; set; } = "";

        /// <summary>First day of the comparison period — the same number of days before <c>from</c>.</summary>
        [JsonPropertyName("previousFrom")]
        public string PreviousFrom { get; set; } = "";

        /// <summary>Last day of the comparison period — the day before <c>from</c>.</summary>
        [JsonPropertyName("previousTo")]
        public string PreviousTo { get; set; } = "";
    }

    /// <summary>One KPI of the overview. <c>previous</c>/<c>delta</c> are omitted when GA4 gave no comparison.</summary>
    public class AnalyticsKpi
    {
        /// <summary>Stable machine key: activeUsers, totalUsers, sessions, screenPageViews, engagementRate, avgEngagementTime.</summary>
        [JsonPropertyName("key")]
        public string Key { get; set; } = "";

        [JsonPropertyName("label")]
        public string Label { get; set; } = "";

        /// <summary>Current-period value; how to read it is governed by <see cref="Format"/>.</summary>
        [JsonPropertyName("value")]
        public double Value { get; set; }

        /// <summary>Previous-period value; omitted when the comparison request failed or returned no row.</summary>
        [JsonPropertyName("previous")]
        public double? Previous { get; set; }

        /// <summary>(value − previous) / previous, 6 decimals; omitted without a non-zero previous.</summary>
        [JsonPropertyName("delta")]
        public double? Delta { get; set; }

        /// <summary>Rendering hint: <c>number</c> | <c>percent</c> (0..1 ratio) | <c>seconds</c>.</summary>
        [JsonPropertyName("format")]
        public string Format { get; set; } = "number";
    }

    /// <summary>GET /api/admin/analytics/overview — six KPIs plus the window they were measured over.</summary>
    public class AnalyticsOverviewResponse : AnalyticsEnvelope
    {
        [JsonPropertyName("range")]
        public AnalyticsRange? Range { get; set; }

        /// <summary>All six KPIs in display order; null only while GA4 is not connected.</summary>
        [JsonPropertyName("kpis")]
        public List<AnalyticsKpi>? Kpis { get; set; }
    }

    /// <summary>One calendar day of a time series.</summary>
    public class AnalyticsPoint
    {
        /// <summary><c>YYYY-MM-DD</c>.</summary>
        [JsonPropertyName("date")]
        public string Date { get; set; } = "";

        /// <summary>0 is a real value — the day was requested and GA4 reported none.</summary>
        [JsonPropertyName("value")]
        public double Value { get; set; }
    }

    /// <summary>GET /api/admin/analytics/timeseries — one point per day, never a hole.</summary>
    public class AnalyticsTimeseriesResponse : AnalyticsEnvelope
    {
        /// <summary>The metric id actually served: users | sessions | pageviews.</summary>
        [JsonPropertyName("metric")]
        public string? Metric { get; set; }

        /// <summary>Display name: Users | Sessions | Page Views.</summary>
        [JsonPropertyName("metricLabel")]
        public string? MetricLabel { get; set; }

        /// <summary>Every day of the window in order; days GA4 omitted carry value 0.</summary>
        [JsonPropertyName("points")]
        public List<AnalyticsPoint>? Points { get; set; }
    }

    /// <summary>
    /// One ranked breakdown row. Which fields exist depends on the dimension:
    /// <c>sessions</c> is absent for pages and events, <c>views</c> absent for
    /// events, <c>count</c> only for events, <c>engagementSeconds</c> only for
    /// pages. Absent means "not measured" — never 0.
    /// </summary>
    public class AnalyticsBreakdownRow
    {
        /// <summary>Group value — <c>pagePath</c> for pages.</summary>
        [JsonPropertyName("key")]
        public string Key { get; set; } = "";

        /// <summary>Display label — <c>pageTitle</c> for pages, otherwise the key.</summary>
        [JsonPropertyName("label")]
        public string Label { get; set; } = "";

        [JsonPropertyName("users")]
        public double Users { get; set; }

        [JsonPropertyName("sessions")]
        public double? Sessions { get; set; }

        [JsonPropertyName("views")]
        public double? Views { get; set; }

        /// <summary><c>eventCount</c> — events only.</summary>
        [JsonPropertyName("count")]
        public double? Count { get; set; }

        /// <summary>Total <c>userEngagementDuration</c> in seconds — pages only.</summary>
        [JsonPropertyName("engagementSeconds")]
        public double? EngagementSeconds { get; set; }

        /// <summary>
        /// This row's users ÷ the total users across the rows returned (the
        /// payload is already cut to <c>limit</c>), 4 decimals — not a share
        /// of the whole window, and for pages/events a user appearing in
        /// several rows is counted in each, so the rows do not partition the
        /// users. Omitted when those rows carry no users.
        /// </summary>
        [JsonPropertyName("share")]
        public double? Share { get; set; }
    }

    /// <summary>GET /api/admin/analytics/breakdown — rows ranked by active users.</summary>
    public class AnalyticsBreakdownResponse : AnalyticsEnvelope
    {
        /// <summary>The dimension actually served: device | source | country | city | page | event.</summary>
        [JsonPropertyName("dimension")]
        public string? Dimension { get; set; }

        /// <summary>Ranked rows, best first; an empty array means GA4 had nothing to show.</summary>
        [JsonPropertyName("rows")]
        public List<AnalyticsBreakdownRow>? Rows { get; set; }
    }

    /// <summary>
    /// One entry of the realtime breakdown — a country or a device category
    /// with the active users seen there. The realtime schema has no page
    /// dimension at all (GA4 rejects <c>pagePath</c> with "not a valid
    /// dimension"), so the live panel is deliberately country/device based
    /// rather than inventing a "currently viewed pages" list.
    /// </summary>
    public class AnalyticsRealtimeEntry
    {
        /// <summary>Group value — the country or device category as GA4 spells it.</summary>
        [JsonPropertyName("key")]
        public string Key { get; set; } = "";

        /// <summary>Display label — identical to <see cref="Key"/> for these dimensions.</summary>
        [JsonPropertyName("label")]
        public string Label { get; set; } = "";

        /// <summary>Active users in the window; the payload ranks entries by this, descending.</summary>
        [JsonPropertyName("users")]
        public int Users { get; set; }
    }

    /// <summary>GET /api/admin/analytics/realtime — GA4's trailing 30-minute window.</summary>
    public class AnalyticsRealtimeResponse : AnalyticsEnvelope
    {
        /// <summary>Headline active users in the window; always present on a successful read.</summary>
        [JsonPropertyName("activeUsers")]
        public int? ActiveUsers { get; set; }

        /// <summary>Screen + page views in the window; always present on a successful read.</summary>
        [JsonPropertyName("screenPageViews")]
        public int? ScreenPageViews { get; set; }

        /// <summary>Always 30 — GA4 realtime is a trailing half hour, not connected-presence.</summary>
        [JsonPropertyName("windowMinutes")]
        public int? WindowMinutes { get; set; }

        /// <summary>Exact wording the UI prints verbatim: "Users active in the last 30 minutes".</summary>
        [JsonPropertyName("label")]
        public string? Label { get; set; }

        /// <summary>Countries ranked by users, at most 10; empty when nobody is in the window.</summary>
        [JsonPropertyName("countries")]
        public List<AnalyticsRealtimeEntry>? Countries { get; set; }

        /// <summary>Device categories ranked by users, at most 3; empty when nobody is in the window.</summary>
        [JsonPropertyName("devices")]
        public List<AnalyticsRealtimeEntry>? Devices { get; set; }
    }

    /// <summary>
    /// One analytics request's resolved shape: the requested period, the
    /// equal-length period immediately before it (for deltas), and the filters
    /// the caller actually passed — absent params stay absent and are never
    /// turned into GA4 filters.
    ///
    /// Missing or malformed dates fall back to the default window: the last
    /// 30 days including today (UTC). An inverted range is swapped rather than
    /// rejected, so no combination of query strings can fail here.
    /// </summary>
    public sealed class AnalyticsQuery
    {
        /// <summary>Default window length when no dates are supplied.</summary>
        private const int DefaultDays = 30;

        /// <summary>The only date shape GA4 and this API use: <c>YYYY-MM-DD</c>.</summary>
        private const string IsoDateFormat = "yyyy-MM-dd";

        private AnalyticsQuery(
            DateOnly from, DateOnly to,
            string? device, string? country, string? source, string? page)
        {
            From = from;
            To = to;
            Device = device;
            Country = country;
            Source = source;
            Page = page;
        }

        /// <summary>First day of the requested period (inclusive).</summary>
        public DateOnly From { get; }

        /// <summary>Last day of the requested period (inclusive).</summary>
        public DateOnly To { get; }

        /// <summary>Optional GA4 <c>deviceCategory</c> filter (trimmed; null when not passed).</summary>
        public string? Device { get; }

        /// <summary>Optional GA4 <c>country</c> filter.</summary>
        public string? Country { get; }

        /// <summary>Optional GA4 <c>sessionDefaultChannelGroup</c> filter.</summary>
        public string? Source { get; }

        /// <summary>Optional GA4 <c>pagePath</c> substring filter.</summary>
        public string? Page { get; }

        /// <summary>Length of the requested period in days, always at least 1.</summary>
        public int LengthDays => To.DayNumber - From.DayNumber + 1;

        /// <summary>
        /// First day of the comparison period: the same number of days that
        /// ends the day before <see cref="From"/> — exclusive arithmetic, so
        /// the two windows are adjacent and never overlap.
        /// </summary>
        public DateOnly PreviousFrom =>
            From.DayNumber >= LengthDays
                ? DateOnly.FromDayNumber(From.DayNumber - LengthDays)
                : DateOnly.MinValue;

        /// <summary>Last day of the comparison period — exactly the day before <see cref="From"/>.</summary>
        public DateOnly PreviousTo =>
            From.DayNumber > 0 ? From.AddDays(-1) : DateOnly.MinValue;

        /// <summary>First day as <c>YYYY-MM-DD</c> for GA4's <c>dateRanges.startDate</c>.</summary>
        public string FromIso => From.ToString(IsoDateFormat, CultureInfo.InvariantCulture);

        /// <summary>Last day as <c>YYYY-MM-DD</c> for GA4's <c>dateRanges.endDate</c>.</summary>
        public string ToIso => To.ToString(IsoDateFormat, CultureInfo.InvariantCulture);

        /// <summary>Comparison window start as <c>YYYY-MM-DD</c>.</summary>
        public string PreviousFromIso => PreviousFrom.ToString(IsoDateFormat, CultureInfo.InvariantCulture);

        /// <summary>Comparison window end as <c>YYYY-MM-DD</c>.</summary>
        public string PreviousToIso => PreviousTo.ToString(IsoDateFormat, CultureInfo.InvariantCulture);

        /// <summary>The <c>range</c> object returned with the overview payload.</summary>
        public AnalyticsRange ToRange() => new()
        {
            From = FromIso,
            To = ToIso,
            PreviousFrom = PreviousFromIso,
            PreviousTo = PreviousToIso,
        };

        /// <summary>
        /// Resolves raw query strings into a concrete window. Each date is
        /// parsed strictly as <c>YYYY-MM-DD</c>; anything missing or malformed
        /// falls back to the default window, and each filter is kept only when
        /// the caller actually passed a non-blank value.
        /// </summary>
        public static AnalyticsQuery Create(
            string? from, string? to,
            string? device, string? country, string? source, string? page)
        {
            var today = DateOnly.FromDateTime(DateTime.UtcNow);
            var toDate = ParseIso(to) ?? today;
            var fromDate = ParseIso(from) ?? ClampedAddDays(toDate, -(DefaultDays - 1));
            if (fromDate > toDate)
                (fromDate, toDate) = (toDate, fromDate);

            return new AnalyticsQuery(
                fromDate, toDate,
                Clean(device), Clean(country), Clean(source), Clean(page));
        }

        private static DateOnly? ParseIso(string? value) =>
            DateOnly.TryParseExact(
                    value?.Trim(), IsoDateFormat, CultureInfo.InvariantCulture,
                    DateTimeStyles.None, out var date)
                ? date
                : null;

        /// <summary>Adds days without ever stepping before <see cref="DateOnly.MinValue"/>.</summary>
        private static DateOnly ClampedAddDays(DateOnly date, int days)
        {
            var day = date.DayNumber + days;
            return day < 0 ? DateOnly.MinValue : DateOnly.FromDayNumber(day);
        }

        /// <summary>Filters are trimmed; a blank param counts as not passed at all.</summary>
        private static string? Clean(string? value) =>
            string.IsNullOrWhiteSpace(value) ? null : value.Trim();
    }

    /// <summary>
    /// Timestamps for the analytics envelope: ISO 8601 UTC with millisecond
    /// precision (<c>2026-10-08T06:30:00.000Z</c>) — the exact shape
    /// JavaScript's <c>Date.toISOString()</c> produces, so the frontend can
    /// parse it without a formatter. A string on purpose: serializing a
    /// <see cref="DateTime"/> would emit seven fractional digits instead.
    /// </summary>
    public static class AnalyticsTimestamp
    {
        /// <summary>The current UTC time in the wire format.</summary>
        public static string UtcNow() =>
            DateTime.UtcNow.ToString("yyyy-MM-dd'T'HH:mm:ss.fff'Z'", CultureInfo.InvariantCulture);
    }
}
