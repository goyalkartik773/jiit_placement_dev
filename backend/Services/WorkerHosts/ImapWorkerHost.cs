using System.Diagnostics;
using System.Text;
using System.Text.Json;
using System.Threading.Channels;
using JIITPlacement.Models;
using JIITPlacement.Models.App_Code;
using Microsoft.Extensions.Options;

namespace JIITPlacement.Services.WorkerHosts
{
    /// <summary>
    /// Supervises <c>scripts/watch_mail.py</c> as a child process.
    ///
    /// The watcher already owns everything that matters — the kernel
    /// single-instance lock, the stop flag, the status file, mark-seen-after-
    /// commit and the pending queue. Nothing is reimplemented here: this class
    /// only starts it, asks it to stop, asks it to reconcile, and turns what it
    /// really says (structured stdout events, its own status file, its exit
    /// code) into state, metrics and log lines for the admin UI.
    ///
    /// Two ownership modes:
    ///   * <b>child</b> — we spawned it, so we have its stdout and its exit code;
    ///   * <b>adopted</b> — a watcher started outside this API already holds the
    ///     instance lock. Spawning a second one is refused by the kernel (exit 3),
    ///     so instead of racing it we supervise it through the flag files it
    ///     already honours. Exactly one watcher either way.
    /// </summary>
    public sealed class ImapWorkerHost : IWorkerHost, IDisposable
    {
        /// <summary>Script name used for execution history (admin_script_runs).</summary>
        private const string ScriptName = "imap_watcher";

        /// <summary>
        /// How long a fresh spawn is watched for an immediate exit. Lock
        /// refusal and auth failure both happen within a second or two of
        /// start-up, so a process still alive after this is running.
        /// </summary>
        private static readonly TimeSpan StartupProbe = TimeSpan.FromSeconds(20);

        private const int MaxMessageChars = 4000;

        private readonly IWorkerStore _store;
        private readonly WorkerOptions _options;
        private readonly ImapWorkerOptions _imap;
        private readonly IServiceScopeFactory _scopeFactory;
        private readonly ILogger<ImapWorkerHost> _logger;

        /// <summary>Single ordered queue for both pipes (console order matters).</summary>
        private readonly Channel<(bool Err, string Text)> _pipe =
            Channel.CreateBounded<(bool, string)>(
                new BoundedChannelOptions(20000)
                {
                    SingleReader = true,
                    SingleWriter = false,
                    FullMode = BoundedChannelFullMode.Wait
                });

        private long _pipeQueued;
        private long _pipeProcessed;
        private Task _pipeTask = Task.CompletedTask;

        /// <summary>Cancels the status monitor when the host is disposed.</summary>
        private readonly CancellationTokenSource _lifetime = new();

        private Process? _process;
        private int _adopted;
        private int _adoptedPid;
        private int _owned;
        private bool _stopping;
        private string? _currentActivity;

        // ------------------------------------------------------------ restart
        //
        // Two things already supervise this child:
        //
        //   * the container (``restart: unless-stopped``) covers the case
        //     where the whole API process dies;
        //   * ``WorkerSupervisor.HeartbeatTickAsync`` polls every
        //     ``Workers:HeartbeatSeconds`` (15 s in production) and relaunches
        //     a dead *automatic* worker, rate-limited to 5 starts per 10
        //     minutes (event ``recover``).
        //
        // What the watchdog cannot do is react to the exit itself: a child
        // that dies right after a tick would sit dead for up to 15 s. This
        // block closes that blind spot - the exit event schedules a restart
        // with exponential backoff (5s -> 300s), reset after a healthy run,
        // so recovery starts at +5 s rather than somewhere inside the next
        // tick. Both paths funnel through ``_owned``: whichever wins the
        // CompareExchange spawns the child and the other stands down silently,
        // so they can never double-start (verified both ways in production on
        // 2026-10-08 - see docs/DEPLOYMENT.md "Restart supervision").
        private int _restartAttempts;
        private DateTimeOffset _childStartedAt = DateTimeOffset.UtcNow;
        private Task? _pendingRestart;

        /// <summary>A run at least this long counts as healthy.</summary>
        private static readonly TimeSpan HealthyRun = TimeSpan.FromMinutes(5);

        private const int FirstRestartDelaySeconds = 5;
        private const int MaxRestartDelaySeconds = 300;

        /// <summary>Monitor generations: only the newest monitor may act.</summary>
        private int _monitorGeneration;

        private string? _runId;
        private DateTimeOffset _runStartedAt = DateTimeOffset.UtcNow;

        private bool _captureOneShot;
        private readonly List<string> _oneShotPlain = new();
        private readonly object _oneShotGate = new();

        public ImapWorkerHost(
            IWorkerStore store,
            IOptions<WorkerOptions> options,
            IServiceScopeFactory scopeFactory,
            ILogger<ImapWorkerHost> logger)
        {
            _store = store;
            _options = options.Value;
            _imap = _options.Imap;
            _scopeFactory = scopeFactory;
            _logger = logger;
            _pipeTask = Task.Run(() => ConsumeAsync(CancellationToken.None));
        }

        public string Worker => Workers.Imap;
        public string DisplayName => "IMAP WATCHER";
        public string Description => "Watching placement mailbox";
        public string HistoryScript => ScriptName;
        public bool IsOwned => Volatile.Read(ref _owned) == 1;
        public string? CurrentActivity => _currentActivity;

