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
from ..orchestration.chat_orchestrator import ChatBackend

logger = logging.getLogger(__name__)
config = BackendConfig.from_env()
backend = ChatBackend(config=config)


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


@app.middleware("http")
async def add_request_id(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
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
    if not config.enabled:
        raise HTTPException(status_code=404, detail="Chatbot disabled")
    client_ip = raw_request.client.host if raw_request.client else "unknown"
    if not _rate_limit_ok(client_ip):
        raise HTTPException(status_code=429, detail="Rate limit exceeded")
    if not request.Message or not request.Message.strip():
        raise HTTPException(status_code=400, detail="Message is required")

    request_id = getattr(raw_request.state, "request_id", str(uuid.uuid4()))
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
        raise HTTPException(status_code=500, detail="Internal server error") from exc
    return ApiEnvelope(status="success", Message=None, Data=answer.model_dump())


@app.exception_handler(Exception)
async def _unhandled(_request: Request, exc: Exception) -> JSONResponse:
    logger.exception("unhandled error: %s", type(exc).__name__)
    return JSONResponse(
        status_code=500,
        content={"status": "error", "Message": "Internal server error", "Data": None},
    )
