"""Tests for production-ready chatbot conversation logging, failure handling, and security."""

from __future__ import annotations

import hashlib
import os
import time
import uuid
from pathlib import Path
from unittest.mock import patch

import psycopg2
import pytest
from fastapi.testclient import TestClient

from jiit_chatbot.api import app as api_module
from jiit_chatbot.core.config import BackendConfig
from jiit_chatbot.core.contracts import ChatAnswer
from jiit_chatbot.observability.chat_log import (
    ChatLogger,
    ChatTurnLogRecord,
    classify_outcome,
    normalize_conversation_id,
    sanitize_diagnostics,
    sanitize_error_detail,
)


def _load_local_pg_env() -> dict:
    env_path = Path(__file__).resolve().parents[2] / ".env"
    values = {}
    if env_path.is_file():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if s and not s.startswith("#") and "=" in s:
                k, _, v = s.partition("=")
                values[k.strip()] = v.strip().strip('"').strip("'")
    host = values.get("PLACEMENT_PG_HOST", "127.0.0.1")
    if host == "db":
        host = "127.0.0.1"
    return {
        "host": host,
        "port": int(values.get("PLACEMENT_PG_PORT", "5432")),
        "dbname": values.get("PLACEMENT_PG_DB", "jiit_placement"),
        "user": values.get("PLACEMENT_PG_USER", "postgres"),
        "password": values.get("PLACEMENT_PG_PASSWORD") or os.environ.get("PGPASSWORD", ""),
    }


def _get_admin_conn():
    cfg = _load_local_pg_env()
    try:
        return psycopg2.connect(
            host=cfg["host"],
            port=cfg["port"],
            dbname=cfg["dbname"],
            user=cfg["user"],
            password=cfg["password"],
            connect_timeout=2,
        )
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"Local PostgreSQL unavailable for DB integration tests: {type(exc).__name__}")


def _make_log_config(**overrides) -> BackendConfig:
    cfg = BackendConfig(
        log_enabled=True,
        log_content="full",
        log_retention_days=90,
        log_db_host="127.0.0.1",
        log_db_port=5432,
        log_db_name="jiit_placement",
        log_db_user="jiit_chatbot_logger",
        log_db_password="test_logger_password",
        log_connect_timeout_s=1,
        log_statement_timeout_ms=1000,
        log_circuit_breaker_threshold=2,
        log_circuit_breaker_cooldown_s=10.0,
    )
    for k, v in overrides.items():
        setattr(cfg, k, v)
    return cfg


# ---------------------------------------------------------------------------
# Unit tests: hashing, sanitization, contracts, circuit breaker, API paths
# ---------------------------------------------------------------------------


def test_diagnostics_excluded_from_public_json():
    ans = ChatAnswer(
        Kind="Unavailable",
        Intent="INT-001",
        Text="Could not process.",
        Diagnostics={"stage": "query_router", "reason": "router_exception"},
    )
    dumped = ans.model_dump()
    assert "Diagnostics" not in dumped


def test_sanitization_strips_secrets():
    raw = "Auth failed Bearer eyJhbGciOiJIUzI1NiJ9 AIzaSyDummyKey123456789012345 password=mysecret"
    cleaned = sanitize_error_detail(raw)
    assert cleaned is not None
    assert "eyJhbGciOiJIUzI1NiJ9" not in cleaned
    assert "AIzaSyDummyKey" not in cleaned
    assert "mysecret" not in cleaned

    diag = sanitize_diagnostics(
        {
            "stage": "sql_execution",
            "authorization": "Bearer secret",
            "sql_params": ["2503310029"],
            "reason": "timeout",
        }
    )
    assert diag == {"stage": "sql_execution", "reason": "timeout"}


def test_normalize_conversation_id_and_classify_outcome():
    valid = str(uuid.uuid4())
    assert normalize_conversation_id(valid) == valid
    fallback = normalize_conversation_id("not-a-uuid")
    assert uuid.UUID(fallback)

    assert classify_outcome(429) == "rate_limited"
    assert classify_outcome(400) == "client_error"
    assert classify_outcome(404) == "client_error"
    assert classify_outcome(500) == "server_error"
    assert classify_outcome(200, ChatAnswer(Kind="Verified", Intent="INT-001", Text="ok")) == "answered"
    assert classify_outcome(200, ChatAnswer(Kind="Unavailable", Intent="INT-001", Text="no")) == "degraded"
    assert (
        classify_outcome(
            200,
            ChatAnswer(Kind="Verified", Intent="INT-001", Text="ok", Diagnostics={"stage": "x"}),
        )
        == "degraded"
    )


def test_disabled_logger_does_not_connect():
    cfg = _make_log_config(log_enabled=False)
    chat_log = ChatLogger(cfg)
    with patch.object(chat_log, "_connect") as mock_conn:
        res = chat_log.log_turn(
            ChatTurnLogRecord(
                conversation_id=str(uuid.uuid4()),
                request_id=str(uuid.uuid4()),
                http_status=200,
                outcome="answered",
                user_content="hi",
                assistant_content="hello",
            )
        )
    assert res is None
    mock_conn.assert_not_called()
    assert chat_log.total_disabled == 1


