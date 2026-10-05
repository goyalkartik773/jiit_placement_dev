using JIITPlacement.Models;

namespace JIITPlacement.Services
{
    public interface IGmailService
    {
        /// <summary>
        /// Fetch message IDs matching a query.
        /// </summary>
        Task<List<string>> GetMessageIdsAsync(string query, int maxResults = 100);

        /// <summary>
        /// Fetch a complete Gmail message by ID.
        /// </summary>
        Task<Google.Apis.Gmail.v1.Data.Message?> GetMessageAsync(string messageId);

        /// <summary>
        /// Identify the source group from message headers.
        /// </summary>
        (string? groupName, string? groupEmail) IdentifySourceGroup(Google.Apis.Gmail.v1.Data.Message message);

        /// <summary>
        /// Synchronize messages from all configured groups (the complete pipeline).
        /// An optional progress sink receives one event per listing/per processed
        /// message so a console script can stream real output while it runs.
        /// </summary>
        Task<GmailSyncResult> SyncAllAsync(GmailSyncRequest request, IProgress<GmailSyncProgress>? progress = null);

        /// <summary>
        /// Get the Google OAuth authorization URL for user consent.
        /// <paramref name="redirectUri"/> is the exact absolute callback the browser
        /// will land on — it must match between authorization and token exchange.
        /// </summary>
        string GetAuthorizationUrl(string redirectUri);

        /// <summary>
        /// Exchange an authorization code for access/refresh tokens.
        /// <paramref name="redirectUri"/> must equal the one used to build the URL.
        /// </summary>
        Task ExchangeCodeAsync(string code, string redirectUri);
    }
}
