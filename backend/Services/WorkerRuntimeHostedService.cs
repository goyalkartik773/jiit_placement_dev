using JIITPlacement.Models;

namespace JIITPlacement.Services
{
    /// <summary>
    /// The watchdog: resumes automatic workers when the API starts and keeps
    /// proving they are alive.
    ///
    /// This runs inside the API process and never depends on a browser. Closing
    /// the admin page, refreshing it or logging out changes nothing here — the
    /// page only observes and issues explicit commands.
    ///
    /// Shutdown stops the workers it owns gracefully (and leaves the desired
    /// state untouched), so the next start resumes them from
    /// <c>admin_workers.desired_state</c> rather than from an in-memory flag.
    /// </summary>
    public class WorkerRuntimeHostedService : BackgroundService
    {
        private readonly IWorkerSupervisor _supervisor;
        private readonly IWorkerStore _store;
        private readonly WorkerOptions _options;
        private readonly ILogger<WorkerRuntimeHostedService> _logger;

        public WorkerRuntimeHostedService(
            IWorkerSupervisor supervisor,
            IWorkerStore store,
            Microsoft.Extensions.Options.IOptions<WorkerOptions> options,
            ILogger<WorkerRuntimeHostedService> logger)
        {
            _supervisor = supervisor;
            _store = store;
            _options = options.Value;
            _logger = logger;
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            var interval = TimeSpan.FromSeconds(Math.Max(5, _options.HeartbeatSeconds));

            try
            {
                await _supervisor.ResumeAutomaticAsync(stoppingToken);
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
                return;
            }
            catch (Exception ex)
            {
                // One broken worker must not stop the others from resuming.
                _logger.LogError(ex, "Could not resume the automatic workers");
            }

            _logger.LogInformation(
                "Worker watchdog started ({Count} workers, heartbeat every {Seconds}s)",
                _supervisor.Hosts.Count, interval.TotalSeconds);

            while (!stoppingToken.IsCancellationRequested)
            {
                try
                {
                    await Task.Delay(interval, stoppingToken);
                }
                catch (OperationCanceledException)
                {
                    break;
                }

                try
                {
                    await _supervisor.HeartbeatTickAsync(stoppingToken);
                }
                catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
                {
                    break;
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Worker watchdog tick failed");
                }
            }
        }

        /// <summary>
        /// Graceful shutdown of what THIS process owns. The desired state is
        /// deliberately not touched: the API is restarting, not the admin
        /// switching the worker off, so the next start resumes it.
        /// </summary>
        public override async Task StopAsync(CancellationToken cancellationToken)
        {
            foreach (var host in _supervisor.Hosts)
            {
                if (!host.IsOwned) continue;

                try
                {
                    _logger.LogInformation("Stopping {Worker} for shutdown", host.Worker);
                    await host.StopAsync(cancellationToken);
                }
                catch (OperationCanceledException)
                {
                    // Shutting down anyway; the host's own cleanup already ran.
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Could not stop {Worker} cleanly during shutdown",
                        host.Worker);
                }
            }

            await base.StopAsync(cancellationToken);
        }
    }
}
