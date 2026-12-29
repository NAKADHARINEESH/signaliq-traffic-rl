"""SQLite repository for system settings and RL hyperparameters."""

from __future__ import annotations

from typing import Any

from backend.database.db import get_db


def _cast_value(raw_value: str, value_type: str) -> Any:
    if value_type == "int":
        return int(float(raw_value))
    if value_type == "float":
        return float(raw_value)
    if value_type == "bool":
        return str(raw_value).strip().lower() in ("1", "true", "yes", "on")
    return raw_value


def list_settings() -> list[dict[str, Any]]:
    """Return all settings rows with typed values."""
    rows = get_db().execute(
        """
        SELECT key, value, value_type, category, label, description, min_val, max_val, updated_at
        FROM system_settings
        ORDER BY category ASC, rowid ASC;
        """
    ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["typed_value"] = _cast_value(item["value"], item["value_type"])
        result.append(item)
    return result


def get_settings_grouped() -> dict[str, list[dict[str, Any]]]:
    """Group all settings records by category."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for item in list_settings():
        grouped.setdefault(item["category"], []).append(item)
    return grouped


def get_settings_map() -> dict[str, Any]:
    """Return flat dictionary mapping setting keys to typed values."""
    return {item["key"]: item["typed_value"] for item in list_settings()}


def update_settings(updates: dict[str, Any]) -> list[dict[str, Any]]:
    """Persist validated key-value setting updates inside one transaction."""
    conn = get_db()
    for key, val in updates.items():
        conn.execute(
            """
            UPDATE system_settings
            SET value = ?, updated_at = datetime('now')
            WHERE key = ?;
            """,
            (str(val), key),
        )
    conn.commit()
    return list_settings()
