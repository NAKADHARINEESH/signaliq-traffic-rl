"""SQLite connection lifecycle, initialization, and live schema inspection."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from flask import Flask, current_app, g

from backend.database.schema import SCHEMA_VERSION, TABLE_PURPOSES, apply_schema
from backend.database.seed import seed_reference_data


def get_db_path(app: Flask | None = None) -> Path:
    """Return the configured SQLite database file path."""
    target_app = app or current_app
    return Path(target_app.config["DATABASE_PATH"])


def connect_sqlite(db_path: Path) -> sqlite3.Connection:
    """Create a configured SQLite connection with foreign keys and Row factory."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), detect_types=sqlite3.PARSE_DECLTYPES)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


def get_db() -> sqlite3.Connection:
    """Get or open the request-scoped SQLite database connection."""
    if "db" not in g:
        g.db = connect_sqlite(get_db_path())
    return g.db


def close_db(exception: BaseException | None = None) -> None:  # noqa: ARG001
    """Close the request-scoped SQLite connection if opened."""
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_db(app: Flask) -> dict[str, Any]:
    """Ensure SQLite database directory exists, apply schema, and seed defaults."""
    db_path = get_db_path(app)
    conn = connect_sqlite(db_path)
    try:
        apply_schema(conn)
        seeded = seed_reference_data(conn)
        return {
            "db_path": str(db_path),
            "schema_version": SCHEMA_VERSION,
            "seeded": seeded,
        }
    finally:
        conn.close()


def run_integrity_check() -> dict[str, Any]:
    """Execute SQLite PRAGMA integrity_check and foreign_key_check."""
    conn = get_db()
    integrity_rows = conn.execute("PRAGMA integrity_check;").fetchall()
    integrity_messages = [row[0] for row in integrity_rows]
    fk_violations = conn.execute("PRAGMA foreign_key_check;").fetchall()
    is_healthy = integrity_messages == ["ok"] and len(fk_violations) == 0
    return {
        "healthy": is_healthy,
        "integrity_messages": integrity_messages,
        "foreign_key_violations": len(fk_violations),
    }


def get_schema_inspection() -> dict[str, Any]:
    """Inspect live SQLite tables, columns, indexes, row counts, and file size."""
    conn = get_db()
    db_path = get_db_path()
    file_size_bytes = db_path.stat().st_size if db_path.exists() else 0
    sqlite_version = conn.execute("SELECT sqlite_version();").fetchone()[0]
    journal_mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]

    table_rows = conn.execute(
        """
        SELECT name FROM sqlite_master
        WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
        ORDER BY name ASC;
        """
    ).fetchall()

    tables: list[dict[str, Any]] = []
    total_rows = 0

    for row in table_rows:
        table_name = row["name"]
        columns_raw = conn.execute(f'PRAGMA table_info("{table_name}");').fetchall()
        fks_raw = conn.execute(f'PRAGMA foreign_key_list("{table_name}");').fetchall()
        indexes_raw = conn.execute(f'PRAGMA index_list("{table_name}");').fetchall()
        row_count = conn.execute(f'SELECT COUNT(*) FROM "{table_name}";').fetchone()[0]
        total_rows += row_count

        fk_map = {
            fk["from"]: f"{fk['table']}.{fk['to']} (ON DELETE {fk['on_delete']})"
            for fk in fks_raw
        }

        columns = [
            {
                "cid": col["cid"],
                "name": col["name"],
                "type": col["type"] or "ANY",
                "notnull": bool(col["notnull"]),
                "default_value": col["dflt_value"],
                "primary_key": bool(col["pk"]),
                "foreign_key": fk_map.get(col["name"]),
            }
            for col in columns_raw
        ]

        purpose_meta = TABLE_PURPOSES.get(
            table_name,
            {"phase": "Core", "purpose": "Application persistence table."},
        )

        tables.append(
            {
                "name": table_name,
                "row_count": row_count,
                "column_count": len(columns),
                "index_count": len(indexes_raw),
                "foreign_key_count": len(fks_raw),
                "phase": purpose_meta["phase"],
                "purpose": purpose_meta["purpose"],
                "columns": columns,
            }
        )

    return {
        "database_file": db_path.name,
        "database_path": str(db_path),
        "sqlite_version": sqlite_version,
        "schema_version": SCHEMA_VERSION,
        "journal_mode": journal_mode,
        "file_size_bytes": file_size_bytes,
        "file_size_kb": round(file_size_bytes / 1024, 2),
        "table_count": len(tables),
        "total_rows": total_rows,
        "tables": tables,
    }
