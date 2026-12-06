"""Runtime configuration for the JIIT placement chatbot backend.

All values come from environment variables (or ``.env``). Nothing is
hardcoded; execution is disabled unless explicitly enabled.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

from .paths import REPO_ROOT


def _load_dotenv() -> None:
    # Resolved once in :mod:`jiit_chatbot.core.paths` so this module never
    # has to guess how deep it sits inside the package tree.
    root = REPO_ROOT
    env_path = root / ".env"
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv()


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
class BackendConfig:
    enabled: bool = True
    max_message_length: int = 2000
    rate_limit_per_minute: int = 30
    retrieval_top_k: int = 5
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    llm_provider: str = "gemini"
    llm_model: Optional[str] = None
    llm_timeout: float = 20.0

    execution_enabled: bool = False

    pg_host: str = "localhost"
    pg_port: int = 5432
    pg_database: str = "jiit_placement"
    pg_user: str = ""
    pg_password: str = ""

    statement_timeout_ms: int = 5_000
    max_rows: int = 100
    max_payload_bytes: int = 65_536
    connection_timeout_s: int = 5
    max_concurrent_executions: int = 5
    require_readonly_role: bool = True

    # Conversation audit logging (separate DB role, disabled by default)
    log_enabled: bool = False
    log_content: str = "full"
    log_retention_days: int = 90
    log_app_version: str = "2.0.0"
    log_db_host: str = ""
    log_db_port: int = 5432
    log_db_name: str = "jiit_placement"
    log_db_user: str = ""
    log_db_password: str = ""
    log_connect_timeout_s: int = 1
    log_statement_timeout_ms: int = 1000
    log_circuit_breaker_threshold: int = 3
    log_circuit_breaker_cooldown_s: float = 30.0

    @classmethod
    def from_env(cls) -> "BackendConfig":
        execution_enabled = _env_bool("CHATBOT_SQL_EXECUTION_ENABLED", False)
        pg_host = (
            _env("CHATBOT_DATABASE_HOST")
            or _env("CHATBOT_PG_HOST")
            or _env("PLACEMENT_PG_HOST", "localhost")
        )
        pg_port = (
            _env_int("CHATBOT_DATABASE_PORT", 0)
            or _env_int("CHATBOT_PG_PORT", 0)
            or _env_int("PLACEMENT_PG_PORT", 5432)
        )
        pg_database = (
            _env("CHATBOT_DATABASE_NAME")
            or _env("CHATBOT_PG_DB")
            or _env("PLACEMENT_PG_DB", "jiit_placement")
        )
        pg_user = (
            _env("CHATBOT_DATABASE_USER")
            or _env("CHATBOT_PG_USER")
            or _env("PLACEMENT_PG_USER", "")
        )
        pg_password = (
            _env("CHATBOT_DATABASE_PASSWORD")
            or _env("CHATBOT_PG_PASSWORD")
            or _env("PLACEMENT_PG_PASSWORD")
            or _env("PGPASSWORD")
        )
        return cls(
            enabled=_env_bool("CHATBOT_ENABLED", True),
            max_message_length=_env_int("CHATBOT_MAX_MESSAGE_LENGTH", 2000),
            rate_limit_per_minute=_env_int("CHATBOT_RATE_LIMIT_PER_MINUTE", 30),
            retrieval_top_k=_env_int("CHATBOT_RETRIEVAL_TOP_K", 5),
            cors_origins=_env("CHATBOT_CORS_ORIGINS", "http://localhost:5173,http://localhost:3000"),
            llm_provider=(_env("QU_LLM_PROVIDER", "gemini").lower() or "gemini"),
            llm_model=_env("QU_LLM_MODEL") or None,
            llm_timeout=float(_env("QU_LLM_TIMEOUT", "20") or 20),
            execution_enabled=execution_enabled,
            pg_host=pg_host,
            pg_port=pg_port,
            pg_database=pg_database,
            pg_user=pg_user,
            pg_password=pg_password,
            statement_timeout_ms=_env_int("CHATBOT_SQL_STATEMENT_TIMEOUT_MS", 5_000),
            max_rows=_env_int("CHATBOT_SQL_MAX_ROWS", 100),
            max_payload_bytes=_env_int("CHATBOT_SQL_MAX_PAYLOAD_BYTES", 65_536),
            connection_timeout_s=_env_int("CHATBOT_SQL_CONNECTION_TIMEOUT_SECONDS", 0)
            or _env_int("CHATBOT_SQL_CONNECTION_TIMEOUT_S", 5),
            max_concurrent_executions=_env_int("CHATBOT_SQL_MAX_CONCURRENT_EXECUTIONS", 5),
            require_readonly_role=_env_bool("CHATBOT_PG_REQUIRE_READONLY_ROLE", True),
            log_enabled=_env_bool("CHATBOT_LOG_ENABLED", False),
            log_content=(_env("CHATBOT_LOG_CONTENT", "full").lower() or "full"),
            log_retention_days=_env_int("CHATBOT_LOG_RETENTION_DAYS", 90),
            log_app_version=_env("CHATBOT_APP_VERSION", "2.0.0"),
            log_db_host=_env("CHATBOT_LOG_DB_HOST") or pg_host,
            log_db_port=_env_int("CHATBOT_LOG_DB_PORT", 0) or pg_port,
            log_db_name=_env("CHATBOT_LOG_DB_NAME") or pg_database,
            log_db_user=_env("CHATBOT_LOG_DB_USER") or _env("CHATBOT_LOG_PG_USER", ""),
            log_db_password=_env("CHATBOT_LOG_DB_PASSWORD") or _env("CHATBOT_LOG_PG_PASSWORD", ""),
            log_connect_timeout_s=max(1, _env_int("CHATBOT_LOG_CONNECT_TIMEOUT_S", 1)),
            log_statement_timeout_ms=max(100, _env_int("CHATBOT_LOG_STATEMENT_TIMEOUT_MS", 1000)),
            log_circuit_breaker_threshold=max(1, _env_int("CHATBOT_LOG_CIRCUIT_BREAKER_THRESHOLD", 3)),
            log_circuit_breaker_cooldown_s=float(_env("CHATBOT_LOG_CIRCUIT_BREAKER_COOLDOWN_S", "30") or 30),
        )

    @property
    def has_db_credentials(self) -> bool:
        return bool(self.pg_user and self.pg_password)

    @property
    def has_log_db_credentials(self) -> bool:
        return bool(self.log_db_host and self.log_db_user and self.log_db_password)
