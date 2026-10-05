using System.Collections.Concurrent;
using System.Text.Json;
using System.Threading.Channels;
using JIITPlacement.Models;
using JIITPlacement.Models.App_Code;

namespace JIITPlacement.Services
{
    /// <summary>
    /// Durable state for the three background workers: desired state, observed
    /// state, heartbeat, counters, and the append-only log stream.
    /// The database is the single source of truth — nothing here treats an
    /// in-memory flag as proof that a worker is alive. Writes go through the
    /// existing <c>fn_api_worker_*</c> functions; each returns a JSON envelope
    /// whose <c>status</c> is checked, because <see cref="DataEntity"/> swallows
    /// database errors and hands back an empty table.
    ///
    /// Published lines also fan out to in-memory subscribers so Server-Sent
    /// Events can push instead of poll. Subscribers always read the database
    /// catch-up window first and then skip anything they have already seen, so
    /// a reconnect neither duplicates nor drops a line.
    /// </summary>
    public interface IWorkerStore
    {
        /// <summary>
        /// GUID of this API process, stamped onto every state transition so a
        /// row written by an incarnation that has since died is recognisable
        /// as stale instead of trusted as current.
        /// </summary>
        string HostId { get; }

        /// <summary>One worker's durable status, or null when unknown.</summary>
        Task<WorkerStatus?> GetStatusAsync(string worker, CancellationToken ct = default);

        /// <summary>Automatic ON/OFF (desired state only — never starts anything).</summary>
        Task SetDesiredAsync(string worker, bool automatic, CancellationToken ct = default);

        /// <summary>Record an observed state transition.</summary>
        Task SetStateAsync(string worker, string state, string? error,
            bool recoveryAttempt = false, CancellationToken ct = default);

        /// <summary>Refresh liveness proof; optional observation counters.</summary>
        Task HeartbeatAsync(string worker, object? metrics = null, CancellationToken ct = default);

        /// <summary>Mark a run/cycle as fully successful (also counts as a heartbeat).</summary>
        Task SuccessAsync(string worker, object? metrics = null, CancellationToken ct = default);

        /// <summary>
        /// Append one real log line; returns its stream id.
        /// <paramref name="ts"/> is the event's own time when known — a line
        /// read off a worker's stdout may be queued briefly before it lands.
        /// </summary>
        Task<long> AppendAsync(string worker, string severity, string evt, string message,
            string? runId = null, DateTimeOffset? ts = null, CancellationToken ct = default);

        /// <summary>Read lines after a cursor (0 = the most recent window).</summary>
        Task<WorkerLogPage> GetLogsAsync(string worker, long afterId, int limit,
            CancellationToken ct = default);

        /// <summary>Newest id currently in the stream (SSE start cursor).</summary>
        Task<long> GetCursorAsync(string worker, CancellationToken ct = default);

        /// <summary>
        /// Live fan-out for one viewer. Channels are single-consumer, so each
        /// subscriber gets its OWN channel — otherwise two open admin tabs
        /// would split the stream between them instead of both seeing it.
        /// Read the database catch-up window first, then this.
        /// </summary>
        WorkerLogSubscription Subscribe(string worker);
    }

    /// <summary>One viewer's private copy of the live log stream.</summary>
    public sealed class WorkerLogSubscription : IDisposable
    {
        private readonly Action _onDispose;

        public ChannelReader<WorkerLogLine> Reader { get; }

        internal WorkerLogSubscription(ChannelReader<WorkerLogLine> reader, Action onDispose)
        {
            Reader = reader;
            _onDispose = onDispose;
        }

        public void Dispose() => _onDispose();
    }

    public class WorkerStore : IWorkerStore
    {
        private readonly IServiceScopeFactory _scopeFactory;
        private readonly ILogger<WorkerStore> _logger;

        /// <summary>Live per-worker channels; bounded so a stuck reader cannot leak.</summary>
        private const int ChannelCapacity = 2000;

        public string HostId { get; } = Guid.NewGuid().ToString("N");

