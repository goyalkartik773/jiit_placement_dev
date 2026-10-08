using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using Google.Apis.Auth.OAuth2;
using JIITPlacement.Models;
using Microsoft.Extensions.Options;

namespace JIITPlacement.Services
{
    /// <summary>
    /// Read-only Google Analytics 4 Data API client.
    ///
    /// Two HTTP verbs exist here and both are POSTs to GA4's <c>v1beta</c>
    /// report endpoints over the named <c>AnalyticsData</c> client
    /// (<c>https://analyticsdata.googleapis.com</c>). Authentication is a
    /// service-account credential read once per process from the configured
    /// file path and scoped to <c>analytics.readonly</c>; the Google library
    /// caches the minted access token until it is close to expiry, so a
    /// dashboard full of widgets still costs one token request per hour.
    ///
    /// Nothing in this class logs or returns credentials, key material, access
    /// tokens, request bodies, or GA4 error bodies — every failure leaves as a
    /// fixed, operator-safe sentence via <see cref="GaAnalyticsException"/>.
    /// </summary>
    public class GaAnalyticsService : IGaAnalyticsService
    {
        /// <summary>Read-only OAuth scope — this credential can never write to GA4.</summary>
        private const string ReadOnlyScope = "https://www.googleapis.com/auth/analytics.readonly";

        /// <summary>Named HttpClient registered in Program.cs.</summary>
        private const string HttpClientName = "AnalyticsData";

        /// <summary>
        /// Realtime request row limits — the same values <c>ga4_smoke.sh</c>
        /// probes with (country 10, device 5). The display caps below are
        /// applied on top, after rows are ranked by users descending in C#.
        /// </summary>
        private const int RealtimeCountryLimit = 10;

        private const int RealtimeDeviceLimit = 5;

        /// <summary>Display caps: the payload carries at most 10 countries and 3 devices.</summary>
        private const int RealtimeCountryCap = 10;

        private const int RealtimeDeviceCap = 3;

        /// <summary>GA4's realtime window is a trailing half hour — reported verbatim to the frontend.</summary>
        private const int RealtimeWindowMinutes = 30;

        /// <summary>
        /// The overview's KPI metrics, in display order. Requested together
        /// with no dimensions, GA4 answers them in a single row.
        /// </summary>
        private static readonly string[] OverviewMetrics =
        {
            "activeUsers", "totalUsers", "sessions", "screenPageViews",
            "engagementRate", "userEngagementDuration",
        };

        /// <summary>Daily chart: <c>metric</c> query value → (GA4 metric, display label).</summary>
        private static readonly Dictionary<string, (string Ga4Metric, string Label)> TimeseriesMetrics =
            new(StringComparer.Ordinal)
            {
                ["users"] = ("activeUsers", "Users"),
                ["sessions"] = ("sessions", "Sessions"),
                ["pageviews"] = ("screenPageViews", "Page Views"),
            };

        /// <summary>
        /// Breakdown: requested id → (GA4 dimensions, GA4 metrics). The metric
        /// set is scope-compatible with the dimension in each row, which is
        /// what GA4 requires (e.g. <c>eventCount</c> only rides with
        /// <c>eventName</c>).
        /// </summary>
        private static readonly Dictionary<string, (string[] Dimensions, string[] Metrics)> Breakdowns =
            new(StringComparer.Ordinal)
            {
                ["device"] = (new[] { "deviceCategory" }, new[] { "activeUsers", "sessions", "screenPageViews" }),
                ["source"] = (new[] { "sessionDefaultChannelGroup" }, new[] { "activeUsers", "sessions", "screenPageViews" }),
                ["country"] = (new[] { "country" }, new[] { "activeUsers", "sessions", "screenPageViews" }),
                ["city"] = (new[] { "city" }, new[] { "activeUsers", "sessions", "screenPageViews" }),
                ["page"] = (new[] { "pagePath", "pageTitle" }, new[] { "activeUsers", "screenPageViews", "userEngagementDuration" }),
                ["event"] = (new[] { "eventName" }, new[] { "activeUsers", "eventCount" }),
            };

        private readonly IHttpClientFactory _httpClientFactory;
        private readonly AnalyticsOptions _options;
        private readonly ILogger<GaAnalyticsService> _logger;

