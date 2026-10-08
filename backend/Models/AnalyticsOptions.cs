namespace JIITPlacement.Models
{
    /// <summary>
    /// Configuration for the read-only Google Analytics 4 integration behind
    /// the Admin → Analytics dashboard.
    ///
    /// Paths and ids only: the service account JSON lives on the server and is
    /// referenced through <see cref="ServiceAccountFile"/> — the key itself is
    /// never part of any config file in this repository, and never enters a
    /// log line or an API response.
    /// </summary>
    public class AnalyticsOptions
    {
        public const string SectionName = "Analytics";

        /// <summary>
        /// Master switch. Off (the default) keeps every endpoint in the
        /// "not connected" answer the dashboard renders its setup state from.
        /// </summary>
        public bool Enabled { get; set; }

        /// <summary>GA4 property id, digits only (e.g. 557873948). Not a secret.</summary>
        public string PropertyId { get; set; } = "";

        /// <summary>
        /// Path to the service account JSON on disk — the path string only,
        /// never the JSON contents.
        /// </summary>
        public string ServiceAccountFile { get; set; } = "";

        /// <summary>
        /// In-memory cache window for overview/timeseries/breakdown answers.
        /// Realtime is pinned separately so a dashboard full of widgets cannot
        /// turn into a stream of GA4 calls.
        /// </summary>
        public int CacheSeconds { get; set; } = 60;
    }
}
