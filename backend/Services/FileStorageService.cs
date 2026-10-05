using System.Net.Http;
using JIITPlacement.Models;
using Microsoft.AspNetCore.StaticFiles;
using Microsoft.Extensions.Options;

namespace JIITPlacement.Services
{
    public class FileStorageService : IFileStorageService
    {
        /// <summary>Used only when configuration leaves <c>FileStorage:RootPath</c> unset.</summary>
        private static readonly string FallbackRoot =
            Path.Combine(AppContext.BaseDirectory, "App_Data", "documents");

        private static int _fallbackWarned;

        private readonly IHttpClientFactory _httpClientFactory;
        private readonly string _rootPath;
        private readonly ILogger<FileStorageService> _logger;
        private readonly FileExtensionContentTypeProvider _contentTypeProvider = new();

        public FileStorageService(
            IHttpClientFactory httpClientFactory,
            IOptions<FileStorageOptions> options,
            ILogger<FileStorageService> logger)
        {
            _httpClientFactory = httpClientFactory;
            _logger = logger;
            _rootPath = ResolveRootPath(options.Value.RootPath);
        }

        /// <summary>
        /// Where downloaded documents are rooted. Configuration always wins
        /// (<c>FileStorage:RootPath</c>, or the <c>FileStorage__RootPath</c>
        /// environment variable a host sets at deploy time).
        ///
        /// When it is unset the root falls back to a folder beside the binary —
        /// deliberately NOT to <c>Path.GetFullPath("")</c>, which resolves to the
        /// process working directory. An unconfigured sync would otherwise write
        /// documents into whatever directory the server happened to be started
        /// from, i.e. straight into the source tree.
        /// </summary>
        private string ResolveRootPath(string? configured)
        {
            if (!string.IsNullOrWhiteSpace(configured))
                return Path.GetFullPath(configured);

            if (Interlocked.Exchange(ref _fallbackWarned, 1) == 0)
            {
                _logger.LogWarning(
                    "FileStorage:RootPath is not set; documents will be stored under {Fallback}. " +
                    "Set FileStorage:RootPath (or the FileStorage__RootPath environment variable) before syncing.",
                    FallbackRoot);
            }

            return FallbackRoot;
        }

        public void EnsureRootDirectory()
        {
            if (!Directory.Exists(_rootPath))
            {
                Directory.CreateDirectory(_rootPath);
                _logger.LogInformation("Created root storage directory: {RootPath}", _rootPath);
            }
        }

        public string GetContentType(string fileName)
        {
            if (_contentTypeProvider.TryGetContentType(fileName, out var contentType))
                return contentType;
            return "application/octet-stream";
        }

        public string? GetPhysicalPath(string relativePath)
        {
            if (string.IsNullOrWhiteSpace(relativePath))
                return null;

            // Rows written on Windows look like `Jobs\uuid\Documents\a.pdf` and rows
            // written on Linux like `Jobs/uuid/Documents/a.pdf`. Treat BOTH characters
            // as separators: on Linux a backslash is a legal FILENAME character, so
            // leaving it alone would look for one absurdly named file instead of the
            // directory tree (i.e. every stored document would 404).
            var normalizedRelative = relativePath.Replace('\\', '/').TrimStart('/');

            // Resolve root (already rooted and normalized by ResolveRootPath)
            var rootFull = _rootPath;

            // Combine and resolve
            var combined = Path.Combine(rootFull, normalizedRelative);
            var full = Path.GetFullPath(combined);

            // Security check: must be inside root. The trailing separator matters —
            // otherwise `root + "Evil"` would pass a plain StartsWith(root) test.
            var rootPrefix = rootFull.TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar)
                + Path.DirectorySeparatorChar;
            if (!full.Equals(rootFull, StringComparison.OrdinalIgnoreCase) &&
                !full.StartsWith(rootPrefix, StringComparison.OrdinalIgnoreCase))
            {
                _logger.LogWarning("Path traversal attempt blocked: {RelativePath}", relativePath);
                return null;
            }

            return full;
        }

