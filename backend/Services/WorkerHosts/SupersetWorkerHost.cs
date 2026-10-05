using JIITPlacement.Models;
using Microsoft.Extensions.Options;

namespace JIITPlacement.Services.WorkerHosts
{
    /// <summary>
    /// Automatic SuperSet synchronization.
    ///
    /// Reuses the existing <see cref="IAdminSyncCoordinator"/> wholesale: same
    /// single-operation slot, same sync loop, same counters and same
    /// <c>admin_script_runs</c> persistence. This class only
    /// adds the things a worker needs and a one-shot trigger lacks — a
    /// schedule, a first pass that runs immediately instead of after an
    /// interval, and graceful stop semantics.
    ///
    /// Duplicate-run protection comes for free: <c>TryStartAsync</c> refuses to
    /// start while any admin operation holds the slot, so a scheduled pass and
    /// a manual "Run Now" can never sync at the same time.
    /// </summary>
    public class SupersetWorkerHost : IWorkerHost, IDisposable
    {
        private readonly IAdminSyncCoordinator _coordinator;
        private readonly IWorkerStore _store;
        private readonly WorkerOptions _options;
        private readonly ILogger<SupersetWorkerHost> _logger;

        private CancellationTokenSource? _loopCts;
        private Task? _loop = Task.CompletedTask;
        private int _owned;
        private string? _currentActivity;

        private DateTimeOffset? _lastRunAt;
        private DateTimeOffset? _nextRunAt;

        public SupersetWorkerHost(
            IAdminSyncCoordinator coordinator,
            IWorkerStore store,
            IOptions<WorkerOptions> options,
            ILogger<SupersetWorkerHost> logger)
        {
            _coordinator = coordinator;
            _store = store;
            _options = options.Value;
            _logger = logger;
        }

        public string Worker => Workers.Superset;
        public string DisplayName => "SUPERSET SYNC";
        public string Description => "Synchronizing jobs & documents";

        /// <summary>Existing history script name — no new table, no new rows type.</summary>
        public string HistoryScript => "jobs_sync";

        /// <summary>
        /// After this many back-to-back failures the loop stops retrying and
        /// yields ownership, so retries stay bounded instead of running forever.
        /// </summary>
        private const int MaxConsecutiveFailures = 3;

        public bool IsOwned => Volatile.Read(ref _owned) == 1;
        public string? CurrentActivity => _currentActivity;

        public async Task StartAsync(CancellationToken ct)
        {
            // Idempotent: ten Starts still leave one loop.
            if (Interlocked.CompareExchange(ref _owned, 1, 0) != 0) return;

            await _store.SetStateAsync(Worker, WorkerStates.Reconciling, null, ct: ct);
            await _store.AppendAsync(Worker, "INFO", "started",
                "SuperSet sync worker started — reconciling before entering the schedule",
                ct: ct);

            // Deliberately NOT linked to ct: the loop must outlive the caller's
            // start timeout, otherwise a slow first sync would kill the worker
            // the moment StartAsync returns.
            _loopCts = new CancellationTokenSource();
            var token = _loopCts.Token;
            _loop = Task.Run(() => RunAsync(token), CancellationToken.None);
        }

