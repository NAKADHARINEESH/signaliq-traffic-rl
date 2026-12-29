"""SQLite repository for system audit and event logs."""

from __future__ import annotations

from typing import Any

from backend.database.db import get_db


def record_log(level: str, module: str, event: str, details: str = "") -> None:
    """Append an audit log entry to system_logs."""
    conn = get_db()
    conn.execute(
        """
        INSERT INTO system_logs (level, module, event, details)
        VALUES (?, ?, ?, ?);
        """,
        (level.upper(), module, event, details),
    )
    conn.commit()


def list_logs(limit: int = 50, level: str | None = None) -> list[dict[str, Any]]:
    """Retrieve recent audit log records, optionally filtered by severity level."""
    conn = get_db()
    safe_limit = max(1, min(int(limit), 200))
    if level and level.upper() in ("DEBUG", "INFO", "WARNING", "ERROR"):
        rows = conn.execute(
            """
            SELECT id, level, module, event, details, created_at
            FROM system_logs
            WHERE level = ?
            ORDER BY id DESC
            LIMIT ?;
            """,
            (level.upper(), safe_limit),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT id, level, module, event, details, created_at
            FROM system_logs
            ORDER BY id DESC
            LIMIT ?;
            """,
            (safe_limit,),
        ).fetchall()
    return [dict(r) for r in rows]
