using System.Collections.Concurrent;
using JIITPlacement.Models;

namespace JIITPlacement.Services
{
    /// <summary>
    /// Single authority for the three background workers.
    ///
    /// Responsibilities:
    ///   * translate admin intent (Automatic, Start, Stop, Run Now) into host
    ///     calls, idempotently — ten Starts leave exactly one worker;
    ///   * guard against duplicate runs with a non-blocking per-worker slot;
    ///   * record observed state in <c>admin_workers</c>, never in memory
    ///     alone, so a restart cannot invent a fresh "running";
    ///   * assess health from state + ownership, so a row left behind by a
    ///     dead API process reads as stale rather than as healthy;
    ///   * recover a worker that should be running but is not, with bounded
    ///     retries so a broken service is not restarted forever.
    ///
    /// The browser is never involved: nothing here depends on a client being
    /// connected, and stopping a worker never happens because a tab closed.
    /// </summary>
    public interface IWorkerSupervisor
    {
        IReadOnlyList<IWorkerHost> Hosts { get; }

        IWorkerHost? Resolve(string worker);

        Task<WorkersOverview> GetOverviewAsync(CancellationToken ct = default);

        Task<WorkerStatus?> GetStatusAsync(string worker, CancellationToken ct = default);

        /// <summary>Automatic ON/OFF. Does not start or stop anything itself.</summary>
        Task<(bool accepted, string message, WorkerStatus? status)> SetAutomaticAsync(
            string worker, bool automatic, string? username, CancellationToken ct = default);

        Task<(bool accepted, string message, WorkerStatus? status)> StartAsync(
            string worker, string? username, CancellationToken ct = default);

        Task<(bool accepted, string message, WorkerStatus? status)> StopAsync(
            string worker, string? username, CancellationToken ct = default);

        Task<(bool accepted, string message, WorkerStatus? status)> RunNowAsync(
            string worker, string? username, CancellationToken ct = default);

        /// <summary>Startup: start every worker whose Automatic is ON.</summary>
        Task ResumeAutomaticAsync(CancellationToken ct = default);

        /// <summary>Periodic: heartbeat live workers, recover dead ones.</summary>
        Task HeartbeatTickAsync(CancellationToken ct = default);
    }

    public class WorkerSupervisor : IWorkerSupervisor
    {
        /// <summary>Recovery attempts allowed inside <see cref="RecoveryWindow"/>.</summary>
        private const int MaxRecoveries = 5;

        private static readonly TimeSpan RecoveryWindow = TimeSpan.FromMinutes(10);

        private readonly IWorkerStore _store;
        private readonly ILogger<WorkerSupervisor> _logger;

        private readonly Dictionary<string, IWorkerHost> _hosts;
        private readonly IReadOnlyList<IWorkerHost> _hostList;

        /// <summary>Non-blocking run gate: one run per worker at a time.</summary>
        private readonly ConcurrentDictionary<string, SemaphoreSlim> _runGates = new();

        /// <summary>Recovery attempts per worker, for the bounded-retry budget.</summary>
        private readonly ConcurrentDictionary<string, List<DateTimeOffset>> _recoveries = new();

        public WorkerSupervisor(
            IEnumerable<IWorkerHost> hosts,
            IWorkerStore store,
            ILogger<WorkerSupervisor> logger)
        {
            _store = store;
            _logger = logger;
            _hostList = hosts.ToList();
            _hosts = _hostList.ToDictionary(h => h.Worker, StringComparer.Ordinal);
        }

        public IReadOnlyList<IWorkerHost> Hosts => _hostList;

        public IWorkerHost? Resolve(string worker) =>
            Workers.IsKnown(worker) && _hosts.TryGetValue(worker, out var host) ? host : null;

        // ------------------------------------------------------------- reads

        public async Task<WorkersOverview> GetOverviewAsync(CancellationToken ct = default)
        {
            var overview = new WorkersOverview();

            foreach (var host in _hostList)
            {
                var status = await GetStatusAsync(host.Worker, ct);
                if (status is not null) overview.Items.Add(status);
            }

            var attn = overview.Items.Where(w => !w.Healthy).ToList();
            overview.AttnCount = attn.Count;
            overview.AllOperational = attn.Count == 0;
            overview.Health = attn.Count switch
            {
                0 => "ALL SYSTEMS OPERATIONAL",
                1 => "1 SERVICE REQUIRES ATTENTION",
                _ => $"{attn.Count} SERVICES REQUIRE ATTENTION"
            };
            return overview;
        }

