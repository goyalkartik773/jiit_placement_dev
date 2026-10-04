namespace JIITPlacement.Services
{
    /// <summary>
    /// One controllable background service (IMAP watcher, SuperSet sync,
    /// job matching).
    ///
    /// A host owns the mechanics of its worker; it never decides *whether* the
    /// worker should be running — that is the configured intent held in
    /// <c>admin_workers.desired_state</c>. This keeps "Automatic: ON but the
    /// worker is unhealthy" a representable, honest state.
    /// </summary>
    public interface IWorkerHost
    {
        /// <summary>Stable id: <c>imap</c> | <c>superset</c> | <c>matching</c>.</summary>
        string Worker { get; }

        /// <summary>Card title, e.g. "IMAP WATCHER".</summary>
        string DisplayName { get; }

        /// <summary>One-line role, e.g. "Watching placement mailbox".</summary>
        string Description { get; }

        /// <summary>
        /// <c>admin_script_runs.script</c> value used for this worker's
        /// execution history, so "Runs" can be served by the existing history
        /// query instead of a second table.
        /// </summary>
        string HistoryScript { get; }

        /// <summary>
        /// True only when THIS process currently has a live worker. This is
        /// the ownership fact the database row cannot provide on its own: a
        /// row that says RUNNING after the API restarted is stale, not proof.
        /// </summary>
        bool IsOwned { get; }

        /// <summary>Short human sentence of the current operation, or null.</summary>
        string? CurrentActivity { get; }

        /// <summary>
        /// Begin (or resume) automatic operation. MUST be idempotent: ten
        /// calls leave exactly one worker. Implementations publish their own
        /// state transitions (STARTING -> RECONCILING -> RUNNING).
        /// </summary>
        Task StartAsync(CancellationToken ct);

        /// <summary>
        /// Graceful stop: refuse new work, finish the current unit where
        /// possible, persist state, release locks, then report STOPPED.
        /// Must not leave rows half-written.
        /// </summary>
        Task StopAsync(CancellationToken ct);

        /// <summary>
        /// One immediate pass (reconcile first, then one unit of work) used by
        /// "Run Now". Reconciles so a manual run cannot miss anything.
        /// <paramref name="triggeredBy"/> is the admin who asked — recorded in
        /// execution history so a manual run is attributable.
        /// </summary>
        Task RunOnceAsync(string? triggeredBy, CancellationToken ct);

        /// <summary>
        /// Real observation counters to publish on the next heartbeat.
        /// Returns null when there is nothing new to report — never a guess.
        /// </summary>
        object? SnapshotMetrics();
    }
}