        // Process-lifetime credential: the JSON file is parsed once; the Google
        // library caches the access token it derives. The gate only prevents
        // two first requests from reading the file simultaneously.
        private readonly SemaphoreSlim _credentialGate = new(1, 1);
        private GoogleCredential? _credential;

        /// <summary>Request bodies are written with GA4's own conventions: camelCase keys, no nulls.</summary>
        private static readonly JsonSerializerOptions RequestJson = new()
        {
            DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull,
        };

        public GaAnalyticsService(
            IHttpClientFactory httpClientFactory,
            IOptions<AnalyticsOptions> options,
            ILogger<GaAnalyticsService> logger)
        {
            _httpClientFactory = httpClientFactory;
            _options = options.Value;
            _logger = logger;
        }

        /// <inheritdoc/>
        public bool IsConfigured =>
            _options.Enabled &&
            !string.IsNullOrWhiteSpace(_options.PropertyId) &&
            !string.IsNullOrWhiteSpace(_options.ServiceAccountFile) &&
            File.Exists(_options.ServiceAccountFile);

        // ------------------------------------------------------------ overview

        /// <inheritdoc/>
        public async Task<AnalyticsOverviewResponse> GetOverviewAsync(
            AnalyticsQuery query, CancellationToken cancellationToken)
        {
            var currentReport = await RunReportAsync(
                query.FromIso, query.ToIso,
                OverviewMetrics, dimensions: null,
                dimensionFilter: BuildDimensionFilter(query),
                orderBy: null, limit: null,
                endpoint: "runReport:overview",
                cancellationToken: cancellationToken);
            var currentRow = FirstRowMetrics(currentReport);

            // The comparison window is best-effort. If GA4 refuses it (or it
            // has no row), previous/delta stay null and the frontend shows
            // "—" instead of inventing a trend — but the current KPIs still
            // ship, so one failed call cannot blank the whole screen.
            Dictionary<string, double>? previousRow = null;
            try
            {
                var previousReport = await RunReportAsync(
                    query.PreviousFromIso, query.PreviousToIso,
                    OverviewMetrics, dimensions: null,
                    dimensionFilter: BuildDimensionFilter(query),
                    orderBy: null, limit: null,
                    endpoint: "runReport:overview:previous",
                    cancellationToken: cancellationToken);
                var previous = FirstRowMetrics(previousReport);
                previousRow = previous.Count > 0 ? previous : null;
            }
            catch (GaAnalyticsException ex)
            {
                _logger.LogWarning(
                    "GA4 {Endpoint} previous-period query failed with status {StatusCode}; previous/delta omitted",
                    ex.Endpoint, ex.StatusCode);
            }

            double Current(string metric) => currentRow.GetValueOrDefault(metric);
            double? Previous(string metric) =>
                previousRow is null ? null : previousRow.GetValueOrDefault(metric);

            // Avg. Engagement Time = userEngagementDuration / activeUsers, in
            // seconds; no active users means 0, never NaN/Infinity.
            var activeUsers = Current("activeUsers");
            var avgEngagementTime = activeUsers > 0
                ? Math.Round(Current("userEngagementDuration") / activeUsers, 1)
                : 0d;
            double? previousAvg = null;
            if (previousRow != null)
            {
                var previousUsers = previousRow.GetValueOrDefault("activeUsers");
                previousAvg = previousUsers > 0
                    ? Math.Round(previousRow.GetValueOrDefault("userEngagementDuration") / previousUsers, 1)
                    : 0d;
            }

            var kpis = new List<AnalyticsKpi>
            {
                Kpi("activeUsers", "Active Users", "number", Current("activeUsers"), Previous("activeUsers")),
                Kpi("totalUsers", "Users", "number", Current("totalUsers"), Previous("totalUsers")),
                Kpi("sessions", "Sessions", "number", Current("sessions"), Previous("sessions")),
                Kpi("screenPageViews", "Page Views", "number", Current("screenPageViews"), Previous("screenPageViews")),
                Kpi("engagementRate", "Engagement Rate", "percent", Current("engagementRate"), Previous("engagementRate")),
                Kpi("avgEngagementTime", "Avg. Engagement Time", "seconds", avgEngagementTime, previousAvg),
            };

            return new AnalyticsOverviewResponse
            {
                Success = true,
                Enabled = true,
                GeneratedAt = AnalyticsTimestamp.UtcNow(),
                Range = query.ToRange(),
                Kpis = kpis,
            };
        }

