"""Security utilities: CSRF tokens, auth decorators, and safe redirects."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from functools import wraps
from urllib.parse import urlparse

from flask import abort, current_app, g, redirect, request, session, url_for

from backend.utils.responses import api_error

CSRF_SESSION_KEY = "_csrf_token"
STATE_CHANGING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def generate_csrf_token() -> str:
    """Return the active session CSRF token, creating one if missing."""
    token = session.get(CSRF_SESSION_KEY)
    if not token or not isinstance(token, str):
        token = secrets.token_urlsafe(32)
        session[CSRF_SESSION_KEY] = token
    return token


def rotate_csrf_token() -> str:
    """Issue a fresh CSRF token after privilege changes (login/logout)."""
    token = secrets.token_urlsafe(32)
    session[CSRF_SESSION_KEY] = token
    return token


def validate_csrf_token(submitted_token: str | None) -> bool:
    """Constant-time check comparing submitted token against session token."""
    expected = session.get(CSRF_SESSION_KEY)
    if not expected or not submitted_token:
        return False
    return hmac.compare_digest(str(expected), str(submitted_token))


def enforce_csrf() -> None:
    """Flask before_request guard protecting all state-changing endpoints."""
    if not current_app.config.get("CSRF_ENABLED", True):
        return
    if request.method not in STATE_CHANGING_METHODS:
        return
    # Skip static files if somehow targeted
    if request.endpoint == "static":
        return

    token = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token")
    if not token and request.is_json:
        body = request.get_json(silent=True) or {}
        if isinstance(body, dict):
            token = body.get("csrf_token")
    if not validate_csrf_token(token):
        if request.path.startswith("/api/"):
            abort(403, description="Invalid or missing CSRF token.")
        abort(403, description="Your form session expired or CSRF verification failed. Please refresh and try again.")


def hash_reset_token(raw_token: str) -> str:
    """Hash a single-use password reset token with SHA-256 for DB storage."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def is_safe_redirect_url(target: str | None) -> bool:
    """Allow only same-origin relative paths to prevent open redirects."""
    if not target or not isinstance(target, str):
        return False
    parsed = urlparse(target)
    return parsed.scheme == "" and parsed.netloc == "" and target.startswith("/") and not target.startswith("//")


def get_safe_next_url(target: str | None, fallback_endpoint: str = "main.overview") -> str:
    """Return validated relative redirect path or fallback dashboard URL."""
    if is_safe_redirect_url(target):
        return target  # type: ignore[return-value]
    return url_for(fallback_endpoint)


def login_required(view_func):
    """Protect HTML dashboard views; redirect unauthenticated visitors to login."""

    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if g.get("current_user") is None:
            next_path = request.full_path.rstrip("?") if request.query_string else request.path
            return redirect(url_for("auth.login", next=next_path))
        return view_func(*args, **kwargs)

    return wrapped


def api_login_required(view_func):
    """Protect JSON API endpoints; return 401 when unauthenticated."""

    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if g.get("current_user") is None:
            return api_error("Authentication required. Please sign in.", status_code=401)
        return view_func(*args, **kwargs)

    return wrapped