        public async Task<WorkerStatus?> GetStatusAsync(string worker, CancellationToken ct = default)
        {
            var host = Resolve(worker);
            if (host is null) return null;

            var status = await _store.GetStatusAsync(worker, ct);
            if (status is null) return null;

            // Identity + ownership come from this process, not from the row.
            status.Name = host.DisplayName;
            status.Description = host.Description;
            status.Owned = host.IsOwned;
            status.CurrentActivity = host.CurrentActivity ?? status.CurrentActivity;

            var (healthy, reason) = Assess(status);
            status.Healthy = healthy;
            status.HealthReason = reason;

            return status;
        }

        /// <summary>
        /// Health verdict from what is actually observed.
        ///
        /// Automatic OFF is a deliberate choice, so it is healthy even with no
        /// worker — but Automatic ON with no live worker is not, and neither is
        /// a row that still claims RUNNING after its owner disappeared.
        /// </summary>
        private static (bool healthy, string? reason) Assess(WorkerStatus s)
        {
            if (WorkerStates.IsFaulted(s.State))
            {
                var detail = string.IsNullOrWhiteSpace(s.LastError)
                    ? "no error detail reported"
                    : s.LastError;
                return (false, $"{s.State} — {detail}");
            }

            if (!s.Automatic) return (true, null); // switched off on purpose

            if (!s.Owned)
            {
                return s.State is WorkerStates.Running or WorkerStates.Reconciling or WorkerStates.Starting
                    ? (false, $"Recorded as {s.State}, but no worker is running in this API process — stale state left by a previous run")
                    : (false, "Automatic is ON, but the worker is not running");
            }

            return (true, null);
        }

        // ------------------------------------------------------------ writes

        public async Task<(bool accepted, string message, WorkerStatus? status)> SetAutomaticAsync(
            string worker, bool automatic, string? username, CancellationToken ct = default)
        {
            var host = Resolve(worker);
            if (host is null)
                return (false, "Unknown worker", null);

            await _store.SetDesiredAsync(worker, automatic, ct);
            await _store.AppendAsync(worker, "INFO", "automatic",
                automatic
                    ? "Automatic mode ON — the worker is allowed to run continuously"
                    : "Automatic mode OFF — the worker will not be restarted automatically",
                ct: ct);

            if (!automatic)
            {
                // Automatic OFF is a request to be quiet; stop a live worker so
                // the displayed state matches the configured intent.
                if (host.IsOwned)
                    await StopCoreAsync(worker, host, username, ct);
            }
            else
            {
                // Enabling Automatic clears any exhausted recovery budget, so
                // the admin can deliberately give the service another chance.
                _recoveries.TryRemove(worker, out _);
            }

            var status = await GetStatusAsync(worker, ct);
            return (true, automatic ? "Automatic enabled" : "Automatic disabled", status);
        }

        public async Task<(bool accepted, string message, WorkerStatus? status)> StartAsync(
            string worker, string? username, CancellationToken ct = default)
        {
            var host = Resolve(worker);
            if (host is null)
                return (false, "Unknown worker", null);

            // Idempotent: clicking Start ten times must yield one worker.
            if (host.IsOwned)
            {
                await _store.AppendAsync(worker, "INFO", "start_ignored",
                    "Start requested but a worker is already running — no second worker was created",
                    ct: ct);
                return (true, "Already running", await GetStatusAsync(worker, ct));
            }

            if (!await TryEnterRunGateAsync(worker))
            {
                var busy = await GetStatusAsync(worker, ct);
                return (false, "Another operation is already running for this worker", busy);
            }

            try
            {
                // Turning Start on implicitly enables Automatic: the admin just
                // asked for this worker to run.
                await _store.SetDesiredAsync(worker, true, ct);
                await _store.SetStateAsync(worker, WorkerStates.Starting, null, ct: ct);
                await _store.AppendAsync(worker, "INFO", "start",
                    $"{host.DisplayName} starting", ct: ct);

                using var linked = CancellationTokenSource.CreateLinkedTokenSource(ct);
                var guard = Task.Delay(TimeSpan.FromMinutes(5), linked.Token);
                var run = host.StartAsync(linked.Token);

                if (await Task.WhenAny(run, guard) == guard)
                {
                    await _store.SetStateAsync(worker, WorkerStates.Failed,
                        "Start did not complete within 5 minutes", ct: ct);
                    return (false, "Start timed out", await GetStatusAsync(worker, ct));
                }

                await run; // surface the real failure, if any
                return (true, "Started", await GetStatusAsync(worker, ct));
            }
            catch (OperationCanceledException) when (ct.IsCancellationRequested)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Starting worker {Worker} failed", worker);
                await _store.SetStateAsync(worker, WorkerStates.Failed, ex.Message, ct: ct);
                await _store.AppendAsync(worker, "ERROR", "start_failed",
                    $"Start failed: {ex.Message}", ct: ct);
                return (false, ex.Message, await GetStatusAsync(worker, ct));
            }
            finally
            {
                ExitRunGate(worker);
            }
        }

