"""Standardized JSON response helpers for REST API endpoints."""

from __future__ import annotations

from typing import Any

from flask import jsonify


def api_success(
    data: Any = None,
    message: str | None = None,
    status_code: int = 200,
    meta: dict[str, Any] | None = None,
):
    """Return a consistent JSON success envelope."""
    payload: dict[str, Any] = {"ok": True}
    if message is not None:
        payload["message"] = message
    if data is not None:
        payload["data"] = data
    if meta is not None:
        payload["meta"] = meta
    return jsonify(payload), status_code


def api_error(
    message: str,
    status_code: int = 400,
    errors: dict[str, str] | list[str] | None = None,
):
    """Return a consistent JSON error envelope."""
    payload: dict[str, Any] = {"ok": False, "error": message}
    if errors is not None:
        payload["errors"] = errors
    return jsonify(payload), status_code