def test_circuit_breaker_and_timeouts_never_raise():
    cfg = _make_log_config(log_circuit_breaker_threshold=2, log_circuit_breaker_cooldown_s=30.0)
    chat_log = ChatLogger(cfg)
    record = ChatTurnLogRecord(
        conversation_id=str(uuid.uuid4()),
        request_id=str(uuid.uuid4()),
        http_status=200,
        outcome="answered",
        user_content="hi",
        assistant_content="hello",
    )

    with patch.object(chat_log, "_connect", side_effect=psycopg2.OperationalError("timeout")):
        assert chat_log.log_turn(record) is None
        assert chat_log.is_circuit_open() is False
        assert chat_log.log_turn(record) is None
        assert chat_log.is_circuit_open() is True
        # Third call skipped by open circuit
        assert chat_log.log_turn(record) is None

    assert chat_log.total_failures == 2
    assert chat_log.total_skipped_circuit == 1


def test_api_boundary_logs_once_and_survives_db_outage(monkeypatch):
    recorded: list[ChatTurnLogRecord] = []

    def _capture(rec: ChatTurnLogRecord):
        recorded.append(rec)
        return 1

    monkeypatch.setattr(api_module.chat_logger, "log_turn", _capture)
    monkeypatch.setattr(api_module.config, "enabled", True)
    monkeypatch.setattr(api_module.config, "rate_limit_per_minute", 100)
    api_module._rate_buckets.clear()

    fake_answer = ChatAnswer(
        Kind="Verified",
        Intent="INT-001",
        Text="Amazon requires 7.0 CGPA.",
        AnswerSource="sql",
        Session="2026-27",
        Schema="public",
        SqlMetadata={"generated": True, "validated": True, "executed": True, "tables_used": ["public.jobs"]},
    )
    monkeypatch.setattr(api_module.backend, "handle_chat", lambda *a, **kw: fake_answer)

    client = TestClient(api_module.app, raise_server_exceptions=False)
    conv_id = str(uuid.uuid4())

    # 1. Normal answer
    r1 = client.post(
        "/api/chat",
        json={"Message": "Amazon CGPA?"},
        headers={"X-Conversation-ID": conv_id},
    )
    assert r1.status_code == 200
    assert len(recorded) == 1
    assert recorded[0].conversation_id == conv_id
    assert recorded[0].outcome == "answered"
    assert recorded[0].user_content == "Amazon CGPA?"
    assert recorded[0].assistant_content == "Amazon requires 7.0 CGPA."

    # 2. Invalid empty message -> 400 logged once
    r2 = client.post("/api/chat", json={"Message": "   "}, headers={"X-Conversation-ID": conv_id})
    assert r2.status_code == 400
    assert len(recorded) == 2
    assert recorded[1].outcome == "client_error"
    assert recorded[1].http_status == 400

    # 3. Internal exception -> 500 logged once
    def _boom(*a, **kw):
        raise RuntimeError("secret_token=abc")

    monkeypatch.setattr(api_module.backend, "handle_chat", _boom)
    r3 = client.post("/api/chat", json={"Message": "boom?"}, headers={"X-Conversation-ID": conv_id})
    assert r3.status_code == 500
    assert len(recorded) == 3
    assert recorded[2].outcome == "server_error"
    assert recorded[2].http_status == 500

    # 4. Rate limit -> 429 logged once
    monkeypatch.setattr(api_module.config, "rate_limit_per_minute", 1)
    api_module._rate_buckets.clear()
    monkeypatch.setattr(api_module.backend, "handle_chat", lambda *a, **kw: fake_answer)
    client.post("/api/chat", json={"Message": "first"})
    r4 = client.post("/api/chat", json={"Message": "second"})
    assert r4.status_code == 429
    assert recorded[-1].outcome == "rate_limited"
    assert recorded[-1].http_status == 429

    # 5. Chatbot disabled -> 404 logged once
    monkeypatch.setattr(api_module.config, "enabled", False)
    r5 = client.post("/api/chat", json={"Message": "disabled"})
    assert r5.status_code == 404
    assert recorded[-1].outcome == "client_error"
    assert recorded[-1].http_status == 404

    # 6. Logging DB unavailable -> chatbot still returns 200
    monkeypatch.setattr(api_module.config, "enabled", True)
    monkeypatch.setattr(api_module.config, "rate_limit_per_minute", 100)
    api_module._rate_buckets.clear()
    real_logger = ChatLogger(_make_log_config(log_db_password="wrong_password"))
    monkeypatch.setattr(api_module, "chat_logger", real_logger)
    r6 = client.post("/api/chat", json={"Message": "still works?"})
    assert r6.status_code == 200
    assert r6.json()["Data"]["Text"] == "Amazon requires 7.0 CGPA."


# ---------------------------------------------------------------------------
# Database integration & security tests (against local PostgreSQL)
# ---------------------------------------------------------------------------


