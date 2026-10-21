namespace JIITPlacement.Models.Historical
{
    /// <summary>
    /// Request to (re-)import a historical placement season from a snapshot
    /// folder produced by <c>fetch_placement_data.py</c>.  The folder must
    /// contain <c>csv/</c> and <c>raw/</c> sub-directories.
    /// </summary>
    public class HistoricalImportRequest
    {
        /// <summary>Server-local path to the snapshot folder (contains csv/ and raw/).</summary>
        public string SourcePath { get; set; } = string.Empty;

        /// <summary>Explicit season identifier, e.g. '202526'.</summary>
        public string SeasonId { get; set; } = "202526";

        /// <summary>Human label, e.g. '2025-26'.  Defaults per-season if omitted.</summary>
        public string? Label { get; set; }

        /// <summary>Graduation (batch) year, e.g. 2026.  Defaults per-season if omitted.</summary>
        public int? BatchYear { get; set; }

        /// <summary>Provenance note stored in the season registry.</summary>
        public string? Source { get; set; }
    }

    /// <summary>Outcome of one import run — counts and checks only, never student PII.</summary>
    public class HistoricalImportResult
    {
        public bool Success { get; set; }
        public string SeasonId { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;

        /// <summary>Rows found in each source file.</summary>
        public Dictionary<string, int> SourceCounts { get; set; } = new();

        /// <summary>Rows written to each hist table.</summary>
        public Dictionary<string, int> Inserted { get; set; } = new();

        /// <summary>Exact-duplicate rows dropped before insert (placed_students).</summary>
        public Dictionary<string, int> DuplicatesRemoved { get; set; } = new();

        /// <summary>Per-table validation: true when inserted == source count.</summary>
        public Dictionary<string, bool> Validation { get; set; } = new();

        /// <summary>Authoritative headline echoed back from stats_summary.</summary>
        public Dictionary<string, object?>? Headline { get; set; }

        /// <summary>Non-fatal notes (blank rolls, missing deadlines, ...).</summary>
        public List<string> Warnings { get; set; } = new();

        public long? ImportLogId { get; set; }
        public long DurationMs { get; set; }
    }
}