        /// <summary>Builds one KPI; <c>delta</c> stays null without a non-zero previous value.</summary>
        private static AnalyticsKpi Kpi(
            string key, string label, string format, double value, double? previous)
        {
            double? delta = null;
            if (previous is double p && p != 0)
                delta = Math.Round((value - p) / p, 6);

            return new AnalyticsKpi
            {
                Key = key,
                Label = label,
                Format = format,
                Value = value,
                Previous = previous,
                Delta = delta,
            };
        }

        // ---------------------------------------------------------- timeseries

        /// <inheritdoc/>
        public async Task<AnalyticsTimeseriesResponse> GetTimeseriesAsync(
            AnalyticsQuery query, string? metric, CancellationToken cancellationToken)
        {
            var requested = string.IsNullOrWhiteSpace(metric) ? "users" : metric.Trim();
            if (!TimeseriesMetrics.TryGetValue(requested, out var spec))
                throw new ArgumentException(
                    $"Unknown metric '{requested}'. Valid values: users, sessions, pageviews.");

            var report = await RunReportAsync(
                query.FromIso, query.ToIso,
                new[] { spec.Ga4Metric },
                dimensions: new[] { "date" },
                dimensionFilter: BuildDimensionFilter(query),
                // GA4's date dimension is YYYYMMDD, so ascending alphanumeric
                // order is exactly ascending chronological order.
                orderBy: OrderByDimensionAscending("date"),
                limit: null,
                endpoint: "runReport:timeseries",
                cancellationToken: cancellationToken);

            // GA4 omits quiet days entirely; the chart needs one point per
            // calendar day, so collect what arrived and fill the rest with 0.
            var byDate = new Dictionary<string, double>(StringComparer.Ordinal);
            if (report.Rows is { } rows)
            {
                foreach (var row in rows)
                {
                    var rawDate = row.DimensionValues is { Count: > 0 } ? row.DimensionValues[0].Value : null;
                    var date = ToIsoDate(rawDate);
                    if (date is null) continue;
                    byDate[date] = MetricValue(report, row, spec.Ga4Metric);
                }
            }

            var points = new List<AnalyticsPoint>();
            for (var day = query.From; day <= query.To; day = day.AddDays(1))
            {
                var date = day.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture);
                points.Add(new AnalyticsPoint { Date = date, Value = byDate.GetValueOrDefault(date) });
            }

            return new AnalyticsTimeseriesResponse
            {
                Success = true,
                Enabled = true,
                GeneratedAt = AnalyticsTimestamp.UtcNow(),
                Metric = requested,
                MetricLabel = spec.Label,
                Points = points,
            };
        }

        // ----------------------------------------------------------- breakdown

        /// <inheritdoc/>
        public async Task<AnalyticsBreakdownResponse> GetBreakdownAsync(
            AnalyticsQuery query, string? dimension, int limit, CancellationToken cancellationToken)
        {
            var requested = dimension?.Trim() ?? "";
            if (!Breakdowns.TryGetValue(requested, out var spec))
                throw new ArgumentException(
                    $"Unknown dimension '{requested}'. Valid values: device, source, country, city, page, event.");

            var report = await RunReportAsync(
                query.FromIso, query.ToIso,
                spec.Metrics, spec.Dimensions,
                dimensionFilter: BuildDimensionFilter(query),
                orderBy: OrderByMetricDescending("activeUsers"),
                limit: limit,
                endpoint: $"runReport:breakdown:{requested}",
                cancellationToken: cancellationToken);

            var rows = new List<AnalyticsBreakdownRow>();
            if (report.Rows is { } reportRows)
            {
                foreach (var reportRow in reportRows)
                {
                    var dimensionValues = reportRow.DimensionValues;
                    var key = dimensionValues is { Count: > 0 }
                        ? dimensionValues[0].Value ?? ""
                        : "";
                    // Pages are the one breakdown with a second dimension:
                    // display the page title, key by its path.
                    var label = requested == "page" && dimensionValues is { Count: > 1 }
                        ? dimensionValues[1].Value ?? key
                        : key;

                    var row = new AnalyticsBreakdownRow
                    {
                        Key = key,
                        Label = label,
                        Users = MetricValue(report, reportRow, "activeUsers"),
                    };

                    if (requested is "device" or "source" or "country" or "city")
                    {
                        row.Sessions = MetricValue(report, reportRow, "sessions");
                        row.Views = MetricValue(report, reportRow, "screenPageViews");
                    }
                    else if (requested == "page")
                    {
                        row.Views = MetricValue(report, reportRow, "screenPageViews");
                        row.EngagementSeconds = MetricValue(report, reportRow, "userEngagementDuration");
                    }
                    else // event
                    {
                        row.Count = MetricValue(report, reportRow, "eventCount");
                    }

                    rows.Add(row);
                }
            }

            var totalUsers = rows.Sum(row => row.Users);
            foreach (var row in rows)
                row.Share = totalUsers > 0 ? Math.Round(row.Users / totalUsers, 4) : null;

            return new AnalyticsBreakdownResponse
            {
                Success = true,
                Enabled = true,
                GeneratedAt = AnalyticsTimestamp.UtcNow(),
                Dimension = requested,
                Rows = rows,
            };
        }