        private async Task RunAsync(CancellationToken token)
        {
            var consecutiveFailures = 0;

            try
            {
                // Pass 1 runs immediately — no waiting for the interval.
                var first = await RunPassAsync(WorkerTriggers.Startup, token);
                if (token.IsCancellationRequested) return;

                // A skipped pass is not a fault (another operation held the
                // slot); a failed pass already recorded FAILED, so leave it.
                if (first != PassOutcome.Failed)
                    await _store.SetStateAsync(Worker, WorkerStates.Running, null, ct: token);
                else
                    consecutiveFailures++;

                var interval = TimeSpan.FromMinutes(
                    Math.Max(1, _options.SupersetIntervalMinutes));

                while (!token.IsCancellationRequested)
                {
                    _nextRunAt = DateTimeOffset.UtcNow.Add(interval);
                    await _store.HeartbeatAsync(Worker, SnapshotMetrics(), ct: token);

                    try
                    {
                        await Task.Delay(interval, token);
                    }
                    catch (OperationCanceledException)
                    {
                        break;
                    }

                    var outcome = await RunPassAsync(WorkerTriggers.Scheduled, token);
                    if (token.IsCancellationRequested) break;

                    if (outcome == PassOutcome.Failed)
                    {
                        consecutiveFailures++;
                        await _store.HeartbeatAsync(Worker, SnapshotMetrics(), ct: token);

                        if (consecutiveFailures >= MaxConsecutiveFailures)
                        {
                            // Stop retrying on our own: hand the worker back so
                            // the supervisor applies its bounded recovery budget
                            // instead of this loop retrying forever.
                            var reason =
                                $"{consecutiveFailures} consecutive failed syncs — yielding to automatic recovery";
                            await _store.SetStateAsync(Worker, WorkerStates.Degraded, reason, ct: token);
                            await _store.AppendAsync(Worker, "ERROR", "yielded",
                                $"{DisplayName} is DEGRADED — {reason}", ct: token);
                            Volatile.Write(ref _owned, 0);
                            return;
                        }

                        continue;
                    }

                    consecutiveFailures = 0;
                    await _store.SetStateAsync(Worker, WorkerStates.Running, null, ct: token);
                    await _store.SuccessAsync(Worker, SnapshotMetrics(), ct: token);
                    _nextRunAt = null;
                }
            }
            catch (OperationCanceledException)
            {
                // Stop was requested while waiting — the outer stop reports it.
            }
            catch (Exception ex)
            {
                // The loop died: report the real reason and release ownership
                // so the watchdog can attempt recovery or show DEGRADED.
                _logger.LogError(ex, "SuperSet worker loop failed");
                Volatile.Write(ref _owned, 0);
                await SafeReportFailureAsync(ex.Message);
            }
        }

        public async Task StopAsync(CancellationToken ct)
        {
            var cts = _loopCts;
            _loopCts = null;
            cts?.Cancel();

            // Let a pass already in flight finish (bounded): abandoning it
            // mid-way would throw away work the sync persists transactionally.
            await DrainRunningPassAsync(ct);

            var loop = _loop ?? Task.CompletedTask;
            var finished = await Task.WhenAny(
                loop, Task.Delay(TimeSpan.FromSeconds(30), ct)) == loop;
            if (!finished)
                _logger.LogWarning("SuperSet worker loop did not stop within 30s");

            cts?.Dispose();
            _nextRunAt = null;
            _currentActivity = null;
            Volatile.Write(ref _owned, 0);
        }

        public async Task RunOnceAsync(string? triggeredBy, CancellationToken ct)
        {
            var previous = (await _store.GetStatusAsync(Worker, ct))?.State
                ?? WorkerStates.Stopped;

            await _store.SetStateAsync(Worker, WorkerStates.Reconciling, null, ct: ct);
            try
            {
                var outcome = await RunPassAsync(WorkerTriggers.Manual, ct, triggeredBy);

                // Run Now does not start a worker: if this host is not a live
                // worker, the card goes back to exactly what it said before.
                if (outcome != PassOutcome.Failed)
                {
                    var target = IsOwned ? WorkerStates.Running : previous;
                    await _store.SetStateAsync(Worker, target, null, ct: ct);
                }
            }
            catch
            {
                if (!IsOwned)
                    await _store.SetStateAsync(Worker, previous, null, ct: ct);
                throw;
            }
        }

