"""Observability: structured logging, request IDs, latency metrics, version."""

from __future__ import annotations

import json
import logging
import sys
import threading
import time
import uuid
from contextvars import ContextVar
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

APP_VERSION = "1.0.0"

_LOG_RECORD_ATTRS = {
    "name",
    "msg",
    "args",
    "levelname",
    "levelno",
    "pathname",
    "filename",
    "module",
    "exc_info",
    "exc_text",
    "stack_info",
    "lineno",
    "funcName",
    "created",
    "msecs",
    "relativeCreated",
    "thread",
    "threadName",
    "processName",
    "process",
    "message",
    "asctime",
}

request_id_var: ContextVar[str] = ContextVar("request_id", default="")


class JsonFormatter(logging.Formatter):
    """JSON log formatter emitting one structured record per line."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": self.formatTime(record, datefmt="%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": request_id_var.get(),
        }
        payload.update(
            {k: v for k, v in record.__dict__.items() if k not in _LOG_RECORD_ATTRS}
        )
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        return json.dumps(payload)


def setup_logging(level: int = logging.INFO) -> None:
    """Configure the root logger to emit structured JSON to stdout."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)


def set_request_id(value: str) -> None:
    request_id_var.set(value)


class Metrics:
    """Thread-safe in-memory request counters and latency timings."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._request_count: dict[str, int] = {}
        self._latency_sum_ms: dict[str, float] = {}
        self._latency_max_ms: dict[str, float] = {}

    def record(self, method: str, path: str, status: int, duration_ms: float) -> None:
        key = f"{method} {path}"
        with self._lock:
            self._request_count[key] = self._request_count.get(key, 0) + 1
            self._latency_sum_ms[key] = self._latency_sum_ms.get(key, 0.0) + duration_ms
            current_max = self._latency_max_ms.get(key, 0.0)
            if duration_ms > current_max:
                self._latency_max_ms[key] = duration_ms

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            keys = list(self._request_count.keys())
        result: dict[str, Any] = {}
        for key in keys:
            count = self._request_count[key]
            result[key] = {
                "requests": count,
                "avg_latency_ms": round(self._latency_sum_ms[key] / count, 2),
                "max_latency_ms": round(self._latency_max_ms[key], 2),
            }
        return result


metrics = Metrics()


class ObservabilityMiddleware(BaseHTTPMiddleware):
    """Assigns a correlation ID, logs each request, and records latency metrics."""

    async def dispatch(self, request: Request, call_next):
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex
        token = request_id_var.set(rid)
        logger = get_logger("advisorflow.request")
        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:  # observability must never break the request  # noqa: BLE001
            request_id_var.reset(token)
            duration_ms = (time.perf_counter() - start) * 1000
            metrics.record(request.method, request.url.path, 500, duration_ms)
            logger.error(
                "request failed",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "status": 500,
                    "duration_ms": round(duration_ms, 2),
                    "request_id": rid,
                },
            )
            raise
        duration_ms = (time.perf_counter() - start) * 1000
        status = response.status_code
        metrics.record(request.method, request.url.path, status, duration_ms)
        logger.info(
            "request completed",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status": status,
                "duration_ms": round(duration_ms, 2),
                "request_id": rid,
            },
        )
        response.headers["x-request-id"] = rid
        response.headers["x-response-time-ms"] = str(round(duration_ms, 2))
        request_id_var.reset(token)
        return response