        // ------------------------------------------------------------- realtime

        /// <inheritdoc/>
        public async Task<AnalyticsRealtimeResponse> GetRealtimeAsync(CancellationToken cancellationToken)
        {
            var propertyPath = $"/v1beta/properties/{Uri.EscapeDataString(_options.PropertyId)}";

            // The three request shapes below are exactly what
            // ga4_smoke.sh verifies end to end. Realtime has no page
            // dimension (GA4 rejects pagePath there), so there is no pages
            // list — and none is invented.

            // 1) Headline: one totals row (no dimensions) — the true count.
            //    Summing any breakdown rows below would double-count users
            //    active in more than one group.
            var totals = await PostAsync<GaReportResponse>(
                $"{propertyPath}:runRealtimeReport",
                new GaRealtimeRequest
                {
                    Metrics = new List<GaNamedMetric>
                    {
                        new() { Name = "activeUsers" },
                        new() { Name = "screenPageViews" },
                    },
                },
                "runRealtimeReport:totals",
                cancellationToken);
            var headline = FirstRowMetrics(totals);

            // 2) By country, requested with the display cap GA4-side.
            var countriesReport = await PostAsync<GaReportResponse>(
                $"{propertyPath}:runRealtimeReport",
                new GaRealtimeRequest
                {
                    Dimensions = new List<GaNamedDimension> { new() { Name = "country" } },
                    Metrics = new List<GaNamedMetric> { new() { Name = "activeUsers" } },
                    Limit = RealtimeCountryLimit,
                },
                "runRealtimeReport:countries",
                cancellationToken);

            // 3) By device category. A 400 here is a real bug (these shapes
            //    are verified), so it surfaces as an error instead of being
            //    retried away.
            var devicesReport = await PostAsync<GaReportResponse>(
                $"{propertyPath}:runRealtimeReport",
                new GaRealtimeRequest
                {
                    Dimensions = new List<GaNamedDimension> { new() { Name = "deviceCategory" } },
                    Metrics = new List<GaNamedMetric> { new() { Name = "activeUsers" } },
                    Limit = RealtimeDeviceLimit,
                },
                "runRealtimeReport:devices",
                cancellationToken);

            return new AnalyticsRealtimeResponse
            {
                Success = true,
                Enabled = true,
                GeneratedAt = AnalyticsTimestamp.UtcNow(),
                ActiveUsers = (int)headline.GetValueOrDefault("activeUsers"),
                ScreenPageViews = (int)headline.GetValueOrDefault("screenPageViews"),
                WindowMinutes = RealtimeWindowMinutes,
                Label = $"Users active in the last {RealtimeWindowMinutes} minutes",
                Countries = RankRealtime(countriesReport, RealtimeCountryCap),
                Devices = RankRealtime(devicesReport, RealtimeDeviceCap),
            };
        }

        /// <summary>
        /// One single-dimension realtime report → entries ranked by users
        /// descending, capped at <paramref name="cap"/>. A report with no
        /// rows (nothing tracked yet) becomes an empty list — data state,
        /// never an error and never <c>enabled: false</c>.
        /// </summary>
        private static List<AnalyticsRealtimeEntry> RankRealtime(GaReportResponse report, int cap)
        {
            var entries = new List<AnalyticsRealtimeEntry>();
            if (report.Rows is { } rows)
            {
                foreach (var row in rows)
                {
                    if (row.DimensionValues is not { Count: > 0 }) continue;
                    var value = row.DimensionValues[0].Value ?? "";
                    entries.Add(new AnalyticsRealtimeEntry
                    {
                        Key = value,
                        Label = value,
                        Users = (int)MetricValue(report, row, "activeUsers"),
                    });
                }
            }

            return entries
                .OrderByDescending(entry => entry.Users)
                .Take(cap)
                .ToList();
        }

