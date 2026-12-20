"""Owner authentication, sessions, login lockout, and rate limiting.

Single-owner MVP design: one passphrase in ALBERT_PASSPHRASE. When it is unset
the app runs in open local-development mode and /api/health reports auth as
disabled. Never run open mode on a public host. Middleware wiring lives in
backend/app.py; this module holds the verifiable core logic.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import time
from collections import defaultdict

from fastapi import Request

SESSION_COOKIE = "albert_session"
SESSION_TTL_SECONDS = 14 * 24 * 3600
LOGIN_MAX_FAILURES = 5
LOGIN_LOCK_SECONDS = 600
PUBLIC_PATHS = {"/api/health", "/api/login"}

RATE_RULES = (  # (path prefix, env var, default requests per minute)
    ("/api/chat", "ALBERT_RATE_CHAT_PER_MIN", 30),
    ("/api/voice/", "ALBERT_RATE_VOICE_PER_MIN", 10),
    ("/api/login", "ALBERT_RATE_LOGIN_PER_MIN", 10),
)

_login_failures: dict[str, list[float]] = defaultdict(list)


def auth_enabled() -> bool:
    return bool(os.getenv("ALBERT_PASSPHRASE"))


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def check_passphrase(candidate: str) -> bool:
    expected = os.getenv("ALBERT_PASSPHRASE", "")
    if not expected:
        return False
    return hmac.compare_digest(candidate.encode(), expected.encode())


def login_locked(ip: str) -> bool:
    now = time.time()
    failures = [t for t in _login_failures[ip] if now - t < LOGIN_LOCK_SECONDS]
    _login_failures[ip] = failures
    return len(failures) >= LOGIN_MAX_FAILURES


def record_login_failure(ip: str) -> None:
    _login_failures[ip].append(time.time())


def clear_login_failures(ip: str) -> None:
    _login_failures.pop(ip, None)


def create_session(conn) -> str:
    """Store only the SHA-256 hash; the raw token exists only in the cookie."""
    token = secrets.token_urlsafe(32)
    conn.execute(
        "INSERT INTO sessions(token_hash, expires_at) VALUES (?, datetime('now', ?))",
        (_hash(token), f"+{SESSION_TTL_SECONDS} seconds"),
    )
    return token


def verify_session(conn, token: str | None) -> bool:
    if not token:
        return False
    return conn.execute(
        "SELECT 1 FROM sessions WHERE token_hash = ? AND expires_at > CURRENT_TIMESTAMP",
        (_hash(token),),
    ).fetchone() is not None


def delete_session(conn, token: str) -> None:
    conn.execute("DELETE FROM sessions WHERE token_hash = ?", (_hash(token),))


class RateLimiter:
    """In-memory fixed-window limiter (single-process MVP)."""

    def __init__(self):
        self._hits: dict[tuple[str, str], list[float]] = defaultdict(list)

    def allow(self, bucket: str, key: str, limit: int, window_seconds: int = 60) -> bool:
        now = time.time()
        hits = [t for t in self._hits[(bucket, key)] if now - t < window_seconds]
        if len(hits) >= limit:
            self._hits[(bucket, key)] = hits
            return False
        hits.append(now)
        self._hits[(bucket, key)] = hits
        return True

    def reset(self) -> None:
        self._hits.clear()


rate_limiter = RateLimiter()


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:"
    )
    if request.url.scheme == "https":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response
