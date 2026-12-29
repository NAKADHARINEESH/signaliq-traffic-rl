"""Real data aggregation for Dashboard Analytics, Comparison, and CSV Reports."""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from typing import Any

from ai.environment.rl_env import RL_SCENARIOS, RLEnvConfig
from ai.q_learning.trainer import evaluate_policy_vs_fixed
from backend.models.comparison import (
    get_latest_comparison,
    list_comparison_runs,
    save_comparison_run,
)
from backend.models.intersection import get_active_intersection
from backend.models.simulation import list_recent_simulation_runs
from backend.models.system_log import record_log
from backend.models.training import (
    get_active_q_table_record,
    get_session_episodes,
    list_training_sessions,
)
from backend.services.rl_service import load_active_agent
from backend.services.simulation_service import get_simulation_state


def run_and_save_comparison(payload: dict[str, Any]) -> dict[str, Any]:
    """Run a fair Fixed-Time vs. Q-Learning comparison and save to SQLite."""
    agent, model_rec = load_active_agent()
    if agent is None or model_rec is None:
        raise ValueError(
            "No trained Q-Learning model found. Train an agent on the AI Training page first."
        )

    active_int = get_active_intersection()
    scenario = str(payload.get("scenario") or model_rec["scenario_name"] or "rush_hour")
    if scenario not in RL_SCENARIOS:
        scenario = "rush_hour"

    episodes = max(1, min(int(payload.get("episodes", 10)), 25))
    duration_sec = max(180, min(int(payload.get("episode_duration_sec", 360)), 900))
    fixed_green_sec = int(payload.get("fixed_green_sec", 20))
    if fixed_green_sec not in (10, 20, 30):
        fixed_green_sec = 20
    base_seed = int(payload.get("base_seed", 9000))

    env_cfg = RLEnvConfig(
        scenario=scenario,
        episode_duration_sec=duration_sec,
        yellow_sec=int(active_int["yellow_sec"]) if active_int else 3,
        all_red_sec=max(1, int(active_int["all_red_sec"])) if active_int else 2,
    )

    raw_result = evaluate_policy_vs_fixed(
        agent=agent,
        env_config=env_cfg,
        episodes=episodes,
        base_seed=base_seed,
        fixed_green_sec=fixed_green_sec,
    )

    label = (
        str(payload.get("label", "")).strip()
        or f"{RL_SCENARIOS[scenario]['label']} · {episodes}ep ({duration_sec}s)"
    )
    saved = save_comparison_run(
        label=label,
        q_table_id=int(model_rec["id"]),
        result=raw_result,
    )
    record_log(
        "INFO",
        "comparison",
        "Comparison benchmark saved",
        f"'{saved['label']}': wait={saved['wait_improvement_pct']}%, queue={saved['queue_improvement_pct']}%, throughput={saved['throughput_improvement_pct']}%.",
    )
    return {
        "saved": saved,
        "raw": raw_result,
        "history": list_comparison_runs(limit=12),
    }


def get_analytics_payload(user_id: int) -> dict[str, Any]:
    """Aggregate strictly real metrics from live sim, active RL training, and SQLite."""
    sim_state = get_simulation_state(user_id)
    active_model = get_active_q_table_record()
    episodes: list[dict[str, Any]] = []
    if active_model is not None:
        episodes = get_session_episodes(int(active_model["session_id"]))

    latest_cmp = get_latest_comparison()
    saved_runs = list_recent_simulation_runs(limit=12)

    # Calculate rolling average reward & throughput (veh/min) from real episode logs
    ep_duration_sec = 360.0
    moving_avg_reward: list[float] = []
    throughput_series: list[float] = []
    cumulative_reward: list[float] = []
    running_sum = 0.0
    window = 5

    for idx, ep in enumerate(episodes):
        r = float(ep["total_reward"])
        running_sum += r
        cumulative_reward.append(round(running_sum, 2))
        start = max(0, idx - window + 1)
        chunk = [float(episodes[j]["total_reward"]) for j in range(start, idx + 1)]
        moving_avg_reward.append(round(sum(chunk) / len(chunk), 2))
        throughput_series.append(
            round((float(ep["vehicles_cleared"]) / ep_duration_sec) * 60.0, 2)
        )

    sim_metrics = sim_state["metrics"]
    sim_throughput = (
        round((sim_metrics["total_cleared"] / sim_state["sim_time_sec"]) * 60.0, 2)
        if sim_state["sim_time_sec"] > 0
        else 0.0
    )

    return {
        "simulation": {
            "controller": sim_state["controller"],
            "running": sim_state["running"],
            "sim_time_sec": sim_state["sim_time_sec"],
            "total_spawned": sim_metrics["total_spawned"],
            "total_cleared": sim_metrics["total_cleared"],
            "total_active": sim_metrics["total_active"],
            "total_queue": sim_metrics["total_queue"],
            "avg_wait_time_sec": sim_metrics["avg_wait_time_sec"],
            "throughput_veh_per_min": sim_throughput,
            "spawned_by_dir": sim_metrics["spawned_by_dir"],
            "cleared_by_dir": sim_metrics["cleared_by_dir"],
            "queues": sim_metrics["queues"],
            "history": sim_state["history"],
        },
        "training": {
            "has_model": active_model is not None,
            "model": active_model,
            "episodes": episodes,
            "moving_avg_reward": moving_avg_reward,
            "cumulative_reward": cumulative_reward,
            "throughput_series": throughput_series,
        },
        "latest_comparison": latest_cmp,
        "saved_runs": saved_runs,
    }