        public WorkerStore(IServiceScopeFactory scopeFactory, ILogger<WorkerStore> logger)
        {
            _scopeFactory = scopeFactory;
            _logger = logger;
        }

        // ------------------------------------------------------------ writes

        public async Task SetDesiredAsync(string worker, bool automatic, CancellationToken ct = default)
        {
            await ExecAsync("fn_api_worker_set_desired_v1", ct,
                ("worker", worker),
                ("desired", automatic ? "running" : "stopped"));
        }

        public async Task SetStateAsync(string worker, string state, string? error,
            bool recoveryAttempt = false, CancellationToken ct = default)
        {
            await ExecAsync("fn_api_worker_set_state_v1", ct,
                ("worker", worker),
                ("state", state),
                ("error", (object?)error ?? DBNull.Value),
                ("restart", recoveryAttempt),
                ("host_id", HostId));
        }

        public Task HeartbeatAsync(string worker, object? metrics = null, CancellationToken ct = default)
            => ExecAsync("fn_api_worker_heartbeat_v1", ct,
                ("worker", worker),
                ("metrics", MetricsJson(metrics)));

        public Task SuccessAsync(string worker, object? metrics = null, CancellationToken ct = default)
            => ExecAsync("fn_api_worker_success_v1", ct,
                ("worker", worker),
                ("metrics", MetricsJson(metrics)));

        public async Task<long> AppendAsync(string worker, string severity, string evt,
            string message, string? runId = null, DateTimeOffset? ts = null,
            CancellationToken ct = default)
        {
            var dt = await Task.Run(() =>
            {
                using var scope = _scopeFactory.CreateScope();
                var dataEntity = scope.ServiceProvider.GetRequiredService<DataEntity>();
                return dataEntity.ExecuteDataTableFNParam("fn_api_worker_log_v1",
                    ("worker", worker),
                    ("run_id", (object?)runId ?? DBNull.Value),
                    ("severity", severity),
                    ("event", evt),
                    ("message", message),
                    ("ts", (object?)ts ?? DBNull.Value));
            }, ct);

            long id = ReadId(dt, out var failure);
            if (id <= 0)
            {
                // Never pretend the line was stored: report it and keep going so
                // one bad write cannot kill the worker that produced it.
                _logger.LogWarning(
                    "Could not persist worker log ({Worker}/{Event}): {Reason}",
                    worker, evt, failure ?? "no rows returned");
                return 0;
            }

            Publish(worker, new WorkerLogLine
            {
                Id = id,
                Worker = worker,
                RunId = runId,
                Ts = ts ?? DateTimeOffset.UtcNow,
                Severity = NormalizeSeverity(severity),
                Event = string.IsNullOrWhiteSpace(evt) ? "log" : evt,
                Message = message
            });
            return id;
        }

        // ------------------------------------------------------------ reads

        public async Task<WorkerStatus?> GetStatusAsync(string worker, CancellationToken ct = default)
        {
            if (!Workers.IsKnown(worker)) return null;

            var dt = await Task.Run(() =>
            {
                using var scope = _scopeFactory.CreateScope();
                var dataEntity = scope.ServiceProvider.GetRequiredService<DataEntity>();
                return dataEntity.ExecuteDataTableFNParam("fn_api_workers_v1", ("worker", worker));
            }, ct);

            if (dt.Rows.Count == 0) return null;

            var root = Common.ParseJson(dt.Rows[0][0].ToString() ?? "");
            if (root.ValueKind != JsonValueKind.Object ||
                !root.TryGetProperty("Items", out var items) ||
                items.ValueKind != JsonValueKind.Array || items.GetArrayLength() == 0)
                return null;

            return ParseStatus(items[0], DateTimeOffset.UtcNow);
        }

