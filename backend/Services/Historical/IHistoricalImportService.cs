using JIITPlacement.Models.Historical;

namespace JIITPlacement.Services.Historical
{
    /// <summary>
    /// Imports a historical placement-season snapshot (CSV + JSON produced by
    /// <c>fetch_placement_data.py</c>) into the isolated <c>hist</c> schema.
    /// The live <c>public.*</c> tables and the 2026-27 ingestion pipeline are
    /// never read or written.  Runs are transactional and idempotent (re-running
    /// replaces that season's historical rows, nothing else).
    /// </summary>
    public interface IHistoricalImportService
    {
        /// <summary>Run the import for one season from a snapshot folder.</summary>
        Task<HistoricalImportResult> ImportAsync(HistoricalImportRequest request, CancellationToken ct = default);

        /// <summary>Most recent import log rows (newest first) for a season.</summary>
        Task<IReadOnlyList<HistoricalImportLogRow>> GetImportLogAsync(string? seasonId = null, int limit = 20);
    }

    /// <summary>One row of the import audit trail (counts only — no PII).</summary>
    public class HistoricalImportLogRow
    {
        public long Id { get; set; }
        public string SeasonId { get; set; } = string.Empty;
        public string? SourcePath { get; set; }
        public DateTimeOffset StartedAt { get; set; }
        public DateTimeOffset? FinishedAt { get; set; }
        public string Status { get; set; } = string.Empty;
        public string? SourceCounts { get; set; }
        public string? Inserted { get; set; }
        public string? Duplicates { get; set; }
        public string? Validation { get; set; }
        public string? Error { get; set; }
    }
}