        // ----------------------------------------------------------- GA4 calls

        /// <summary>
        /// One <c>runReport</c> call: date range, metrics, optional
        /// dimensions/filter/order/limit.
        /// </summary>
        private async Task<GaReportResponse> RunReportAsync(
            string startDate,
            string endDate,
            IReadOnlyList<string> metrics,
            IReadOnlyList<string>? dimensions,
            GaFilterExpression? dimensionFilter,
            GaOrderBy? orderBy,
            int? limit,
            string endpoint,
            CancellationToken cancellationToken)
        {
            var body = new GaRunReportRequest
            {
                DateRanges = new List<GaDateRange>
                {
                    new() { StartDate = startDate, EndDate = endDate },
                },
                Metrics = metrics.Select(name => new GaNamedMetric { Name = name }).ToList(),
            };
            if (dimensions is { Count: > 0 })
                body.Dimensions = dimensions.Select(name => new GaNamedDimension { Name = name }).ToList();
            if (dimensionFilter != null)
                body.DimensionFilter = dimensionFilter;
            if (orderBy != null)
                body.OrderBys = new List<GaOrderBy> { orderBy };
            if (limit.HasValue)
                body.Limit = limit.Value;

            var path = $"/v1beta/properties/{Uri.EscapeDataString(_options.PropertyId)}:runReport";
            return await PostAsync<GaReportResponse>(path, body, endpoint, cancellationToken);
        }

        /// <summary>
        /// POSTs one JSON body to a GA4 endpoint and deserializes the reply.
        ///
        /// Every failure becomes a <see cref="GaAnalyticsException"/> with a
        /// fixed safe message: the response body is inspected only to tell a
        /// permission problem apart from other 403s, and is never logged or
        /// echoed. The access token is attached to the outgoing request and
        /// appears nowhere else — not in a log, not in an exception.
        /// </summary>
        private async Task<TResponse> PostAsync<TResponse>(
            string path, object body, string endpoint, CancellationToken cancellationToken)
            where TResponse : class
        {
            var stopwatch = Stopwatch.StartNew();

            string token;
            try
            {
                token = await GetAccessTokenAsync(cancellationToken);
            }
            catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
            {
                throw;
            }
            catch (Exception ex)
            {
                stopwatch.Stop();
                _logger.LogWarning(
                    "GA4 {Endpoint} authentication failed after {ElapsedMs} ms: {ErrorType}",
                    endpoint, stopwatch.ElapsedMilliseconds, ex.GetType().Name);
                throw new GaAnalyticsException(
                    "Google Analytics authentication failed. Check the Analytics service account configuration.",
                    endpoint, null, ex);
            }

            try
            {
                var client = _httpClientFactory.CreateClient(HttpClientName);
                using var request = new HttpRequestMessage(HttpMethod.Post, path);
                request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);
                request.Content = new StringContent(
                    JsonSerializer.Serialize(body, body.GetType(), RequestJson),
                    Encoding.UTF8, "application/json");

                using var response = await client.SendAsync(request, cancellationToken);
                var payload = await response.Content.ReadAsStringAsync(cancellationToken);
                stopwatch.Stop();

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogWarning(
                        "GA4 {Endpoint} returned {StatusCode} after {ElapsedMs} ms",
                        endpoint, (int)response.StatusCode, stopwatch.ElapsedMilliseconds);
                    throw new GaAnalyticsException(
                        DescribeFailure(response.StatusCode, payload),
                        endpoint, (int)response.StatusCode);
                }

                var parsed = JsonSerializer.Deserialize<TResponse>(payload);
                if (parsed is null)
                {
                    _logger.LogWarning(
                        "GA4 {Endpoint} returned an empty body (status {StatusCode}) after {ElapsedMs} ms",
                        endpoint, (int)response.StatusCode, stopwatch.ElapsedMilliseconds);
                    throw new GaAnalyticsException(
                        "Google Analytics returned an empty response.", endpoint, (int)response.StatusCode);
                }

