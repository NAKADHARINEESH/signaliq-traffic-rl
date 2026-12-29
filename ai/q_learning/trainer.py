"""Q-Learning training loop and paired Fixed-Time vs. RL policy evaluator."""

from __future__ import annotations

import time
from typing import Any

import numpy as np

from ai.config import RLHyperparameters
from ai.environment.rl_env import (
    RL_ACTIONS,
    RLEnvConfig,
    TrafficSignalRLEnv,
)
from ai.q_learning.agent import QLearningAgent


def train_q_learning(
    params: RLHyperparameters,
    env_config: RLEnvConfig,
    episodes: int | None = None,
    seed: int = 42,
) -> dict[str, Any]:
    """Execute genuine multi-episode Tabular Q-Learning training.

    Returns:
        Dictionary containing the trained `agent`, per-episode metrics list,
        sample Q-table update traces (first and last updates), and summary.
    """
    total_episodes = max(1, min(int(episodes if episodes is not None else params.episodes), 1000))
    env = TrafficSignalRLEnv(config=env_config)
    agent = QLearningAgent(num_actions=len(RL_ACTIONS), params=params, seed=seed)

    episode_logs: list[dict[str, Any]] = []
    first_update_trace: dict[str, Any] | None = None

    for ep in range(1, total_episodes + 1):
        ep_start = time.perf_counter()
        ep_seed = seed + ep * 17
        state = env.reset(seed=ep_seed)
        done = False
        total_reward = 0.0
        td_errors: list[float] = []
        current_eps = float(agent.epsilon)

        while not done:
            valid_actions = env.valid_actions()
            action = agent.select_action(state, valid_actions, training=True)
            next_state, reward, done, _ = env.step(action)
            next_valid = env.valid_actions()
            td_err = agent.update(state, action, reward, next_state, next_valid, done)

            if first_update_trace is None and agent.last_update_trace is not None:
                first_update_trace = dict(agent.last_update_trace)

            total_reward += reward
            td_errors.append(abs(td_err))
            state = next_state

        agent.decay_exploration()
        duration_ms = (time.perf_counter() - ep_start) * 1000.0
        summary = env.get_episode_summary()

        episode_logs.append(
            {
                "episode_number": ep,
                "total_reward": round(float(total_reward), 2),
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
        )

    return {
        "agent": agent,
        "episodes": episode_logs,
        "first_update_trace": first_update_trace,
        "last_update_trace": agent.last_update_trace,
        "q_summary": agent.get_summary(top_n=25),
    }


def evaluate_policy_vs_fixed(
    agent: QLearningAgent,
    env_config: RLEnvConfig,
    episodes: int = 8,
    base_seed: int = 9000,
    fixed_green_sec: int = 20,
) -> dict[str, Any]:
    """Compare trained greedy Q-Learning policy vs Fixed-Time on identical unseen seeds."""
    eval_episodes = max(1, min(int(episodes), 30))
    fixed_action_for_phase = {
        0: next(i for i, (p, d) in enumerate(RL_ACTIONS) if p == 0 and d == fixed_green_sec),
        1: next(i for i, (p, d) in enumerate(RL_ACTIONS) if p == 1 and d == fixed_green_sec),
    }

    rl_results: list[dict[str, Any]] = []
    fixed_results: list[dict[str, Any]] = []

    for idx in range(eval_episodes):
        ep_seed = base_seed + idx * 31

        # 1. Trained Q-Learning greedy evaluation (epsilon = 0)
        rl_env = TrafficSignalRLEnv(config=env_config)
        state = rl_env.reset(seed=ep_seed)
        done = False
        rl_reward = 0.0
        while not done:
            action = agent.select_action(state, rl_env.valid_actions(), training=False)
            state, reward, done, _ = rl_env.step(action)
            rl_reward += reward
        rl_sum = rl_env.get_episode_summary()
        rl_sum["total_reward"] = round(rl_reward, 2)
        rl_results.append(rl_sum)

        # 2. Fixed-Time baseline on EXACT same random seed
        fx_env = TrafficSignalRLEnv(config=env_config)
        fx_env.reset(seed=ep_seed)
        done = False
        fx_reward = 0.0
        next_phase = 0
        while not done:
            action = fixed_action_for_phase[next_phase]
            _, reward, done, _ = fx_env.step(action)
            fx_reward += reward
            next_phase = 1 - next_phase
        fx_sum = fx_env.get_episode_summary()
        fx_sum["total_reward"] = round(fx_reward, 2)
        fixed_results.append(fx_sum)

    def _agg(rows: list[dict[str, Any]]) -> dict[str, float | int]:
        total_cleared = int(sum(r["vehicles_cleared"] for r in rows))
        total_sim_sec = max(1, sum(r["sim_time_sec"] for r in rows))
        throughput_per_min = round((total_cleared / total_sim_sec) * 60.0, 2)
        return {
            "avg_reward": round(float(np.mean([r["total_reward"] for r in rows])), 2),
            "avg_wait_time_sec": round(float(np.mean([r["avg_wait_time_sec"] for r in rows])), 2),
            "avg_queue_length": round(float(np.mean([r["avg_queue_length"] for r in rows])), 2),
            "avg_cleared": round(float(np.mean([r["vehicles_cleared"] for r in rows])), 2),
            "total_cleared": total_cleared,
            "throughput_veh_per_min": throughput_per_min,
            "avg_switches": round(float(np.mean([r["phase_switches"] for r in rows])), 2),
        }

    rl_agg = _agg(rl_results)
    fx_agg = _agg(fixed_results)

    wait_diff_pct = (
        round(((fx_agg["avg_wait_time_sec"] - rl_agg["avg_wait_time_sec"]) / fx_agg["avg_wait_time_sec"]) * 100.0, 2)
        if fx_agg["avg_wait_time_sec"] > 0
        else 0.0
    )
    queue_diff_pct = (
        round(((fx_agg["avg_queue_length"] - rl_agg["avg_queue_length"]) / fx_agg["avg_queue_length"]) * 100.0, 2)
        if fx_agg["avg_queue_length"] > 0
        else 0.0
    )
    throughput_diff_pct = (
        round(((rl_agg["throughput_veh_per_min"] - fx_agg["throughput_veh_per_min"]) / fx_agg["throughput_veh_per_min"]) * 100.0, 2)
        if fx_agg["throughput_veh_per_min"] > 0
        else 0.0
    )

    return {
        "episodes": eval_episodes,
        "episode_duration_sec": int(env_config.episode_duration_sec),
        "base_seed": base_seed,
        "scenario": env_config.scenario,
        "fixed_green_sec": fixed_green_sec,
        "q_learning": rl_agg,
        "fixed_time": fx_agg,
        "comparison": {
            "wait_time_reduction_pct": wait_diff_pct,
            "queue_reduction_pct": queue_diff_pct,
            "throughput_improvement_pct": throughput_diff_pct,
            "reward_delta": round(float(rl_agg["avg_reward"]) - float(fx_agg["avg_reward"]), 2),
        },
        "per_episode_rl": rl_results,
        "per_episode_fixed": fixed_results,
    }