        // -------------------------------------------------------------- start

        public async Task StartAsync(CancellationToken ct)
        {
            // Idempotent: ten Starts still leave exactly one watcher.
            if (Interlocked.CompareExchange(ref _owned, 1, 0) != 0) return;

            _stopping = false;
            _currentActivity = "Starting the IMAP watcher";

            try
            {
                await _store.SetStateAsync(Worker, WorkerStates.Starting, null, ct: ct);
                await ClearStaleFlagsAsync(ct);

                await _store.AppendAsync(Worker, "INFO", "starting",
                    $"Launching {_imap.Script} with {_imap.PythonExecutable}",
                    ct: ct);

                var process = StartProcess(DaemonArgs());
                _process = process;
                _runStartedAt = DateTimeOffset.UtcNow;
                _childStartedAt = DateTimeOffset.UtcNow;

                var exitedEarly = await Task.Run(() => process.WaitForExit((int)StartupProbe.TotalMilliseconds), ct);
                if (exitedEarly)
                {
                    await DrainPipeAsync(TimeSpan.FromSeconds(3));
                    await HandleEarlyExitAsync(process.ExitCode, ct);
                    return;
                }

                // The watcher writes its status file before it starts sweeping,
                // so this is proof the process we spawned is the one running.
                var acknowledged = await WaitForAsync(
                    () => ReadStatus()?.Pid == process.Id,
                    TimeSpan.FromSeconds(60), ct);
                await DrainPipeAsync(TimeSpan.FromSeconds(2));

                if (!acknowledged)
                {
                    await _store.AppendAsync(Worker, "WARN", "no_status",
                        "The watcher is running but has not reported a status file yet — " +
                        "its state will be picked up as soon as it does",
                        ct: ct);
                }
                else
                {
                    var status = ReadStatus();
                    if (status is not null) await ApplyStatusAsync(status, ct);
                }

                _runId = BeginRun("system (imap watcher worker)",
                    $"start {_imap.Script}", WorkerTriggers.Startup);

                StartMonitor();
            }
            catch (Exception ex)
            {
                Volatile.Write(ref _owned, 0);
                _process = null;
                _currentActivity = null;
                _logger.LogError(ex, "Starting the IMAP watcher failed");
                await SafeSetStateAsync(WorkerStates.Failed, ex.Message);
                await SafeAppendAsync("ERROR", "start_failed", $"Start failed: {ex.Message}");
                throw;
            }
        }

        /// <summary>
        /// Exit codes the CLI defines: 0 clean, 1 cycle failed, 3 another
        /// instance holds the lock, 4 IMAP authentication failed.
        /// </summary>
        private async Task HandleEarlyExitAsync(int exitCode, CancellationToken ct)
        {
            _currentActivity = null;

            if (exitCode == 3)
            {
                await AdoptExistingAsync(ct);
                return;
            }

            var reason = exitCode switch
            {
                0 => "the watcher exited immediately without reporting a problem",
                1 => "the watch cycle failed",
                4 => "IMAP authentication failed — check IMAP_EMAIL / IMAP_APP_PASSWORD in placement_pipeline/.env",
                _ => $"the watcher exited with code {exitCode}"
            };

            Volatile.Write(ref _owned, 0);
            _process = null;
            await _store.SetStateAsync(Worker, WorkerStates.Failed, reason, ct: ct);
            await _store.AppendAsync(Worker, "ERROR", "start_failed",
                $"Could not start the watcher: {reason}", ct: ct);
        }

        /// <summary>
        /// A watcher started outside this API already holds the lock. Take
        /// supervision of it rather than starting a second one — the alternative
        /// would be two processes draining the same PENDING queue, which the
        /// processing path has no cross-process guard against.
        /// </summary>
        private async Task AdoptExistingAsync(CancellationToken ct)
        {
            Volatile.Write(ref _owned, 1);
            Interlocked.Exchange(ref _adopted, 1);
            _process = null;

            await _store.AppendAsync(Worker, "WARN", "adopted",
                "An IMAP watcher started outside this API already holds the instance lock — " +
                "supervising that process instead of starting a second one",
                ct: ct);

            // The refusal above overwrote the shared status file with this
            // attempt's own record; ignore it until the live watcher rewrites
            // it at the end of its current cycle.
            var status = ReadStatus();
            if (status is null ||
                string.Equals(status.State, "refused", StringComparison.OrdinalIgnoreCase))
            {
                await _store.SetStateAsync(Worker, WorkerStates.Starting,
                    "Adopting an existing watcher — waiting for it to report status",
                    ct: ct);
            }
            else
            {
                await ApplyStatusAsync(status, ct);
            }

            _runId = BeginRun("system (imap watcher worker)",
                "adopted an existing watcher instance", WorkerTriggers.Startup);
            StartMonitor();
        }

        // --------------------------------------------------------------- stop

