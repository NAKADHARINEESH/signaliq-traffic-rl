"""SQLite schema DDL definitions designed for all six development phases."""

from __future__ import annotations

import sqlite3

SCHEMA_VERSION = 3

SCHEMA_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS schema_metadata (
        key         TEXT PRIMARY KEY,
        value       TEXT NOT NULL,
        updated_at  TEXT NOT NULL DEFAULT (datetime('now'))
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS intersections (
        id                          INTEGER PRIMARY KEY AUTOINCREMENT,
        code                        TEXT NOT NULL UNIQUE,
        name                        TEXT NOT NULL,
        intersection_type           TEXT NOT NULL DEFAULT 'four_way'
                                    CHECK (intersection_type IN ('four_way', 't_junction')),
        description                 TEXT NOT NULL DEFAULT '',
        lanes_north                 INTEGER NOT NULL DEFAULT 2 CHECK (lanes_north BETWEEN 1 AND 6),
        lanes_south                 INTEGER NOT NULL DEFAULT 2 CHECK (lanes_south BETWEEN 1 AND 6),
        lanes_east                  INTEGER NOT NULL DEFAULT 2 CHECK (lanes_east BETWEEN 1 AND 6),
        lanes_west                  INTEGER NOT NULL DEFAULT 2 CHECK (lanes_west BETWEEN 1 AND 6),
        approach_length_m           INTEGER NOT NULL DEFAULT 250 CHECK (approach_length_m BETWEEN 50 AND 1000),
        saturation_flow_veh_per_min INTEGER NOT NULL DEFAULT 18 CHECK (saturation_flow_veh_per_min BETWEEN 4 AND 60),
        min_green_sec               INTEGER NOT NULL DEFAULT 10 CHECK (min_green_sec BETWEEN 5 AND 60),
        max_green_sec               INTEGER NOT NULL DEFAULT 60 CHECK (max_green_sec BETWEEN 15 AND 180),
        yellow_sec                  INTEGER NOT NULL DEFAULT 3 CHECK (yellow_sec BETWEEN 2 AND 10),
        all_red_sec                 INTEGER NOT NULL DEFAULT 2 CHECK (all_red_sec BETWEEN 0 AND 10),
        is_active                   INTEGER NOT NULL DEFAULT 0 CHECK (is_active IN (0, 1)),
        created_at                  TEXT NOT NULL DEFAULT (datetime('now')),
        updated_at                  TEXT NOT NULL DEFAULT (datetime('now')),
        CHECK (max_green_sec > min_green_sec)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS system_settings (
        key         TEXT PRIMARY KEY,
        value       TEXT NOT NULL,
        value_type  TEXT NOT NULL CHECK (value_type IN ('int', 'float', 'str', 'bool')),
        category    TEXT NOT NULL,
        label       TEXT NOT NULL,
        description TEXT NOT NULL DEFAULT '',
        min_val     REAL,
        max_val     REAL,
        updated_at  TEXT NOT NULL DEFAULT (datetime('now'))
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS training_sessions (
        id                  INTEGER PRIMARY KEY AUTOINCREMENT,
        name                TEXT NOT NULL,
        intersection_id     INTEGER NOT NULL,
        algorithm           TEXT NOT NULL DEFAULT 'q_learning',
        scenario_name       TEXT NOT NULL DEFAULT 'balanced',
        status              TEXT NOT NULL DEFAULT 'pending'
                            CHECK (status IN ('pending', 'running', 'completed', 'failed', 'cancelled')),
        total_episodes      INTEGER NOT NULL CHECK (total_episodes >= 1),
        episodes_completed  INTEGER NOT NULL DEFAULT 0,
        alpha               REAL NOT NULL,
        gamma               REAL NOT NULL,
        epsilon_start       REAL NOT NULL,
        epsilon_end         REAL NOT NULL,
        epsilon_decay       REAL NOT NULL,
        random_seed         INTEGER,
        notes               TEXT NOT NULL DEFAULT '',
        started_at          TEXT,
        completed_at        TEXT,
        created_at          TEXT NOT NULL DEFAULT (datetime('now')),
        FOREIGN KEY (intersection_id) REFERENCES intersections (id) ON DELETE RESTRICT
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS training_episodes (
        id                  INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id          INTEGER NOT NULL,
        episode_number      INTEGER NOT NULL,
        total_reward        REAL NOT NULL,
        avg_wait_time_sec   REAL NOT NULL,
        avg_queue_length    REAL NOT NULL,
        max_queue_length    INTEGER NOT NULL,
        vehicles_cleared    INTEGER NOT NULL,
        phase_switches      INTEGER NOT NULL,
        epsilon             REAL NOT NULL,
        q_states_visited    INTEGER NOT NULL DEFAULT 0,
        duration_ms         REAL NOT NULL DEFAULT 0,
        created_at          TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE (session_id, episode_number),
        FOREIGN KEY (session_id) REFERENCES training_sessions (id) ON DELETE CASCADE
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS q_tables (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id      INTEGER NOT NULL,
        label           TEXT NOT NULL,
        file_path       TEXT NOT NULL,
        state_count     INTEGER NOT NULL DEFAULT 0,
        action_count    INTEGER NOT NULL DEFAULT 2,
        file_size_bytes INTEGER NOT NULL DEFAULT 0,
        is_active       INTEGER NOT NULL DEFAULT 0 CHECK (is_active IN (0, 1)),
        created_at      TEXT NOT NULL DEFAULT (datetime('now')),
        FOREIGN KEY (session_id) REFERENCES training_sessions (id) ON DELETE CASCADE
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS simulation_runs (
        id                  INTEGER PRIMARY KEY AUTOINCREMENT,
        name                TEXT NOT NULL,
        intersection_id     INTEGER NOT NULL,
        q_table_id          INTEGER,
        controller_type     TEXT NOT NULL
                            CHECK (controller_type IN ('fixed_time', 'q_learning')),
        scenario_name       TEXT NOT NULL DEFAULT 'balanced',
        status              TEXT NOT NULL DEFAULT 'completed'
                            CHECK (status IN ('running', 'completed', 'failed')),
        total_steps         INTEGER NOT NULL DEFAULT 0,
        step_duration_sec   INTEGER NOT NULL DEFAULT 5,
        random_seed         INTEGER,
        total_vehicles      INTEGER NOT NULL DEFAULT 0,
        vehicles_cleared    INTEGER NOT NULL DEFAULT 0,
        avg_wait_time_sec   REAL NOT NULL DEFAULT 0,
        avg_queue_length    REAL NOT NULL DEFAULT 0,
        max_queue_length    INTEGER NOT NULL DEFAULT 0,
        total_reward        REAL NOT NULL DEFAULT 0,
        phase_switches      INTEGER NOT NULL DEFAULT 0,
        created_at          TEXT NOT NULL DEFAULT (datetime('now')),
        FOREIGN KEY (intersection_id) REFERENCES intersections (id) ON DELETE RESTRICT,
        FOREIGN KEY (q_table_id) REFERENCES q_tables (id) ON DELETE SET NULL
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS simulation_steps (
        id                  INTEGER PRIMARY KEY AUTOINCREMENT,
        run_id              INTEGER NOT NULL,
        step_index          INTEGER NOT NULL,
        sim_time_sec        INTEGER NOT NULL,
        active_phase        TEXT NOT NULL CHECK (active_phase IN ('NS_GREEN', 'EW_GREEN', 'YELLOW', 'ALL_RED')),
        action_taken        TEXT NOT NULL CHECK (action_taken IN ('HOLD', 'SWITCH', 'FIXED')),
        queue_north         INTEGER NOT NULL DEFAULT 0,
        queue_south         INTEGER NOT NULL DEFAULT 0,
        queue_east          INTEGER NOT NULL DEFAULT 0,
        queue_west          INTEGER NOT NULL DEFAULT 0,
        arrivals_total      INTEGER NOT NULL DEFAULT 0,
        departures_total    INTEGER NOT NULL DEFAULT 0,
        step_reward         REAL NOT NULL DEFAULT 0,
        UNIQUE (run_id, step_index),
        FOREIGN KEY (run_id) REFERENCES simulation_runs (id) ON DELETE CASCADE
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS system_logs (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        level       TEXT NOT NULL DEFAULT 'INFO'
                    CHECK (level IN ('DEBUG', 'INFO', 'WARNING', 'ERROR')),
        module      TEXT NOT NULL,
        event       TEXT NOT NULL,
        details     TEXT NOT NULL DEFAULT '',
        created_at  TEXT NOT NULL DEFAULT (datetime('now'))
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS users (
        id            INTEGER PRIMARY KEY AUTOINCREMENT,
        full_name     TEXT NOT NULL,
        email         TEXT NOT NULL UNIQUE COLLATE NOCASE,
        password_hash TEXT NOT NULL,
        role          TEXT NOT NULL DEFAULT 'operator'
                      CHECK (role IN ('admin', 'operator')),
        last_login_at TEXT,
        created_at    TEXT NOT NULL DEFAULT (datetime('now')),
        updated_at    TEXT NOT NULL DEFAULT (datetime('now'))
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS password_reset_tokens (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id     INTEGER NOT NULL,
        token_hash  TEXT NOT NULL UNIQUE,
        expires_at  TEXT NOT NULL,
        used_at     TEXT,
        created_at  TEXT NOT NULL DEFAULT (datetime('now')),
        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS comparison_runs (
        id                       INTEGER PRIMARY KEY AUTOINCREMENT,
        label                    TEXT NOT NULL,
        q_table_id               INTEGER,
        scenario_name            TEXT NOT NULL,
        episode_duration_sec     INTEGER NOT NULL,
        episodes_count           INTEGER NOT NULL,
        base_seed                INTEGER NOT NULL,
        fixed_green_sec          INTEGER NOT NULL DEFAULT 20,
        rl_avg_wait_sec          REAL NOT NULL,
        rl_avg_queue             REAL NOT NULL,
        rl_total_cleared         INTEGER NOT NULL,
        rl_throughput_veh_min    REAL NOT NULL,
        rl_avg_switches          REAL NOT NULL,
        rl_avg_reward            REAL NOT NULL,
        fx_avg_wait_sec          REAL NOT NULL,
        fx_avg_queue             REAL NOT NULL,
        fx_total_cleared         INTEGER NOT NULL,
        fx_throughput_veh_min    REAL NOT NULL,
        fx_avg_switches          REAL NOT NULL,
        fx_avg_reward            REAL NOT NULL,
        wait_improvement_pct     REAL NOT NULL,
        queue_improvement_pct    REAL NOT NULL,
        throughput_improvement_pct REAL NOT NULL,
        details_json             TEXT NOT NULL DEFAULT '{}',
        created_at               TEXT NOT NULL DEFAULT (datetime('now')),
        FOREIGN KEY (q_table_id) REFERENCES q_tables (id) ON DELETE SET NULL
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_comparison_runs_created ON comparison_runs (created_at DESC);",
    "CREATE INDEX IF NOT EXISTS idx_users_email ON users (email);",
    "CREATE INDEX IF NOT EXISTS idx_reset_tokens_user ON password_reset_tokens (user_id);",
    "CREATE INDEX IF NOT EXISTS idx_training_episodes_session ON training_episodes (session_id, episode_number);",
    "CREATE INDEX IF NOT EXISTS idx_simulation_steps_run ON simulation_steps (run_id, step_index);",
    "CREATE INDEX IF NOT EXISTS idx_simulation_runs_controller ON simulation_runs (controller_type, scenario_name);",
    "CREATE INDEX IF NOT EXISTS idx_system_logs_created ON system_logs (created_at DESC);",
)

TABLE_PURPOSES: dict[str, dict[str, str]] = {
    "schema_metadata": {
        "phase": "Phase 1",
        "purpose": "Tracks SQLite schema version and migration timestamps.",
    },
    "intersections": {
        "phase": "Phase 1",
        "purpose": "Stores 4-way intersection geometry, lanes, and signal timing constraints.",
    },
    "system_settings": {
        "phase": "Phase 1",
        "purpose": "Stores validated Q-Learning hyperparameters, simulation, and reward weights.",
    },
    "training_sessions": {
        "phase": "Phase 4",
        "purpose": "Tracks Q-Learning training session configs, status, and hyperparameter snapshots.",
    },
    "training_episodes": {
        "phase": "Phase 4",
        "purpose": "Stores per-episode reward, waiting time, queue length, and epsilon logs.",
    },
    "q_tables": {
        "phase": "Phase 4",
        "purpose": "Indexes serialized Q-table artifacts saved on disk with state/action counts.",
    },
    "simulation_runs": {
        "phase": "Phase 3 / 5",
        "purpose": "Records Fixed-Time and RL simulation run summaries for evaluation and reports.",
    },
    "simulation_steps": {
        "phase": "Phase 3 / 5",
        "purpose": "Stores step-by-step lane queues, phase transitions, arrivals, and rewards.",
    },
    "users": {
        "phase": "Phase 2",
        "purpose": "Stores operator accounts with Werkzeug scrypt password hashes and login timestamps.",
    },
    "password_reset_tokens": {
        "phase": "Phase 2",
        "purpose": "Stores SHA-256 hashes of single-use, expiring password reset tokens.",
    },
    "comparison_runs": {
        "phase": "Phase 5",
        "purpose": "Stores fair paired-seed Fixed-Time vs Q-Learning comparison benchmarks.",
    },
    "system_logs": {
        "phase": "Phase 1",
        "purpose": "Audit log for database initialization, config updates, and system events.",
    },
}


def apply_schema(conn: sqlite3.Connection) -> None:
    """Create all required tables and indexes if they do not exist."""
    cursor = conn.cursor()
    for statement in SCHEMA_STATEMENTS:
        cursor.execute(statement)

    cursor.execute(
        """
        INSERT INTO schema_metadata (key, value, updated_at)
        VALUES ('schema_version', ?, datetime('now'))
        ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = datetime('now');
        """,
        (str(SCHEMA_VERSION),),
    )
    conn.commit()