        public bool DocumentExists(string jobUuid, string documentIdentifier)
        {
            var relativePath = BuildRelativePath(jobUuid, documentIdentifier);
            var physicalPath = GetPhysicalPath(relativePath);
            return physicalPath != null && File.Exists(physicalPath);
        }

        public async Task<(string relativePath, string contentType, long fileSize)?> DownloadDocumentAsync(
            string temporaryUrl,
            string jobUuid,
            string documentIdentifier,
            string documentName)
        {
            EnsureRootDirectory();

            var safeFileName = SanitizeFileName(documentName);
            if (string.IsNullOrEmpty(safeFileName))
                safeFileName = $"{documentIdentifier}.bin";

            var relativePath = Path.Combine("Jobs", jobUuid, "Documents", safeFileName);
            var physicalPath = GetPhysicalPath(relativePath);

            if (physicalPath == null)
            {
                _logger.LogWarning("Invalid path for document {DocId}: {RelPath}", documentIdentifier, relativePath);
                return null;
            }

            // Check if already downloaded
            if (File.Exists(physicalPath))
            {
                var existingSize = new FileInfo(physicalPath).Length;
                _logger.LogInformation("Document already exists, skipping download: {RelPath}", relativePath);
                return (relativePath, GetContentType(safeFileName), existingSize);
            }

            // Create directory if needed
            var dir = Path.GetDirectoryName(physicalPath);
            if (dir != null && !Directory.Exists(dir))
                Directory.CreateDirectory(dir);

            var tempPath = physicalPath + ".download";

            try
            {
                var client = _httpClientFactory.CreateClient("SuperSet");
                client.Timeout = TimeSpan.FromMinutes(5);

                using var response = await client.GetAsync(temporaryUrl, HttpCompletionOption.ResponseHeadersRead);
                response.EnsureSuccessStatusCode();

                var contentType = response.Content.Headers.ContentType?.MediaType ?? GetContentType(safeFileName);
                var fileSize = response.Content.Headers.ContentLength ?? 0;

                // Stream to temp file
                await using var stream = await response.Content.ReadAsStreamAsync();
                await using var fileStream = new FileStream(tempPath, FileMode.Create, FileAccess.Write, FileShare.None, 81920, true);
                await stream.CopyToAsync(fileStream);
                await fileStream.FlushAsync();
                await fileStream.DisposeAsync();

                // Get actual file size if header was 0
                if (fileSize == 0)
                    fileSize = new FileInfo(tempPath).Length;

                // Atomic move: temp -> final
                File.Move(tempPath, physicalPath, overwrite: true);

                _logger.LogInformation(
                    "Downloaded document {DocName} for job {JobUuid} to {RelPath} ({Size} bytes)",
                    documentName, jobUuid, relativePath, fileSize);

                return (relativePath, contentType, fileSize);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to download document {DocName} for job {JobUuid}", documentName, jobUuid);

                // Cleanup temp file
                try { if (File.Exists(tempPath)) File.Delete(tempPath); } catch { }

                return null;
            }
        }

        /// <summary>
        /// Build relative path for a document given jobUuid and documentIdentifier.
        /// </summary>
        private static string BuildRelativePath(string jobUuid, string documentIdentifier)
        {
            var safeId = documentIdentifier.Replace('/', '_').Replace('\\', '_');
            return Path.Combine("Jobs", jobUuid, "Documents", safeId);
        }

        /// <summary>
        /// Sanitize a filename for safe use on Windows filesystem.
        /// </summary>
        public static string SanitizeFileName(string fileName)
        {
            if (string.IsNullOrWhiteSpace(fileName))
                return string.Empty;

            // Remove path traversal
            fileName = Path.GetFileName(fileName);

            // Replace invalid chars
            var invalid = Path.GetInvalidFileNameChars();
            var sanitized = new char[fileName.Length];
            for (int i = 0; i < fileName.Length; i++)
            {
                sanitized[i] = Array.IndexOf(invalid, fileName[i]) >= 0 ? '_' : fileName[i];
            }
            var result = new string(sanitized).Trim().Trim('.');

            // Limit length
            if (result.Length > 200)
            {
                var ext = Path.GetExtension(result);
                result = result.Substring(0, 200 - ext.Length) + ext;
            }

            return result;
        }
    }
}
