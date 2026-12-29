"""Genuine Tabular Q-Learning agent using NumPy (Phase 4).

Implements the standard off-policy TD(0) Q-Learning update:

    Q(s, a) <- Q(s, a) + alpha * [ r + gamma * max_{a'} Q(s', a') - Q(s, a) ]

Zero hardcoded heuristics or predetermined actions: all Q-values start at 0.0
and evolve strictly from observed environment experience.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from ai.config import RLHyperparameters
from ai.environment.rl_env import ACTION_LABELS, format_state_label
from ai.interfaces import RLAgentInterface, StateKey


class QLearningAgent(RLAgentInterface):
    """NumPy-backed tabular Q-Learning agent with epsilon-greedy exploration."""

    def __init__(
        self,
        num_actions: int = len(ACTION_LABELS),
        params: RLHyperparameters | None = None,
        seed: int = 42,
    ) -> None:
        self.num_actions = int(num_actions)
        self.params = params or RLHyperparameters()
        self.alpha = float(self.params.alpha)
        self.gamma = float(self.params.gamma)
        self.epsilon = float(self.params.epsilon_start)
        self.epsilon_end = float(self.params.epsilon_end)
        self.epsilon_decay = float(self.params.epsilon_decay)

        self._rng = np.random.default_rng(seed)
        self.q_table: dict[StateKey, np.ndarray] = {}
        self.visit_counts: dict[StateKey, int] = {}
        self.total_updates: int = 0
        self.last_update_trace: dict[str, Any] | None = None

    def _ensure_state(self, state: StateKey) -> np.ndarray:
        row = self.q_table.get(state)
        if row is None:
            row = np.zeros(self.num_actions, dtype=np.float64)
            self.q_table[state] = row
            self.visit_counts[state] = 0
        return row

    def get_q_values(self, state: StateKey) -> np.ndarray:
        """Return a copy of Q(s, .) for inspection without mutating the table."""
        row = self.q_table.get(state)
        if row is None:
            return np.zeros(self.num_actions, dtype=np.float64)
        return row.copy()

    def select_action(
        self,
        state: StateKey,
        valid_actions: list[int],
        training: bool = True,
    ) -> int:
        """Epsilon-greedy action selection restricted strictly to valid safe actions."""
        if not valid_actions:
            raise ValueError("valid_actions must contain at least one safe action.")

        # Do NOT mutate q_table during greedy evaluation / live inference
        q_row = self._ensure_state(state) if training else self.get_q_values(state)

        # Exploration during training
        if training and self._rng.random() < self.epsilon:
            return int(self._rng.choice(valid_actions))

        # Exploitation: pick argmax among valid actions
        valid_q = np.array([q_row[a] for a in valid_actions], dtype=np.float64)
        max_q = float(np.max(valid_q))
        best_indices = [
            valid_actions[i]
            for i, val in enumerate(valid_q)
            if np.isclose(val, max_q, atol=1e-12)
        ]
        # Deterministic tie-breaking during evaluation/live control for reproducible benchmarks
        if not training or len(best_indices) == 1:
            return int(best_indices[0])
        return int(self._rng.choice(best_indices))

    def update(
        self,
        state: StateKey,
        action: int,
        reward: float,
        next_state: StateKey,
        next_valid_actions: list[int],
        done: bool,
    ) -> float:
        """Apply exact Q-Learning Bellman update and return TD error."""
        q_row = self._ensure_state(state)
        next_q_row = self._ensure_state(next_state)

        q_before = float(q_row[action])
        if done or not next_valid_actions:
            max_next_q = 0.0
        else:
            max_next_q = float(np.max([next_q_row[a] for a in next_valid_actions]))

        td_target = float(reward) + self.gamma * max_next_q
        td_error = td_target - q_before
        q_after = q_before + self.alpha * td_error

        q_row[action] = q_after
        self.visit_counts[state] = self.visit_counts.get(state, 0) + 1
        self.total_updates += 1

        self.last_update_trace = {
            "state": list(state),
            "state_label": format_state_label(state),
            "action": int(action),
            "action_label": ACTION_LABELS[action],
            "reward": round(float(reward), 3),
            "next_state": list(next_state),
            "q_before": round(q_before, 4),
            "max_next_q": round(max_next_q, 4),
            "td_error": round(td_error, 4),
            "q_after": round(q_after, 4),
        }
        return float(td_error)

    def decay_exploration(self) -> float:
        """Multiplicatively decay exploration probability at end of each episode."""
        self.epsilon = max(self.epsilon_end, self.epsilon * self.epsilon_decay)
        return float(self.epsilon)

    def save(self, filepath: Path) -> None:
        """Persist Q-table arrays, visit counts, and metadata as compressed .npz."""
        filepath = Path(filepath)
        filepath.parent.mkdir(parents=True, exist_ok=True)

        if self.q_table:
            keys = sorted(self.q_table.keys())
            states_arr = np.array(keys, dtype=np.int32)
            values_arr = np.vstack([self.q_table[k] for k in keys]).astype(np.float64)
            visits_arr = np.array([self.visit_counts.get(k, 0) for k in keys], dtype=np.int32)
        else:
            states_arr = np.empty((0, 5), dtype=np.int32)
            values_arr = np.empty((0, self.num_actions), dtype=np.float64)
            visits_arr = np.empty((0,), dtype=np.int32)

        metadata = json.dumps(
            {
                "num_actions": self.num_actions,
                "alpha": self.alpha,
                "gamma": self.gamma,
                "epsilon": self.epsilon,
                "epsilon_end": self.epsilon_end,
                "epsilon_decay": self.epsilon_decay,
                "total_updates": self.total_updates,
                "params": self.params.to_dict(),
            }
        )
        np.savez_compressed(
            str(filepath),
            states=states_arr,
            values=values_arr,
            visits=visits_arr,
            metadata=np.array([metadata], dtype=object),
        )

    def load(self, filepath: Path) -> None:
        """Load persisted Q-table .npz artifact into memory."""
        filepath = Path(filepath)
        data = np.load(str(filepath), allow_pickle=True)
        states_arr = data["states"]
        values_arr = data["values"]
        visits_arr = data["visits"]
        meta_raw = str(data["metadata"][0])
        meta = json.loads(meta_raw)

        self.num_actions = int(meta["num_actions"])
        self.alpha = float(meta["alpha"])
        self.gamma = float(meta["gamma"])
        self.epsilon = float(meta["epsilon"])
        self.epsilon_end = float(meta["epsilon_end"])
        self.epsilon_decay = float(meta["epsilon_decay"])
        self.total_updates = int(meta.get("total_updates", 0))

        self.q_table = {}
        self.visit_counts = {}
        for i in range(len(states_arr)):
            key = tuple(int(x) for x in states_arr[i])
            self.q_table[key] = values_arr[i].astype(np.float64)
            self.visit_counts[key] = int(visits_arr[i])

    def get_summary(self, top_n: int = 20) -> dict[str, Any]:
        """Return factual statistics & top visited learned Q-table rows."""
        state_count = len(self.q_table)
        if state_count == 0:
            return {
                "state_count": 0,
                "action_count": self.num_actions,
                "total_updates": self.total_updates,
                "non_zero_entries": 0,
                "min_q": 0.0,
                "max_q": 0.0,
                "mean_q": 0.0,
                "epsilon": round(self.epsilon, 4),
                "last_update": self.last_update_trace,
                "rows": [],
            }

        all_vals = np.vstack(list(self.q_table.values()))
        non_zero = int(np.count_nonzero(np.abs(all_vals) > 1e-12))

        sorted_states = sorted(
            self.q_table.keys(),
            key=lambda s: self.visit_counts.get(s, 0),
            reverse=True,
        )[:top_n]

        rows = []
        for s in sorted_states:
            vals = self.q_table[s]
            best_idx = int(np.argmax(vals))
            rows.append(
                {
                    "state": list(s),
                    "state_label": format_state_label(s),
                    "visits": int(self.visit_counts.get(s, 0)),
                    "q_values": [round(float(v), 3) for v in vals],
                    "best_action_index": best_idx,
                    "best_action_label": ACTION_LABELS[best_idx],
                }
            )

        return {
            "state_count": state_count,
            "action_count": self.num_actions,
            "total_updates": int(self.total_updates),
            "non_zero_entries": non_zero,
            "min_q": round(float(np.min(all_vals)), 3),
            "max_q": round(float(np.max(all_vals)), 3),
            "mean_q": round(float(np.mean(all_vals)), 3),
            "epsilon": round(self.epsilon, 4),
            "last_update": self.last_update_trace,
            "rows": rows,
        }
