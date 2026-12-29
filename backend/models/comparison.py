"""SQLite repository for paired Fixed-Time vs. Q-Learning comparison runs."""

from __future__ import annotations

import json
from typing import Any

from backend.database.db import get_db


def save_comparison_run(
    *,
    label: str,
    q_table_id: int | None,
    result: dict[str, Any],
) -> dict[str, Any]:
    """Persist a fair paired-seed comparison benchmark into SQLite."""
    rl = result["q_learning"]
    fx = result["fixed_time"]
    cmp_meta = result["comparison"]

    details_json = json.dumps(
        {
            "per_episode_rl": result.get("per_episode_rl", []),
            "per_episode_fixed": result.get("per_episode_fixed", []),
        }
    )

    conn = get_db()
    cursor = conn.execute(
        """
        INSERT INTO comparison_runs (
            label, q_table_id, scenario_name, episode_duration_sec, episodes_count,
            base_seed, fixed_green_sec,
            rl_avg_wait_sec, rl_avg_queue, rl_total_cleared, rl_throughput_veh_min,
            rl_avg_switches, rl_avg_reward,
            fx_avg_wait_sec, fx_avg_queue, fx_total_cleared, fx_throughput_veh_min,
            fx_avg_switches, fx_avg_reward,
            wait_improvement_pct, queue_improvement_pct, throughput_improvement_pct,
            details_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """,
        (
            label,
            int(q_table_id) if q_table_id is not None else None,
            str(result["scenario"]),
            int(result["episode_duration_sec"]),
            int(result["episodes"]),
            int(result["base_seed"]),
            int(result["fixed_green_sec"]),
            float(rl["avg_wait_time_sec"]),
            float(rl["avg_queue_length"]),
            int(rl["total_cleared"]),
            float(rl["throughput_veh_per_min"]),
            float(rl["avg_switches"]),
            float(rl["avg_reward"]),
            float(fx["avg_wait_time_sec"]),
            float(fx["avg_queue_length"]),
            int(fx["total_cleared"]),
            float(fx["throughput_veh_per_min"]),
            float(fx["avg_switches"]),
            float(fx["avg_reward"]),
            float(cmp_meta["wait_time_reduction_pct"]),
            float(cmp_meta["queue_reduction_pct"]),
            float(cmp_meta["throughput_improvement_pct"]),
            details_json,
        ),
    )
    conn.commit()
    return get_comparison_by_id(int(cursor.lastrowid))  # type: ignore[return-value]


def _hydrate_row(row: Any) -> dict[str, Any]:
    data = dict(row)
    try:
        data["details"] = json.loads(data.get("details_json") or "{}")
    except json.JSONDecodeError:
        data["details"] = {}
    return data


def get_comparison_by_id(comparison_id: int) -> dict[str, Any] | None:
    row = get_db().execute(
        "SELECT * FROM comparison_runs WHERE id = ?;", (int(comparison_id),)
    ).fetchone()
    return _hydrate_row(row) if row else None


def get_latest_comparison() -> dict[str, Any] | None:
    row = get_db().execute(
        "SELECT * FROM comparison_runs ORDER BY id DESC LIMIT 1;"
    ).fetchone()
    return _hydrate_row(row) if row else None


def list_comparison_runs(limit: int = 12) -> list[dict[str, Any]]:
    rows = get_db().execute(
        "SELECT * FROM comparison_runs ORDER BY id DESC LIMIT ?;",
        (int(limit),),
    ).fetchall()
    return [_hydrate_row(r) for r in rows]


def count_comparison_runs() -> int:
    return int(get_db().execute("SELECT COUNT(*) FROM comparison_runs;").fetchone()[0])