        public async Task StopAsync(CancellationToken ct)
        {
            _stopping = true;
            _currentActivity = "Stopping the IMAP watcher";

            var child = _process;
            var adopted = Volatile.Read(ref _adopted) == 1;

            if (child is null && !adopted)
            {
                Volatile.Write(ref _owned, 0);
                _currentActivity = null;
                return;
            }

            // Ask nicely: the watcher finishes the operation in flight, writes
            // its status, releases the kernel lock and exits 0.
            WriteFlag(_imap.ResolveStopPath(), "stop");

            if (child is not null)
            {
                var exited = await Task.Run(
                    () => child.WaitForExit(_imap.StopTimeoutSeconds * 1000), ct);
                await DrainPipeAsync(TimeSpan.FromSeconds(3));

                if (!exited)
                {
                    await _store.AppendAsync(Worker, "WARN", "force_kill",
                        $"The watcher did not exit within {_imap.StopTimeoutSeconds}s — forcing it to stop",
                        ct: ct);
                    TryKill(child);
                    exited = await Task.Run(() => child.WaitForExit(10_000), ct);
                    if (!exited)
                        throw new TimeoutException("The watcher could not be stopped");
                }

                var code = child.ExitCode;
                if (code != 0)
                    _logger.LogInformation("Watcher exited with code {Code} during stop", code);
            }
            else
            {
                var confirmed = await WaitForAsync(
                    () => ReadStatus()?.State == "stopped" || !AdoptedLooksAlive(),
                    TimeSpan.FromSeconds(_imap.StopTimeoutSeconds), ct);

                if (!confirmed)
                {
                    // Last resort: signal the process directly. Only reachable
                    // when it ignored the stop flag for the whole timeout.
                    if (_adoptedPid > 0 && IsProcessAlive(_adoptedPid)) TryKillPid(_adoptedPid);
                    confirmed = await WaitForAsync(
                        () => !AdoptedLooksAlive(), TimeSpan.FromSeconds(10), ct);
                    if (!confirmed)
                        throw new TimeoutException("The adopted watcher could not be confirmed stopped");
                }
            }

            FinishRun(_runId, "completed", "Watcher stopped", null, null,
                DateTimeOffset.UtcNow - _runStartedAt);
            _runId = null;

            _process = null;
            Interlocked.Exchange(ref _adopted, 0);
            _adoptedPid = 0;
            Volatile.Write(ref _owned, 0);
            _currentActivity = null;
        }

        // ----------------------------------------------------------- run now

        public async Task RunOnceAsync(string? triggeredBy, CancellationToken ct)
        {
            var actor = string.IsNullOrWhiteSpace(triggeredBy)
                ? "system (imap watcher worker)"
                : triggeredBy!;
            var previous = (await _store.GetStatusAsync(Worker, ct))?.State
                ?? WorkerStates.Stopped;

            if (IsOwned)
            {
                // A watcher is already live: ask IT to sweep. Spawning a second
                // process here would race run_processing, which is guarded only
                // by a lock this process already holds.
                await RequestReconcileAsync(actor, ct);
                return;
            }

            await _store.SetStateAsync(Worker, WorkerStates.Reconciling, null, ct: ct);
            try
            {
                await RunOneShotAsync(actor, ct);
                // Run Now does not start a worker: report what is really left running.
                await _store.SetStateAsync(Worker,
                    IsOwned ? WorkerStates.Running : WorkerStates.Stopped, null, ct: ct);
            }
            catch
            {
                if (!IsOwned)
                    await _store.SetStateAsync(Worker, previous, null, ct: ct);
                throw;
            }
        }

        /// <summary>Live watcher: drop the reconcile flag and wait for the real result.</summary>
        private async Task RequestReconcileAsync(string actor, CancellationToken ct)
        {
            var path = _imap.ResolveReconcilePath();
            var before = ReadStatus()?.ReconciledAt;

            await _store.AppendAsync(Worker, "INFO", "reconcile_requested",
                $"Reconcile requested by {actor} — asking the running watcher to sweep now",
                ct: ct);

            WriteFlag(path, "reconcile");

            var accepted = await WaitForAsync(
                () => !File.Exists(path),
                TimeSpan.FromSeconds(_imap.ReconcileAckSeconds), ct);

            if (!accepted)
            {
                await _store.AppendAsync(Worker, "WARN", "reconcile_pending",
                    $"The watcher has not accepted the reconcile request within " +
                    $"{_imap.ReconcileAckSeconds}s — it will be handled on its next cycle",
                    ct: ct);
                return;
            }

            var finished = await WaitForAsync(() =>
                {
                    var reconciledAt = ReadStatus()?.ReconciledAt;
                    return reconciledAt is not null && reconciledAt != before;
                },
                TimeSpan.FromSeconds(_imap.ReconcileTimeoutSeconds), ct);

            if (!finished)
            {
                await _store.AppendAsync(Worker, "WARN", "reconcile_timeout",
                    $"The reconcile pass did not report a result within " +
                    $"{_imap.ReconcileTimeoutSeconds}s — the watcher is still running",
                    ct: ct);
                return;
            }

            await AppendReconcileResultAsync(ct);
        }

        private async Task AppendReconcileResultAsync(CancellationToken ct)
        {
            var status = ReadStatus();
            var summary = status?.LastReconcile;
            if (summary is null)
            {
                await _store.AppendAsync(Worker, "INFO", "reconcile_done",
                    "Reconcile pass finished", ct: ct);
                return;
            }

            await _store.AppendAsync(Worker, "INFO", "reconcile_done",
                $"Reconcile pass finished — {RenderSummary(summary.Value)}", ct: ct);
            await _store.SuccessAsync(Worker, SnapshotMetrics(), ct: ct);
        }

