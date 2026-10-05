using System.Text.Json.Serialization;

namespace JIITPlacement.Models
{
    /// <summary>
    /// The three long-running services the admin can control. The set is
    /// closed on purpose: an admin action may only target one of these, never
    /// an arbitrary name that reaches the database or a process.
    /// </summary>
    public static class Workers
    {
        public const string Imap = "imap";
        public const string Superset = "superset";
        public const string Matching = "matching";

        public static readonly IReadOnlyList<string> All = new[] { Imap, Superset, Matching };

        public static bool IsKnown(string? worker) =>
            worker is Imap or Superset or Matching;
    }

    /// <summary>
    /// Observed worker states. These are recorded verbatim in
    /// <c>admin_workers.state</c> (guarded by a CHECK constraint).
    ///
    /// <c>RUNNING</c> means the process actually reported a live cycle - it is
    /// never set because a worker "should" be running. <c>FAILED</c> /
    /// <c>DEGRADED</c> therefore stay visible even while Automatic is ON.
    /// </summary>
    public static class WorkerStates
    {
        public const string Stopped = "STOPPED";
        public const string Starting = "STARTING";
        public const string Reconciling = "RECONCILING";
        public const string Running = "RUNNING";
        public const string Stopping = "STOPPING";
        public const string Failed = "FAILED";
        public const string Degraded = "DEGRADED";

        public static readonly IReadOnlyList<string> All = new[]
        {
            Stopped, Starting, Reconciling, Running, Stopping, Failed, Degraded
        };

        /// <summary>A worker in one of these states is currently broken.</summary>
        public static bool IsFaulted(string? state) =>
            state is Failed or Degraded;

        /// <summary>The worker claims to be doing work right now.</summary>
        public static bool IsLive(string? state) =>
            state is Running or Reconciling;
    }

    /// <summary>
    /// Why a run happened. Persisted on <c>admin_script_runs.run_trigger</c>.
    /// </summary>
    public static class WorkerTriggers
    {
        public const string Startup = "STARTUP";
        public const string Scheduled = "SCHEDULED";
        public const string Manual = "MANUAL";
        public const string Recovery = "RECOVERY";
        public const string Dependency = "DEPENDENCY";

        public static readonly IReadOnlyList<string> All = new[]
        {
            Startup, Scheduled, Manual, Recovery, Dependency
        };
    }

    /// <summary>
    /// Live status of one worker, assembled from <c>admin_workers</c> (durable
    /// state written by the owning process) plus the supervisor's view of
    /// whether it still owns a live worker in *this* process.
    /// </summary>
    public class WorkerStatus
    {
        [JsonPropertyName("worker")]
        public string Worker { get; set; } = "";

        /// <summary>Display name, e.g. "IMAP WATCHER".</summary>
        [JsonPropertyName("name")]
        public string Name { get; set; } = "";

        /// <summary>One-line role, e.g. "Watching placement mailbox".</summary>
        [JsonPropertyName("description")]
        public string Description { get; set; } = "";

        /// <summary>Automatic ON/OFF — the configured intent, not health.</summary>
        [JsonPropertyName("automatic")]
        public bool Automatic { get; set; }

        /// <summary>Observed state (STOPPED … DEGRADED).</summary>
        [JsonPropertyName("state")]
        public string State { get; set; } = WorkerStates.Stopped;

        [JsonPropertyName("stateSince")]
        public DateTimeOffset? StateSince { get; set; }

        /// <summary>Written only by the process that owns the worker.</summary>
        [JsonPropertyName("heartbeatAt")]
        public DateTimeOffset? HeartbeatAt { get; set; }

        [JsonPropertyName("heartbeatAgeSeconds")]
        public long? HeartbeatAgeSeconds { get; set; }

        [JsonPropertyName("lastSuccessAt")]
        public DateTimeOffset? LastSuccessAt { get; set; }

        [JsonPropertyName("lastError")]
        public string? LastError { get; set; }

        [JsonPropertyName("restartCount")]
        public int RestartCount { get; set; }

