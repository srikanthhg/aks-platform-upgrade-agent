from __future__ import annotations

import re
import shutil
import time
import uuid
from contextlib import asynccontextmanager
from typing import AsyncIterator

from database import connect_db
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from api.routes import router
from config import get_settings
from telemetry import (
    current_trace_id,
    initialize_telemetry,
    record_http_request,
    reset_log_context,
    set_log_context,
)
from tools.logger import logger

settings = get_settings()
_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    initialize_telemetry(settings.applicationinsights_connection_string, "api")
    logger.info("AKS Upgrade Agent API starting in %s mode", settings.app_environment)
    yield
    logger.info("AKS Upgrade Agent API stopping")


app = FastAPI(title="AKS Upgrade Agent API", version="4.2.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-API-Key", "X-Request-ID"],
    expose_headers=["X-Request-ID", "X-Trace-ID"],
)


@app.middleware("http")
async def correlation_and_metrics(request: Request, call_next):
    supplied_id = request.headers.get("X-Request-ID", "")
    request_id = supplied_id if _REQUEST_ID_PATTERN.fullmatch(supplied_id) else str(uuid.uuid4())
    tokens = set_log_context(request_id=request_id)
    started = time.perf_counter()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        response.headers["X-Request-ID"] = request_id
        trace_id = current_trace_id()
        if trace_id:
            response.headers["X-Trace-ID"] = trace_id
        return response
    finally:
        route = request.scope.get("route")
        route_name = getattr(route, "path", "unmatched")
        duration = time.perf_counter() - started
        record_http_request(request.method, route_name, status_code, duration)
        logger.info(
            "HTTP request completed method=%s route=%s status_code=%s duration_ms=%.2f",
            request.method,
            route_name,
            status_code,
            duration * 1000,
        )
        reset_log_context(tokens)


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-API-Key", "X-Request-ID"],
    expose_headers=["X-Request-ID", "X-Trace-ID"],
)
app.include_router(router, prefix="/api/v1", tags=["workflows"])


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/ready")
def ready():
    try:
        with connect_db(connect_timeout=5) as connection:
            connection.execute("SELECT 1").fetchone()
    except Exception:
        logger.exception("Readiness check failed: PostgreSQL is unavailable")
        raise HTTPException(503, "PostgreSQL is not ready") from None
    return {"status": "ready"}


@app.get("/diagnostics")
def diagnostics():
    return {
        "environment": settings.app_environment,
        "auth_mode": settings.auth_mode,
        "allow_real_upgrades": settings.allow_real_upgrades,
        "default_dry_run": settings.default_dry_run,
        "ai_advisor_enabled": settings.ai_enabled,
        "ai_provider": "Azure OpenAI" if settings.ai_enabled else None,
        "database": "postgresql",
        "az_available": shutil.which("az") is not None,
        "kubectl_available": shutil.which("kubectl") is not None,
        "kubelogin_available": shutil.which("kubelogin") is not None,
        "multi_replica_supported": True,
    }
