"""
FinSage AI — Lightweight In-Memory Sliding-Window Rate Limiter
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict

from fastapi import Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Per-IP sliding-window rate limiter with stricter limits on auth routes."""

    def __init__(self, app) -> None:
        super().__init__(app)
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    async def dispatch(self, request: Request, call_next):
        if settings.ENVIRONMENT.lower() == "testing":
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        path = request.url.path
        is_auth = "/auth/login" in path or "/auth/register" in path
        bucket_key = f"{client_ip}:{'auth' if is_auth else 'api'}"
        limit = (
            settings.AUTH_RATE_LIMIT_PER_MINUTE
            if is_auth
            else settings.RATE_LIMIT_REQUESTS_PER_MINUTE
        )
        now = time.monotonic()
        window = 60.0

        with self._lock:
            q = self._hits[bucket_key]
            while q and now - q[0] > window:
                q.popleft()
            if len(q) >= limit:
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content={
                        "error": "Rate limit exceeded. Please wait before retrying.",
                        "detail": "Too many requests",
                    },
                    headers={"Retry-After": "60"},
                )
            q.append(now)

        return await call_next(request)