        /// <summary>Not running: one locked process sweeps, then runs one cycle.</summary>
        private async Task RunOneShotAsync(string actor, CancellationToken ct)
        {
            lock (_oneShotGate) { _oneShotPlain.Clear(); }
            _captureOneShot = true;

            var runId = BeginRun(actor,
                "python scripts/watch_mail.py --once --reconcile", WorkerTriggers.Manual);
            var startedAt = DateTimeOffset.UtcNow;

            try
            {
                await _store.AppendAsync(Worker, "INFO", "run_started",
                    $"Reconciling the mailbox and the pending queue (by {actor})", ct: ct);

                var process = StartProcess(new[]
                {
                    _imap.Script, "--once", "--reconcile"
                });

                var exited = await Task.Run(() => process.WaitForExit(15 * 60_000), ct);
                if (!exited)
                {
                    TryKill(process);
                    throw new TimeoutException("The reconcile run did not finish within 15 minutes");
                }

                process.WaitForExit(); // flush the async readers
                await DrainPipeAsync(TimeSpan.FromSeconds(5));

                var code = process.ExitCode;
                List<string> plain;
                lock (_oneShotGate) { plain = new List<string>(_oneShotPlain); }

                if (code != 0)
                {
                    var detail = plain.Count > 0
                        ? Truncate(string.Join(" | ", plain), 800)
                        : $"exit code {code}";
                    var message = code switch
                    {
                        3 => "Another watcher instance is already running — nothing was executed",
                        4 => $"IMAP authentication failed — {detail}",
                        _ => $"The reconcile run failed — {detail}"
                    };

                    FinishRun(runId, "failed", message, null, detail,
                        DateTimeOffset.UtcNow - startedAt, ToOutputLines(plain));
                    await SafeSetStateAsync(WorkerStates.Failed, message);
                    await SafeAppendAsync("ERROR", "run_failed", message);
                    throw new InvalidOperationException(message);
                }

                var counters = TryParseSummary(plain);
                var summaryText = counters is null
                    ? "Reconcile run completed"
                    : $"Reconcile run completed — {RenderSummary(counters.Value)}";

                FinishRun(runId, "completed", summaryText, counters, null,
                    DateTimeOffset.UtcNow - startedAt, ToOutputLines(plain));
                await _store.AppendAsync(Worker, "INFO", "run_completed", summaryText, ct: ct);
                await _store.SuccessAsync(Worker, SnapshotMetrics(), ct: ct);
            }
            finally
            {
                _captureOneShot = false;
                lock (_oneShotGate) { _oneShotPlain.Clear(); }
            }
        }

        // ------------------------------------------------------------ metrics

        public object? SnapshotMetrics()
        {
            var status = ReadStatus();
            var metrics = new Dictionary<string, object?>
            {
                ["currentActivity"] = _currentActivity,
                ["watcherState"] = status?.State,
                ["pid"] = status?.Pid ?? (_process is { } p && !p.HasExited ? p.Id : null),
                ["cycles"] = status?.Cycles,
                ["watcherStartedAt"] = status?.StartedAt,
                ["watcherUpdatedAt"] = status?.UpdatedAt,
                ["watcherLastError"] = status?.Error,
                ["lastReconcileAt"] = status?.ReconciledAt,
                ["lastReconcile"] = status?.LastReconcile,
                ["lastCycle"] = status?.Last,
                ["ownership"] = Volatile.Read(ref _adopted) == 1 ? "adopted" : "child",
                ["restartAttempts"] = _restartAttempts
            };
            return metrics;
        }

        // ------------------------------------------------------------ monitor

        private void StartMonitor()
        {
            var generation = Interlocked.Increment(ref _monitorGeneration);
            _ = Task.Run(() => MonitorAsync(generation));
        }

        private async Task MonitorAsync(int generation)
        {
            var interval = TimeSpan.FromSeconds(Math.Max(1, _imap.StatusPollSeconds));

            // The state published during start-up is the baseline: only a
            // genuine CHANGE is worth a state transition and a log line.
            var lastState = MapWatcherState(ReadStatus()?.State);

            while (IsCurrentGeneration(generation) && !_lifetime.IsCancellationRequested)
            {
                try
                {
                    await Task.Delay(interval);
                }
                catch (OperationCanceledException)
                {
                    break;
                }

                try
                {
                    var child = _process;
                    if (child is not null)
                    {
                        bool exited;
                        try { exited = child.HasExited; }
                        catch { exited = true; }

                        if (exited)
                        {
                            await HandleChildExitAsync(child);
                            break;
                        }
                    }
                    else if (Volatile.Read(ref _adopted) == 1)
                    {
                        if (!AdoptedLooksAlive())
                        {
                            await HandleAdoptedGoneAsync();
                            break;
                        }
                    }
                    else
                    {
                        break; // ownership was released elsewhere
                    }

                    var status = ReadStatus();
                    if (status is null) continue;

                    // Never adopt the pid from a refusal record: that record was
                    // written by OUR failed probe, whose process is already dead.
                    if (Volatile.Read(ref _adopted) == 1 &&
                        status.State is not null &&
                        !string.Equals(status.State, "refused", StringComparison.OrdinalIgnoreCase))
                    {
                        _adoptedPid = status.Pid ?? _adoptedPid;
                    }

                    var mapped = MapWatcherState(status.State);
                    if (mapped is null || mapped == lastState) continue;

                    lastState = mapped;
                    await _store.SetStateAsync(Worker, mapped,
                        string.IsNullOrWhiteSpace(status.Error) ? null : status.Error);
                    await _store.AppendAsync(Worker,
                        mapped == WorkerStates.Degraded ? "WARN" : "INFO",
                        "watcher_state",
                        $"The watcher reported state \"{status.State}\" → {mapped}");
                }
                catch (Exception ex)
                {
                    if (IsCurrentGeneration(generation)) _logger.LogWarning(ex, "IMAP monitor tick failed");
                }
            }
        }

