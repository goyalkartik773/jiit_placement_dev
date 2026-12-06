using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Npgsql;
using NpgsqlTypes;

namespace JIITPlacement.Controllers
{
    /// <summary>
    /// Admin-only read API for chatbot conversation audit logs and analytics.
    /// Reads exclusively from the `chatbot` schema behind `[Authorize]` JWT auth.
    /// </summary>
    [ApiController]
    [Route("api/admin/chat-logs")]
    [Authorize]
    public class AdminChatLogsController : ControllerBase
    {
        private readonly string _pgConnection;
        private readonly ILogger<AdminChatLogsController> _logger;

        public AdminChatLogsController(
            IConfiguration configuration,
            ILogger<AdminChatLogsController> logger)
        {
            _pgConnection = configuration.GetConnectionString("PostgreSQL")
                ?? configuration.GetConnectionString("DefaultConnection")
                ?? throw new ArgumentNullException("PostgreSQL connection string not found");
            _logger = logger;
        }

        /// <summary>GET /api/admin/chat-logs/summary?days=30</summary>
        [HttpGet("summary")]
        public async Task<ActionResult> GetSummary(
            [FromQuery] int days = 30,
            CancellationToken ct = default)
        {
            var clampedDays = Math.Clamp(days, 1, 365);
            try
            {
                await using var conn = new NpgsqlConnection(_pgConnection);
                await conn.OpenAsync(ct);

                long totalRequests = 0;
                long uniqueIps = 0;
                long uniqueConversations = 0;
                double? avgLatencyMs = null;
                long sqlExecutedCount = 0;

                await using (var cmd = new NpgsqlCommand(@"
                    SELECT
                        COUNT(*)::bigint,
                        COUNT(DISTINCT COALESCE(NULLIF(client_ip, ''), 'unknown'))::bigint,
                        COUNT(DISTINCT conversation_id)::bigint,
                        ROUND(AVG(latency_ms)::numeric, 1)::double precision,
                        COUNT(*) FILTER (WHERE sql_executed IS TRUE)::bigint
                    FROM chatbot.chat_request
                    WHERE created_at >= now() - make_interval(days => @days);", conn))
                {
                    cmd.Parameters.AddWithValue("days", clampedDays);
                    await using var reader = await cmd.ExecuteReaderAsync(ct);
                    if (await reader.ReadAsync(ct))
                    {
                        totalRequests = reader.GetInt64(0);
                        uniqueIps = reader.GetInt64(1);
                        uniqueConversations = reader.GetInt64(2);
                        avgLatencyMs = reader.IsDBNull(3) ? null : reader.GetDouble(3);
                        sqlExecutedCount = reader.GetInt64(4);
                    }
                }

                var outcomes = new List<object>();
                await using (var cmd = new NpgsqlCommand(@"
                    SELECT outcome, COUNT(*)::bigint AS cnt
                    FROM chatbot.chat_request
                    WHERE created_at >= now() - make_interval(days => @days)
                    GROUP BY outcome
                    ORDER BY cnt DESC;", conn))
                {
                    cmd.Parameters.AddWithValue("days", clampedDays);
                    await using var reader = await cmd.ExecuteReaderAsync(ct);
                    while (await reader.ReadAsync(ct))
                    {
                        outcomes.Add(new
                        {
                            outcome = reader.GetString(0),
                            count = reader.GetInt64(1),
                        });
                    }
                }

                var answerSources = new List<object>();
                await using (var cmd = new NpgsqlCommand(@"
                    SELECT COALESCE(NULLIF(answer_source, ''), 'none') AS src, COUNT(*)::bigint AS cnt
                    FROM chatbot.chat_request
                    WHERE created_at >= now() - make_interval(days => @days)
                    GROUP BY src
                    ORDER BY cnt DESC;", conn))
                {
                    cmd.Parameters.AddWithValue("days", clampedDays);
                    await using var reader = await cmd.ExecuteReaderAsync(ct);
                    while (await reader.ReadAsync(ct))
                    {
                        answerSources.Add(new
                        {
                            answerSource = reader.GetString(0),
                            count = reader.GetInt64(1),
                        });
                    }
                }

                var topIntents = new List<object>();
                await using (var cmd = new NpgsqlCommand(@"
                    SELECT COALESCE(NULLIF(intent, ''), 'none') AS intent_name, COUNT(*)::bigint AS cnt
                    FROM chatbot.chat_request
                    WHERE created_at >= now() - make_interval(days => @days)
                    GROUP BY intent_name
                    ORDER BY cnt DESC
                    LIMIT 10;", conn))
                {
                    cmd.Parameters.AddWithValue("days", clampedDays);
                    await using var reader = await cmd.ExecuteReaderAsync(ct);
                    while (await reader.ReadAsync(ct))
                    {
                        topIntents.Add(new
                        {
                            intent = reader.GetString(0),
                            count = reader.GetInt64(1),
                        });
                    }
                }

                var dailyTrends = new List<object>();
                await using (var cmd = new NpgsqlCommand(@"
                    SELECT
                        to_char(date_trunc('day', created_at), 'YYYY-MM-DD') AS day_key,
                        COUNT(*)::bigint AS total,
                        COUNT(*) FILTER (WHERE outcome = 'answered')::bigint AS successful
                    FROM chatbot.chat_request
                    WHERE created_at >= now() - make_interval(days => @days)
                    GROUP BY date_trunc('day', created_at)
                    ORDER BY date_trunc('day', created_at) ASC;", conn))
                {
                    cmd.Parameters.AddWithValue("days", clampedDays);
                    await using var reader = await cmd.ExecuteReaderAsync(ct);
                    while (await reader.ReadAsync(ct))
                    {
                        dailyTrends.Add(new
                        {
                            date = reader.GetString(0),
                            total = reader.GetInt64(1),
                            successful = reader.GetInt64(2),
                        });
                    }
                }

                var responseTypes = new List<object>();
                await using (var cmd = new NpgsqlCommand(@"
                    SELECT
                        CASE
                            WHEN outcome IN ('server_error', 'rate_limited', 'client_error') THEN 'Error'
                            WHEN kind = 'Ambiguous' THEN 'Clarification'
                            WHEN kind = 'Unsupported' THEN 'Unsupported'
                            WHEN outcome = 'degraded' OR kind IN ('Unavailable', 'Partial') THEN 'Degraded'
                            ELSE 'Answered'
                        END AS resp_type,
                        COUNT(*)::bigint AS cnt
                    FROM chatbot.chat_request
                    WHERE created_at >= now() - make_interval(days => @days)
                    GROUP BY resp_type
                    ORDER BY cnt DESC;", conn))
                {
                    cmd.Parameters.AddWithValue("days", clampedDays);
                    await using var reader = await cmd.ExecuteReaderAsync(ct);
                    while (await reader.ReadAsync(ct))
                    {
                        responseTypes.Add(new
                        {
                            type = reader.GetString(0),
                            count = reader.GetInt64(1),
                        });
                    }
                }

                return Ok(new
                {
                    success = true,
                    days = clampedDays,
                    totalRequests,
                    uniqueIps,
                    uniqueConversations,
                    avgLatencyMs,
                    sqlExecutedCount,
                    outcomes,
                    answerSources,
                    topIntents,
                    dailyTrends,
                    responseTypes,
                });
            }
            catch (PostgresException ex) when (ex.SqlState == "42P01" || ex.SqlState == "3F000")
            {
                return Ok(new
                {
                    success = true,
                    days = clampedDays,
                    totalRequests = 0,
                    uniqueIps = 0,
                    uniqueConversations = 0,
                    avgLatencyMs = (double?)null,
                    sqlExecutedCount = 0,
                    outcomes = Array.Empty<object>(),
                    answerSources = Array.Empty<object>(),
                    topIntents = Array.Empty<object>(),
                    dailyTrends = Array.Empty<object>(),
                    responseTypes = Array.Empty<object>(),
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed reading chatbot log summary");
                return StatusCode(500, new { success = false, message = "Failed to load chatbot log summary." });
            }
        }

        /// <summary>GET /api/admin/chat-logs/ips?days=30&amp;search=&amp;limit=50&amp;offset=0</summary>
        [HttpGet("ips")]
        public async Task<ActionResult> GetIpGroups(
            [FromQuery] int days = 30,
            [FromQuery] string? search = null,
            [FromQuery] int limit = 50,
            [FromQuery] int offset = 0,
            CancellationToken ct = default)
        {
            var clampedDays = Math.Clamp(days, 1, 365);
            var clampedLimit = Math.Clamp(limit, 1, 200);
            var clampedOffset = Math.Max(0, offset);
            var searchTerm = string.IsNullOrWhiteSpace(search) ? null : $"%{search.Trim()}%";

            try
            {
                await using var conn = new NpgsqlConnection(_pgConnection);
                await conn.OpenAsync(ct);

                var items = new List<object>();
                await using var cmd = new NpgsqlCommand(@"
                    SELECT
                        COALESCE(NULLIF(client_ip, ''), 'unknown') AS ip,
                        COUNT(*)::bigint AS total_requests,
                        COUNT(DISTINCT conversation_id)::bigint AS conversation_count,
                        COUNT(*) FILTER (WHERE outcome = 'answered')::bigint AS answered_count,
                        COUNT(*) FILTER (WHERE outcome = 'degraded')::bigint AS degraded_count,
                        COUNT(*) FILTER (WHERE outcome IN ('client_error', 'rate_limited', 'server_error'))::bigint AS error_count,
                        MAX(created_at) AS last_seen_at
                    FROM chatbot.chat_request
                    WHERE created_at >= now() - make_interval(days => @days)
                      AND (@search IS NULL OR COALESCE(NULLIF(client_ip, ''), 'unknown') ILIKE @search)
                    GROUP BY ip
                    ORDER BY last_seen_at DESC
                    LIMIT @limit OFFSET @offset;", conn);

                cmd.Parameters.Add(new NpgsqlParameter("days", NpgsqlDbType.Integer) { Value = clampedDays });
                cmd.Parameters.Add(new NpgsqlParameter("search", NpgsqlDbType.Text) { Value = (object?)searchTerm ?? DBNull.Value });
                cmd.Parameters.Add(new NpgsqlParameter("limit", NpgsqlDbType.Integer) { Value = clampedLimit });
                cmd.Parameters.Add(new NpgsqlParameter("offset", NpgsqlDbType.Integer) { Value = clampedOffset });

                await using var reader = await cmd.ExecuteReaderAsync(ct);
                while (await reader.ReadAsync(ct))
                {
                    items.Add(new
                    {
                        clientIp = reader.GetString(0),
                        totalRequests = reader.GetInt64(1),
                        conversationCount = reader.GetInt64(2),
                        answeredCount = reader.GetInt64(3),
                        degradedCount = reader.GetInt64(4),
                        errorCount = reader.GetInt64(5),
                        lastSeenAt = reader.GetDateTime(6),
                    });
                }

                return Ok(new { success = true, items });
            }
            catch (PostgresException ex) when (ex.SqlState == "42P01" || ex.SqlState == "3F000")
            {
                return Ok(new { success = true, items = Array.Empty<object>() });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed reading chatbot IP groups");
                return StatusCode(500, new { success = false, message = "Failed to load IP chat history." });
            }
        }

        /// <summary>GET /api/admin/chat-logs/history</summary>
        [HttpGet("history")]
        public async Task<ActionResult> GetHistory(
            [FromQuery] int days = 30,
            [FromQuery] string? ip = null,
            [FromQuery] string? conversationId = null,
            [FromQuery] string? outcome = null,
            [FromQuery] string? search = null,
            [FromQuery] int limit = 50,
            [FromQuery] int offset = 0,
            CancellationToken ct = default)
        {
            var clampedDays = Math.Clamp(days, 1, 365);
            var clampedLimit = Math.Clamp(limit, 1, 200);
            var clampedOffset = Math.Max(0, offset);

            Guid? parsedConvId = null;
            if (!string.IsNullOrWhiteSpace(conversationId) && Guid.TryParse(conversationId.Trim(), out var gid))
                parsedConvId = gid;

            var ipFilter = string.IsNullOrWhiteSpace(ip) ? null : ip.Trim();
            var outcomeFilter = string.IsNullOrWhiteSpace(outcome) ? null : outcome.Trim();
            var searchTerm = string.IsNullOrWhiteSpace(search) ? null : $"%{search.Trim()}%";

            try
            {
                await using var conn = new NpgsqlConnection(_pgConnection);
                await conn.OpenAsync(ct);

                const string whereSql = @"
                    WHERE r.created_at >= now() - make_interval(days => @days)
                      AND (@ip IS NULL OR COALESCE(NULLIF(r.client_ip, ''), 'unknown') = @ip)
                      AND (@convId IS NULL OR r.conversation_id = @convId)
                      AND (@outcome IS NULL OR r.outcome = @outcome)
                      AND (
                          @search IS NULL
                          OR COALESCE(um.content, '') ILIKE @search
                          OR COALESCE(am.content, '') ILIKE @search
                          OR COALESCE(r.intent, '') ILIKE @search
                          OR COALESCE(NULLIF(r.client_ip, ''), 'unknown') ILIKE @search
                      )";

                long total = 0;
                await using (var countCmd = new NpgsqlCommand($@"
                    SELECT COUNT(*)::bigint
                    FROM chatbot.chat_request r
                    LEFT JOIN chatbot.chat_message um
                        ON um.request_log_id = r.id AND um.role = 'user'
                    LEFT JOIN chatbot.chat_message am
                        ON am.request_log_id = r.id AND am.role = 'assistant'
                    {whereSql};", conn))
                {
                    countCmd.Parameters.Add(new NpgsqlParameter("days", NpgsqlDbType.Integer) { Value = clampedDays });
                    countCmd.Parameters.Add(new NpgsqlParameter("ip", NpgsqlDbType.Text) { Value = (object?)ipFilter ?? DBNull.Value });
                    countCmd.Parameters.Add(new NpgsqlParameter("convId", NpgsqlDbType.Uuid) { Value = (object?)parsedConvId ?? DBNull.Value });
                    countCmd.Parameters.Add(new NpgsqlParameter("outcome", NpgsqlDbType.Text) { Value = (object?)outcomeFilter ?? DBNull.Value });
                    countCmd.Parameters.Add(new NpgsqlParameter("search", NpgsqlDbType.Text) { Value = (object?)searchTerm ?? DBNull.Value });
                    var scalar = await countCmd.ExecuteScalarAsync(ct);
                    if (scalar != null && scalar != DBNull.Value)
                        total = Convert.ToInt64(scalar);
                }

                var items = new List<object>();
                await using (var cmd = new NpgsqlCommand($@"
                    SELECT
                        r.id,
                        r.request_id,
                        r.conversation_id,
                        COALESCE(NULLIF(r.client_ip, ''), 'unknown') AS client_ip,
                        r.http_status,
                        r.outcome,
                        r.kind,
                        r.intent,
                        r.answer_source,
                        r.session,
                        r.schema,
                        r.sql_executed,
                        r.sql_execution_time_ms,
                        r.sql_tables,
                        r.model_provider,
                        r.model_name,
                        r.latency_ms,
                        r.error_code,
                        r.error_detail,
                        r.created_at,
                        um.content AS user_message,
                        am.content AS assistant_message
                    FROM chatbot.chat_request r
                    LEFT JOIN chatbot.chat_message um
                        ON um.request_log_id = r.id AND um.role = 'user'
                    LEFT JOIN chatbot.chat_message am
                        ON am.request_log_id = r.id AND am.role = 'assistant'
                    {whereSql}
                    ORDER BY r.created_at DESC
                    LIMIT @limit OFFSET @offset;", conn))
                {
                    cmd.Parameters.Add(new NpgsqlParameter("days", NpgsqlDbType.Integer) { Value = clampedDays });
                    cmd.Parameters.Add(new NpgsqlParameter("ip", NpgsqlDbType.Text) { Value = (object?)ipFilter ?? DBNull.Value });
                    cmd.Parameters.Add(new NpgsqlParameter("convId", NpgsqlDbType.Uuid) { Value = (object?)parsedConvId ?? DBNull.Value });
                    cmd.Parameters.Add(new NpgsqlParameter("outcome", NpgsqlDbType.Text) { Value = (object?)outcomeFilter ?? DBNull.Value });
                    cmd.Parameters.Add(new NpgsqlParameter("search", NpgsqlDbType.Text) { Value = (object?)searchTerm ?? DBNull.Value });
                    cmd.Parameters.Add(new NpgsqlParameter("limit", NpgsqlDbType.Integer) { Value = clampedLimit });
                    cmd.Parameters.Add(new NpgsqlParameter("offset", NpgsqlDbType.Integer) { Value = clampedOffset });

                    await using var reader = await cmd.ExecuteReaderAsync(ct);
                    while (await reader.ReadAsync(ct))
                    {
                        items.Add(new
                        {
                            id = reader.GetInt64(0),
                            requestId = reader.GetString(1),
                            conversationId = reader.GetGuid(2),
                            clientIp = reader.GetString(3),
                            httpStatus = reader.GetInt32(4),
                            outcome = reader.GetString(5),
                            kind = reader.IsDBNull(6) ? null : reader.GetString(6),
                            intent = reader.IsDBNull(7) ? null : reader.GetString(7),
                            answerSource = reader.IsDBNull(8) ? null : reader.GetString(8),
                            session = reader.IsDBNull(9) ? null : reader.GetString(9),
                            schema = reader.IsDBNull(10) ? null : reader.GetString(10),
                            sqlExecuted = reader.IsDBNull(11) ? (bool?)null : reader.GetBoolean(11),
                            sqlExecutionTimeMs = reader.IsDBNull(12) ? (double?)null : reader.GetDouble(12),
                            sqlTables = reader.IsDBNull(13) ? null : reader.GetFieldValue<string[]>(13),
                            modelProvider = reader.IsDBNull(14) ? null : reader.GetString(14),
                            modelName = reader.IsDBNull(15) ? null : reader.GetString(15),
                            latencyMs = reader.IsDBNull(16) ? (double?)null : reader.GetDouble(16),
                            errorCode = reader.IsDBNull(17) ? null : reader.GetString(17),
                            errorDetail = reader.IsDBNull(18) ? null : reader.GetString(18),
                            createdAt = reader.GetDateTime(19),
                            userMessage = reader.IsDBNull(20) ? null : reader.GetString(20),
                            assistantMessage = reader.IsDBNull(21) ? null : reader.GetString(21),
                        });
                    }
                }

                return Ok(new { success = true, total, items });
            }
            catch (PostgresException ex) when (ex.SqlState == "42P01" || ex.SqlState == "3F000")
            {
                return Ok(new { success = true, total = 0, items = Array.Empty<object>() });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed reading chatbot history");
                return StatusCode(500, new { success = false, message = "Failed to load chat history." });
            }
        }
    }
}
