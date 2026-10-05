using JIITPlacement.Models;
using Microsoft.Extensions.Options;

namespace JIITPlacement.Services.WorkerHosts
{
    /// <summary>
    /// Automatic offer-to-job matching.
    ///
    /// Wraps the existing <see cref="IAdminScriptRunner.StartOfferSyncAsync"/>
    /// trigger, which already owns the single-script slot and the
    /// <c>admin_script_runs</c> history row. This class only adds the schedule
    /// and the start/stop semantics a worker needs.
    ///
    /// Idempotency of the work itself lives in
    /// <c>fn_api_sync_offer_students_v2</c> (one row per company + student, so
    /// re-running never inflates placement counts) and in
    /// <c>TryBeginScript</c>, which refuses a second concurrent pass. Neither is
    /// re-implemented here.
    /// </summary>
    public class MatchingWorkerHost : IWorkerHost, IDisposable
    {
        /// <summary>Who an automatic pass runs as. Not a human admin.</summary>
        private const string AutomaticActor = "system (matching worker)";

        private const int MaxConsecutiveFailures = 3;

        private readonly IAdminScriptRunner _runner;
        private readonly IWorkerStore _store;
        private readonly WorkerOptions _options;
        private readonly ILogger<MatchingWorkerHost> _logger;

        private CancellationTokenSource? _loopCts;
        private Task? _loop = Task.CompletedTask;
        private int _owned;
        private string? _currentActivity;

        private DateTimeOffset? _lastRunAt;
        private DateTimeOffset? _nextRunAt;

        public MatchingWorkerHost(
            IAdminScriptRunner runner,
            IWorkerStore store,
            IOptions<WorkerOptions> options,
            ILogger<MatchingWorkerHost> logger)
        {
            _runner = runner;
            _store = store;
            _options = options.Value;
            _logger = logger;
        }

        public string Worker => Workers.Matching;
        public string DisplayName => "JOB MATCHING";
        public string Description => "Matching offers to job listings";
        public string HistoryScript => AdminScriptRunner.OfferScript;
        public bool IsOwned => Volatile.Read(ref _owned) == 1;
        public string? CurrentActivity => _currentActivity;

        public async Task StartAsync(CancellationToken ct)
        {
            // Idempotent: ten Starts still leave one loop.
            if (Interlocked.CompareExchange(ref _owned, 1, 0) != 0) return;

            await _store.SetStateAsync(Worker, WorkerStates.Reconciling, null, ct: ct);
            await _store.AppendAsync(Worker, "INFO", "started",
                "Matching worker started — reconciling before entering the schedule",
                ct: ct);

            // Not linked to ct: the loop must outlive the caller's timeout.
            _loopCts = new CancellationTokenSource();
            var token = _loopCts.Token;
            _loop = Task.Run(() => RunAsync(token), CancellationToken.None);
        }

        private async Task RunAsync(CancellationToken token)
        {
            var consecutiveFailures = 0;

            try
            {
                var first = await RunPassAsync(
                    WorkerTriggers.Startup, AutomaticActor, token);
                if (token.IsCancellationRequested) return;

                if (first != PassOutcome.Failed)
                    await _store.SetStateAsync(
                        Worker, WorkerStates.Running, null, ct: token);
                else
                    consecutiveFailures++;

                var interval = TimeSpan.FromMinutes(
                    Math.Max(1, _options.MatchingIntervalMinutes));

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

                    var outcome = await RunPassAsync(
                        WorkerTriggers.Scheduled, AutomaticActor, token);
                    if (token.IsCancellationRequested) break;

                    if (outcome == PassOutcome.Failed)
                    {
                        consecutiveFailures++;
                        await _store.HeartbeatAsync(Worker, SnapshotMetrics(), ct: token);

                        if (consecutiveFailures >= MaxConsecutiveFailures)
                        {
                            var reason =
                                $"{consecutiveFailures} consecutive failed matching passes — yielding to automatic recovery";
                            await _store.SetStateAsync(
                                Worker, WorkerStates.Degraded, reason, ct: token);
                            await _store.AppendAsync(Worker, "ERROR", "yielded",
                                $"{DisplayName} is DEGRADED — {reason}", ct: token);
                            Volatile.Write(ref _owned, 0);
                            return;
                        }

                        continue;
                    }

                    consecutiveFailures = 0;
                    await _store.SetStateAsync(
                        Worker, WorkerStates.Running, null, ct: token);
                    await _store.SuccessAsync(Worker, SnapshotMetrics(), ct: token);
                    _nextRunAt = null;
                }
            }
            catch (OperationCanceledException)
            {
                // Stop was requested while waiting.
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Matching worker loop failed");
                Volatile.Write(ref _owned, 0);
                await SafeReportFailureAsync(ex.Message);
            }
        }