        private bool IsCurrentGeneration(int generation) =>
            Volatile.Read(ref _monitorGeneration) == generation;

        private async Task HandleChildExitAsync(Process child)
        {
            if (_stopping) return; // StopAsync owns the state from here

            int code;
            try { code = child.ExitCode; }
            catch { code = -1; }

            Volatile.Write(ref _owned, 0);
            _process = null;
            _currentActivity = null;

            var reason = code switch
            {
                0 => "The watcher exited on its own (exit code 0) without a stop being requested",
                3 => "Another watcher instance started and could not take the lock",
                4 => "IMAP authentication failed — check IMAP_EMAIL / IMAP_APP_PASSWORD in placement_pipeline/.env",
                _ => $"The watcher exited unexpectedly with code {code}"
            };

            FinishRun(_runId, code == 0 ? "completed" : "failed", reason, null, reason,
                DateTimeOffset.UtcNow - _runStartedAt);
            _runId = null;

            await SafeSetStateAsync(WorkerStates.Failed, reason);
            await SafeAppendAsync(code == 0 ? "WARN" : "ERROR", "watcher_exited", reason);

            ScheduleRestart("child exit");
        }

        /// <summary>
        /// Bring an unexpectedly dead watcher back up, without waiting for the
        /// next <c>WorkerSupervisor</c> heartbeat tick (up to 15 s away).
        /// Deliberately never gives up: the backoff caps at 5 minutes, so a
        /// watcher that died for a fixable reason (bad key, transient IMAP
        /// error) heals itself once the reason is gone, instead of waiting for
        /// a human to notice a Failed worker hours later.
        ///
        /// This is a <b>backstop, not the primary supervisor</b>:
        /// <c>WorkerSupervisor.AttemptRecoveryAsync</c> runs on a timer and
        /// usually gets there first. If it already claimed <c>_owned</c>, this
        /// method stands down without logging - only one of the two ever
        /// starts the child.
        /// </summary>
        private void ScheduleRestart(string cause)
        {
            if (_stopping || _lifetime.IsCancellationRequested) return;
            if (Volatile.Read(ref _owned) != 0) return; // already owned again
            if (_pendingRestart is { IsCompleted: false }) return; // already scheduled

            // A run that lasted long enough starts the backoff from scratch,
            // so one crash after a healthy week does not inherit last week's
            // delay - and a crash loop still backs off to 5 minutes.
            if (DateTimeOffset.UtcNow - _childStartedAt >= HealthyRun)
                _restartAttempts = 0;

            _restartAttempts++;
            var delay = RestartDelaySeconds(_restartAttempts);
            _pendingRestart = Task.Run(() => RestartAsync(delay, cause));
        }

        private static int RestartDelaySeconds(int attempt) =>
            Math.Min(MaxRestartDelaySeconds,
                     FirstRestartDelaySeconds << Math.Min(Math.Max(attempt - 1, 0), 6));

        private async Task RestartAsync(int delaySeconds, string cause)
        {
            try
            {
                await Task.Delay(TimeSpan.FromSeconds(delaySeconds), _lifetime.Token);
            }
            catch (OperationCanceledException)
            {
                return;
            }

            if (_stopping || _lifetime.IsCancellationRequested) return;
            if (Volatile.Read(ref _owned) != 0) return;

            await SafeAppendAsync("WARN", "watcher_restarting",
                $"The watcher stopped ({cause}); restarting it " +
                $"{delaySeconds}s later (attempt {_restartAttempts})");

            try
            {
                await StartAsync(CancellationToken.None);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "IMAP watcher auto-restart failed");
            }

            if (Volatile.Read(ref _owned) == 1)
            {
                await SafeAppendAsync("INFO", "watcher_recovered",
                    "The watcher is running again — polling resumed");
                return;
            }

            // StartAsync refused or failed and released ownership. Try again
            // with a longer delay rather than staying dead. This task is the
            // one stored in _pendingRestart, so it is reassigned here instead
            // of going through ScheduleRestart (which would see it running).
            _restartAttempts++;
            var next = RestartDelaySeconds(_restartAttempts);
            _pendingRestart = Task.Run(() => RestartAsync(next, cause));
        }

        private async Task HandleAdoptedGoneAsync()
        {
            Volatile.Write(ref _owned, 0);
            Interlocked.Exchange(ref _adopted, 0);
            _adoptedPid = 0;
            _currentActivity = null;

            var stopped = ReadStatus()?.State == "stopped";
            var reason = stopped
                ? "The adopted watcher stopped"
                : "The adopted watcher stopped reporting status — it is no longer running";

            FinishRun(_runId, stopped ? "completed" : "failed", reason, null,
                stopped ? null : reason, DateTimeOffset.UtcNow - _runStartedAt);
            _runId = null;

            await _store.SetStateAsync(Worker,
                stopped ? WorkerStates.Stopped : WorkerStates.Failed, reason);
            await _store.AppendAsync(Worker, stopped ? "INFO" : "ERROR",
                "watcher_lost", reason);

            // An adopted watcher dying unexpectedly is the same supervision
            // gap as a child dying: take ownership back and start our own
            // (the kernel lock still guarantees exactly one instance). An
            // operator-requested stop is left alone.
            if (!stopped) ScheduleRestart("adopted watcher lost");
        }

