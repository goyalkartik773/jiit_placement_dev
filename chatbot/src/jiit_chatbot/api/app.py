"""FastAPI application for the JIIT placement chatbot backend."""

from __future__ import annotations

import logging
import time
import uuid
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from typing import Any, Dict

from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from ..core.config import BackendConfig
from ..core.contracts import ApiEnvelope, ChatRequest
from ..observability.chat_log import (
    ChatLogger,
    ChatTurnLogRecord,
    classify_outcome,
    normalize_conversation_id,
)
from ..orchestration.chat_orchestrator import ChatBackend

logger = logging.getLogger(__name__)
config = BackendConfig.from_env()
backend = ChatBackend(config=config)
chat_logger = ChatLogger(config=config)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Best-effort init; failures are logged, not fatal.
    try:
        await run_in_threadpool(backend.initialize)
    except Exception as exc:  # noqa: BLE001
        logger.warning("backend init failed: %s", type(exc).__name__)
    yield


app = FastAPI(title="JIIT Placement Chatbot", version="2.0.0", lifespan=lifespan)

origins = [o.strip() for o in config.cors_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins or ["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


# Simple in-memory per-IP rate limiter (sliding window).
_rate_buckets: Dict[str, deque] = defaultdict(deque)


def _rate_limit_ok(client_ip: str) -> bool:
    limit = config.rate_limit_per_minute
    if limit <= 0:
        return True
    now = time.time()
    bucket = _rate_buckets[client_ip]
    while bucket and bucket[0] < now - 60:
        bucket.popleft()
    if len(bucket) >= limit:
        return False
    bucket.append(now)
    return True


def _extract_client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        first = forwarded.split(",")[0].strip()
        if first:
            return first
    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return real_ip.strip()
    return request.client.host if request.client else "unknown"


def _elapsed_ms(request: Request) -> float:
    start = getattr(request.state, "start_time", None)
    if start is None:
        return 0.0
    return round((time.perf_counter() - start) * 1000.0, 2)


def _log_once(request: Request, record: ChatTurnLogRecord) -> None:
    if getattr(request.state, "chat_logged", False):
        return
    request.state.chat_logged = True
    chat_logger.log_turn(record)


@app.middleware("http")
async def add_request_id(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    request.state.request_id = request_id
    request.state.conversation_id = normalize_conversation_id(request.headers.get("X-Conversation-ID"))
    request.state.start_time = time.perf_counter()
    request.state.chat_logged = False
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id

    if (
        request.url.path == "/api/chat"
        and request.method == "POST"
        and not getattr(request.state, "chat_logged", False)
    ):
        record = ChatTurnLogRecord(
            conversation_id=request.state.conversation_id,
            request_id=request_id,
            http_status=response.status_code,
            outcome=classify_outcome(response.status_code),
            client_ip=_extract_client_ip(request),
            latency_ms=_elapsed_ms(request),
            error_code=getattr(request.state, "error_code", None)
            or ("validation_error" if response.status_code in (400, 422) else None),
            error_detail=getattr(request.state, "error_detail", None),
            user_content=getattr(request.state, "user_message", None),
        )
        await run_in_threadpool(_log_once, request, record)

    return response


@app.get("/healthz")
async def healthz() -> Dict[str, Any]:
    db_check: Dict[str, Any] = {}
    if config.execution_enabled:
        from jiit_chatbot.text_to_sql.sql_executor import verify_readonly_role

        db_check = await run_in_threadpool(verify_readonly_role)
    return {
        "status": "ok",
        "enabled": config.enabled,
        "execution_enabled": config.execution_enabled,
        "db_role_check": db_check,
    }


@app.get("/readyz")
async def readyz() -> Dict[str, Any]:
    caps = await run_in_threadpool(backend.capabilities)
    ready = bool(config.enabled and caps.get("RagAvailable") and caps.get("ProviderAvailable"))
    if config.execution_enabled:
        ready = ready and bool(caps.get("DatabaseConnected"))
    return {"status": "ready" if ready else "degraded", "capabilities": caps}


@app.get("/api/chat/capabilities")
async def capabilities() -> ApiEnvelope:
    if not config.enabled:
        raise HTTPException(status_code=404, detail="Chatbot disabled")
    data = await run_in_threadpool(backend.capabilities)
    return ApiEnvelope(status="success", Message=None, Data=data)


@app.post("/api/chat")
async def chat(request: ChatRequest, raw_request: Request) -> ApiEnvelope:
    request_id = getattr(raw_request.state, "request_id", str(uuid.uuid4()))
    conversation_id = getattr(
        raw_request.state,
        "conversation_id",
        normalize_conversation_id(raw_request.headers.get("X-Conversation-ID")),
    )
    client_ip = _extract_client_ip(raw_request)
    raw_request.state.user_message = request.Message

    if not config.enabled:
        raw_request.state.error_code = "chatbot_disabled"
        raw_request.state.error_detail = "Chatbot disabled"
        raise HTTPException(status_code=404, detail="Chatbot disabled")
    if not _rate_limit_ok(client_ip):
        raw_request.state.error_code = "rate_limited"
        raw_request.state.error_detail = "Rate limit exceeded"
        raise HTTPException(status_code=429, detail="Rate limit exceeded")
    if not request.Message or not request.Message.strip():
        raw_request.state.error_code = "empty_message"
        raw_request.state.error_detail = "Message is required"
        raise HTTPException(status_code=400, detail="Message is required")

    profile = request.Profile.model_dump() if request.Profile else None
    history = [h.model_dump() for h in request.History] if request.History else None
    try:
        answer = await run_in_threadpool(
            backend.handle_chat,
            request.Message,
            profile,
            bool(request.IncludeEvidence),
            request_id,
            history,
            request.Session,
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("chat request failed request_id=%s: %s", request_id, type(exc).__name__)
        raw_request.state.error_code = "internal_error"
        raw_request.state.error_detail = type(exc).__name__
        await run_in_threadpool(
            _log_once,
            raw_request,
            ChatTurnLogRecord(
                conversation_id=conversation_id,
                request_id=request_id,
                http_status=500,
                outcome="server_error",
                client_ip=client_ip,
                session=request.Session,
                latency_ms=_elapsed_ms(raw_request),
                error_code="internal_error",
                error_detail=type(exc).__name__,
                user_content=request.Message,
            ),
        )
        raise HTTPException(status_code=500, detail="Internal server error") from exc

    sql_meta = answer.SqlMetadata or {}
    await run_in_threadpool(
        _log_once,
        raw_request,
        ChatTurnLogRecord(
            conversation_id=conversation_id,
            request_id=request_id,
            http_status=200,
            outcome=classify_outcome(200, answer=answer),
            client_ip=client_ip,
            kind=answer.Kind,
            intent=answer.Intent,
            answer_source=answer.AnswerSource,
            session=answer.Session or request.Session,
            schema=answer.Schema,
            sql_generated=sql_meta.get("generated"),
            sql_validated=sql_meta.get("validated"),
            sql_executed=sql_meta.get("executed"),
            sql_execution_time_ms=sql_meta.get("execution_time_ms"),
            sql_tables=sql_meta.get("tables_used") or None,
            sql_validation_errors=sql_meta.get("validation_errors") or None,
            sql_execution_blocked=bool(sql_meta.get("execution_blocked")) if "execution_blocked" in sql_meta else None,
            model_provider=config.llm_provider,
            model_name=config.llm_model,
            latency_ms=_elapsed_ms(raw_request),
            diagnostics=answer.Diagnostics,
            user_content=request.Message,
            assistant_content=answer.Text,
        ),
    )
    return ApiEnvelope(status="success", Message=None, Data=answer.model_dump())


@app.exception_handler(Exception)
async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("unhandled error: %s", type(exc).__name__)
    if request.url.path == "/api/chat" and request.method == "POST":
        request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
        conversation_id = getattr(
            request.state,
            "conversation_id",
            normalize_conversation_id(request.headers.get("X-Conversation-ID")),
        )
        await run_in_threadpool(
            _log_once,
            request,
            ChatTurnLogRecord(
                conversation_id=conversation_id,
                request_id=request_id,
                http_status=500,
                outcome="server_error",
                client_ip=_extract_client_ip(request),
                latency_ms=_elapsed_ms(request),
                error_code="unhandled_exception",
                error_detail=type(exc).__name__,
                user_content=getattr(request.state, "user_message", None),
            ),
        )
    return JSONResponse(
        status_code=500,
        content={"status": "error", "Message": "Internal server error", "Data": None},
    )