                return parsed;
            }
            catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
            {
                throw; // the caller disconnected — not an analytics failure
            }
            catch (GaAnalyticsException)
            {
                throw; // already logged and classified above
            }
            catch (JsonException ex)
            {
                _logger.LogWarning(
                    "GA4 {Endpoint} returned malformed JSON after {ElapsedMs} ms: {ErrorType}",
                    endpoint, stopwatch.ElapsedMilliseconds, ex.GetType().Name);
                throw new GaAnalyticsException(
                    "Google Analytics returned an unexpected response.", endpoint, null, ex);
            }
            catch (HttpRequestException ex)
            {
                _logger.LogWarning(
                    "GA4 {Endpoint} transport failure after {ElapsedMs} ms: {ErrorType}",
                    endpoint, stopwatch.ElapsedMilliseconds, ex.GetType().Name);
                throw new GaAnalyticsException(
                    "Could not reach Google Analytics.", endpoint, null, ex);
            }
            catch (TaskCanceledException ex)
            {
                // HttpClient's own timeout — the caller's token was not cancelled
                // (that case rethrows above).
                _logger.LogWarning(
                    "GA4 {Endpoint} timed out after {ElapsedMs} ms", endpoint, stopwatch.ElapsedMilliseconds);
                throw new GaAnalyticsException(
                    "Google Analytics timed out. Try again shortly.", endpoint, null, ex);
            }
        }

        /// <summary>
        /// Loads the service-account credential once per process from the
        /// configured path. The JSON contents stay inside the Google library:
        /// no log line here contains the path, the file, the credential, or
        /// anything derived from them.
        /// </summary>
        private async Task<GoogleCredential> GetCredentialAsync(CancellationToken cancellationToken)
        {
            if (_credential != null)
                return _credential;

            await _credentialGate.WaitAsync(cancellationToken);
            try
            {
                if (_credential != null)
                    return _credential;

                _credential = GoogleCredential
                    .FromFile(_options.ServiceAccountFile)
                    .CreateScoped(ReadOnlyScope);
                return _credential;
            }
            finally
            {
                _credentialGate.Release();
            }
        }

        /// <summary>
        /// Mints (or reuses the cached) access token for the read-only scope.
        /// GoogleCredential implements ITokenAccess explicitly, so the call
        /// goes through the interface; the token itself is handed straight to
        /// the request header and never stored, logged, or returned.
        /// </summary>
        private async Task<string> GetAccessTokenAsync(CancellationToken cancellationToken)
        {
            var credential = await GetCredentialAsync(cancellationToken);
            var tokenAccess = (ITokenAccess)credential;
            return await tokenAccess.GetAccessTokenForRequestAsync(null, cancellationToken);
        }

        /// <summary>
        /// Turns a GA4 error status into one short operator-safe sentence —
        /// in particular, a 403 whose body mentions permissions tells the
        /// operator to grant property access. The body itself never reaches
        /// the log or the browser.
        /// </summary>
        private static string DescribeFailure(HttpStatusCode statusCode, string payload)
        {
            var head = payload.Length > 2048 ? payload[..2048] : payload;
            var mentionsPermission =
                head.Contains("PERMISSION_DENIED", StringComparison.OrdinalIgnoreCase) ||
                head.Contains("permission", StringComparison.OrdinalIgnoreCase);

            switch ((int)statusCode)
            {
                case 400:
                    return "Google Analytics rejected the request. Check the property id and filters.";
                case 401:
                    return "Google Analytics authentication failed. Check the service account configuration.";
                case 403 when mentionsPermission:
                    return "Access denied. Grant this service account Google Analytics Viewer access to the GA4 property.";
                case 403:
                    return "Google Analytics denied access to this property.";
                case 404:
                    return "The Google Analytics property was not found. Check the Analytics property id.";
                case 429:
                    return "Google Analytics rate limit exceeded. Try again in a moment.";
                default:
                    return (int)statusCode >= 500
                        ? "Google Analytics is temporarily unavailable."
                        : "The Google Analytics request failed.";
            }
        }

        // ------------------------------------------------------------- shaping

        /// <summary>
        /// Builds the <c>dimensionFilter</c> for the filters the caller
        /// actually passed, in the exact shape <c>ga4_smoke.sh</c> verifies:
        /// a single filter goes over as the bare <c>{"filter": …}</c>
        /// expression, and only when two or more filters are passed are they
        /// wrapped in an <c>andGroup</c>. Exact matches for the
        /// category-style dimensions, a substring match for page paths. An
        /// absent param never becomes a filter, and with none passed the
        /// whole block is omitted.
        /// </summary>
        private static GaFilterExpression? BuildDimensionFilter(AnalyticsQuery query)
        {
            var expressions = new List<GaFilterExpression>();

            void Add(string? value, string dimensionName, string matchType)
            {
                if (string.IsNullOrWhiteSpace(value)) return;
                expressions.Add(new GaFilterExpression
                {
                    Filter = new GaFilter
                    {
                        FieldName = dimensionName,
                        StringFilter = new GaStringFilter
                        {
                            MatchType = matchType,
                            Value = value.Trim(),
                        },
                    },
                });
            }

            Add(query.Device, "deviceCategory", "EXACT");
            Add(query.Country, "country", "EXACT");
            Add(query.Source, "sessionDefaultChannelGroup", "EXACT");
            Add(query.Page, "pagePath", "CONTAINS");

            return expressions.Count switch
            {
                0 => null,
                // One filter → the bare expression, exactly as probed live.
                1 => expressions[0],
                _ => new GaFilterExpression { AndGroup = new GaAndGroup { Expressions = expressions } },
            };
        }

        /// <summary>
        /// Ascending order by a dimension — how the daily <c>date</c> axis is
        /// sorted. The wire shape is exactly what <c>ga4_smoke.sh</c> verifies:
        /// <c>{"dimension":{"dimensionName":"date"},"desc":false}</c>. GA4's
        /// date dimension is YYYYMMDD, so ascending alphanumeric order is
        /// exactly ascending chronological order.
        /// </summary>
        private static GaOrderBy OrderByDimensionAscending(string dimensionName) => new()
        {
            Dimension = new GaOrderByDimension
            {
                DimensionName = dimensionName,
            },
        };

        /// <summary>Descending order by a metric — how breakdown rows are ranked.</summary>
        private static GaOrderBy OrderByMetricDescending(string metricName) => new()
        {
            Metric = new GaOrderByMetric { MetricName = metricName },
            Desc = true,
        };

        /// <summary>Metric name → value of the report's first row; empty when GA4 returned no rows.</summary>
        private static Dictionary<string, double> FirstRowMetrics(GaReportResponse report)
        {
            var result = new Dictionary<string, double>(StringComparer.Ordinal);
            if (report.Rows is not { Count: > 0 } || report.MetricHeaders is null)
                return result;

            var row = report.Rows[0];
            if (row.MetricValues is null)
                return result;

            for (var i = 0; i < report.MetricHeaders.Count && i < row.MetricValues.Count; i++)
            {
                if (ParseDouble(row.MetricValues[i].Value, out var value))
                    result[report.MetricHeaders[i].Name ?? ""] = value;
            }

            return result;
        }

        /// <summary>One named metric of one row; missing or unparsable reads as 0.</summary>
        private static double MetricValue(GaReportResponse report, GaReportRow row, string metricName)
        {
            if (report.MetricHeaders is null || row.MetricValues is null)
                return 0;

            for (var i = 0; i < report.MetricHeaders.Count && i < row.MetricValues.Count; i++)
            {
                if (string.Equals(report.MetricHeaders[i].Name, metricName, StringComparison.Ordinal) &&
                    ParseDouble(row.MetricValues[i].Value, out var value))
                {
                    return value;
                }
            }

            return 0;
        }

        private static bool ParseDouble(string? raw, out double value) =>
            double.TryParse(raw, NumberStyles.Float, CultureInfo.InvariantCulture, out value);

        /// <summary>GA4's <c>date</c> dimension (<c>YYYYMMDD</c>) → <c>YYYY-MM-DD</c>; null when malformed.</summary>
        private static string? ToIsoDate(string? value)
        {
            if (value is not { Length: 8 } || !value.All(char.IsAsciiDigit))
                return null;
            return $"{value[..4]}-{value[4..6]}-{value[6..]}";
        }

        // -------------------------------------------------------- GA4 wire DTO
        //
        // GA4's own camelCase request/response shape. These classes only ever
        // travel between this service and Google: responses are read here,
        // requests are written here, and neither is exposed to controllers or
        // the frontend. [JsonPropertyName] on every property keeps this
        // correct regardless of the host app's serializer naming policy.

        private sealed class GaRunReportRequest
        {
            [JsonPropertyName("dateRanges")]
            public List<GaDateRange>? DateRanges { get; set; }

            [JsonPropertyName("dimensions")]
            public List<GaNamedDimension>? Dimensions { get; set; }

            [JsonPropertyName("metrics")]
            public List<GaNamedMetric>? Metrics { get; set; }

            [JsonPropertyName("dimensionFilter")]
            public GaFilterExpression? DimensionFilter { get; set; }

            [JsonPropertyName("orderBys")]
            public List<GaOrderBy>? OrderBys { get; set; }

            [JsonPropertyName("limit")]
            public int? Limit { get; set; }
        }

        /// <summary>Realtime requests carry no date range — the window is always the trailing 30 minutes.</summary>
        private sealed class GaRealtimeRequest
        {
            [JsonPropertyName("dimensions")]
            public List<GaNamedDimension>? Dimensions { get; set; }

            [JsonPropertyName("metrics")]
            public List<GaNamedMetric>? Metrics { get; set; }

            [JsonPropertyName("limit")]
            public int? Limit { get; set; }
        }

        private sealed class GaDateRange
        {
            [JsonPropertyName("startDate")]
            public string StartDate { get; set; } = "";

            [JsonPropertyName("endDate")]
            public string EndDate { get; set; } = "";
        }

        private sealed class GaNamedDimension
        {
            [JsonPropertyName("name")]
            public string Name { get; set; } = "";
        }

        private sealed class GaNamedMetric
        {
            [JsonPropertyName("name")]
            public string Name { get; set; } = "";
        }

        /// <summary>
        /// GA4's FilterExpression — one bare filter for the single-filter
        /// case (exactly what the smoke script sends), or an andGroup of
        /// expressions when the caller passed several filters.
        /// </summary>
        private sealed class GaFilterExpression
        {
            [JsonPropertyName("filter")]
            public GaFilter? Filter { get; set; }

            [JsonPropertyName("andGroup")]
            public GaAndGroup? AndGroup { get; set; }
        }

        private sealed class GaAndGroup
        {
            [JsonPropertyName("expressions")]
            public List<GaFilterExpression>? Expressions { get; set; }
        }

        private sealed class GaFilter
        {
            [JsonPropertyName("fieldName")]
            public string FieldName { get; set; } = "";

            [JsonPropertyName("stringFilter")]
            public GaStringFilter? StringFilter { get; set; }
        }

        private sealed class GaStringFilter
        {
            /// <summary>EXACT for category-style dimensions, CONTAINS for page paths.</summary>
            [JsonPropertyName("matchType")]
            public string MatchType { get; set; } = "EXACT";

            [JsonPropertyName("value")]
            public string Value { get; set; } = "";
        }

        private sealed class GaOrderBy
        {
            [JsonPropertyName("dimension")]
            public GaOrderByDimension? Dimension { get; set; }

            [JsonPropertyName("metric")]
            public GaOrderByMetric? Metric { get; set; }

            [JsonPropertyName("desc")]
            public bool Desc { get; set; }
        }

        private sealed class GaOrderByDimension
        {
            /// <summary>GA4 wants dimensionName here — never "name".</summary>
            [JsonPropertyName("dimensionName")]
            public string DimensionName { get; set; } = "";
        }

        private sealed class GaOrderByMetric
        {
            [JsonPropertyName("metricName")]
            public string MetricName { get; set; } = "";
        }

        /// <summary>The subset of <c>runReport</c>/<c>runRealtimeReport</c> responses this service reads.</summary>
        private sealed class GaReportResponse
        {
            [JsonPropertyName("rows")]
            public List<GaReportRow>? Rows { get; set; }

            [JsonPropertyName("metricHeaders")]
            public List<GaMetricHeader>? MetricHeaders { get; set; }
        }

        private sealed class GaReportRow
        {
            [JsonPropertyName("dimensionValues")]
            public List<GaTypedValue>? DimensionValues { get; set; }

            [JsonPropertyName("metricValues")]
            public List<GaTypedValue>? MetricValues { get; set; }
        }

        private sealed class GaTypedValue
        {
            [JsonPropertyName("value")]
            public string? Value { get; set; }
        }

        private sealed class GaMetricHeader
        {
            [JsonPropertyName("name")]
            public string? Name { get; set; }
        }
    }
}
