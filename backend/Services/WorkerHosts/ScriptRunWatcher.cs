using JIITPlacement.Models;

namespace JIITPlacement.Services.WorkerHosts
{
    /// <summary>
    /// How one worker pass ended. <see cref="Skipped"/> matters: the pass did
    /// not run because another operation held the slot, which is not a
    /// failure and must not be recorded as one.
    /// </summary>
    public enum PassOutcome
    {
        Completed,
        Skipped,
        Failed
    }

    /// <summary>
    /// Outcome of waiting for an existing background script run.
    /// </summary>
    public sealed record ScriptRunOutcome(bool Completed, string? Error);

    /// <summary>
    /// Waits for one of the EXISTING admin script runs (job sync, offer sync)
    /// to finish, bridging the console lines it has already produced into the
    /// unified worker log.
    ///
    /// Deliberately read-only with respect to the script machinery: the sync
    /// and matching code keep their own persistence, progress counters and
    /// single-operation slot untouched — this only observes them. The wait is
    /// against an in-memory status object, so it costs no database traffic
    /// while a run is active.
    /// </summary>
    internal static class ScriptRunWatcher
    {
        private static readonly TimeSpan PollInterval = TimeSpan.FromMilliseconds(700);

        public static async Task<ScriptRunOutcome> WaitAsync(
            IWorkerStore store,
            string worker,
            Func<string?> readStatus,
            Func<IReadOnlyList<ScriptOutputLine>?> readOutput,
            Func<string?> readError,
            Func<string?> readMessage,
            CancellationToken ct)
        {
            var bridged = 0;
            string? lastMessage = null;

            while (!ct.IsCancellationRequested)
            {
                var status = readStatus();

                // Bridge every line the run has produced since the last tick.
                // A fresh run starts a NEW output list, so a count that went
                // backwards means the list was replaced - restart from zero
                // rather than silently skipping the new run entirely.
                var output = readOutput();
                if (output is not null)
                {
                    if (output.Count < bridged) bridged = 0;

                    for (var i = bridged; i < output.Count; i++)
                    {
                        var line = output[i];
                        if (string.IsNullOrWhiteSpace(line.Text)) continue;
                        await store.AppendAsync(worker, ToSeverity(line.Tone), "script",
                            line.Text, ct: ct);
                    }
                    bridged = output.Count;
                }

                var message = readMessage();
                if (!string.IsNullOrWhiteSpace(message) && message != lastMessage)
                {
                    lastMessage = message;
                    await store.AppendAsync(worker, "INFO", "progress", message, ct: ct);
                }

                if (status is not null &&
                    !string.Equals(status, "running", StringComparison.OrdinalIgnoreCase) &&
                    !string.Equals(status, "idle", StringComparison.OrdinalIgnoreCase))
                {
                    var error = readError();
                    if (!string.IsNullOrWhiteSpace(error))
                    {
                        await store.AppendAsync(worker, "ERROR", "script_failed",
                            $"Run failed: {error}", ct: ct);
                        return new ScriptRunOutcome(false, error);
                    }

                    return new ScriptRunOutcome(true, null);
                }

                try
                {
                    await Task.Delay(PollInterval, ct);
                }
                catch (OperationCanceledException)
                {
                    break;
                }
            }

            return new ScriptRunOutcome(false, "cancelled");
        }

        /// <summary>Map the existing script tones onto log severities.</summary>
        private static string ToSeverity(string? tone) => tone?.ToLowerInvariant() switch
        {
            "error" => "ERROR",
            "warn" => "WARN",
            "success" => "INFO",
            "cmd" or "step" => "INFO",
            _ => "INFO"
        };
    }
}