        private bool AdoptedLooksAlive()
        {
            if (Volatile.Read(ref _adopted) != 1) return false;

            if (_adoptedPid > 0) return IsProcessAlive(_adoptedPid);

            // No trustworthy pid yet (our own refusal overwrote the file):
            // a status record that keeps being rewritten is the proof of life.
            var status = ReadStatus();
            if (status is null || status.State is null) return false;
            return status.UpdatedAtTimestamp is DateTimeOffset updated &&
                   (DateTimeOffset.UtcNow - updated).TotalSeconds
                       <= _imap.StatusStaleSeconds;
        }

        // ------------------------------------------------------------ process

        private Process StartProcess(IReadOnlyList<string> args)
        {
            var psi = new ProcessStartInfo
            {
                FileName = _imap.PythonExecutable,
                WorkingDirectory = _imap.WorkingDirectory,
                UseShellExecute = false,
                CreateNoWindow = true,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                StandardOutputEncoding = Encoding.UTF8,
                StandardErrorEncoding = Encoding.UTF8
            };
            foreach (var arg in args) psi.ArgumentList.Add(arg);

            var process = new Process { StartInfo = psi };
            process.OutputDataReceived += (_, e) =>
            {
                if (e.Data is null) return;
                Enqueue(false, e.Data);
            };
            process.ErrorDataReceived += (_, e) =>
            {
                if (e.Data is null) return;
                Enqueue(true, e.Data);
            };

            if (!process.Start())
                throw new InvalidOperationException(
                    $"{_imap.PythonExecutable} did not start — check the configured path");

            process.BeginOutputReadLine();
            process.BeginErrorReadLine();
            return process;
        }

        private List<string> DaemonArgs()
        {
            var args = new List<string> { _imap.Script };
            if (_imap.PollSeconds > 0)
            {
                args.Add("--interval");
                args.Add(_imap.PollSeconds.ToString());
            }
            return args;
        }

        private void Enqueue(bool error, string text)
        {
            Interlocked.Increment(ref _pipeQueued);
            try
            {
                _pipe.Writer.WriteAsync((error, text)).AsTask().GetAwaiter().GetResult();
            }
            catch (Exception ex)
            {
                Interlocked.Increment(ref _pipeProcessed);
                _logger.LogDebug(ex, "Could not queue watcher output");
            }
        }

        private async Task ConsumeAsync(CancellationToken token)
        {
            var reader = _pipe.Reader;
            try
            {
                while (await reader.WaitToReadAsync(token))
                {
                    while (reader.TryRead(out var item))
                    {
                        try
                        {
                            if (item.Err) await HandleStderrAsync(item.Text);
                            else await HandleStdoutAsync(item.Text);
                        }
                        catch (Exception ex)
                        {
                            _logger.LogWarning(ex, "Could not record a watcher log line");
                        }
                        finally
                        {
                            Interlocked.Increment(ref _pipeProcessed);
                        }
                    }
                }
            }
            catch (OperationCanceledException) { }
        }

        private async Task HandleStdoutAsync(string line)
        {
            if (string.IsNullOrWhiteSpace(line)) return;

            if (TryParseEvent(line, out var ts, out var level, out var evt, out var message))
            {
                await _store.AppendAsync(Worker, MapSeverity(level), evt, message, null, ts);
                return;
            }

            // Not a structured event: either plain output or the pretty-printed
            // cycle summary. During a Run Now it is kept aside so the summary can
            // be reported as real counters instead of a wall of JSON fragments.
            if (_captureOneShot)
            {
                lock (_oneShotGate) { _oneShotPlain.Add(line); }
                return;
            }

            await _store.AppendAsync(Worker, "INFO", "stdout", Truncate(line));
        }

        private async Task HandleStderrAsync(string line)
        {
            if (string.IsNullOrWhiteSpace(line)) return;

            if (_captureOneShot)
            {
                lock (_oneShotGate) { _oneShotPlain.Add(line); }
            }

            var severity = line.Contains("FATAL", StringComparison.OrdinalIgnoreCase) ||
                           line.Contains("Traceback", StringComparison.OrdinalIgnoreCase) ||
                           line.Contains("Error", StringComparison.OrdinalIgnoreCase)
                ? "ERROR"
                : "WARN";

            await _store.AppendAsync(Worker, severity, "stderr", Truncate(line));
        }

        // ------------------------------------------------------------ parsing

