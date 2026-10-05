namespace JIITPlacement.Models
{
    /// <summary>
    /// Configuration for the three background workers. Paths only — no
    /// credentials. The IMAP watcher keeps its own secrets in
    /// <c>placement_pipeline/.env</c> and never receives them from here.
    /// </summary>
    public class WorkerOptions
    {
        public const string SectionName = "Workers";

        public ImapWorkerOptions Imap { get; set; } = new();

        /// <summary>Delay between automatic SuperSet sync passes.</summary>
        public int SupersetIntervalMinutes { get; set; } = 15;

        /// <summary>Delay between automatic matching passes.</summary>
        public int MatchingIntervalMinutes { get; set; } = 10;

        /// <summary>How often the watchdog proves liveness and looks for dead workers.</summary>
        public int HeartbeatSeconds { get; set; } = 15;
    }

    public class ImapWorkerOptions
    {
        /// <summary>Interpreter used to run the watcher. Must be on PATH or absolute.</summary>
        public string PythonExecutable { get; set; } = "python";

        /// <summary>
        /// Working directory of the placement pipeline (its <c>.env</c> lives here).
        /// Configuration always wins; this is only the fallback for a checkout that
        /// has not set it. Rather than naming one machine's drive layout, it walks
        /// up from the app's own directory until it finds the pipeline package.
        /// </summary>
        public string WorkingDirectory { get; set; } = ResolveWorkingDirectory();

        private static string ResolveWorkingDirectory()
        {
            // `services/placement_pipeline` is the consolidated layout;
            // `placement_pipeline` is kept so a pre-consolidation checkout still
            // resolves. `scripts` marks the real package rather than a directory
            // that merely happens to share its name.
            string[] candidates = { Path.Combine("services", "placement_pipeline"), "placement_pipeline" };

            for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
            {
                foreach (var candidate in candidates)
                {
                    var path = Path.Combine(dir.FullName, candidate);
                    if (Directory.Exists(Path.Combine(path, "scripts"))) return path;
                }
            }

            return Path.Combine(AppContext.BaseDirectory, "services", "placement_pipeline");
        }

        /// <summary>Watcher entry point, relative to <see cref="WorkingDirectory"/>.</summary>
        public string Script { get; set; } = @"scripts\watch_mail.py";

        /// <summary>How long a graceful stop waits before the process is forced.</summary>
        public int StopTimeoutSeconds { get; set; } = 90;

        /// <summary>Watcher poll interval in seconds; 0 keeps the .env default.</summary>
        public int PollSeconds { get; set; }

        /// <summary>Age at which the watcher's own status file is considered stale.</summary>
        public int StatusStaleSeconds { get; set; } = 180;

        /// <summary>Seconds to wait for the watcher to accept an on-demand reconcile.</summary>
        public int ReconcileAckSeconds { get; set; } = 120;

        /// <summary>Seconds to wait for an on-demand reconcile to finish.</summary>
        public int ReconcileTimeoutSeconds { get; set; } = 600;

        /// <summary>How often the status file is re-read while the watcher runs.</summary>
        public int StatusPollSeconds { get; set; } = 5;

        // Runtime file names, resolved against WorkingDirectory. They mirror the
        // constants in app/gmail/imap_watcher.py — if that file moves, these
        // move with it.
        public string StatusFile { get; set; } = ".imap_watcher_status.json";
        public string StopFile { get; set; } = ".imap_watcher.stop";
        public string ReconcileFile { get; set; } = ".imap_watcher.reconcile";

        public string ResolveStatusPath() => Resolve(StatusFile);
        public string ResolveStopPath() => Resolve(StopFile);
        public string ResolveReconcilePath() => Resolve(ReconcileFile);

        private string Resolve(string name) =>
            Path.IsPathRooted(name) ? name : Path.Combine(WorkingDirectory, name);
    }
}
