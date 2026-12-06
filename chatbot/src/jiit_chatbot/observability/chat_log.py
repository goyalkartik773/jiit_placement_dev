"""Durable, fail-safe conversation audit logging for the JIIT placement chatbot.

Writes one atomic turn record via ``chatbot.fn_log_chat_turn_v1`` using a
dedicated least-privilege database connection (``jiit_chatbot_logger``) with
bounded connect/statement timeouts and a circuit breaker so logging outages
never degrade or fail user-facing chatbot responses.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import threading
import time
import uuid
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import psycopg2

from ..core.config import BackendConfig
from ..core.contracts import ChatAnswer

logger = logging.getLogger(__name__)

_SECRET_PATTERNS = [
    re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE),
    re.compile(r"\bAIza[0-9A-Za-z\-_]{20,}\b"),
    re.compile(r"\bgsk_[0-9A-Za-z]{20,}\b"),
    re.compile(r"\bsk-[0-9A-Za-z]{20,}\b"),
    re.compile(r"(password|passwd|secret|token|api_key|apikey)\s*[=:]\s*\S+", re.IGNORECASE),
]

_SENSITIVE_KEYS = {
    "authorization",
    "cookie",
    "password",
    "passwd",
    "secret",
    "token",
    "api_key",
    "apikey",
    "sql_params",
    "params",
    "traceback",
    "stacktrace",
    "chain_of_thought",
    "reasoning",
}


def sha256_hex(text: str) -> str:
    """Return the lowercase SHA-256 hex digest of UTF-8 text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sanitize_error_detail(detail: Optional[str], max_len: int = 500) -> Optional[str]:
    """Strip secrets, line breaks, and excessive length from error metadata."""
    if not detail:
        return None
    cleaned = " ".join(str(detail).split())
    for pattern in _SECRET_PATTERNS:
        cleaned = pattern.sub("[REDACTED]", cleaned)
    if len(cleaned) > max_len:
        cleaned = cleaned[: max_len - 3] + "..."
    return cleaned