        /// <summary>
        /// True when this API process currently owns a live worker. A row that
        /// says RUNNING while no owner exists is reported as stale, never as
        /// healthy.
        /// </summary>
        [JsonPropertyName("owned")]
        public bool Owned { get; set; }

        /// <summary>Real health verdict, derived from state + heartbeat + ownership.</summary>
        [JsonPropertyName("healthy")]
        public bool Healthy { get; set; }

        [JsonPropertyName("healthReason")]
        public string? HealthReason { get; set; }

        /// <summary>Observation counters the worker itself published.</summary>
        [JsonPropertyName("metrics")]
        public Dictionary<string, object?> Metrics { get; set; } = new();

        /// <summary>What the worker is doing right now, if it reported one.</summary>
        [JsonPropertyName("currentActivity")]
        public string? CurrentActivity { get; set; }

        /// <summary>Cursors the log stream resumes from.</summary>
        [JsonPropertyName("logCursor")]
        public long LogCursor { get; set; }

        [JsonPropertyName("updatedAt")]
        public DateTimeOffset? UpdatedAt { get; set; }
    }

    /// <summary>One durable log line from <c>admin_worker_logs</c>.</summary>
    public class WorkerLogLine
    {
        [JsonPropertyName("id")]
        public long Id { get; set; }

        [JsonPropertyName("worker")]
        public string Worker { get; set; } = "";

        [JsonPropertyName("runId")]
        public string? RunId { get; set; }

        [JsonPropertyName("ts")]
        public DateTimeOffset Ts { get; set; }

        /// <summary>DEBUG | INFO | WARN | ERROR.</summary>
        [JsonPropertyName("severity")]
        public string Severity { get; set; } = "INFO";

        /// <summary>Machine-readable event name (started, cycle, error, …).</summary>
        [JsonPropertyName("event")]
        public string Event { get; set; } = "log";

        [JsonPropertyName("message")]
        public string Message { get; set; } = "";
    }

    /// <summary>A page of log lines plus the cursor to continue from.</summary>
    public class WorkerLogPage
    {
        [JsonPropertyName("items")]
        public List<WorkerLogLine> Items { get; set; } = new();

        [JsonPropertyName("count")]
        public int Count { get; set; }

        /// <summary>Feed this as Last-Event-ID to resume without duplication.</summary>
        [JsonPropertyName("cursor")]
        public long Cursor { get; set; }
    }

    /// <summary>One entry of the execution history.</summary>
    public class WorkerRun
    {
        [JsonPropertyName("id")]
        public string Id { get; set; } = "";

        [JsonPropertyName("worker")]
        public string Worker { get; set; } = "";

        [JsonPropertyName("status")]
        public string Status { get; set; } = "";

        [JsonPropertyName("trigger")]
        public string? Trigger { get; set; }

        [JsonPropertyName("message")]
        public string? Message { get; set; }

        [JsonPropertyName("error")]
        public string? Error { get; set; }

        [JsonPropertyName("startedAt")]
        public DateTimeOffset? StartedAt { get; set; }

        [JsonPropertyName("finishedAt")]
        public DateTimeOffset? FinishedAt { get; set; }

        [JsonPropertyName("durationMs")]
        public long? DurationMs { get; set; }

        [JsonPropertyName("counters")]
        public Dictionary<string, object?>? Counters { get; set; }

        [JsonPropertyName("recordsProcessed")]
        public long? RecordsProcessed { get; set; }
    }

    /// <summary>Roster response for GET /api/admin/workers.</summary>
    public class WorkersOverview
    {
        [JsonPropertyName("items")]
        public List<WorkerStatus> Items { get; set; } = new();

        /// <summary>
        /// "ALL SYSTEMS OPERATIONAL" when everything is healthy, otherwise a
        /// real description of how many services need attention.
        /// </summary>
        [JsonPropertyName("health")]
        public string Health { get; set; } = "";

        /// <summary>True only when every worker is healthy.</summary>
        [JsonPropertyName("allOperational")]
        public bool AllOperational { get; set; }

        [JsonPropertyName("attnCount")]
        public int AttnCount { get; set; }
    }
}
