"""SQLite repository for intersection topology and signal timing configurations."""

from __future__ import annotations

import sqlite3
from typing import Any

from backend.database.db import get_db


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    data["is_active"] = bool(data.get("is_active", 0))
    data["total_lanes"] = (
        data["lanes_north"] + data["lanes_south"] + data["lanes_east"] + data["lanes_west"]
    )
    return data


def list_intersections() -> list[dict[str, Any]]:
    """Return all configured intersections, active one first."""
    rows = get_db().execute(
        """
        SELECT * FROM intersections
        ORDER BY is_active DESC, id ASC;
        """
    ).fetchall()
    return [_row_to_dict(row) for row in rows]


def get_intersection_by_id(intersection_id: int) -> dict[str, Any] | None:
    """Fetch a single intersection by primary key."""
    row = get_db().execute(
        "SELECT * FROM intersections WHERE id = ?;",
        (intersection_id,),
    ).fetchone()
    return _row_to_dict(row) if row else None


def get_active_intersection() -> dict[str, Any] | None:
    """Fetch the currently active intersection profile, if any."""
    row = get_db().execute(
        "SELECT * FROM intersections WHERE is_active = 1 ORDER BY id ASC LIMIT 1;"
    ).fetchone()
    if row is None:
        row = get_db().execute("SELECT * FROM intersections ORDER BY id ASC LIMIT 1;").fetchone()
    return _row_to_dict(row) if row else None


def create_intersection(payload: dict[str, Any]) -> dict[str, Any]:
    """Insert a new intersection profile. Optionally sets it active."""
    conn = get_db()
    if payload.get("is_active"):
        conn.execute("UPDATE intersections SET is_active = 0;")

    cursor = conn.execute(
        """
        INSERT INTO intersections (
            code, name, intersection_type, description,
            lanes_north, lanes_south, lanes_east, lanes_west,
            approach_length_m, saturation_flow_veh_per_min,
            min_green_sec, max_green_sec, yellow_sec, all_red_sec,
            is_active
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            payload["code"],
            payload["name"],
            payload["intersection_type"],
            payload["description"],
            payload["lanes_north"],
            payload["lanes_south"],
            payload["lanes_east"],
            payload["lanes_west"],
            payload["approach_length_m"],
            payload["saturation_flow_veh_per_min"],
            payload["min_green_sec"],
            payload["max_green_sec"],
            payload["yellow_sec"],
            payload["all_red_sec"],
            1 if payload.get("is_active") else 0,
        ),
    )
    conn.commit()
    created = get_intersection_by_id(int(cursor.lastrowid))
    assert created is not None
    return created


def update_intersection(intersection_id: int, payload: dict[str, Any]) -> dict[str, Any] | None:
    """Update an existing intersection profile."""
    conn = get_db()
    existing = get_intersection_by_id(intersection_id)
    if existing is None:
        return None

    if payload.get("is_active"):
        conn.execute("UPDATE intersections SET is_active = 0 WHERE id != ?;", (intersection_id,))

    conn.execute(
        """
        UPDATE intersections
        SET code = ?,
            name = ?,
            intersection_type = ?,
            description = ?,
            lanes_north = ?,
            lanes_south = ?,
            lanes_east = ?,
            lanes_west = ?,
            approach_length_m = ?,
            saturation_flow_veh_per_min = ?,
            min_green_sec = ?,
            max_green_sec = ?,
            yellow_sec = ?,
            all_red_sec = ?,
            is_active = ?,
            updated_at = datetime('now')
        WHERE id = ?;
        """,
        (
            payload["code"],
            payload["name"],
            payload["intersection_type"],
            payload["description"],
            payload["lanes_north"],
            payload["lanes_south"],
            payload["lanes_east"],
            payload["lanes_west"],
            payload["approach_length_m"],
            payload["saturation_flow_veh_per_min"],
            payload["min_green_sec"],
            payload["max_green_sec"],
            payload["yellow_sec"],
            payload["all_red_sec"],
            1 if payload.get("is_active") else 0,
            intersection_id,
        ),
    )
    conn.commit()
    return get_intersection_by_id(intersection_id)


def set_active_intersection(intersection_id: int) -> dict[str, Any] | None:
    """Promote an intersection to the active profile."""
    conn = get_db()
    existing = get_intersection_by_id(intersection_id)
    if existing is None:
        return None

    conn.execute("UPDATE intersections SET is_active = 0;")
    conn.execute(
        "UPDATE intersections SET is_active = 1, updated_at = datetime('now') WHERE id = ?;",
        (intersection_id,),
    )
    conn.commit()
    return get_intersection_by_id(intersection_id)


def delete_intersection(intersection_id: int) -> tuple[bool, str | None]:
    """Delete an intersection if not referenced and not the last remaining record."""
    conn = get_db()
    existing = get_intersection_by_id(intersection_id)
    if existing is None:
        return False, "Intersection not found."

    total_count = conn.execute("SELECT COUNT(*) FROM intersections;").fetchone()[0]
    if total_count <= 1:
        return False, "At least one intersection profile must remain configured."

    try:
        conn.execute("DELETE FROM intersections WHERE id = ?;", (intersection_id,))
        if existing["is_active"]:
            next_row = conn.execute(
                "SELECT id FROM intersections ORDER BY id ASC LIMIT 1;"
            ).fetchone()
            if next_row:
                conn.execute(
                    "UPDATE intersections SET is_active = 1 WHERE id = ?;",
                    (next_row["id"],),
                )
        conn.commit()
        return True, None
    except sqlite3.IntegrityError:
        return False, "Cannot delete intersection because simulation or training records reference it."