        private static bool TryParseEvent(string line, out DateTimeOffset ts,
            out string level, out string evt, out string message)
        {
            ts = DateTimeOffset.UtcNow;
            level = "INFO";
            evt = "log";
            message = line;

            try
            {
                using var doc = JsonDocument.Parse(line);
                if (doc.RootElement.ValueKind != JsonValueKind.Object) return false;
                var root = doc.RootElement;

                if (!root.TryGetProperty("level", out var lvl) || lvl.ValueKind != JsonValueKind.String ||
                    !root.TryGetProperty("event", out var ev) || ev.ValueKind != JsonValueKind.String)
                    return false;

                level = lvl.GetString() ?? "INFO";
                evt = ev.GetString() ?? "log";

                if (root.TryGetProperty("ts", out var t) && t.ValueKind == JsonValueKind.String &&
                    DateTimeOffset.TryParse(t.GetString(), out var parsed))
                    ts = parsed;

                var fields = new List<string>();
                string? error = null;
                foreach (var prop in root.EnumerateObject())
                {
                    if (prop.Name is "ts" or "level" or "event") continue;
                    if (prop.Name == "error" && prop.Value.ValueKind == JsonValueKind.String)
                    {
                        error = prop.Value.GetString();
                        continue;
                    }
                    fields.Add($"{prop.Name}={Scalar(prop.Value)}");
                }

                message = fields.Count > 0
                    ? string.Join(" ", fields)
                    : evt;
                if (!string.IsNullOrWhiteSpace(error))
                    message = $"{message} · {Truncate(error!, 800)}";

                return true;
            }
            catch (JsonException)
            {
                return false;
            }
        }

        private static string Scalar(JsonElement value) => value.ValueKind switch
        {
            JsonValueKind.String => Truncate(value.GetString() ?? "", 300),
            JsonValueKind.Null => "",
            JsonValueKind.Object or JsonValueKind.Array =>
                Truncate(value.GetRawText(), 300),
            _ => value.GetRawText()
        };

        private static string MapSeverity(string level) =>
            level.ToUpperInvariant() switch
            {
                "DEBUG" => "DEBUG",
                "WARNING" or "WARN" => "WARN",
                "ERROR" or "CRITICAL" or "FATAL" => "ERROR",
                _ => "INFO"
            };

        private static string? MapWatcherState(string? state) => state switch
        {
            "running" or "idle" => WorkerStates.Running,
            "reconciling" => WorkerStates.Reconciling,
            "backoff" => WorkerStates.Degraded,
            "failed" or "refused" => WorkerStates.Failed,
            "stopped" => WorkerStates.Stopped,
            _ => null // unknown: report nothing rather than guess
        };

        // ------------------------------------------------------- status file

        private WatcherStatus? ReadStatus()
        {
            try
            {
                var path = _imap.ResolveStatusPath();
                if (!File.Exists(path)) return null;

                using var doc = JsonDocument.Parse(File.ReadAllText(path, Encoding.UTF8));
                if (doc.RootElement.ValueKind != JsonValueKind.Object) return null;
                var root = doc.RootElement;

                var status = new WatcherStatus
                {
                    State = Str(root, "state"),
                    Pid = Int(root, "pid"),
                    Cycles = Long(root, "cycles"),
                    Error = Str(root, "error"),
                    StartedAt = Str(root, "started_at"),
                    UpdatedAt = Str(root, "updated_at"),
                    ReconciledAt = Str(root, "reconciled_at")
                };

                if (root.TryGetProperty("last", out var last) && last.ValueKind == JsonValueKind.Object)
                    status.Last = last.Clone();
                if (root.TryGetProperty("last_reconcile", out var rec) &&
                    rec.ValueKind == JsonValueKind.Object)
                    status.LastReconcile = rec.Clone();

                return status;
            }
            catch (Exception ex)
            {
                _logger.LogDebug(ex, "Could not read the watcher status file");
                return null;
            }

            static string? Str(JsonElement e, string name) =>
                e.TryGetProperty(name, out var v) && v.ValueKind == JsonValueKind.String
                    ? v.GetString() : null;

            static int? Int(JsonElement e, string name) =>
                e.TryGetProperty(name, out var v) && v.ValueKind == JsonValueKind.Number
                    ? v.GetInt32() : null;

            static long? Long(JsonElement e, string name) =>
                e.TryGetProperty(name, out var v) && v.ValueKind == JsonValueKind.Number
                    ? v.GetInt64() : null;
        }

        private sealed class WatcherStatus
        {
            public string? State;
            public int? Pid;
            public long? Cycles;
            public string? Error;
            public string? StartedAt;
            public string? UpdatedAt;
            public string? ReconciledAt;
            public JsonElement? Last;
            public JsonElement? LastReconcile;

            public DateTimeOffset? UpdatedAtTimestamp =>
                DateTimeOffset.TryParse(UpdatedAt, out var t) ? t : null;
        }

        private async Task ApplyStatusAsync(WatcherStatus status, CancellationToken ct)
        {
            var mapped = MapWatcherState(status.State);
            if (mapped is null) return;

            await _store.SetStateAsync(Worker, mapped,
                string.IsNullOrWhiteSpace(status.Error) ? null : status.Error, ct: ct);
        }

        // --------------------------------------------------------- flag files

        private async Task ClearStaleFlagsAsync(CancellationToken ct)
        {
            foreach (var (path, label) in new[]
            {
                (_imap.ResolveStopPath(), "stop"),
                (_imap.ResolveReconcilePath(), "reconcile")
            })
            {
                try
                {
                    if (!File.Exists(path)) continue;
                    File.Delete(path);
                    await _store.AppendAsync(Worker, "INFO", "stale_flag",
                        $"A leftover {label} request from a previous run was cleared before starting",
                        ct: ct);
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Could not clear the {Label} flag", label);
                }
            }
        }

