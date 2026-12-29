"""Idempotent reference data seeding for Phase 1.

NOTE: This module seeds ONLY reference topology (1 default intersection),
default validated hyperparameters, and an initialization audit log entry.
It intentionally does NOT insert fake AI training metrics or dummy runs.
"""

from __future__ import annotations

import sqlite3

from backend.utils.constants import DEFAULT_INTERSECTION, DEFAULT_SETTINGS


def seed_reference_data(conn: sqlite3.Connection) -> dict[str, int]:
    """Insert baseline reference records if missing. Returns inserted counts."""
    cursor = conn.cursor()
    inserted = {"intersections": 0, "settings": 0, "logs": 0}

    # 1. Seed reference intersection only when intersections table is empty
    existing_intersections = cursor.execute(
        "SELECT COUNT(*) FROM intersections"
    ).fetchone()[0]
    if existing_intersections == 0:
        cursor.execute(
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
                DEFAULT_INTERSECTION["code"],
                DEFAULT_INTERSECTION["name"],
                DEFAULT_INTERSECTION["intersection_type"],
                DEFAULT_INTERSECTION["description"],
                DEFAULT_INTERSECTION["lanes_north"],
                DEFAULT_INTERSECTION["lanes_south"],
                DEFAULT_INTERSECTION["lanes_east"],
                DEFAULT_INTERSECTION["lanes_west"],
                DEFAULT_INTERSECTION["approach_length_m"],
                DEFAULT_INTERSECTION["saturation_flow_veh_per_min"],
                DEFAULT_INTERSECTION["min_green_sec"],
                DEFAULT_INTERSECTION["max_green_sec"],
                DEFAULT_INTERSECTION["yellow_sec"],
                DEFAULT_INTERSECTION["all_red_sec"],
                DEFAULT_INTERSECTION["is_active"],
            ),
        )
        inserted["intersections"] = 1

    # 2. Seed missing default settings without overwriting user-customized values
    for setting in DEFAULT_SETTINGS:
        cursor.execute(
            """
            INSERT OR IGNORE INTO system_settings (
                key, value, value_type, category, label, description, min_val, max_val
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                setting["key"],
                setting["value"],
                setting["value_type"],
                setting["category"],
                setting["label"],
                setting["description"],
                setting["min_val"],
                setting["max_val"],
            ),
        )
        if cursor.rowcount > 0:
            inserted["settings"] += 1

    # 3. Record initial setup log entry once when logs table is empty
    existing_logs = cursor.execute("SELECT COUNT(*) FROM system_logs").fetchone()[0]
    if existing_logs == 0:
        cursor.execute(
            """
            INSERT INTO system_logs (level, module, event, details)
            VALUES (?, ?, ?, ?)
            """,
            (
                "INFO",
                "database.init",
                "Database initialized",
                "Phase 1 SQLite schema verified and baseline configuration seeded.",
            ),
        )
        inserted["logs"] = 1

    conn.commit()
    return inserted
