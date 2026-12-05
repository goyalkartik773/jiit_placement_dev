"""Controlled PostgreSQL execution for validated Text-to-SQL previews.

This module is the ONLY place in the chatbot package that opens a database
connection. It never receives an LLM draft: callers must pass SQL that has
already cleared ``sql_validator.validate_sql`` together with the resolved
session/schema context, and execution is gated by application configuration.

Design notes
------------
* Credentials come from environment variables only (``CHATBOT_PG_*`` with
  fallback to ``PLACEMENT_PG_*`` for host/port/database). No secrets are
  hardcoded and none are ever logged.
* The configured role is expected to be a dedicated read-only role. A best-effort
  role-capability check is performed at startup and reported via
  :func:`verify_readonly_role`; it never silently upgrades privileges.
* Every execution runs inside a read-only transaction with a transaction-local
  ``statement_timeout``. Result rows are fetched with a hard cap and the
  caller is told when the cap was hit; aggregates are NOT rewritten, so their
  semantics are preserved (the cap is a fetch-time guard, documented as such).
* Raw database errors are logged server-side; students receive a safe,
  generic message.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence

logger = logging.getLogger(__name__)

_DEFAULT_STATEMENT_TIMEOUT_MS = 5_000
_DEFAULT_MAX_ROWS = 100
_DEFAULT_MAX_PAYLOAD_BYTES = 65_536
_DEFAULT_CONNECTION_TIMEOUT_S = 5
_DEFAULT_MAX_CONCURRENT_EXECUTIONS = 5


def _env(name: str, default: str = "") -> str:
    value = os.environ.get(name)
    return value if value not in (None, "") else default


def _env_int(name: str, default: int) -> int:
    try:
        return int(_env(name, str(default)))
    except ValueError:
        return default


def _env_bool(name: str, default: bool = False) -> bool:
    raw = _env(name)
    if raw == "":
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


@dataclass
class ExecutionConfig:
    """Runtime configuration for controlled execution."""

    enabled: bool = False
    host: str = "localhost"
    port: int = 5432
    database: str = "jiit_placement"
    user: str = ""
    password: str = ""
    statement_timeout_ms: int = _DEFAULT_STATEMENT_TIMEOUT_MS
    max_rows: int = _DEFAULT_MAX_ROWS
    max_payload_bytes: int = _DEFAULT_MAX_PAYLOAD_BYTES
    connection_timeout_s: int = _DEFAULT_CONNECTION_TIMEOUT_S
    max_concurrent_executions: int = _DEFAULT_MAX_CONCURRENT_EXECUTIONS
    require_readonly_role: bool = True

    @classmethod
    def from_env(cls) -> "ExecutionConfig":
        host = (
            _env("CHATBOT_DATABASE_HOST")
            or _env("CHATBOT_PG_HOST")
            or _env("PLACEMENT_PG_HOST", "localhost")
        )
        port = (
            _env_int("CHATBOT_DATABASE_PORT", 0)
            or _env_int("CHATBOT_PG_PORT", 0)
            or _env_int("PLACEMENT_PG_PORT", 5432)
        )
        database = (
            _env("CHATBOT_DATABASE_NAME")
            or _env("CHATBOT_PG_DB")
            or _env("PLACEMENT_PG_DB", "jiit_placement")
        )
        user = (
            _env("CHATBOT_DATABASE_USER")
            or _env("CHATBOT_PG_USER")
            or _env("PLACEMENT_PG_USER", "")
        )
        password = (
            _env("CHATBOT_DATABASE_PASSWORD")
            or _env("CHATBOT_PG_PASSWORD")
            or _env("PLACEMENT_PG_PASSWORD")
            or _env("PGPASSWORD")
        )
        return cls(
            enabled=_env_bool("CHATBOT_SQL_EXECUTION_ENABLED", False),
            host=host,
            port=port,
            database=database,
            user=user,
            password=password,
            statement_timeout_ms=_env_int("CHATBOT_SQL_STATEMENT_TIMEOUT_MS", _DEFAULT_STATEMENT_TIMEOUT_MS),
            max_rows=_env_int("CHATBOT_SQL_MAX_ROWS", _DEFAULT_MAX_ROWS),
            max_payload_bytes=_env_int("CHATBOT_SQL_MAX_PAYLOAD_BYTES", _DEFAULT_MAX_PAYLOAD_BYTES),
            connection_timeout_s=_env_int("CHATBOT_SQL_CONNECTION_TIMEOUT_SECONDS", 0)
            or _env_int("CHATBOT_SQL_CONNECTION_TIMEOUT_S", _DEFAULT_CONNECTION_TIMEOUT_S),
            max_concurrent_executions=_env_int("CHATBOT_SQL_MAX_CONCURRENT_EXECUTIONS", _DEFAULT_MAX_CONCURRENT_EXECUTIONS),
            require_readonly_role=_env_bool("CHATBOT_PG_REQUIRE_READONLY_ROLE", True),
        )

    @property
    def has_credentials(self) -> bool:
        return bool(self.user and self.password)

    @property
    def dsn(self) -> str:
        auth = f"{self.user}:{self.password}@" if self.password else f"{self.user}@"
        return f"postgresql://{auth}{self.host}:{self.port}/{self.database}"


@dataclass
class ExecutionResult:
    """Outcome of one controlled execution. Never raises to callers."""

    success: bool
    sql: str
    session: Optional[str] = None
    schema: Optional[str] = None
    columns: List[str] = field(default_factory=list)
    rows: List[Dict[str, Any]] = field(default_factory=list)
    row_count: int = 0
    truncated: bool = False
    execution_time_ms: float = 0.0
    error: Optional[str] = None  # safe, student-facing message
    error_code: Optional[str] = None


def _safe_error(exc: BaseException) -> tuple[str, str]:
    """Map a DB exception to a (safe_message, code) pair. Never leaks internals."""
    text = str(exc).lower()
    if "timeout" in text or "canceling statement" in text:
        return "The query took too long and was cancelled.", "timeout"
    if "permission denied" in text or "insufficient privilege" in text:
        return "The database role is not permitted to run this query.", "permission_denied"
    if "operator does not exist" in text:
        return "The query used an incompatible data type comparison.", "type_mismatch"
    if "does not exist" in text or "undefined" in text:
        return "The query referenced an object that is not available.", "invalid_object"
    if "syntax error" in text:
        return "The validated SQL could not be executed.", "invalid_sql"
    if "connection" in text or "could not connect" in text or "refused" in text:
        return "The placement database is currently unavailable.", "connection_failed"
    return "The placement database could not complete this request.", "execution_failed"


def verify_readonly_role(config: Optional[ExecutionConfig] = None) -> Dict[str, Any]:
    """Best-effort check that the configured role lacks write/DDL privileges.

    Returns a dict with ``ok`` (bool), ``role`` and ``issues`` (list). Never
    raises. A failed check is a warning, not a hard block, so development
    setups keep working; production should treat ``ok is False`` as a blocker.
    """
    cfg = config or ExecutionConfig.from_env()
    result: Dict[str, Any] = {"ok": True, "role": cfg.user, "issues": []}
    if not cfg.has_credentials:
        result["ok"] = False
        result["issues"].append("no credentials configured")
        return result
    try:
        import psycopg2
    except ImportError:  # pragma: no cover - dependency declared
        result["ok"] = False
        result["issues"].append("psycopg2 not installed")
        return result
    try:
        conn = psycopg2.connect(
            host=cfg.host,
            port=cfg.port,
            dbname=cfg.database,
            user=cfg.user,
            password=cfg.password,
            connect_timeout=cfg.connection_timeout_s,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("verify_readonly_role: connection failed: %s", type(exc).__name__)
        result["ok"] = False
        result["issues"].append("connection failed")
        return result
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT rolsuper, rolcreatedb, rolcreaterole, rolcanlogin "
                "FROM pg_roles WHERE rolname = %s",
                (cfg.user,),
            )
            row = cur.fetchone()
            if row is None:
                result["ok"] = False
                result["issues"].append("role not found")
                return result
            superuser, createdb, createrole, canlogin = row
            if superuser:
                result["issues"].append("role is a superuser")
            if createdb:
                result["issues"].append("role can create databases")
            if createrole:
                result["issues"].append("role can create roles")
            if not canlogin:
                result["issues"].append("role cannot log in")
            # Check for write privileges on any placement table.
            cur.execute(
                "SELECT count(*) FROM information_schema.role_table_grants "
                "WHERE grantee = %s AND privilege_type IN "
                "('INSERT','UPDATE','DELETE','TRUNCATE','REFERENCES','TRIGGER')",
                (cfg.user,),
            )
            write_grants = (cur.fetchone() or [0])[0]
            if write_grants:
                result["issues"].append(f"{write_grants} write/DDL grants present")
            if result["issues"]:
                result["ok"] = False
    except Exception as exc:  # noqa: BLE001
        logger.warning("verify_readonly_role: check failed: %s", type(exc).__name__)
        result["issues"].append("check failed")
        result["ok"] = False
    finally:
        try:
            conn.close()
        except Exception:  # noqa: BLE001
            pass
    return result


def _columns_from_cursor(cursor: Any) -> List[str]:
    if cursor.description is None:
        return []
    return [str(desc[0]) for desc in cursor.description]


_EXECUTION_SEMAPHORES: Dict[int, threading.Semaphore] = {}
_EXECUTION_SEMAPHORES_LOCK = threading.Lock()


def _execution_semaphore(limit: int) -> threading.Semaphore:
    limit = max(1, int(limit))
    with _EXECUTION_SEMAPHORES_LOCK:
        sem = _EXECUTION_SEMAPHORES.get(limit)
        if sem is None:
            sem = threading.Semaphore(limit)
            _EXECUTION_SEMAPHORES[limit] = sem
        return sem


def execute_sql(
    sql: str,
    *,
    config: Optional[ExecutionConfig] = None,
    schema: Optional[str] = None,
    session: Optional[str] = None,
    expected_tables: Optional[Sequence[str]] = None,
    timeout_override_ms: Optional[int] = None,
) -> ExecutionResult:
    """Execute one already-validated SQL statement under a read-only transaction.

    ``sql`` MUST have passed ``sql_validator.validate_sql``. This function does
    not re-parse; it enforces the runtime guards (enabled flag, credentials,
    read-only transaction, statement timeout, row cap, payload cap) and returns
    a safe :class:`ExecutionResult`.
    """
    cfg = config or ExecutionConfig.from_env()
    started = time.perf_counter()

    if not cfg.enabled:
        return ExecutionResult(
            success=False,
            sql=sql,
            session=session,
            schema=schema,
            error="SQL execution is disabled by configuration.",
            error_code="execution_disabled",
            execution_time_ms=(time.perf_counter() - started) * 1000.0,
        )
    if not cfg.has_credentials:
        return ExecutionResult(
            success=False,
            sql=sql,
            session=session,
            schema=schema,
            error="SQL execution is not configured (missing database credentials).",
            error_code="execution_not_configured",
            execution_time_ms=(time.perf_counter() - started) * 1000.0,
        )
    if not isinstance(sql, str) or not sql.strip():
        return ExecutionResult(
            success=False,
            sql=sql or "",
            session=session,
            schema=schema,
            error="No SQL statement to execute.",
            error_code="empty_sql",
            execution_time_ms=(time.perf_counter() - started) * 1000.0,
        )

    timeout_ms = timeout_override_ms if timeout_override_ms is not None else cfg.statement_timeout_ms

    try:
        import psycopg2
        import psycopg2.extras
    except ImportError:  # pragma: no cover - dependency declared
        return ExecutionResult(
            success=False,
            sql=sql,
            session=session,
            schema=schema,
            error="Database driver is not installed.",
            error_code="driver_missing",
            execution_time_ms=(time.perf_counter() - started) * 1000.0,
        )

    conn = None
    sem = _execution_semaphore(getattr(cfg, "max_concurrent_executions", _DEFAULT_MAX_CONCURRENT_EXECUTIONS))
    acquired = sem.acquire(timeout=max(1, int(cfg.connection_timeout_s)))
    if not acquired:
        return ExecutionResult(
            success=False,
            sql=sql,
            session=session,
            schema=schema,
            error="The database is busy. Please try again.",
            error_code="busy",
            execution_time_ms=(time.perf_counter() - started) * 1000.0,
        )
    try:
        conn = psycopg2.connect(
            host=cfg.host,
            port=cfg.port,
            dbname=cfg.database,
            user=cfg.user,
            password=cfg.password,
            connect_timeout=cfg.connection_timeout_s,
        )
        # Read-only transaction: psycopg2's set_session(readonly=True) issues
        # SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY, which the server
        # enforces for the whole session. We additionally wrap in a transaction
        # and roll back at the end so nothing is ever committed.
        conn.set_session(readonly=True, autocommit=False)
        with conn.cursor() as cur:
            # Transaction-local statement timeout (milliseconds).
            cur.execute("SET LOCAL statement_timeout = %s", (int(timeout_ms),))
            cur.execute(sql)
            columns = _columns_from_cursor(cur)
            rows: List[Dict[str, Any]] = []
            truncated = False
            # Fetch one extra row to detect truncation without an extra round trip.
            batch = cur.fetchmany(cfg.max_rows + 1)
            if len(batch) > cfg.max_rows:
                truncated = True
                batch = batch[: cfg.max_rows]
            for record in batch:
                rows.append({columns[i]: record[i] for i in range(len(columns))})

        # Defensive payload cap: drop trailing rows if the serialized size is too big.
        payload_size = 0
        kept: List[Dict[str, Any]] = []
        for row in rows:
            import json as _json

            size = len(_json.dumps(row, default=str).encode("utf-8"))
            if payload_size + size > cfg.max_payload_bytes and kept:
                truncated = True
                break
            payload_size += size
            kept.append(row)
        rows = kept

        conn.rollback()
        return ExecutionResult(
            success=True,
            sql=sql,
            session=session,
            schema=schema,
            columns=columns,
            rows=rows,
            row_count=len(rows),
            truncated=truncated,
            execution_time_ms=(time.perf_counter() - started) * 1000.0,
        )
    except Exception as exc:  # noqa: BLE001
        safe_message, code = _safe_error(exc)
        logger.warning(
            "sql_executor: execution failed (%s): %s",
            type(exc).__name__,
            str(exc)[:300],
        )
        if conn is not None:
            try:
                conn.rollback()
            except Exception:  # noqa: BLE001
                pass
        return ExecutionResult(
            success=False,
            sql=sql,
            session=session,
            schema=schema,
            error=safe_message,
            error_code=code,
            execution_time_ms=(time.perf_counter() - started) * 1000.0,
        )
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:  # noqa: BLE001
                pass
        sem.release()


__all__ = [
    "ExecutionConfig",
    "ExecutionResult",
    "execute_sql",
    "verify_readonly_role",
]
