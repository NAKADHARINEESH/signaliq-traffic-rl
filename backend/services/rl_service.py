"""Service coordinating real Q-Learning training, persistence, evaluation & live control."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import threading
import time
from typing import Any

import numpy as np
from flask import current_app

from ai.config import RLHyperparameters
from ai.environment.rl_env import RL_ACTIONS, RL_SCENARIOS, RLEnvConfig, TrafficSignalRLEnv
from ai.q_learning.agent import QLearningAgent
from ai.q_learning.trainer import evaluate_policy_vs_fixed, train_q_learning
from backend.models.intersection import get_active_intersection
from backend.models.settings import get_settings_map
from backend.models.system_log import record_log
from backend.models.training import (
    clear_training_records,
    create_training_session,
    get_active_q_table_record,
    get_session_episodes,
    list_q_table_paths,
    list_training_sessions,
    save_q_table_artifact,
    save_training_episodes,
)

# Thread-safe live incremental training jobs (enables real Start / Progress / Stop)
_JOB_LOCK = threading.RLock()
_LIVE_JOBS: dict[int, dict[str, Any]] = {}


def start_live_training(user_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    """Initialize a chunked Q-Learning training session for real-time progress + Stop."""
    active_int = get_active_intersection()
    if active_int is None:
        raise ValueError("No active intersection configured.")

    settings = get_settings_map()
    scenario = str(payload.get("scenario", "rush_hour")).strip()
    if scenario not in RL_SCENARIOS:
        scenario = "rush_hour"

    total_episodes = max(5, min(int(payload.get("episodes", 120)), 500))
    seed = int(payload.get("seed", 42))

    params = RLHyperparameters(
        alpha=float(payload.get("alpha", settings.get("rl_alpha", 0.15))),
        gamma=float(payload.get("gamma", settings.get("rl_gamma", 0.90))),
        epsilon_start=float(payload.get("epsilon_start", settings.get("rl_epsilon_start", 1.00))),
        epsilon_end=float(payload.get("epsilon_end", settings.get("rl_epsilon_end", 0.05))),
        epsilon_decay=float(payload.get("epsilon_decay", 0.965)),
        episodes=total_episodes,
        wait_penalty=float(payload.get("wait_penalty", settings.get("reward_wait_penalty", 1.0))),
        switch_penalty=float(payload.get("switch_penalty", settings.get("reward_switch_penalty", 2.0))),
    )

    env_cfg = RLEnvConfig(
        scenario=scenario,
        episode_duration_sec=int(payload.get("episode_duration_sec", 360)),
        yellow_sec=int(active_int["yellow_sec"]),
        all_red_sec=max(1, int(active_int["all_red_sec"])),
        wait_penalty=params.wait_penalty,
        switch_penalty=params.switch_penalty,
    )

    session_name = f"Q-Learning · {RL_SCENARIOS[scenario]['label']} ({total_episodes} ep)"
    session_id = create_training_session(
        name=session_name,
        intersection_id=int(active_int["id"]),
        scenario_name=scenario,
        total_episodes=total_episodes,
        alpha=params.alpha,
        gamma=params.gamma,
        epsilon_start=params.epsilon_start,
        epsilon_end=params.epsilon_end,
        epsilon_decay=params.epsilon_decay,
        random_seed=seed,
        notes="Phase 5 live progressive Tabular Q-Learning session.",
    )

    env = TrafficSignalRLEnv(config=env_cfg)
    agent = QLearningAgent(num_actions=len(RL_ACTIONS), params=params, seed=seed)

    with _JOB_LOCK:
        _LIVE_JOBS[user_id] = {
            "session_id": session_id,
            "scenario": scenario,
            "total_episodes": total_episodes,
            "completed": 0,
            "cumulative_reward": 0.0,
            "seed": seed,
            "env": env,
            "agent": agent,
            "episodes": [],
            "first_update_trace": None,
            "finished": False,
        }

    return {
        "session_id": session_id,
        "total_episodes": total_episodes,
        "completed": 0,
        "done": False,
        "epsilon": round(agent.epsilon, 4),
    }


def _finalize_live_job(job: dict[str, Any], stopped_early: bool = False) -> dict[str, Any]:
    """Persist completed episodes and trained Q-table artifact for a live job."""
    if job["finished"]:
        return {}
    job["finished"] = True
    agent: QLearningAgent = job["agent"]
    episodes: list[dict[str, Any]] = job["episodes"]
    session_id = int(job["session_id"])

    if episodes:
        save_training_episodes(session_id, episodes)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        model_path = _models_dir() / f"qtable_s{session_id}_{timestamp}.npz"
        agent.save(model_path)
        file_size = model_path.stat().st_size if model_path.exists() else 0
        artifact = save_q_table_artifact(
            session_id=session_id,
            label=f"qtable_s{session_id}_{job['scenario']}",
            file_path=str(model_path),
            state_count=len(agent.q_table),
            action_count=agent.num_actions,
            file_size_bytes=file_size,
        )
        record_log(
            "INFO",
            "rl.training",
            "Q-Learning training stopped" if stopped_early else "Q-Learning training completed",
            f"Session {session_id}: {len(episodes)}/{job['total_episodes']} ep, {len(agent.q_table)} states, {agent.total_updates} updates.",
        )
    else:
        artifact = None

    return {
        "artifact": artifact,
        "q_summary": agent.get_summary(top_n=25),
        "first_update_trace": job["first_update_trace"],
        "last_update_trace": agent.last_update_trace,
        "sessions": list_training_sessions(limit=10),
    }


def step_live_training(user_id: int, batch_size: int = 8) -> dict[str, Any]:
    """Run next batch of real Q-Learning episodes and return live metrics."""
    with _JOB_LOCK:
        job = _LIVE_JOBS.get(user_id)
        if job is None or job["finished"]:
            raise ValueError("No active training job. Click Start Training first.")

        env: TrafficSignalRLEnv = job["env"]
        agent: QLearningAgent = job["agent"]
        safe_batch = max(1, min(int(batch_size), 25))
        new_episodes: list[dict[str, Any]] = []

        for _ in range(safe_batch):
            if job["completed"] >= job["total_episodes"]:
                break
            ep = job["completed"] + 1
            ep_start = time.perf_counter()
            state = env.reset(seed=job["seed"] + ep * 17)
            done = False
            ep_reward = 0.0
            td_errors: list[float] = []
            current_eps = float(agent.epsilon)

            while not done:
                valid = env.valid_actions()
                action = agent.select_action(state, valid, training=True)
                next_state, reward, done, _ = env.step(action)
                next_valid = env.valid_actions()
                td_err = agent.update(state, action, reward, next_state, next_valid, done)
                if job["first_update_trace"] is None and agent.last_update_trace is not None:
                    job["first_update_trace"] = dict(agent.last_update_trace)
                ep_reward += reward
                td_errors.append(abs(td_err))
                state = next_state

            agent.decay_exploration()
            duration_ms = (time.perf_counter() - ep_start) * 1000.0
            summary = env.get_episode_summary()
            job["completed"] = ep
            job["cumulative_reward"] += ep_reward

            ep_row = {
                "episode_number": ep,
                "total_reward": round(float(ep_reward), 2),
                "avg_wait_time_sec": summary["avg_wait_time_sec"],
                "avg_queue_length": summary["avg_queue_length"],
                "max_queue_length": summary["max_queue_length"],
                "vehicles_cleared": summary["vehicles_cleared"],
                "phase_switches": summary["phase_switches"],
                "epsilon": round(current_eps, 4),
                "q_states_visited": len(agent.q_table),
                "mean_abs_td_error": round(float(np.mean(td_errors)) if td_errors else 0.0, 3),
                "duration_ms": round(duration_ms, 2),
            }
            job["episodes"].append(ep_row)
            new_episodes.append(ep_row)

        is_done = job["completed"] >= job["total_episodes"]
        response: dict[str, Any] = {
            "session_id": job["session_id"],
            "completed": job["completed"],
            "total_episodes": job["total_episodes"],
            "progress_pct": round((job["completed"] / job["total_episodes"]) * 100.0, 1),
            "current_reward": new_episodes[-1]["total_reward"] if new_episodes else 0.0,
            "cumulative_reward": round(float(job["cumulative_reward"]), 2),
            "epsilon": round(float(agent.epsilon), 4),
            "q_states": len(agent.q_table),
            "total_updates": agent.total_updates,
            "new_episodes": new_episodes,
            "done": is_done,
        }
        if is_done:
            response.update(_finalize_live_job(job, stopped_early=False))
            _LIVE_JOBS.pop(user_id, None)
        return response


def stop_live_training(user_id: int) -> dict[str, Any]:
    """Stop active training job early and persist learned Q-table from completed episodes."""
    with _JOB_LOCK:
        job = _LIVE_JOBS.pop(user_id, None)
        if job is None:
            return {"stopped": False, "completed": 0, "message": "No active training job."}
        completed = job["completed"]
        finalized = _finalize_live_job(job, stopped_early=True)
        return {
            "stopped": True,
            "completed": completed,
            "total_episodes": job["total_episodes"],
            "episodes": job["episodes"],
            **finalized,
        }


def _models_dir() -> Path:
    db_path = Path(current_app.config["DATABASE_PATH"])
    models_dir = db_path.parent / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    return models_dir


def load_active_agent() -> tuple[QLearningAgent | None, dict[str, Any] | None]:
    """Load the active persisted Q-Learning agent from disk (.npz)."""
    record = get_active_q_table_record()
    if record is None:
        return None, None
    path = Path(record["file_path"])
    if not path.exists():
        return None, None

    agent = QLearningAgent(num_actions=int(record["action_count"]))
    agent.load(path)
    return agent, record


def get_rl_status() -> dict[str, Any]:
    """Return factual active model status, recent sessions, and saved episode curve."""
    settings = get_settings_map()
    sessions = list_training_sessions(limit=10)
    agent, active_record = load_active_agent()

    latest_episodes: list[dict[str, Any]] = []
    q_summary = None
    if active_record is not None:
        latest_episodes = get_session_episodes(int(active_record["session_id"]))
    if agent is not None:
        q_summary = agent.get_summary(top_n=20)

    return {
        "has_trained_model": agent is not None,
        "active_model": active_record,
        "q_summary": q_summary,
        "episodes": latest_episodes,
        "sessions": sessions,
        "scenarios": RL_SCENARIOS,
        "actions": [
            {"index": i, "phase": "NS_GREEN" if p == 0 else "EW_GREEN", "green_sec": dur}
            for i, (p, dur) in enumerate(RL_ACTIONS)
        ],
        "defaults": {
            "alpha": settings.get("rl_alpha", 0.10),
            "gamma": settings.get("rl_gamma", 0.95),
            "epsilon_start": settings.get("rl_epsilon_start", 1.00),
            "epsilon_end": settings.get("rl_epsilon_end", 0.05),
            "epsilon_decay": settings.get("rl_epsilon_decay", 0.985),
            "episodes": min(int(settings.get("rl_default_episodes", 120)), 300),
            "wait_penalty": settings.get("reward_wait_penalty", 1.0),
            "switch_penalty": settings.get("reward_switch_penalty", 2.0),
        },
    }


def run_training_session(payload: dict[str, Any]) -> dict[str, Any]:
    """Train a fresh Q-Learning agent from scratch and persist model + logs to SQLite."""
    active_int = get_active_intersection()
    if active_int is None:
        raise ValueError("No active intersection configured.")

    settings = get_settings_map()
    scenario = str(payload.get("scenario", "rush_hour")).strip()
    if scenario not in RL_SCENARIOS:
        scenario = "rush_hour"

    episodes = max(5, min(int(payload.get("episodes", 100)), 500))
    seed = int(payload.get("seed", 42))

    params = RLHyperparameters(
        alpha=float(payload.get("alpha", settings.get("rl_alpha", 0.10))),
        gamma=float(payload.get("gamma", settings.get("rl_gamma", 0.95))),
        epsilon_start=float(payload.get("epsilon_start", settings.get("rl_epsilon_start", 1.00))),
        epsilon_end=float(payload.get("epsilon_end", settings.get("rl_epsilon_end", 0.05))),
        epsilon_decay=float(payload.get("epsilon_decay", 0.96)),
        episodes=episodes,
        wait_penalty=float(payload.get("wait_penalty", settings.get("reward_wait_penalty", 1.0))),
        switch_penalty=float(payload.get("switch_penalty", settings.get("reward_switch_penalty", 2.0))),
    )

    env_cfg = RLEnvConfig(
        scenario=scenario,
        episode_duration_sec=int(payload.get("episode_duration_sec", 360)),
        yellow_sec=int(active_int["yellow_sec"]),
        all_red_sec=max(1, int(active_int["all_red_sec"])),
        wait_penalty=params.wait_penalty,
        switch_penalty=params.switch_penalty,
    )

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    session_name = f"Q-Learning · {RL_SCENARIOS[scenario]['label']} ({episodes} ep)"

    session_id = create_training_session(
        name=session_name,
        intersection_id=int(active_int["id"]),
        scenario_name=scenario,
        total_episodes=episodes,
        alpha=params.alpha,
        gamma=params.gamma,
        epsilon_start=params.epsilon_start,
        epsilon_end=params.epsilon_end,
        epsilon_decay=params.epsilon_decay,
        random_seed=seed,
        notes="Phase 4 real Tabular Q-Learning training run.",
    )

    result = train_q_learning(
        params=params,
        env_config=env_cfg,
        episodes=episodes,
        seed=seed,
    )
    agent: QLearningAgent = result["agent"]
    episode_logs = result["episodes"]

    # Persist real per-episode metrics
    save_training_episodes(session_id, episode_logs)

    # Save trained Q-table NumPy artifact to disk
    model_path = _models_dir() / f"qtable_s{session_id}_{timestamp}.npz"
    agent.save(model_path)
    file_size = model_path.stat().st_size if model_path.exists() else 0

    artifact = save_q_table_artifact(
        session_id=session_id,
        label=f"qtable_s{session_id}_{scenario}",
        file_path=str(model_path),
        state_count=len(agent.q_table),
        action_count=agent.num_actions,
        file_size_bytes=file_size,
    )

    record_log(
        "INFO",
        "rl.training",
        "Q-Learning training completed",
        f"Session {session_id}: {episodes} ep, {len(agent.q_table)} states, {agent.total_updates} updates, saved {model_path.name}.",
    )

    return {
        "session_id": session_id,
        "artifact": artifact,
        "episodes": episode_logs,
        "q_summary": result["q_summary"],
        "first_update_trace": result["first_update_trace"],
        "last_update_trace": result["last_update_trace"],
        "sessions": list_training_sessions(limit=10),
    }


def evaluate_active_model(payload: dict[str, Any]) -> dict[str, Any]:
    """Evaluate active trained Q-Learning agent vs Fixed-Time on unseen seeded demand."""
    agent, record = load_active_agent()
    if agent is None or record is None:
        raise ValueError("No trained Q-Learning model found. Train an agent first.")

    active_int = get_active_intersection()
    scenario = str(payload.get("scenario") or record["scenario_name"] or "rush_hour")
    if scenario not in RL_SCENARIOS:
        scenario = "rush_hour"
    episodes = max(1, min(int(payload.get("episodes", 8)), 25))
    base_seed = int(payload.get("base_seed", 9000))

    env_cfg = RLEnvConfig(
        scenario=scenario,
        episode_duration_sec=360,
        yellow_sec=int(active_int["yellow_sec"]) if active_int else 3,
        all_red_sec=max(1, int(active_int["all_red_sec"])) if active_int else 2,
    )

    evaluation = evaluate_policy_vs_fixed(
        agent=agent,
        env_config=env_cfg,
        episodes=episodes,
        base_seed=base_seed,
        fixed_green_sec=20,
    )

    record_log(
        "INFO",
        "rl.evaluate",
        "Trained policy evaluated",
        f"Model {record['label']} vs Fixed-Time ({episodes} unseen ep, wait_delta={evaluation['comparison']['wait_time_reduction_pct']}%).",
    )
    return evaluation


def reset_trained_models() -> int:
    """Remove all persisted Q-table artifacts and reset training tables cleanly."""
    paths = list_q_table_paths()
    removed = 0
    for raw_path in paths:
        p = Path(raw_path)
        if p.exists():
            try:
                p.unlink()
                removed += 1
            except OSError:
                pass
    clear_training_records()
    record_log(
        "WARNING",
        "rl.reset",
        "Q-Learning models reset",
        f"Cleared training sessions/episodes/q_tables and removed {removed} .npz artifact(s).",
    )
    return removed
