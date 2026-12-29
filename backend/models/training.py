"""SQLite repository for Q-Learning training sessions, episodes, and Q-tables."""

from __future__ import annotations

from typing import Any

from backend.database.db import get_db


def create_training_session(
    *,
    name: str,
    intersection_id: int,
    scenario_name: str,
    total_episodes: int,
    alpha: float,
    gamma: float,
    epsilon_start: float,
    epsilon_end: float,
    epsilon_decay: float,
    random_seed: int,
    notes: str = "",
) -> int:
    conn = get_db()
    cursor = conn.execute(
        """
        INSERT INTO training_sessions (
            name, intersection_id, algorithm, scenario_name, status,
            total_episodes, episodes_completed, alpha, gamma,
            epsilon_start, epsilon_end, epsilon_decay, random_seed,
            notes, started_at
        ) VALUES (?, ?, 'q_learning', ?, 'running', ?, 0, ?, ?, ?, ?, ?, ?, ?, datetime('now'));
        """,
        (
            name,
            int(intersection_id),
            scenario_name,
            int(total_episodes),
            float(alpha),
            float(gamma),
            float(epsilon_start),
            float(epsilon_end),
            float(epsilon_decay),
            int(random_seed),
            notes,
        ),
    )
    conn.commit()
    return int(cursor.lastrowid)


def save_training_episodes(session_id: int, episodes: list[dict[str, Any]]) -> None:
    conn = get_db()
    conn.executemany(
        """
        INSERT INTO training_episodes (
            session_id, episode_number, total_reward, avg_wait_time_sec,
            avg_queue_length, max_queue_length, vehicles_cleared,
            phase_switches, epsilon, q_states_visited, duration_ms
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """,
        [
            (
                int(session_id),
                int(ep["episode_number"]),
                float(ep["total_reward"]),
                float(ep["avg_wait_time_sec"]),
                float(ep["avg_queue_length"]),
                int(ep["max_queue_length"]),
                int(ep["vehicles_cleared"]),
                int(ep["phase_switches"]),
                float(ep["epsilon"]),
                int(ep["q_states_visited"]),
                float(ep["duration_ms"]),
            )
            for ep in episodes
        ],
    )
    conn.execute(
        """
        UPDATE training_sessions
        SET episodes_completed = ?, status = 'completed', completed_at = datetime('now')
        WHERE id = ?;
        """,
        (len(episodes), int(session_id)),
    )
    conn.commit()


def save_q_table_artifact(
    *,
    session_id: int,
    label: str,
    file_path: str,
    state_count: int,
    action_count: int,
    file_size_bytes: int,
) -> dict[str, Any]:
    conn = get_db()
    conn.execute("UPDATE q_tables SET is_active = 0;")
    cursor = conn.execute(
        """
        INSERT INTO q_tables (
            session_id, label, file_path, state_count, action_count, file_size_bytes, is_active
        ) VALUES (?, ?, ?, ?, ?, ?, 1);
        """,
        (
            int(session_id),
            label,
            file_path,
            int(state_count),
            int(action_count),
            int(file_size_bytes),
        ),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM q_tables WHERE id = ?;", (int(cursor.lastrowid),)).fetchone()
    return dict(row)


def get_active_q_table_record() -> dict[str, Any] | None:
    row = get_db().execute(
        """
        SELECT q.*, ts.scenario_name, ts.total_episodes, ts.alpha, ts.gamma,
               ts.epsilon_start, ts.epsilon_end, ts.epsilon_decay, ts.random_seed,
               ts.completed_at AS trained_at
        FROM q_tables q
        JOIN training_sessions ts ON ts.id = q.session_id
        WHERE q.is_active = 1
        ORDER BY q.id DESC
        LIMIT 1;
        """
    ).fetchone()
    return dict(row) if row else None


def get_session_episodes(session_id: int) -> list[dict[str, Any]]:
    rows = get_db().execute(
        """
        SELECT episode_number, total_reward, avg_wait_time_sec, avg_queue_length,
               max_queue_length, vehicles_cleared, phase_switches, epsilon,
               q_states_visited, duration_ms
        FROM training_episodes
        WHERE session_id = ?
        ORDER BY episode_number ASC;
        """,
        (int(session_id),),
    ).fetchall()
    return [dict(r) for r in rows]


def list_training_sessions(limit: int = 10) -> list[dict[str, Any]]:
    rows = get_db().execute(
        """
        SELECT ts.*, i.code AS intersection_code,
               (SELECT COUNT(*) FROM q_tables q WHERE q.session_id = ts.id AND q.is_active = 1) AS is_active_model
        FROM training_sessions ts
        JOIN intersections i ON i.id = ts.intersection_id
        ORDER BY ts.id DESC
        LIMIT ?;
        """,
        (int(limit),),
    ).fetchall()
    return [dict(r) for r in rows]


def list_q_table_paths() -> list[str]:
    rows = get_db().execute("SELECT file_path FROM q_tables;").fetchall()
    return [str(r["file_path"]) for r in rows]


def clear_training_records() -> None:
    conn = get_db()
    conn.execute("DELETE FROM q_tables;")
    conn.execute("DELETE FROM training_episodes;")
    conn.execute("DELETE FROM training_sessions;")
    conn.commit()