def test_db_logging_lifecycle_retries_retention_and_role_security():
    admin_conn = _get_admin_conn()
    admin_conn.autocommit = True
    conv_id = str(uuid.uuid4())
    req_id_1 = f"test-req-{uuid.uuid4()}"
    req_id_retry = f"test-retry-{uuid.uuid4()}"
    long_question = "Q " * 1500  # 3000 chars: must not be truncated
    long_answer = "A " * 2000    # 4000 chars: must not be truncated

    pg_cfg = _load_local_pg_env()
    logger_pw = f"tmp_logger_{uuid.uuid4().hex[:12]}"
    try:
        with admin_conn.cursor() as cur:
            cur.execute(f"ALTER ROLE jiit_chatbot_logger WITH PASSWORD '{logger_pw}';")

        logger_cfg = _make_log_config(
            log_db_host=pg_cfg["host"],
            log_db_port=pg_cfg["port"],
            log_db_name=pg_cfg["dbname"],
            log_db_user="jiit_chatbot_logger",
            log_db_password=logger_pw,
        )
        chat_log = ChatLogger(logger_cfg)

        # Turn 1
        id1 = chat_log.log_turn(
            ChatTurnLogRecord(
                conversation_id=conv_id,
                request_id=req_id_1,
                http_status=200,
                outcome="answered",
                client_ip="203.0.113.10",
                kind="Verified",
                intent="INT-001",
                answer_source="sql",
                session="2026-27",
                schema="public",
                sql_generated=True,
                sql_validated=True,
                sql_executed=True,
                sql_execution_time_ms=12.5,
                sql_tables=["public.jobs"],
                model_provider="gemini",
                latency_ms=150.0,
                user_content=long_question,
                assistant_content=long_answer,
            )
        )
        assert isinstance(id1, int)

        time.sleep(0.05)

        # Turn 2 + retry sharing same request_id and conversation_id
        id2 = chat_log.log_turn(
            ChatTurnLogRecord(
                conversation_id=conv_id,
                request_id=req_id_retry,
                http_status=500,
                outcome="server_error",
                client_ip="203.0.113.10",
                error_code="internal_error",
                user_content="retry me",
            )
        )
        id3 = chat_log.log_turn(
            ChatTurnLogRecord(
                conversation_id=conv_id,
                request_id=req_id_retry,
                http_status=200,
                outcome="answered",
                client_ip="203.0.113.10",
                user_content="retry me",
                assistant_content="retry succeeded",
            )
        )
        assert id2 != id3

        with admin_conn.cursor() as cur:
            cur.execute(
                "SELECT started_at, last_seen_at FROM chatbot.chat_conversation WHERE id = %s::uuid",
                (conv_id,),
            )
            started_at, last_seen_at = cur.fetchone()
            assert last_seen_at > started_at

            cur.execute(
                "SELECT count(*) FROM chatbot.chat_request WHERE conversation_id = %s::uuid",
                (conv_id,),
            )
            assert cur.fetchone()[0] == 3

            cur.execute(
                "SELECT count(*) FROM chatbot.chat_request WHERE request_id = %s",
                (req_id_retry,),
            )
            assert cur.fetchone()[0] == 2

            cur.execute(
                "SELECT role, content, content_sha256, content_chars FROM chatbot.chat_message "
                "WHERE request_log_id = %s ORDER BY seq",
                (id1,),
            )
            rows = cur.fetchall()
            assert len(rows) == 2
            assert rows[0][0] == "user"
            assert rows[0][1] == long_question
            assert rows[0][2] == hashlib.sha256(long_question.encode("utf-8")).hexdigest()
            assert rows[0][3] == len(long_question)
            assert rows[1][0] == "assistant"
            assert rows[1][1] == long_answer
            assert rows[1][2] == hashlib.sha256(long_answer.encode("utf-8")).hexdigest()
            assert rows[1][3] == len(long_answer)

            # Security checks on jiit_chatbot_logger
            logger_conn = psycopg2.connect(
                host=pg_cfg["host"],
                port=pg_cfg["port"],
                dbname=pg_cfg["dbname"],
                user="jiit_chatbot_logger",
                password=logger_pw,
            )
            try:
                with logger_conn.cursor() as lcur:
                    for forbidden in (
                        "SELECT count(*) FROM chatbot.chat_request",
                        "SELECT count(*) FROM chatbot.chat_message",
                        "DELETE FROM chatbot.chat_request",
                        "SELECT chatbot.fn_cleanup_chat_logs_v1(90)",
                    ):
                        with pytest.raises(psycopg2.Error):
                            lcur.execute(forbidden)
                        logger_conn.rollback()
            finally:
                logger_conn.close()

            # Retention cleanup test
            cur.execute(
                "UPDATE chatbot.chat_request SET created_at = now() - interval '91 days' WHERE id = %s",
                (id1,),
            )
            cur.execute("SELECT chatbot.fn_cleanup_chat_logs_v1(90)")
            deleted = cur.fetchone()[0]
            assert deleted >= 1
            cur.execute("SELECT count(*) FROM chatbot.chat_message WHERE request_log_id = %s", (id1,))
            assert cur.fetchone()[0] == 0
    finally:
        with admin_conn.cursor() as cur:
            cur.execute("DELETE FROM chatbot.chat_conversation WHERE id = %s::uuid", (conv_id,))
        admin_conn.close()
