"""Lightweight security dependencies: admin token guard and chat rate limiting."""

from __future__ import annotations

from collections import deque
import hmac
import threading
import time

from fastapi import Header, HTTPException, Request, status


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter keyed by client host."""

    def __init__(self, max_requests: int, window_seconds: int) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = {}

    def check(self, key: str) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds) for the given client key."""
        if self.max_requests <= 0:
            return True, 0

        now = time.monotonic()
        cutoff = now - self.window_seconds

        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                bucket = deque()
                self._buckets[key] = bucket

            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= self.max_requests:
                retry_after = max(1, int(self.window_seconds - (now - bucket[0])) + 1)
                return False, retry_after

            bucket.append(now)

            # Periodically prune idle keys to prevent unbounded memory growth.
            if len(self._buckets) > 1024:
                stale_keys = [
                    k for k, q in self._buckets.items() if not q or q[-1] <= cutoff
                ]
                for stale in stale_keys:
                    del self._buckets[stale]

            return True, 0


def _extract_bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.strip().split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip() or None
    return None


def require_document_admin(
    request: Request,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
    authorization: str | None = Header(default=None, alias="Authorization"),
) -> None:
    """Protect document CRUD and reindex endpoints behind opt-in flag + admin token."""
    settings = request.app.state.settings
    if not settings.enable_document_management:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Document management endpoints are disabled.",
        )

    expected = (settings.admin_api_token or "").strip()
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Document management requires ADMIN_API_TOKEN configuration.",
        )

    provided = (x_admin_token or "").strip() or _extract_bearer_token(authorization)
    if not provided:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Admin authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8")):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid admin token.",
        )


def require_chat_rate_limit(request: Request) -> None:
    """Enforce per-client sliding-window rate limits on chat requests."""
    limiter: SlidingWindowRateLimiter | None = getattr(
        request.app.state, "chat_rate_limiter", None
    )
    if limiter is None:
        return
    client_key = request.client.host if request.client else "unknown"
    allowed, retry_after = limiter.check(client_key)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please wait before sending another message.",
            headers={"Retry-After": str(retry_after)},
        )