        public async Task<WorkerLogPage> GetLogsAsync(string worker, long afterId, int limit,
            CancellationToken ct = default)
        {
            var page = new WorkerLogPage { Cursor = afterId };
            if (!Workers.IsKnown(worker)) return page;

            var dt = await Task.Run(() =>
            {
                using var scope = _scopeFactory.CreateScope();
                var dataEntity = scope.ServiceProvider.GetRequiredService<DataEntity>();
                return dataEntity.ExecuteDataTableFNParam("fn_api_worker_logs_since_v1",
                    ("worker", worker),
                    ("after_id", afterId),
                    ("limit", limit));
            }, ct);

            if (dt.Rows.Count == 0) return page;

            var root = Common.ParseJson(dt.Rows[0][0].ToString() ?? "");
            if (root.ValueKind != JsonValueKind.Object) return page;

            if (root.TryGetProperty("Cursor", out var cursor) && cursor.ValueKind == JsonValueKind.Number)
                page.Cursor = cursor.GetInt64();

            if (root.TryGetProperty("Items", out var items) && items.ValueKind == JsonValueKind.Array)
            {
                foreach (var item in items.EnumerateArray())
                    page.Items.Add(ParseLogLine(item));
            }

            page.Count = page.Items.Count;
            return page;
        }

        public async Task<long> GetCursorAsync(string worker, CancellationToken ct = default)
        {
            var page = await GetLogsAsync(worker, 0, 1, ct);
            return page.Count > 0 ? page.Items[^1].Id : page.Cursor;
        }

        public WorkerLogSubscription Subscribe(string worker)
        {
            var channel = Channel.CreateBounded<WorkerLogLine>(
                new BoundedChannelOptions(ChannelCapacity)
                {
                    SingleReader = true,
                    SingleWriter = false,
                    FullMode = BoundedChannelFullMode.DropOldest
                });

            lock (_subscribers)
            {
                if (!_subs.TryGetValue(worker, out var list))
                {
                    list = new List<Channel<WorkerLogLine>>();
                    _subs[worker] = list;
                }
                list.Add(channel);
            }

            return new WorkerLogSubscription(channel.Reader, () =>
            {
                lock (_subscribers)
                {
                    if (_subs.TryGetValue(worker, out var open)) open.Remove(channel);
                }
                channel.Writer.TryComplete();
            });
        }

        // ----------------------------------------------------------- helpers

        /// <summary>Subscriber registry; every subscriber sees every line.</summary>
        private readonly object _subscribers = new();
        private readonly Dictionary<string, List<Channel<WorkerLogLine>>> _subs = new();

        private void Publish(string worker, WorkerLogLine line)
        {
            lock (_subscribers)
            {
                if (!_subs.TryGetValue(worker, out var list)) return;
                foreach (var subscriber in list) subscriber.Writer.TryWrite(line);
            }
        }

        /// <summary>
        /// Run one function and assert it reported SUCCESS. <see cref="DataEntity"/>
        /// logs and rolls back on failure, returning zero rows — treating that as
        /// success would put a fake state into the admin UI.
        /// </summary>
        private async Task<JsonElement> ExecAsync(string fn, CancellationToken ct,
            params (string name, object? value)[] args)
        {
            var dt = await Task.Run(() =>
            {
                using var scope = _scopeFactory.CreateScope();
                var dataEntity = scope.ServiceProvider.GetRequiredService<DataEntity>();
                return dataEntity.ExecuteDataTableFNParam(fn, args);
            }, ct);

            if (dt.Rows.Count == 0)
                throw new InvalidOperationException($"{fn} returned no rows (database rejected the call)");

            var root = Common.ParseJson(dt.Rows[0][0].ToString() ?? "");
            if (root.ValueKind != JsonValueKind.Object)
                throw new InvalidOperationException($"{fn} returned a non-object payload");

            if (root.TryGetProperty("status", out var status) &&
                status.ValueKind == JsonValueKind.String &&
                !string.Equals(status.GetString(), "SUCCESS", StringComparison.OrdinalIgnoreCase))
            {
                var message = root.TryGetProperty("message", out var msg)
                    ? msg.GetString() : "unspecified error";
                throw new InvalidOperationException($"{fn} failed: {message}");
            }

            return root;
        }

        private static string MetricsJson(object? metrics) =>
            metrics is null
                ? ""
                : metrics as string ?? JsonSerializer.Serialize(metrics);

