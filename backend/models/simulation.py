"""Read-only telemetry counts for simulation and training tables (Phases 2–4)."""

from __future__ import annotations

from typing import Any

from backend.database.db import get_db


def get_ai_pipeline_counts() -> dict[str, int]:
    """Return real SQLite row counts for simulation and RL artifacts."""
    conn = get_db()
    return {
        "training_sessions": conn.execute("SELECT COUNT(*) FROM training_sessions;").fetchone()[0],
        "training_episodes": conn.execute("SELECT COUNT(*) FROM training_episodes;").fetchone()[0],
        "q_tables": conn.execute("SELECT COUNT(*) FROM q_tables;").fetchone()[0],
        "simulation_runs": conn.execute("SELECT COUNT(*) FROM simulation_runs;").fetchone()[0],
        "simulation_steps": conn.execute("SELECT COUNT(*) FROM simulation_steps;").fetchone()[0],
    }


def get_recent_sessions(limit: int = 5) -> list[dict[str, Any]]:
    """Return real training session rows (empty list until Phase 4 runs)."""
    rows = get_db().execute(
        """
        SELECT ts.*, i.code AS intersection_code, i.name AS intersection_name
        FROM training_sessions ts
        JOIN intersections i ON i.id = ts.intersection_id
        ORDER BY ts.created_at DESC
        LIMIT ?;
        """,
        (limit,),
    ).fetchall()
    return [dict(r) for r in rows]


def save_simulation_run(
    intersection_id: int,
    state: dict[str, Any],
    name: str | None = None,
) -> dict[str, Any]:
    """Persist a real Fixed-Time simulation snapshot into SQLite simulation_runs."""
    metrics = state["metrics"]
    cfg = state["config"]
    run_name = (
        name.strip()
        if name and name.strip()
        else f"Fixed-Time ({cfg['density']}) @ {state['sim_time_sec']}s"
    )

    conn = get_db()
    cursor = conn.execute(
        """
        INSERT INTO simulation_runs (
            name, intersection_id, q_table_id, controller_type, scenario_name,
            status, total_steps, step_duration_sec, random_seed,
            total_vehicles, vehicles_cleared, avg_wait_time_sec,
            avg_queue_length, max_queue_length, total_reward, phase_switches
        ) VALUES (?, ?, NULL, 'fixed_time', ?, 'completed', ?, ?, ?, ?, ?, ?, ?, ?, 0, ?);
        """,
        (
            run_name,
            int(intersection_id),
            str(cfg["density"]),
            int(state["step_count"]),
            max(1, int(round(float(state["dt"]) * 10))),
            int(cfg["seed"]),
            int(metrics["total_spawned"]),
            int(metrics["total_cleared"]),
            float(metrics["avg_wait_time_sec"]),
            round(
                sum(p["total_queue"] for p in state["history"]) / max(1, len(state["history"])),
                2,
            ),
            max((p["total_queue"] for p in state["history"]), default=0),
            int(state["phase"]["switches"]),
        ),
    )
    conn.commit()
    row = conn.execute(
        "SELECT * FROM simulation_runs WHERE id = ?;", (int(cursor.lastrowid),)
    ).fetchone()
    return dict(row)


def list_recent_simulation_runs(limit: int = 8) -> list[dict[str, Any]]:
    """Return latest persisted simulation run snapshots."""
    rows = get_db().execute(
        """
        SELECT r.*, i.code AS intersection_code
        FROM simulation_runs r
        JOIN intersections i ON i.id = r.intersection_id
        ORDER BY r.id DESC
        LIMIT ?;
        """,
        (limit,),
    ).fetchall()
    return [dict(r) for r in rows]