def sanitize_diagnostics(diagnostics: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Return a sanitized shallow copy of internal diagnostics for audit storage."""
    if not diagnostics or not isinstance(diagnostics, dict):
        return None
    cleaned: Dict[str, Any] = {}
    for key, value in diagnostics.items():
        key_str = str(key)
        if key_str.lower() in _SENSITIVE_KEYS:
            continue
        if isinstance(value, str):
            cleaned[key_str] = sanitize_error_detail(value, max_len=300)
        elif isinstance(value, (int, float, bool)) or value is None:
            cleaned[key_str] = value
        elif isinstance(value, list):
            cleaned[key_str] = [
                sanitize_error_detail(str(item), max_len=200) if isinstance(item, str) else item
                for item in value[:10]
                if isinstance(item, (str, int, float, bool))
            ]
        elif isinstance(value, dict):
            nested = sanitize_diagnostics(value)
            if nested:
                cleaned[key_str] = nested
    return cleaned or None


def normalize_conversation_id(raw_value: Optional[str]) -> str:
    """Validate an incoming UUID conversation ID or generate a safe per-request UUID."""
    if raw_value:
        candidate = raw_value.strip()
        try:
            return str(uuid.UUID(candidate))
        except (ValueError, TypeError, AttributeError):
            pass
    return str(uuid.uuid4())


def classify_outcome(
    http_status: int,
    answer: Optional[ChatAnswer] = None,
    error_code: Optional[str] = None,
) -> str:
    """Map HTTP status and ChatAnswer state to the canonical audit outcome."""
    if http_status == 429:
        return "rate_limited"
    if 400 <= http_status < 500:
        return "client_error"
    if http_status >= 500 or error_code == "internal_error":
        return "server_error"
    if answer is not None:
        if answer.Kind in ("Unavailable", "Partial") or bool(answer.Diagnostics):
            return "degraded"
    return "answered"


@dataclass
class ChatTurnLogRecord:
    conversation_id: str
    request_id: str
    http_status: int
    outcome: str
    app_version: Optional[str] = None
    client_ip: Optional[str] = None
    kind: Optional[str] = None
    intent: Optional[str] = None
    answer_source: Optional[str] = None
    session: Optional[str] = None
    schema: Optional[str] = None
    sql_generated: Optional[bool] = None
    sql_validated: Optional[bool] = None
    sql_executed: Optional[bool] = None
    sql_execution_time_ms: Optional[float] = None
    sql_tables: Optional[List[str]] = None
    sql_validation_errors: Optional[List[str]] = None
    sql_execution_blocked: Optional[bool] = None
    model_provider: Optional[str] = None
    model_name: Optional[str] = None
    latency_ms: Optional[float] = None
    error_code: Optional[str] = None
    error_detail: Optional[str] = None
    diagnostics: Optional[Dict[str, Any]] = None
    user_content: Optional[str] = None
    assistant_content: Optional[str] = None


class ChatLogger:
    """Bounded synchronous best-effort logger with circuit breaker and counters."""

    def __init__(self, config: BackendConfig) -> None:
        self.config = config
        self._lock = threading.Lock()
        self._consecutive_failures = 0
        self._circuit_open_until = 0.0
        self.total_logged = 0
        self.total_failures = 0
        self.total_skipped_circuit = 0
        self.total_disabled = 0

    def is_circuit_open(self) -> bool:
        with self._lock:
            return time.monotonic() < self._circuit_open_until

    def stats(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "enabled": self.config.log_enabled,
                "total_logged": self.total_logged,
                "total_failures": self.total_failures,
                "total_skipped_circuit": self.total_skipped_circuit,
                "total_disabled": self.total_disabled,
                "consecutive_failures": self._consecutive_failures,
                "circuit_open": time.monotonic() < self._circuit_open_until,
            }

    def _record_success(self) -> None:
        with self._lock:
            self._consecutive_failures = 0
            self._circuit_open_until = 0.0
            self.total_logged += 1

    def _record_failure(self) -> None:
        with self._lock:
            self._consecutive_failures += 1
            self.total_failures += 1
            if self._consecutive_failures >= self.config.log_circuit_breaker_threshold:
                self._circuit_open_until = time.monotonic() + self.config.log_circuit_breaker_cooldown_s

    def _prepare_message(self, content: Optional[str]) -> tuple[Optional[str], Optional[str], Optional[int], bool]:
        if content is None:
            return None, None, None, False
        mode = (self.config.log_content or "full").lower()
        if mode == "none":
            redacted_text = "[REDACTED]"
            return redacted_text, sha256_hex(content), len(content), True
        return content, sha256_hex(content), len(content), False

    def _connect(self):
        return psycopg2.connect(
            host=self.config.log_db_host,
            port=self.config.log_db_port,
            dbname=self.config.log_db_name,
            user=self.config.log_db_user,
            password=self.config.log_db_password,
            connect_timeout=self.config.log_connect_timeout_s,
            options=f"-c statement_timeout={self.config.log_statement_timeout_ms}",
        )

    def log_turn(self, record: ChatTurnLogRecord) -> Optional[int]:
        """Persist one chat turn atomically. Never raises."""
        if not self.config.log_enabled or not self.config.has_log_db_credentials:
            with self._lock:
                self.total_disabled += 1
            return None

        if self.is_circuit_open():
            with self._lock:
                self.total_skipped_circuit += 1
            return None

        user_content, user_sha, user_chars, user_redacted = self._prepare_message(record.user_content)
        asst_content, asst_sha, asst_chars, asst_redacted = self._prepare_message(record.assistant_content)
        sanitized_detail = sanitize_error_detail(record.error_detail)
        sanitized_diag = sanitize_diagnostics(record.diagnostics)
        diag_json = json.dumps(sanitized_diag) if sanitized_diag is not None else None

        conn = None
        try:
            conn = self._connect()
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT chatbot.fn_log_chat_turn_v1(
                        %s::uuid,
                        %s::text,
                        %s::integer,
                        %s::text,
                        %s::text,
                        %s::text,
                        %s::text,
                        %s::text,
                        %s::text,
                        %s::text,
                        %s::text,
                        %s::boolean,
                        %s::boolean,
                        %s::boolean,
                        %s::double precision,
                        %s::text[],
                        %s::text[],
                        %s::boolean,
                        %s::text,
                        %s::text,
                        %s::double precision,
                        %s::text,
                        %s::text,
                        %s::jsonb,
                        %s::text,
                        %s::text,
                        %s::integer,
                        %s::boolean,
                        %s::text,
                        %s::text,
                        %s::integer,
                        %s::boolean
                    )
                    """,
                    (
                        record.conversation_id,
                        record.request_id,
                        record.http_status,
                        record.outcome,
                        record.app_version or self.config.log_app_version,
                        record.client_ip,
                        record.kind,
                        record.intent,
                        record.answer_source,
                        record.session,
                        record.schema,
                        record.sql_generated,
                        record.sql_validated,
                        record.sql_executed,
                        record.sql_execution_time_ms,
                        record.sql_tables,
                        record.sql_validation_errors,
                        record.sql_execution_blocked,
                        record.model_provider,
                        record.model_name,
                        record.latency_ms,
                        record.error_code,
                        sanitized_detail,
                        diag_json,
                        user_content,
                        user_sha,
                        user_chars,
                        user_redacted,
                        asst_content,
                        asst_sha,
                        asst_chars,
                        asst_redacted,
                    ),
                )
                row = cur.fetchone()
            conn.commit()
            self._record_success()
            return int(row[0]) if row and row[0] is not None else None
        except Exception as exc:  # noqa: BLE001
            if conn is not None:
                try:
                    conn.rollback()
                except Exception:  # noqa: BLE001
                    pass
            self._record_failure()
            logger.warning(
                "chat_log failed request_id=%s err=%s",
                record.request_id,
                type(exc).__name__,
            )
            return None
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:  # noqa: BLE001
                    pass