        public object? SnapshotMetrics()
        {
            var status = _coordinator.GetStatus();
            return new Dictionary<string, object?>
            {
                ["currentActivity"] = _currentActivity,
                ["lastRunAt"] = _lastRunAt,
                ["nextRunAt"] = _nextRunAt,
                ["lastRunStatus"] = status.Status,
                ["lastSyncId"] = status.SyncId,
                ["jobsTotal"] = status.JobsTotal,
                ["jobsProcessed"] = status.JobsProcessed,
                ["newJobs"] = status.NewJobs,
                ["documentsDownloaded"] = status.DocumentsDownloaded,
                ["documentsFailed"] = status.DocumentsFailed,
                ["failedJobs"] = status.FailedJobs
            };
        }

        // ------------------------------------------------------------ passes

        private async Task<PassOutcome> RunPassAsync(
            string trigger, CancellationToken ct, string? triggeredBy = null)
        {
            _currentActivity = "Fetching job list from SuperSet";

            var (started, status, busyOperation) = await _coordinator.TryStartAsync(null, trigger);
            if (!started)
            {
                _currentActivity = null;
                await _store.AppendAsync(Worker, "WARN", "busy",
                    $"Sync skipped — {Describe(busyOperation)} is already running",
                    ct: ct);
                return PassOutcome.Skipped;
            }

            var syncId = status.SyncId;
            var actor = string.IsNullOrWhiteSpace(triggeredBy) ? "" : $" by {triggeredBy}";
            await _store.AppendAsync(Worker, "INFO", "sync_started",
                $"Reconciling SuperSet feed (run {syncId}, trigger {trigger}{actor})",
                ct: ct);

            var outcome = await ScriptRunWatcher.WaitAsync(
                _store,
                Worker,
                () => _coordinator.GetStatus().Status,
                () => _coordinator.GetStatus().Output,
                () => _coordinator.GetStatus().Error,
                () => _coordinator.GetStatus().Message,
                ct);

            _currentActivity = null;

            if (outcome.Completed)
            {
                _lastRunAt = DateTimeOffset.UtcNow;
                await _store.AppendAsync(Worker, "INFO", "sync_completed",
                    "SuperSet synchronization completed", ct: ct);
                await _store.SuccessAsync(Worker, SnapshotMetrics(), ct: ct);
                return PassOutcome.Completed;
            }

            if (!string.IsNullOrWhiteSpace(outcome.Error))
            {
                await SafeReportFailureAsync(outcome.Error!);
                return PassOutcome.Failed;
            }

            // Cancelled (stop requested) — not a failure, not a completion.
            return PassOutcome.Skipped;
        }

        private async Task DrainRunningPassAsync(CancellationToken ct)
        {
            if (!string.Equals(_coordinator.GetStatus().Status, "running",
                    StringComparison.OrdinalIgnoreCase))
                return;

            await _store.AppendAsync(Worker, "INFO", "stopping",
                "Finishing the synchronization already in progress before stopping",
                ct: ct);

            using var drain = CancellationTokenSource.CreateLinkedTokenSource(ct);
            drain.CancelAfter(TimeSpan.FromSeconds(60));

            await ScriptRunWatcher.WaitAsync(
                _store,
                Worker,
                () => _coordinator.GetStatus().Status,
                () => _coordinator.GetStatus().Output,
                () => _coordinator.GetStatus().Error,
                () => _coordinator.GetStatus().Message,
                drain.Token);

            _lastRunAt = DateTimeOffset.UtcNow;
            _currentActivity = null;
        }

        private async Task SafeReportFailureAsync(string error)
        {
            try
            {
                await _store.SetStateAsync(Worker, WorkerStates.Failed, error);
                await _store.AppendAsync(Worker, "ERROR", "failed",
                    $"SuperSet synchronization failed: {error}");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Could not record SuperSet failure state");
            }
        }

        private static string Describe(string? operation) => operation switch
        {
            "sync" => "a job synchronization",
            "delete" => "an admin deletion",
            null => "another admin operation",
            _ => operation
        };

        public void Dispose()
        {
            _loopCts?.Cancel();
            _loopCts?.Dispose();
            _loopCts = null;
        }
    }
}