        public async Task<(bool accepted, string message, WorkerStatus? status)> StopAsync(
            string worker, string? username, CancellationToken ct = default)
        {
            var host = Resolve(worker);
            if (host is null)
                return (false, "Unknown worker", null);

            if (!host.IsOwned)
            {
                // Idempotent: an already-stopped worker still reports STOPPED.
                await _store.SetDesiredAsync(worker, false, ct);
                await _store.SetStateAsync(worker, WorkerStates.Stopped, null, ct: ct);
                await _store.AppendAsync(worker, "INFO", "stop_ignored",
                    "Stop requested but no worker was running", ct: ct);
                return (true, "Already stopped", await GetStatusAsync(worker, ct));
            }

            await _store.SetDesiredAsync(worker, false, ct);
            await StopCoreAsync(worker, host, username, ct);
            return (true, "Stopped", await GetStatusAsync(worker, ct));
        }

        private async Task StopCoreAsync(string worker, IWorkerHost host,
            string? username, CancellationToken ct)
        {
            await _store.SetStateAsync(worker, WorkerStates.Stopping, null, ct: ct);
            await _store.AppendAsync(worker, "INFO", "stop",
                $"{host.DisplayName} stopping — finishing the current operation first",
                ct: ct);

            try
            {
                using var linked = CancellationTokenSource.CreateLinkedTokenSource(ct);
                var guard = Task.Delay(TimeSpan.FromMinutes(2), linked.Token);
                var run = host.StopAsync(linked.Token);

                if (await Task.WhenAny(run, guard) == guard)
                {
                    // Do not hang the request: report what really happened.
                    await _store.SetStateAsync(worker, WorkerStates.Failed,
                        "Graceful stop did not finish within 2 minutes", ct: ct);
                    await _store.AppendAsync(worker, "ERROR", "stop_timeout",
                        "Graceful stop timed out after 2 minutes", ct: ct);
                    return;
                }

                await run;
                await _store.SetStateAsync(worker, WorkerStates.Stopped, null, ct: ct);
                await _store.AppendAsync(worker, "INFO", "stopped",
                    $"{host.DisplayName} stopped", ct: ct);
            }
            catch (OperationCanceledException) when (ct.IsCancellationRequested)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Stopping worker {Worker} failed", worker);
                await _store.SetStateAsync(worker, WorkerStates.Failed, ex.Message, ct: ct);
                await _store.AppendAsync(worker, "ERROR", "stop_failed",
                    $"Stop failed: {ex.Message}", ct: ct);
            }
        }

        public async Task<(bool accepted, string message, WorkerStatus? status)> RunNowAsync(
            string worker, string? username, CancellationToken ct = default)
        {
            var host = Resolve(worker);
            if (host is null)
                return (false, "Unknown worker", null);

            // Duplicate-run protection: a second Run Now while one is in
            // flight is rejected rather than racing the first.
            if (!await TryEnterRunGateAsync(worker))
            {
                await _store.AppendAsync(worker, "WARN", "run_rejected",
                    "Run Now ignored — this worker is already running a pass", ct: ct);
                return (false, "This worker is already running", await GetStatusAsync(worker, ct));
            }

            try
            {
                await _store.AppendAsync(worker, "INFO", "run_now",
                    $"Run Now requested for {host.DisplayName}", ct: ct);

                using var linked = CancellationTokenSource.CreateLinkedTokenSource(ct);
                var guard = Task.Delay(TimeSpan.FromMinutes(15), linked.Token);
                var run = host.RunOnceAsync(username, linked.Token);

                if (await Task.WhenAny(run, guard) == guard)
                {
                    await _store.AppendAsync(worker, "ERROR", "run_timeout",
                        "Run Now did not finish within 15 minutes", ct: ct);
                    return (false, "Run timed out", await GetStatusAsync(worker, ct));
                }

                await run;
                return (true, "Run completed", await GetStatusAsync(worker, ct));
            }
            catch (OperationCanceledException) when (ct.IsCancellationRequested)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Run Now for worker {Worker} failed", worker);
                await _store.AppendAsync(worker, "ERROR", "run_failed",
                    $"Run failed: {ex.Message}", ct: ct);
                return (false, ex.Message, await GetStatusAsync(worker, ct));
            }
            finally
            {
                ExitRunGate(worker);
            }
        }

        // --------------------------------------------------- automatic mode

        public async Task ResumeAutomaticAsync(CancellationToken ct = default)
        {
            foreach (var host in _hostList)
            {
                if (ct.IsCancellationRequested) break;

                var status = await _store.GetStatusAsync(host.Worker, ct);
                if (status is null || !status.Automatic) continue;

                _logger.LogInformation(
                    "Resuming {Worker} (Automatic was ON when the API started)", host.Worker);

                if (host.IsOwned)
                {
                    // Already running in this process — nothing to resume.
                    continue;
                }

                var (accepted, message, _) = await StartAsync(host.Worker, null, ct);
                await _store.AppendAsync(host.Worker, accepted ? "INFO" : "WARN", "startup",
                    accepted
                        ? "Resumed on startup (Automatic is ON)"
                        : $"Could not resume on startup: {message}",
                    ct: ct);
            }
        }

        public async Task HeartbeatTickAsync(CancellationToken ct = default)
        {
            foreach (var host in _hostList)
            {
                if (ct.IsCancellationRequested) break;

                try
                {
                    var status = await _store.GetStatusAsync(host.Worker, ct);
                    if (status is null) continue;

                    if (host.IsOwned)
                    {
                        await _store.HeartbeatAsync(host.Worker, host.SnapshotMetrics(), ct);

                        // A live worker clears any exhausted recovery budget.
                        _recoveries.TryRemove(host.Worker, out _);
                        continue;
                    }

                    if (!status.Automatic) continue;

                    // Automatic is ON but nothing is running. Either the row is
                    // stale from a previous API process, or the worker died.
                    await AttemptRecoveryAsync(host, status, ct);
                }
                catch (OperationCanceledException) when (ct.IsCancellationRequested)
                {
                    throw;
                }
                catch (Exception ex)
                {
                    // The watchdog must never die because one worker misbehaved.
                    _logger.LogWarning(ex, "Heartbeat tick failed for {Worker}", host.Worker);
                }
            }
        }

        private async Task AttemptRecoveryAsync(IWorkerHost host, WorkerStatus status,
            CancellationToken ct)
        {
            var now = DateTimeOffset.UtcNow;
            if (!_recoveries.TryGetValue(host.Worker, out var attempts))
            {
                attempts = new List<DateTimeOffset>();
                _recoveries[host.Worker] = attempts;
            }

            attempts.RemoveAll(t => now - t > RecoveryWindow);

            var staleRow = status.State is WorkerStates.Running
                or WorkerStates.Reconciling
                or WorkerStates.Starting;

            if (staleRow)
            {
                // A previous API process died while claiming to run this worker.
                await _store.SetStateAsync(host.Worker, WorkerStates.Failed,
                    "Worker was lost — the API process that owned it is gone", ct: ct);
                await _store.AppendAsync(host.Worker, "ERROR", "lost",
                    "Recorded as running, but the API process that owned it is gone — recovering",
                    ct: ct);
            }

            if (attempts.Count >= MaxRecoveries)
            {
                if (status.State != WorkerStates.Degraded)
                {
                    var reason =
                        $"Gave up after {attempts.Count} recovery attempts in {RecoveryWindow.TotalMinutes:0} minutes" +
                        (string.IsNullOrWhiteSpace(status.LastError) ? "" : $": {status.LastError}");
                    await _store.SetStateAsync(host.Worker, WorkerStates.Degraded, reason, ct: ct);
                    await _store.AppendAsync(host.Worker, "ERROR", "degraded",
                        $"{host.DisplayName} is DEGRADED — {reason}. Automatic is still ON; use Start to retry.",
                        ct: ct);
                }
                return;
            }

            attempts.Add(now);
            await _store.SetStateAsync(host.Worker, WorkerStates.Reconciling, null,
                recoveryAttempt: true, ct: ct);
            await _store.AppendAsync(host.Worker, "WARN", "recover",
                $"Automatic recovery attempt {attempts.Count}/{MaxRecoveries} for {host.DisplayName}",
                ct: ct);

            try
            {
                await host.StartAsync(ct);
            }
            catch (OperationCanceledException) when (ct.IsCancellationRequested)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Recovery attempt for {Worker} failed", host.Worker);
                await _store.SetStateAsync(host.Worker, WorkerStates.Failed, ex.Message, ct: ct);
                await _store.AppendAsync(host.Worker, "ERROR", "recover_failed",
                    $"Recovery attempt failed: {ex.Message}", ct: ct);
            }
        }

        // -------------------------------------------------------------- gate

        private async Task<bool> TryEnterRunGateAsync(string worker)
        {
            var gate = _runGates.GetOrAdd(worker, _ => new SemaphoreSlim(1, 1));
            return await gate.WaitAsync(0);
        }

        private void ExitRunGate(string worker)
        {
            if (_runGates.TryGetValue(worker, out var gate))
                gate.Release();
        }
    }
}
