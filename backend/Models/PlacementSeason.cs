namespace JIITPlacement.Models
{
    /// <summary>
    /// The two placement seasons the app serves, and the validation used by the
    /// season-aware read endpoints.
    ///
    /// The LIVE season (202627) is the default and is served by the existing
    /// <c>public.fn_api_*</c> functions over the live tables — behaviour is
    /// byte-for-byte unchanged when no season (or "202627") is supplied.
    ///
    /// The HISTORICAL season (202526) is served by the <c>public.fn_api_hist_*</c>
    /// functions, which read ONLY the isolated <c>hist</c> schema. The two never
    /// mix: live functions resolve unqualified tables via search_path to
    /// <c>public</c> only and cannot see <c>hist.*</c>.
    /// </summary>
    public static class PlacementSeason
    {
        /// <summary>The current live season. Served by the untouched live pipeline.</summary>
        public const string Live = "202627";

        /// <summary>The archived season stored in the isolated <c>hist</c> schema.</summary>
        public const string Historical = "202526";

        /// <summary>Historical season — routed to the <c>hist</c>-backed functions.</summary>
        public static bool IsHistorical(string? season)
            => string.Equals(season?.Trim(), Historical, StringComparison.Ordinal);

        /// <summary>Live season — true also when no season is supplied (the default).</summary>
        public static bool IsLive(string? season)
            => string.IsNullOrWhiteSpace(season)
               || string.Equals(season?.Trim(), Live, StringComparison.Ordinal);

        /// <summary>Only the two known seasons are accepted; anything else is a 400.</summary>
        public static bool IsValid(string? season) => IsLive(season) || IsHistorical(season);

        /// <summary>
        /// The 400 message for an unknown season id — shared verbatim by every
        /// season-aware controller (placements, jobs, eligibility) so the API
        /// answers with one consistent wording.
        /// </summary>
        public static string InvalidSeasonMessage(string? season)
            => $"Invalid season '{season}'. Allowed: '{Live}' (live) or '{Historical}' (archived).";
    }
}
