using JIITPlacement.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace JIITPlacement.Controllers
{
    /// <summary>
    /// Gmail OAuth bootstrap only.
    ///
    /// These two endpoints are the one way the refresh token used by the live
    /// <c>POST /api/admin/gmail/sync</c> worker gets minted, so they stay even
    /// though they are anonymous. Everything else this controller used to
    /// expose (the <c>gmail/admin/*</c> mailbox browser, the reprocess routes
    /// and the <c>gmail/placements*</c> readers) had no caller anywhere in the
    /// workspace — the admin UI reads mail through <c>/api/notices</c> and
    /// placements through <c>/api/placements/*</c>.
    ///
    /// Actions default to admin: only an explicit <c>[AllowAnonymous]</c> can
    /// opt out, because Google redirects the browser here with no session.
    /// </summary>
    [ApiController]
    [Route("api")]
    [Authorize]
    public class GmailController : ControllerBase
    {
        private readonly IGmailService _gmailService;
        private readonly ILogger<GmailController> _logger;

        public GmailController(
            IGmailService gmailService,
            ILogger<GmailController> logger)
        {
            _gmailService = gmailService;
            _logger = logger;
        }

        /// <summary>
        /// The absolute OAuth callback as this request saw it. Deriving it keeps
        /// host/port/scheme out of the source and guarantees both halves of the
        /// flow (authorize URL and token exchange) send the exact same value.
        /// </summary>
        private string BuildRedirectUri()
            => $"{Request.Scheme}://{Request.Host}/api/gmail/auth/callback";

        /// <summary>
        /// Start Gmail OAuth authorization. Opens Google consent screen in browser.
        /// After granting access, Google redirects to /api/gmail/auth/callback.
        /// </summary>
        [HttpGet("gmail/auth")]
        [AllowAnonymous]
        public ActionResult StartAuth()
        {
            try
            {
                var authUrl = _gmailService.GetAuthorizationUrl(BuildRedirectUri());
                return Redirect(authUrl);
            }
            catch (Exception)
            {
                // Anonymous endpoint: log the detail, never echo it back.
                _logger.LogError("Failed to generate the Gmail authorization URL");
                return BadRequest(new { error = "Could not start authorization. Check the Gmail OAuth configuration and try again." });
            }
        }

        /// <summary>
        /// OAuth callback endpoint. Google redirects here after user grants access.
        /// Exchanges the code for tokens and saves them.
        /// </summary>
        [HttpGet("gmail/auth/callback")]
        [AllowAnonymous]
        public async Task<ActionResult> AuthCallback(
            [FromQuery] string? code,
            [FromQuery] string? error)
        {
            if (!string.IsNullOrEmpty(error))
            {
                // `error` is attacker-controlled query string rendered into HTML.
                return Content($@"
                    <html><body style='font-family:Arial,sans-serif;text-align:center;padding:50px'>
                    <h2 style='color:red'>Authorization Failed</h2>
                    <p>Error: {System.Net.WebUtility.HtmlEncode(error)}</p>
                    <p><a href='/api/gmail/auth'>Try Again</a></p>
                    </body></html>", "text/html");
            }

            if (string.IsNullOrEmpty(code))
            {
                return Content(@"
                    <html><body style='font-family:Arial,sans-serif;text-align:center;padding:50px'>
                    <h2 style='color:red'>Missing Authorization Code</h2>
                    <p><a href='/api/gmail/auth'>Try Again</a></p>
                    </body></html>", "text/html");
            }

            try
            {
                await _gmailService.ExchangeCodeAsync(code, BuildRedirectUri());

                return Content(@"
                    <html><body style='font-family:Arial,sans-serif;text-align:center;padding:50px'>
                    <h2 style='color:green'>&#10004; Gmail Authorized Successfully!</h2>
                    <p>You can now use the Gmail sync API.</p>
                    <p><a href='/swagger'>Go to Swagger</a></p>
                    </body></html>", "text/html");
            }
            catch (Exception ex)
            {
                // Exception text can carry paths and connection strings; the
                // page gets a fixed sentence, the detail goes to the log.
                _logger.LogError(ex, "Failed to exchange the OAuth code");
                return Content(@"
                    <html><body style='font-family:Arial,sans-serif;text-align:center;padding:50px'>
                    <h2 style='color:red'>Token Exchange Failed</h2>
                    <p>The authorization code could not be exchanged. It may have already been used — request a new one.</p>
                    <p><a href='/api/gmail/auth'>Try Again</a></p>
                    </body></html>", "text/html");
            }
        }
    }
}
