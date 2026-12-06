-- ============================================================================
-- Production-Ready Chatbot Conversation Logging & Auditing
-- ============================================================================
-- Creates the isolated `chatbot` schema, conversation/request/message audit
-- tables, atomic turn-logging function `fn_log_chat_turn_v1`, 90-day retention
-- cleanup function `fn_cleanup_chat_logs_v1`, and least-privilege grants for
-- `jiit_chatbot_logger`.
--
-- Idempotent: safe to re-run across environments.
-- ============================================================================

CREATE SCHEMA IF NOT EXISTS chatbot;

-- ----------------------------------------------------------------------------
-- 1. Conversation table
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS chatbot.chat_conversation (
    id UUID PRIMARY KEY,
    started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    app_version TEXT,
    client_ip TEXT
);

-- ----------------------------------------------------------------------------
-- 2. Request audit table (one row per API request, including retries)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS chatbot.chat_request (
    id BIGSERIAL PRIMARY KEY,
    request_id TEXT NOT NULL,
    conversation_id UUID NOT NULL REFERENCES chatbot.chat_conversation(id) ON DELETE CASCADE,
    client_ip TEXT,
    http_status INTEGER NOT NULL,
    outcome TEXT NOT NULL CHECK (
        outcome IN ('answered', 'degraded', 'client_error', 'rate_limited', 'server_error')
    ),
    kind TEXT,
    intent TEXT,
    answer_source TEXT,
    session TEXT,
    schema TEXT,
    sql_generated BOOLEAN,
    sql_validated BOOLEAN,
    sql_executed BOOLEAN,
    sql_execution_time_ms DOUBLE PRECISION,
    sql_tables TEXT[],
    sql_validation_errors TEXT[],
    sql_execution_blocked BOOLEAN,
    model_provider TEXT,
    model_name TEXT,
    latency_ms DOUBLE PRECISION,
    error_code TEXT,
    error_detail TEXT,
    diagnostics JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_chat_request_request_id
    ON chatbot.chat_request (request_id);

CREATE INDEX IF NOT EXISTS idx_chat_request_conv_created
    ON chatbot.chat_request (conversation_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_chat_request_outcome_created
    ON chatbot.chat_request (outcome, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_chat_request_created_at
    ON chatbot.chat_request (created_at DESC);

CREATE INDEX IF NOT EXISTS idx_chat_request_client_ip_created
    ON chatbot.chat_request (client_ip, created_at DESC);

-- ----------------------------------------------------------------------------
-- 3. Message content table (full user & assistant turns)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS chatbot.chat_message (
    id BIGSERIAL PRIMARY KEY,
    request_log_id BIGINT NOT NULL REFERENCES chatbot.chat_request(id) ON DELETE CASCADE,
    conversation_id UUID NOT NULL REFERENCES chatbot.chat_conversation(id) ON DELETE CASCADE,
    request_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
    seq INTEGER NOT NULL,
    content TEXT NOT NULL,
    content_sha256 TEXT NOT NULL,
    content_chars INTEGER NOT NULL,
    redacted BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_chat_message_request_role UNIQUE (request_log_id, role)
);

CREATE INDEX IF NOT EXISTS idx_chat_message_conv_created
    ON chatbot.chat_message (conversation_id, created_at ASC);

-- ----------------------------------------------------------------------------
-- 4. Atomic logging function
-- ----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION chatbot.fn_log_chat_turn_v1(
    p_conversation_id UUID,
    p_request_id TEXT,
    p_http_status INTEGER,
    p_outcome TEXT,
    p_app_version TEXT DEFAULT NULL,
    p_client_ip TEXT DEFAULT NULL,
    p_kind TEXT DEFAULT NULL,
    p_intent TEXT DEFAULT NULL,
    p_answer_source TEXT DEFAULT NULL,
    p_session TEXT DEFAULT NULL,
    p_schema TEXT DEFAULT NULL,
    p_sql_generated BOOLEAN DEFAULT NULL,
    p_sql_validated BOOLEAN DEFAULT NULL,
    p_sql_executed BOOLEAN DEFAULT NULL,
    p_sql_execution_time_ms DOUBLE PRECISION DEFAULT NULL,
    p_sql_tables TEXT[] DEFAULT NULL,
    p_sql_validation_errors TEXT[] DEFAULT NULL,
    p_sql_execution_blocked BOOLEAN DEFAULT NULL,
    p_model_provider TEXT DEFAULT NULL,
    p_model_name TEXT DEFAULT NULL,
    p_latency_ms DOUBLE PRECISION DEFAULT NULL,
    p_error_code TEXT DEFAULT NULL,
    p_error_detail TEXT DEFAULT NULL,
    p_diagnostics JSONB DEFAULT NULL,
    p_user_content TEXT DEFAULT NULL,
    p_user_sha256 TEXT DEFAULT NULL,
    p_user_chars INTEGER DEFAULT NULL,
    p_user_redacted BOOLEAN DEFAULT false,
    p_assistant_content TEXT DEFAULT NULL,
    p_assistant_sha256 TEXT DEFAULT NULL,
    p_assistant_chars INTEGER DEFAULT NULL,
    p_assistant_redacted BOOLEAN DEFAULT false
)
RETURNS BIGINT
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = chatbot, pg_temp
AS $function$
DECLARE
    _now TIMESTAMPTZ := clock_timestamp();
    _request_log_id BIGINT;
    _next_seq INTEGER := 1;
BEGIN
    INSERT INTO chatbot.chat_conversation (
        id, started_at, last_seen_at, app_version, client_ip
    )
    VALUES (
        p_conversation_id, _now, _now, p_app_version, p_client_ip
    )
    ON CONFLICT (id) DO UPDATE
    SET last_seen_at = EXCLUDED.last_seen_at,
        app_version = COALESCE(EXCLUDED.app_version, chatbot.chat_conversation.app_version),
        client_ip = COALESCE(EXCLUDED.client_ip, chatbot.chat_conversation.client_ip);

    INSERT INTO chatbot.chat_request (
        request_id,
        conversation_id,
        client_ip,
        http_status,
        outcome,
        kind,
        intent,
        answer_source,
        session,
        schema,
        sql_generated,
        sql_validated,
        sql_executed,
        sql_execution_time_ms,
        sql_tables,
        sql_validation_errors,
        sql_execution_blocked,
        model_provider,
        model_name,
        latency_ms,
        error_code,
        error_detail,
        diagnostics,
        created_at
    )
    VALUES (
        p_request_id,
        p_conversation_id,
        p_client_ip,
        p_http_status,
        p_outcome,
        p_kind,
        p_intent,
        p_answer_source,
        p_session,
        p_schema,
        p_sql_generated,
        p_sql_validated,
        p_sql_executed,
        p_sql_execution_time_ms,
        p_sql_tables,
        p_sql_validation_errors,
        p_sql_execution_blocked,
        p_model_provider,
        p_model_name,
        p_latency_ms,
        p_error_code,
        p_error_detail,
        p_diagnostics,
        _now
    )
    RETURNING id INTO _request_log_id;

    IF p_user_content IS NOT NULL THEN
        INSERT INTO chatbot.chat_message (
            request_log_id,
            conversation_id,
            request_id,
            role,
            seq,
            content,
            content_sha256,
            content_chars,
            redacted,
            created_at
        )
        VALUES (
            _request_log_id,
            p_conversation_id,
            p_request_id,
            'user',
            _next_seq,
            p_user_content,
            COALESCE(p_user_sha256, encode(sha256(convert_to(p_user_content, 'UTF8')), 'hex')),
            COALESCE(p_user_chars, char_length(p_user_content)),
            COALESCE(p_user_redacted, false),
            _now
        )
        ON CONFLICT (request_log_id, role) DO NOTHING;
        _next_seq := _next_seq + 1;
    END IF;

    IF p_assistant_content IS NOT NULL THEN
        INSERT INTO chatbot.chat_message (
            request_log_id,
            conversation_id,
            request_id,
            role,
            seq,
            content,
            content_sha256,
            content_chars,
            redacted,
            created_at
        )
        VALUES (
            _request_log_id,
            p_conversation_id,
            p_request_id,
            'assistant',
            _next_seq,
            p_assistant_content,
            COALESCE(p_assistant_sha256, encode(sha256(convert_to(p_assistant_content, 'UTF8')), 'hex')),
            COALESCE(p_assistant_chars, char_length(p_assistant_content)),
            COALESCE(p_assistant_redacted, false),
            _now
        )
        ON CONFLICT (request_log_id, role) DO NOTHING;
    END IF;

    RETURN _request_log_id;
END;
$function$;

-- ----------------------------------------------------------------------------
-- 5. Retention cleanup function (default 90 days)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION chatbot.fn_cleanup_chat_logs_v1(
    p_retention_days INTEGER DEFAULT 90
)
RETURNS INTEGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = chatbot, pg_temp
AS $function$
DECLARE
    _cutoff TIMESTAMPTZ;
    _deleted_requests INTEGER := 0;
BEGIN
    _cutoff := clock_timestamp() - make_interval(days => GREATEST(COALESCE(p_retention_days, 90), 1));

    DELETE FROM chatbot.chat_request
    WHERE created_at < _cutoff;
    GET DIAGNOSTICS _deleted_requests = ROW_COUNT;

    DELETE FROM chatbot.chat_conversation c
    WHERE c.last_seen_at < _cutoff
      AND NOT EXISTS (
          SELECT 1
          FROM chatbot.chat_request r
          WHERE r.conversation_id = c.id
      );

    RETURN _deleted_requests;
END;
$function$;

-- ----------------------------------------------------------------------------
-- 6. Least-privilege role & permissions
-- ----------------------------------------------------------------------------
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'jiit_chatbot_logger') THEN
        CREATE ROLE jiit_chatbot_logger LOGIN;
    END IF;
END
$$;

REVOKE ALL ON SCHEMA chatbot FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA chatbot FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA chatbot FROM PUBLIC;

GRANT USAGE ON SCHEMA chatbot TO jiit_chatbot_logger;
GRANT EXECUTE ON FUNCTION chatbot.fn_log_chat_turn_v1(
    UUID, TEXT, INTEGER, TEXT, TEXT, TEXT, TEXT, TEXT, TEXT, TEXT, TEXT,
    BOOLEAN, BOOLEAN, BOOLEAN, DOUBLE PRECISION, TEXT[], TEXT[], BOOLEAN,
    TEXT, TEXT, DOUBLE PRECISION, TEXT, TEXT, JSONB,
    TEXT, TEXT, INTEGER, BOOLEAN,
    TEXT, TEXT, INTEGER, BOOLEAN
) TO jiit_chatbot_logger;

REVOKE ALL ON TABLE chatbot.chat_conversation, chatbot.chat_request, chatbot.chat_message FROM jiit_chatbot_logger;
REVOKE ALL ON SEQUENCE chatbot.chat_request_id_seq, chatbot.chat_message_id_seq FROM jiit_chatbot_logger;
REVOKE EXECUTE ON FUNCTION chatbot.fn_cleanup_chat_logs_v1(INTEGER) FROM jiit_chatbot_logger;

-- Ensure the logger role cannot read or mutate placement tables in public/hist
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = 'public') THEN
        REVOKE ALL ON ALL TABLES IN SCHEMA public FROM jiit_chatbot_logger;
    END IF;
    IF EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = 'hist') THEN
        REVOKE ALL ON ALL TABLES IN SCHEMA hist FROM jiit_chatbot_logger;
    END IF;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'jiit_chatbot_ro') THEN
        REVOKE ALL ON SCHEMA chatbot FROM jiit_chatbot_ro;
    END IF;
END
$$;
