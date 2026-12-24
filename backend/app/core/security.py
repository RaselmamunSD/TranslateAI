"""Security helpers: Fernet secret vault, API key masking, and rate limiting."""

from __future__ import annotations

import base64
import hashlib
import time
from collections import defaultdict, deque
from typing import Any

from cryptography.fernet import Fernet, InvalidToken
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from .config import Settings


class SecretVault:
    """Encrypts/decrypts sensitive values at rest using Fernet."""

    def __init__(self, encryption_key: str = "") -> None:
        if encryption_key:
            try:
                self._fernet = Fernet(encryption_key.encode("utf-8"))
            except Exception:
                derived = base64.urlsafe_b64encode(hashlib.sha256(encryption_key.encode()).digest())
                self._fernet = Fernet(derived)
        else:
            # Deterministic local-machine ephemeral fallback when env key is unset
            # Users should configure SECRET_ENCRYPTION_KEY in production.
            self._fernet = Fernet(Fernet.generate_key())
        self.uses_configured_key = bool(encryption_key)

    def encrypt(self, plaintext: str) -> str:
        if not plaintext:
            return ""
        return self._fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")

    def decrypt(self, ciphertext: str) -> str:
        if not ciphertext:
            return ""
        try:
            return self._fernet.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
        except InvalidToken:
            return ""


def mask_api_key(key: str) -> str:
    """Return a safe display hint without exposing the secret key."""
    if not key:
        return ""
    if len(key) <= 8:
        return "••••••••"
    return f"{key[:4]}••••••{key[-4:]}"


class InMemoryRateLimiter:
    """Sliding-window per-client rate limiter for API protection."""

    def __init__(self, max_requests: int = 180, window_sec: float = 60.0) -> None:
        self.max_requests = max_requests
        self.window_sec = window_sec
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, client_key: str) -> bool:
        now = time.monotonic()
        bucket = self._hits[client_key]
        cutoff = now - self.window_sec
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            return False
        bucket.append(now)
        return True


class SecurityMiddleware(BaseHTTPMiddleware):
    """Adds security headers, optional local bearer check, and rate limiting."""

    def __init__(self, app: Any, settings: Settings) -> None:
        super().__init__(app)
        self.settings = settings
        self.limiter = InMemoryRateLimiter(max_requests=settings.rate_limit_requests_per_minute)

    async def dispatch(self, request: Request, call_next: Any) -> Response:
        path = request.url.path

        # Skip auth/rate limit for lightweight health checks and WebSocket upgrade
        if path.startswith("/api/") and path != "/api/v1/health":
            client_ip = request.client.host if request.client else "unknown"
            if not self.limiter.allow(client_ip):
                return Response(
                    content='{"detail":"Rate limit exceeded. Please slow down."}',
                    status_code=429,
                    media_type="application/json",
                )
            if self.settings.local_api_auth_token:
                auth_header = request.headers.get("authorization", "")
                expected = f"Bearer {self.settings.local_api_auth_token}"
                if auth_header != expected:
                    return Response(
                        content='{"detail":"Unauthorized"}',
                        status_code=401,
                        media_type="application/json",
                    )

        response: Response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "geolocation=(), camera=()"
        response.headers["Cache-Control"] = (
            "no-store" if path.startswith("/api/") else "public, max-age=300"
        )
        return response