def get_reports_context(user_id: int) -> dict[str, Any]:
    """Assemble real Simulation, AI Training, and Comparison summaries for Reports."""
    sim_runs = list_recent_simulation_runs(limit=25)
    sessions = list_training_sessions(limit=15)
    active_model = get_active_q_table_record()
    comparisons = list_comparison_runs(limit=15)
    live_sim = get_simulation_state(user_id)
    active_int = get_active_intersection()

    episodes: list[dict[str, Any]] = []
    if active_model is not None:
        episodes = get_session_episodes(int(active_model["session_id"]))

    return {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "active_intersection": active_int,
        "live_sim": live_sim,
        "sim_runs": sim_runs,
        "sessions": sessions,
        "active_model": active_model,
        "latest_episodes_count": len(episodes),
        "latest_reward": episodes[-1]["total_reward"] if episodes else None,
        "best_reward": max((e["total_reward"] for e in episodes), default=None),
        "comparisons": comparisons,
    }


def build_csv_report(user_id: int) -> str:
    """Generate a real RFC-4180 CSV report containing all persisted data."""
    ctx = get_reports_context(user_id)
    buf = io.StringIO()
    writer = csv.writer(buf)

    writer.writerow(["SignalIQ — Adaptive Traffic Signal Optimization Report"])
    writer.writerow(["Generated At", ctx["generated_at"]])
    if ctx["active_intersection"]:
        writer.writerow(
            [
                "Active Intersection",
                f"{ctx['active_intersection']['code']} - {ctx['active_intersection']['name']}",
            ]
        )
    writer.writerow([])

    # Section 1: Saved Simulation Runs
    writer.writerow(["SECTION 1: SAVED SIMULATION RUNS"])
    writer.writerow(
        [
            "ID",
            "Name",
            "Intersection",
            "Controller",
            "Scenario",
            "Steps",
            "Total Vehicles",
            "Vehicles Cleared",
            "Avg Wait (s)",
            "Avg Queue",
            "Max Queue",
            "Phase Switches",
            "Created At",
        ]
    )
    for r in ctx["sim_runs"]:
        writer.writerow(
            [
                r["id"],
                r["name"],
                r["intersection_code"],
                r["controller_type"],
                r["scenario_name"],
                r["total_steps"],
                r["total_vehicles"],
                r["vehicles_cleared"],
                r["avg_wait_time_sec"],
                r["avg_queue_length"],
                r["max_queue_length"],
                r["phase_switches"],
                r["created_at"],
            ]
        )
    writer.writerow([])

    # Section 2: AI Training Sessions
    writer.writerow(["SECTION 2: Q-LEARNING TRAINING SESSIONS"])
    writer.writerow(
        [
            "ID",
            "Name",
            "Scenario",
            "Episodes Completed",
            "Total Episodes",
            "Alpha",
            "Gamma",
            "Epsilon Start",
            "Epsilon End",
            "Epsilon Decay",
            "Seed",
            "Status",
            "Active Model",
        ]
    )
    for s in ctx["sessions"]:
        writer.writerow(
            [
                s["id"],
                s["name"],
                s["scenario_name"],
                s["episodes_completed"],
                s["total_episodes"],
                s["alpha"],
                s["gamma"],
                s["epsilon_start"],
                s["epsilon_end"],
                s["epsilon_decay"],
                s["random_seed"],
                s["status"],
                "Yes" if s["is_active_model"] else "No",
            ]
        )
    writer.writerow([])

    # Section 3: Performance Comparisons (Fixed-Time vs Q-Learning)
    writer.writerow(["SECTION 3: PERFORMANCE COMPARISONS (FIXED-TIME VS Q-LEARNING)"])
    writer.writerow(
        [
            "ID",
            "Label",
            "Scenario",
            "Episodes",
            "Duration (s)",
            "Base Seed",
            "Fixed Green (s)",
            "RL Avg Wait (s)",
            "Fixed Avg Wait (s)",
            "Wait Improvement (%)",
            "RL Avg Queue",
            "Fixed Avg Queue",
            "Queue Improvement (%)",
            "RL Total Cleared",
            "Fixed Total Cleared",
            "RL Throughput (veh/min)",
            "Fixed Throughput (veh/min)",
            "Throughput Improvement (%)",
            "Created At",
        ]
    )
    for c in ctx["comparisons"]:
        writer.writerow(
            [
                c["id"],
                c["label"],
                c["scenario_name"],
                c["episodes_count"],
                c["episode_duration_sec"],
                c["base_seed"],
                c["fixed_green_sec"],
                c["rl_avg_wait_sec"],
                c["fx_avg_wait_sec"],
                c["wait_improvement_pct"],
                c["rl_avg_queue"],
                c["fx_avg_queue"],
                c["queue_improvement_pct"],
                c["rl_total_cleared"],
                c["fx_total_cleared"],
                c["rl_throughput_veh_min"],
                c["fx_throughput_veh_min"],
                c["throughput_improvement_pct"],
                c["created_at"],
            ]
        )

    return buf.getvalue()