        private static long ReadId(System.Data.DataTable dt, out string? failure)
        {
            failure = null;
            if (dt.Rows.Count == 0)
            {
                failure = "no rows returned";
                return 0;
            }

            var root = Common.ParseJson(dt.Rows[0][0].ToString() ?? "");
            if (root.ValueKind != JsonValueKind.Object)
            {
                failure = "non-object payload";
                return 0;
            }

            if (root.TryGetProperty("status", out var status) &&
                status.ValueKind == JsonValueKind.String &&
                !string.Equals(status.GetString(), "SUCCESS", StringComparison.OrdinalIgnoreCase))
            {
                failure = root.TryGetProperty("message", out var msg) ? msg.GetString() : "rejected";
                return 0;
            }

            return root.TryGetProperty("id", out var id) && id.ValueKind == JsonValueKind.Number
                ? id.GetInt64()
                : 0;
        }

        private static string NormalizeSeverity(string severity) =>
            severity?.ToUpperInvariant() switch
            {
                "DEBUG" => "DEBUG",
                "WARN" or "WARNING" => "WARN",
                "ERROR" or "FATAL" => "ERROR",
                _ => "INFO"
            };

        private static WorkerStatus ParseStatus(JsonElement row, DateTimeOffset now)
        {
            var state = Str(row, "state") ?? WorkerStates.Stopped;
            var heartbeat = Date(row, "heartbeat_at");

            var metrics = new Dictionary<string, object?>();
            if (row.TryGetProperty("metrics", out var m) && m.ValueKind == JsonValueKind.Object)
            {
                foreach (var prop in m.EnumerateObject())
                    metrics[prop.Name] = prop.Value.Clone();
            }

            var status = new WorkerStatus
            {
                Worker = Str(row, "worker") ?? "",
                Automatic = string.Equals(Str(row, "desired_state"), "running", StringComparison.OrdinalIgnoreCase),
                State = state,
                StateSince = Date(row, "state_since"),
                HeartbeatAt = heartbeat,
                LastSuccessAt = Date(row, "last_success_at"),
                LastError = Str(row, "last_error"),
                RestartCount = (int)(Num(row, "restart_count") ?? 0),
                Metrics = metrics,
                UpdatedAt = Date(row, "updated_at"),
                // Ownership and health are decided by the supervisor, which is
                // the only thing that knows whether THIS process has a live
                // worker right now. The database row alone is not proof.
                Owned = false,
                LogCursor = Num(row, "log_cursor") ?? 0
            };

            status.HeartbeatAgeSeconds = heartbeat is null
                ? null
                : (long)Math.Max(0, (now - heartbeat.Value).TotalSeconds);

            // fn_api_workers_v1 already projects metrics->>'currentActivity',
            // so drop it from the raw bag - the card must not render the same
            // value twice.
            status.CurrentActivity = Str(row, "current_activity");
            metrics.Remove("currentActivity");

            return status;
        }

        private static WorkerLogLine ParseLogLine(JsonElement row) => new()
        {
            Id = Num(row, "id") ?? 0,
            Worker = Str(row, "worker") ?? "",
            RunId = Str(row, "run_id"),
            Ts = Date(row, "ts") ?? DateTimeOffset.UtcNow,
            Severity = Str(row, "severity") ?? "INFO",
            Event = Str(row, "event") ?? "log",
            Message = Str(row, "message") ?? ""
        };

        private static string? Str(JsonElement row, string name) =>
            row.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.String
                ? value.GetString()
                : null;

        private static DateTimeOffset? Date(JsonElement row, string name)
        {
            if (!row.TryGetProperty(name, out var value)) return null;
            if (value.ValueKind == JsonValueKind.Null) return null;
            if (value.ValueKind == JsonValueKind.String &&
                DateTimeOffset.TryParse(value.GetString(), out var parsed))
                return parsed;
            return null;
        }

        private static long? Num(JsonElement row, string name) =>
            row.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.Number
                ? value.GetInt64()
                : null;
    }
}
