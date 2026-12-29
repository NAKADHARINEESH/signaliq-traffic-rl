"""Discrete-time 4-way traffic signal RL environment (Phase 4).

Implements `TrafficEnvironmentInterface` for genuine Tabular Q-Learning.
Enforces strict safety invariants:
  - Conflicting directions (N/S vs E/W) never receive green simultaneously.
  - Switching phases always incurs mandatory yellow + all-red clearance.
  - Green durations are selected strictly from safe discrete options bounded
    by [min_green_sec, max_green_sec].
  - Anti-starvation cap prevents one corridor from holding green indefinitely.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from ai.interfaces import StateKey, TrafficEnvironmentInterface

# Predefined safe action space: (phase_idx, green_duration_sec)
# phase_idx: 0 = NS_GREEN, 1 = EW_GREEN
PHASE_NAMES: dict[int, str] = {0: "NS_GREEN", 1: "EW_GREEN"}

RL_ACTIONS: tuple[tuple[int, int], ...] = (
    (0, 10),  # Action 0: North-South green for 10s
    (0, 20),  # Action 1: North-South green for 20s
    (0, 30),  # Action 2: North-South green for 30s
    (1, 10),  # Action 3: East-West green for 10s
    (1, 20),  # Action 4: East-West green for 20s
    (1, 30),  # Action 5: East-West green for 30s
)

ACTION_LABELS: tuple[str, ...] = tuple(
    f"{'NS' if p == 0 else 'EW'}_{dur}s" for p, dur in RL_ACTIONS
)

# Traffic arrival scenarios (vehicles per second per approach)
RL_SCENARIOS: dict[str, dict[str, Any]] = {
    "balanced": {
        "label": "Balanced Urban",
        "rates": {"north": 0.24, "south": 0.24, "east": 0.22, "west": 0.22},
    },
    "rush_hour": {
        "label": "Asymmetric Rush Hour (Heavy N/S)",
        "rates": {"north": 0.44, "south": 0.40, "east": 0.14, "west": 0.12},
    },
    "cross_surge": {
        "label": "Cross-Traffic Surge (Heavy E/W)",
        "rates": {"north": 0.14, "south": 0.12, "east": 0.44, "west": 0.38},
    },
    "high_demand": {
        "label": "High Peak Demand",
        "rates": {"north": 0.36, "south": 0.34, "east": 0.34, "west": 0.32},
    },
}


def discretize_queue(queue_len: float) -> int:
    """Map continuous/integer vehicle queue count into 4 discrete congestion levels.

    0 = Clear (0–1), 1 = Light (2–4), 2 = Moderate (5–8), 3 = Heavy (9+)
    """
    if queue_len <= 1:
        return 0
    if queue_len <= 4:
        return 1
    if queue_len <= 8:
        return 2
    return 3


def encode_traffic_state(
    queue_north: float,
    queue_south: float,
    queue_east: float,
    queue_west: float,
    active_phase_idx: int,
) -> StateKey:
    """Encode intersection conditions into a hashable discrete RL state tuple."""
    return (
        discretize_queue(queue_north),
        discretize_queue(queue_south),
        discretize_queue(queue_east),
        discretize_queue(queue_west),
        1 if active_phase_idx == 1 else 0,
    )


def format_state_label(state: StateKey) -> str:
    """Human-readable representation of a state tuple."""
    level_names = ("Clr", "Lgt", "Mod", "Hvy")
    n, s, e, w, p = state
    return (
        f"N:{level_names[n]} S:{level_names[s]} "
        f"E:{level_names[e]} W:{level_names[w]} | {'NS' if p == 0 else 'EW'}"
    )


@dataclass
class RLEnvConfig:
    """Configuration for the discrete-time Q-Learning traffic environment."""

    scenario: str = "rush_hour"
    episode_duration_sec: int = 360
    max_queue_per_approach: int = 30
    saturation_flow_per_sec: float = 0.55   # ~33 veh/min per approach (2 lanes)
    yellow_sec: int = 3
    all_red_sec: int = 2
    max_consecutive_green_sec: int = 60
    wait_penalty: float = 1.0
    switch_penalty: float = 2.0
    queue_penalty: float = 0.5
    cleared_reward: float = 2.0

    def validate(self) -> None:
        if self.scenario not in RL_SCENARIOS:
            self.scenario = "rush_hour"
        self.episode_duration_sec = max(120, min(int(self.episode_duration_sec), 1800))
        self.yellow_sec = max(2, min(int(self.yellow_sec), 10))
        self.all_red_sec = max(1, min(int(self.all_red_sec), 6))
        self.max_consecutive_green_sec = max(30, min(int(self.max_consecutive_green_sec), 120))


class TrafficSignalRLEnv(TrafficEnvironmentInterface):
    """Macro-step signalized 4-way intersection environment for Tabular Q-Learning.

    Every decision step executes:
      1. Optional mandatory yellow + all-red clearance if phase switches.
      2. Green discharge for the chosen safe duration (10s, 20s, or 30s).
      3. Poisson vehicle arrivals across N/S/E/W approaches at 1-second resolution.
      4. Multi-objective reward computation (throughput vs wait, queue, switching).
    """

    def __init__(self, config: RLEnvConfig | None = None) -> None:
        self.config = config or RLEnvConfig()
        self.config.validate()
        self._rng = np.random.default_rng(42)

        self.queues: dict[str, int] = {"north": 0, "south": 0, "east": 0, "west": 0}
        self.active_phase: int = 0
        self.consecutive_green_sec: int = 0
        self.sim_time_sec: int = 0
        self.total_wait_sec: float = 0.0
        self.total_cleared: int = 0
        self.total_arrived: int = 0
        self.phase_switches: int = 0
        self.max_queue_seen: int = 0
        self.queue_samples: list[float] = []
        self.decision_steps: int = 0

    def reset(self, seed: int | None = None) -> StateKey:
        """Reset intersection to clean state with reproducible seed."""
        self._rng = np.random.default_rng(seed)
        self.queues = {
            "north": int(self._rng.integers(0, 4)),
            "south": int(self._rng.integers(0, 4)),
            "east": int(self._rng.integers(0, 4)),
            "west": int(self._rng.integers(0, 4)),
        }
        self.active_phase = 0
        self.consecutive_green_sec = 0
        self.sim_time_sec = 0
        self.total_wait_sec = 0.0
        self.total_cleared = 0
        self.total_arrived = 0
        self.phase_switches = 0
        self.max_queue_seen = sum(self.queues.values())
        self.queue_samples = [float(self.max_queue_seen)]
        self.decision_steps = 0
        return self.get_state()

    def get_state(self) -> StateKey:
        return encode_traffic_state(
            self.queues["north"],
            self.queues["south"],
            self.queues["east"],
            self.queues["west"],
            self.active_phase,
        )

    def valid_actions(self) -> list[int]:
        """Return safe actions enforcing anti-starvation max consecutive green cap."""
        if self.consecutive_green_sec >= self.config.max_consecutive_green_sec:
            # Must switch to opposing corridor to guarantee fairness/safety
            opposing_phase = 1 - self.active_phase
            return [i for i, (p, _) in enumerate(RL_ACTIONS) if p == opposing_phase]
        return list(range(len(RL_ACTIONS)))

    def _simulate_seconds(self, seconds: int, green_phase: int | None) -> tuple[int, float, int]:
        """Simulate `seconds` of traffic at 1-second resolution.

        green_phase=None represents mandatory ALL-RED/YELLOW clearance (no discharge).
        Returns (vehicles_cleared, wait_vehicle_seconds, arrivals).
        """
        rates = RL_SCENARIOS[self.config.scenario]["rates"]
        cleared_total = 0
        wait_total = 0.0
        arrived_total = 0

        for _ in range(seconds):
            # 1. Vehicle arrivals (Poisson process per direction)
            for d in ("north", "south", "east", "west"):
                arr = int(self._rng.poisson(rates[d]))
                if arr > 0:
                    room = self.config.max_queue_per_approach - self.queues[d]
                    accepted = min(arr, max(0, room))
                    self.queues[d] += accepted
                    arrived_total += accepted

            # 2. Discharge ONLY for active green corridor (never conflicting!)
            if green_phase == 0:
                served_dirs = ("north", "south")
            elif green_phase == 1:
                served_dirs = ("east", "west")
            else:
                served_dirs = ()

            for d in served_dirs:
                if self.queues[d] > 0:
                    # Stochastic integer saturation discharge (~0.55 veh/s = 1 veh every ~1.8s per approach)
                    dep_cap = int(self._rng.poisson(self.config.saturation_flow_per_sec))
                    dep = min(self.queues[d], dep_cap)
                    self.queues[d] -= dep
                    cleared_total += dep

            # 3. Accumulate waiting vehicle-seconds & queue length samples
            q_sum = sum(self.queues.values())
            wait_total += float(q_sum)
            if q_sum > self.max_queue_seen:
                self.max_queue_seen = q_sum
            self.queue_samples.append(float(q_sum))
            self.sim_time_sec += 1

        return cleared_total, wait_total, arrived_total

    def step(self, action: int) -> tuple[StateKey, float, bool, dict[str, Any]]:
        """Apply safe phase+duration action, enforce clearances, and compute reward."""
        allowed = self.valid_actions()
        if action not in allowed:
            # Safety fallback: clamp to first allowed safe action
            action = allowed[0]

        target_phase, green_dur = RL_ACTIONS[action]
        switched = target_phase != self.active_phase

        clearance_cleared = 0
        clearance_wait = 0.0
        clearance_arrived = 0

        if switched:
            # Mandatory yellow + all-red clearance before opposing direction receives green
            clearance_sec = self.config.yellow_sec + self.config.all_red_sec
            clearance_cleared, clearance_wait, clearance_arrived = self._simulate_seconds(
                clearance_sec, green_phase=None
            )
            self.active_phase = target_phase
            self.consecutive_green_sec = 0
            self.phase_switches += 1

        green_cleared, green_wait, green_arrived = self._simulate_seconds(
            green_dur, green_phase=self.active_phase
        )
        self.consecutive_green_sec += green_dur

        step_cleared = clearance_cleared + green_cleared
        step_wait = clearance_wait + green_wait
        step_arrived = clearance_arrived + green_arrived
        step_seconds = green_dur + ((self.config.yellow_sec + self.config.all_red_sec) if switched else 0)
        mean_queue = step_wait / max(1, step_seconds)

        self.total_cleared += step_cleared
        self.total_wait_sec += step_wait
        self.total_arrived += step_arrived
        self.decision_steps += 1

        # Multi-objective reward normalized cleanly per decision interval:
        #   + rewards vehicles cleared
        #   - penalizes waiting vehicle-seconds (scaled by 1/10s for stable Q values)
        #   - penalizes long queues
        #   - penalizes unnecessary phase switches
        reward_throughput = self.config.cleared_reward * step_cleared
        reward_wait = -self.config.wait_penalty * (step_wait / 10.0)
        reward_queue = -self.config.queue_penalty * mean_queue
        reward_switch = -self.config.switch_penalty if switched else 0.0
        reward = float(reward_throughput + reward_wait + reward_queue + reward_switch)

        done = self.sim_time_sec >= self.config.episode_duration_sec

        info = {
            "action_index": int(action),
            "action_label": ACTION_LABELS[action],
            "phase": PHASE_NAMES[self.active_phase],
            "green_sec": green_dur,
            "switched": switched,
            "step_cleared": step_cleared,
            "step_wait_sec": round(step_wait, 2),
            "step_arrived": step_arrived,
            "mean_queue": round(mean_queue, 2),
            "reward_breakdown": {
                "throughput": round(reward_throughput, 2),
                "wait_penalty": round(reward_wait, 2),
                "queue_penalty": round(reward_queue, 2),
                "switch_penalty": round(reward_switch, 2),
            },
            "sim_time_sec": self.sim_time_sec,
            "queues": dict(self.queues),
        }
        return self.get_state(), reward, done, info

    def get_episode_summary(self) -> dict[str, Any]:
        """Compute exact episode summary metrics from accumulated physics."""
        avg_queue = float(np.mean(self.queue_samples)) if self.queue_samples else 0.0
        denom = max(1, self.total_cleared + sum(self.queues.values()))
        avg_wait = self.total_wait_sec / denom
        return {
            "avg_wait_time_sec": round(avg_wait, 2),
            "avg_queue_length": round(avg_queue, 2),
            "max_queue_length": int(self.max_queue_seen),
            "vehicles_cleared": int(self.total_cleared),
            "vehicles_arrived": int(self.total_arrived),
            "phase_switches": int(self.phase_switches),
            "sim_time_sec": int(self.sim_time_sec),
        }