        private void WriteFlag(string path, string label)
        {
            try
            {
                var directory = Path.GetDirectoryName(path);
                if (!string.IsNullOrEmpty(directory)) Directory.CreateDirectory(directory);
                File.WriteAllText(path, label + "\n");
            }
            catch (Exception ex)
            {
                throw new InvalidOperationException($"Could not write the {label} request: {ex.Message}", ex);
            }
        }

        // ------------------------------------------------------------ helpers

        private async Task<bool> WaitForAsync(Func<bool> condition, TimeSpan timeout, CancellationToken ct)
        {
            var deadline = DateTime.UtcNow + timeout;
            while (DateTime.UtcNow < deadline)
            {
                if (condition()) return true;
                try
                {
                    await Task.Delay(TimeSpan.FromMilliseconds(500), ct);
                }
                catch (OperationCanceledException)
                {
                    break;
                }
            }
            return condition();
        }

        private async Task DrainPipeAsync(TimeSpan timeout)
        {
            var deadline = DateTime.UtcNow + timeout;
            while (DateTime.UtcNow < deadline)
            {
                if (Interlocked.Read(ref _pipeQueued) == Interlocked.Read(ref _pipeProcessed))
                    return;
                try
                {
                    await Task.Delay(100);
                }
                catch (OperationCanceledException)
                {
                    return;
                }
            }
        }

        private void TryKill(Process process)
        {
            try
            {
                if (!process.HasExited) process.Kill(entireProcessTree: true);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Could not kill the watcher process");
            }
        }

        private void TryKillPid(int pid)
        {
            try
            {
                using var process = Process.GetProcessById(pid);
                if (!process.HasExited) process.Kill(entireProcessTree: true);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Could not kill watcher pid {Pid}", pid);
            }
        }

        private static bool IsProcessAlive(int pid)
        {
            if (pid <= 0) return false;
            try
            {
                using var process = Process.GetProcessById(pid);
                return !process.HasExited;
            }
            catch
            {
                return false;
            }
        }

        private static string Truncate(string value, int max = MaxMessageChars) =>
            string.IsNullOrEmpty(value) || value.Length <= max
                ? value
                : value.Substring(0, max) + " …";

        private static string RenderSummary(JsonElement summary)
        {
            var parts = new List<string>();
            foreach (var prop in summary.EnumerateObject())
            {
                if (prop.Value.ValueKind is JsonValueKind.Object or JsonValueKind.Array) continue;
                if (prop.Value.ValueKind == JsonValueKind.False) continue;
                if (prop.Value.ValueKind == JsonValueKind.Null) continue;
                parts.Add($"{prop.Name}={Scalar(prop.Value)}");
            }
            return string.Join(" ", parts);
        }

        private static JsonElement? TryParseSummary(IReadOnlyList<string> plain)
        {
            if (plain.Count == 0) return null;
            try
            {
                using var doc = JsonDocument.Parse(string.Join("\n", plain));
                return doc.RootElement.ValueKind == JsonValueKind.Object
                    ? doc.RootElement.Clone()
                    : null;
            }
            catch (JsonException)
            {
                return null;
            }
        }

        private static IEnumerable<ScriptOutputLine> ToOutputLines(IEnumerable<string> lines) =>
            lines.Select(line => new ScriptOutputLine
            {
                Time = DateTimeOffset.Now.ToString("HH:mm:ss"),
                Tone = "info",
                Text = Truncate(line, 1000)
            });

        // ----------------------------------------------------------- history

        private string? BeginRun(string username, string message, string trigger)
        {
            try
            {
                using var scope = _scopeFactory.CreateScope();
                var dataEntity = scope.ServiceProvider.GetRequiredService<DataEntity>();
                return AdminScriptRunLog.Begin(dataEntity, ScriptName, username, message, trigger);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Could not open the {Script} history row", ScriptName);
                return null;
            }
        }

        private void FinishRun(string? runId, string status, string message,
            object? counters, string? error, TimeSpan duration,
            IEnumerable<ScriptOutputLine>? output = null)
        {
            if (string.IsNullOrEmpty(runId)) return;
            try
            {
                using var scope = _scopeFactory.CreateScope();
                var dataEntity = scope.ServiceProvider.GetRequiredService<DataEntity>();
                AdminScriptRunLog.Finish(dataEntity, runId, status, message, counters,
                    output ?? Array.Empty<ScriptOutputLine>(), error,
                    (long)Math.Max(0, duration.TotalMilliseconds));
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Could not close the {Script} history row", ScriptName);
            }
        }

        private async Task SafeSetStateAsync(string state, string? error)
        {
            try
            {
                await _store.SetStateAsync(Worker, state, error);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Could not record watcher state {State}", state);
            }
        }

        private async Task SafeAppendAsync(string severity, string evt, string message)
        {
            try
            {
                await _store.AppendAsync(Worker, severity, evt, message);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Could not record watcher log line {Event}", evt);
            }
        }

        public void Dispose()
        {
            _lifetime.Cancel();

            var process = _process;
            if (process is not null)
            {
                TryKill(process);
                try { process.Dispose(); } catch { /* already gone */ }
                _process = null;
            }

            _pipe.Writer.TryComplete();
            _lifetime.Dispose();
        }
    }
}