        public async Task StopAsync(CancellationToken ct)
        {
            var cts = _loopCts;
            _loopCts = null;
            cts?.Cancel();

            // A pass already in flight is a DB function call; let it commit.
            await DrainRunningPassAsync(ct);

            var loop = _loop ?? Task.CompletedTask;
            var finished = await Task.WhenAny(
                loop, Task.Delay(TimeSpan.FromSeconds(30), ct)) == loop;
            if (!finished)
                _logger.LogWarning("Matching worker loop did not stop within 30s");

            cts?.Dispose();
            _nextRunAt = null;
            _currentActivity = null;
            Volatile.Write(ref _owned, 0);
        }

        public async Task RunOnceAsync(string? triggeredBy, CancellationToken ct)
        {
            var previous = (await _store.GetStatusAsync(Worker, ct))?.State
                ?? WorkerStates.Stopped;
            var actor = string.IsNullOrWhiteSpace(triggeredBy)
                ? AutomaticActor
                : triggeredBy!;

            await _store.SetStateAsync(Worker, WorkerStates.Reconciling, null, ct: ct);
            try
            {
                var outcome = await RunPassAsync(WorkerTriggers.Manual, actor, ct);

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
            var status = _runner.GetStatus(AdminScriptRunner.OfferScript);
            return new Dictionary<string, object?>
            {
                ["currentActivity"] = _currentActivity,
                ["lastRunAt"] = _lastRunAt,
                ["nextRunAt"] = _nextRunAt,
                ["lastRunStatus"] = status.Status,
                ["lastRunMessage"] = string.IsNullOrWhiteSpace(status.Message)
                    ? null
                    : status.Message,
                ["lastDurationMs"] = status.DurationMs,
                ["lastRunId"] = string.IsNullOrWhiteSpace(status.RunId)
                    ? null
                    : status.RunId,
                ["lastCounters"] = status.Counters
            };
        }

        // ------------------------------------------------------------ passes

        private async Task<PassOutcome> RunPassAsync(
            string trigger, string? actor, CancellationToken ct)
        {
            _currentActivity = "Matching offers to job listings";

                var (started, busyScript) = await _runner.StartOfferSyncAsync(
                actor ?? AutomaticActor, trigger);
            if (!started)
            {
                _currentActivity = null;
                await _store.AppendAsync(Worker, "WARN", "busy",
                    $"Matching pass skipped — {Describe(busyScript)} is already running",
                    ct: ct);
                return PassOutcome.Skipped;
            }

            var runId = _runner.GetStatus(AdminScriptRunner.OfferScript).RunId;
            await _store.AppendAsync(Worker, "INFO", "pass_started",
                $"Reconciling offer-to-job mappings" +
                (string.IsNullOrWhiteSpace(runId) ? "" : $" (run {runId})") +
                $" (trigger {trigger}, by {actor ?? AutomaticActor})",
                ct: ct);

            var outcome = await ScriptRunWatcher.WaitAsync(
                _store,
                Worker,
                () => _runner.GetStatus(AdminScriptRunner.OfferScript).Status,
                () => _runner.GetStatus(AdminScriptRunner.OfferScript).Output,
                () => _runner.GetStatus(AdminScriptRunner.OfferScript).Error,
                () => _runner.GetStatus(AdminScriptRunner.OfferScript).Message,
                ct);

            _currentActivity = null;

            if (outcome.Completed)
            {
                _lastRunAt = DateTimeOffset.UtcNow;
                await _store.AppendAsync(Worker, "INFO", "pass_completed",
                    "Matching pass completed", ct: ct);
                await _store.SuccessAsync(Worker, SnapshotMetrics(), ct: ct);
                return PassOutcome.Completed;
            }

            if (!string.IsNullOrWhiteSpace(outcome.Error))
            {
                await SafeReportFailureAsync(outcome.Error!);
                return PassOutcome.Failed;
            }

            return PassOutcome.Skipped;
        }

        private async Task DrainRunningPassAsync(CancellationToken ct)
        {
            if (!string.Equals(
                    _runner.GetStatus(AdminScriptRunner.OfferScript).Status,
                    "running", StringComparison.OrdinalIgnoreCase))
                return;

            await _store.AppendAsync(Worker, "INFO", "stopping",
                "Finishing the matching pass already in progress before stopping",
                ct: ct);

            using var drain = CancellationTokenSource.CreateLinkedTokenSource(ct);
            drain.CancelAfter(TimeSpan.FromSeconds(60));

            await ScriptRunWatcher.WaitAsync(
                _store,
                Worker,
                () => _runner.GetStatus(AdminScriptRunner.OfferScript).Status,
                () => _runner.GetStatus(AdminScriptRunner.OfferScript).Output,
                () => _runner.GetStatus(AdminScriptRunner.OfferScript).Error,
                () => _runner.GetStatus(AdminScriptRunner.OfferScript).Message,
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
                    $"Matching pass failed: {error}");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Could not record matching failure state");
            }
        }

        private static string Describe(string? script) => script switch
        {
            AdminScriptRunner.OfferScript => "a matching pass",
            AdminScriptRunner.GmailScript => "the mailbox sync",
            null => "another admin script",
            _ => script
        };

        public void Dispose()
        {
            _loopCts?.Cancel();
            _loopCts?.Dispose();
            _loopCts = null;
        }
    }
}
