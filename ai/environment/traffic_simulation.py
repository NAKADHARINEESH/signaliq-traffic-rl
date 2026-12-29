"""Structured 4-way urban traffic intersection simulation engine (Phase 3).

This module is strictly decoupled from Flask and HTML5 Canvas rendering.
It implements a deterministic, collision-free, fixed-time-step microscopic
traffic environment with four directions (North, South, East, West), four
vehicle types (car, bus, truck, motorcycle), mandatory yellow/all-red
clearance intervals, and accurate queue / waiting-time telemetry.

NOTE: This phase uses a Fixed-Time baseline signal controller.
Reinforcement Learning (Q-Learning) control is NOT implemented yet
and is scheduled for Phase 4.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np

# Logical canvas coordinate dimensions (0..800 x 0..800, centered at 400, 400)
WORLD_SIZE = 800.0
ROAD_HALF_WIDTH = 80.0  # Total road width = 160px (2 lanes x 40px per direction)
LANE_OFFSET_INNER = 20.0
LANE_OFFSET_OUTER = 60.0

# Scalar distance s along each lane (front bumper position):
# Spawn starts at s=0 (outside visible world) and exits at s=EXIT_WORLD_S
SPAWN_MARGIN = 60.0
STOP_LINE_S = 366.0        # Aligns front bumper precisely at edge before crosswalk
CLEAR_BOX_S = 554.0        # Past opposite edge of intersection box
EXIT_WORLD_S = 920.0       # Fully outside opposite edge of canvas
MIN_SPAWN_CLEARANCE = 24.0 # Minimum bumper gap behind entry vehicle to spawn safely

DIRECTIONS: tuple[str, ...] = ("north", "south", "east", "west")

# Vehicle physical specs (top-down logical px, px/s, px/s^2, safe bumper gap, spawn probability)
VEHICLE_SPECS: dict[str, dict[str, Any]] = {
    "car": {
        "label": "Car",
        "length": 34.0,
        "width": 18.0,
        "max_speed": 118.0,
        "accel": 96.0,
        "decel": 150.0,
        "safe_gap": 14.0,
        "weight": 0.58,
    },
    "bus": {
        "label": "Bus",
        "length": 62.0,
        "width": 22.0,
        "max_speed": 84.0,
        "accel": 58.0,
        "decel": 115.0,
        "safe_gap": 18.0,
        "weight": 0.10,
    },
    "truck": {
        "label": "Truck",
        "length": 54.0,
        "width": 22.0,
        "max_speed": 90.0,
        "accel": 64.0,
        "decel": 120.0,
        "safe_gap": 16.0,
        "weight": 0.14,
    },
    "motorcycle": {
        "label": "Motorcycle",
        "length": 22.0,
        "width": 11.0,
        "max_speed": 134.0,
        "accel": 125.0,
        "decel": 175.0,
        "safe_gap": 11.0,
        "weight": 0.18,
    },
}

VEHICLE_TYPES: tuple[str, ...] = tuple(VEHICLE_SPECS.keys())
VEHICLE_WEIGHTS: np.ndarray = np.array(
    [VEHICLE_SPECS[vt]["weight"] for vt in VEHICLE_TYPES], dtype=np.float64
)

# Color palette matching the dark smart-city dashboard theme
CAR_COLORS: tuple[str, ...] = ("#38bdf8", "#60a5fa", "#94a3b8", "#2dd4bf", "#818cf8")
BUS_COLORS: tuple[str, ...] = ("#14b8a6", "#0ea5e9")
TRUCK_COLORS: tuple[str, ...] = ("#f59e0b", "#cbd5e1")
MOTO_COLORS: tuple[str, ...] = ("#fb7185", "#a78bfa", "#34d399")

# Arrivals per second per approach direction
DENSITY_PRESETS: dict[str, dict[str, Any]] = {
    "low": {
        "label": "Low Traffic",
        "arrival_rates": {"north": 0.16, "south": 0.16, "east": 0.14, "west": 0.14},
    },
    "medium": {
        "label": "Medium Traffic",
        "arrival_rates": {"north": 0.30, "south": 0.28, "east": 0.26, "west": 0.26},
    },
    "high": {
        "label": "High Traffic",
        "arrival_rates": {"north": 0.46, "south": 0.44, "east": 0.42, "west": 0.42},
    },
    "rush_hour": {
        "label": "Rush Hour (Asymmetric)",
        "arrival_rates": {"north": 0.62, "south": 0.54, "east": 0.38, "west": 0.36},
    },
}

# Safe 6-stage fixed-time signal phase cycle (conflicting directions NEVER share green/yellow)
SIGNAL_PHASES: tuple[dict[str, Any], ...] = (
    {
        "name": "NS_GREEN",
        "signals": {"north": "green", "south": "green", "east": "red", "west": "red"},
        "duration_key": "green_sec",
    },
    {
        "name": "NS_YELLOW",
        "signals": {"north": "yellow", "south": "yellow", "east": "red", "west": "red"},
        "duration_key": "yellow_sec",
    },
    {
        "name": "ALL_RED_TO_EW",
        "signals": {"north": "red", "south": "red", "east": "red", "west": "red"},
        "duration_key": "all_red_sec",
    },
    {
        "name": "EW_GREEN",
        "signals": {"north": "red", "south": "red", "east": "green", "west": "green"},
        "duration_key": "green_sec",
    },
    {
        "name": "EW_YELLOW",
        "signals": {"north": "red", "south": "red", "east": "yellow", "west": "yellow"},
        "duration_key": "yellow_sec",
    },
    {
        "name": "ALL_RED_TO_NS",
        "signals": {"north": "red", "south": "red", "east": "red", "west": "red"},
        "duration_key": "all_red_sec",
    },
)


@dataclass
class Vehicle:
    """Single vehicle state traveling straight along one assigned lane."""

    id: int
    direction: str          # origin approach: north | south | east | west
    lane: int               # 0 = outer lane, 1 = inner lane
    vehicle_type: str       # car | bus | truck | motorcycle
    color: str
    length: float
    width: float
    max_speed: float
    accel: float
    decel: float
    safe_gap: float
    s: float = 0.0          # front-bumper progress along lane
    speed: float = 0.0
    wait_time: float = 0.0
    waiting: bool = False
    crossed_stop: bool = False

    def world_pose(self) -> tuple[float, float, float]:
        """Compute center (x, y, heading_rad) on the 800x800 intersection canvas."""
        half_len = self.length / 2.0
        center_s = self.s - half_len
        lane_off = LANE_OFFSET_OUTER if self.lane == 0 else LANE_OFFSET_INNER

        if self.direction == "north":
            # Enters from top, travels South (+y), right-hand side is West (-x)
            return 400.0 - lane_off, center_s - SPAWN_MARGIN, float(np.pi / 2.0)
        if self.direction == "south":
            # Enters from bottom, travels North (-y), right-hand side is East (+x)
            return 400.0 + lane_off, WORLD_SIZE + SPAWN_MARGIN - center_s, float(-np.pi / 2.0)
        if self.direction == "west":
            # Enters from left, travels East (+x), right-hand side is South (+y)
            return center_s - SPAWN_MARGIN, 400.0 + lane_off, 0.0
        # east: enters from right, travels West (-x), right-hand side is North (-y)
        return WORLD_SIZE + SPAWN_MARGIN - center_s, 400.0 - lane_off, float(np.pi)

    def to_dict(self) -> dict[str, Any]:
        """Serialize compact vehicle snapshot for Canvas rendering."""
        x, y, heading = self.world_pose()
        return {
            "id": self.id,
            "direction": self.direction,
            "lane": self.lane,
            "type": self.vehicle_type,
            "color": self.color,
            "x": round(x, 2),
            "y": round(y, 2),
            "heading": round(heading, 4),
            "length": self.length,
            "width": self.width,
            "speed": round(self.speed, 1),
            "waiting": self.waiting,
            "wait_time": round(self.wait_time, 1),
            "s": round(self.s, 2),
        }


@dataclass
class SimulationConfig:
    """Validated parameters governing the fixed-time intersection simulation."""

    density: str = "medium"
    green_sec: float = 12.0
    yellow_sec: float = 3.0
    all_red_sec: float = 2.0
    speed_multiplier: float = 1.0
    dt: float = 0.1
    lanes_per_direction: int = 2
    max_active_per_lane: int = 10
    seed: int = 42
    intersection_code: str = "INT-MAIN-01"
    intersection_name: str = "Central Avenue & Harbor Boulevard"

    def validate(self) -> None:
        if self.density not in DENSITY_PRESETS:
            self.density = "medium"
        self.green_sec = float(np.clip(self.green_sec, 5.0, 60.0))
        self.yellow_sec = float(np.clip(self.yellow_sec, 2.0, 10.0))
        self.all_red_sec = float(np.clip(self.all_red_sec, 1.0, 6.0))
        self.speed_multiplier = float(np.clip(self.speed_multiplier, 0.5, 4.0))
        self.dt = float(np.clip(self.dt, 0.05, 0.25))
        self.lanes_per_direction = int(np.clip(self.lanes_per_direction, 1, 2))


@dataclass
class TrafficSimulation:
    """Authoritative microscopic 4-way intersection simulator (Fixed-Time Baseline)."""

    config: SimulationConfig = field(default_factory=SimulationConfig)
    running: bool = False
    sim_time: float = 0.0
    step_count: int = 0
    phase_index: int = 0
    phase_elapsed: float = 0.0
    phase_switches: int = 0
    _next_vehicle_id: int = 1
    _rng: np.random.Generator = field(init=False)
    lanes: dict[tuple[str, int], list[Vehicle]] = field(init=False)
    total_spawned: int = 0
    total_cleared: int = 0
    completed_wait_sum: float = 0.0
    spawned_by_dir: dict[str, int] = field(init=False)
    cleared_by_dir: dict[str, int] = field(init=False)
    spawned_by_type: dict[str, int] = field(init=False)
    history: list[dict[str, Any]] = field(init=False)
    _last_history_time: float = -10.0

    def __post_init__(self) -> None:
        self.controller_mode: str = "fixed_time"  # 'fixed_time' | 'q_learning'
        self._rl_agent: Any = None
        self._rl_green_duration_override: float | None = None
        self._rl_consecutive_green: float = 0.0
        self.last_ai_decision: dict[str, Any] | None = None
        self.ai_decision_count: int = 0
        self.config.validate()
        self.reset(seed=self.config.seed)

    def reset(self, seed: int | None = None) -> dict[str, Any]:
        """Reset all vehicles, timers, metrics, and signal states cleanly."""
        if seed is not None:
            self.config.seed = int(seed)
        self._rng = np.random.default_rng(self.config.seed)
        self.running = False
        self.sim_time = 0.0
        self.step_count = 0
        self.phase_index = 0
        self.phase_elapsed = 0.0
        self.phase_switches = 0
        self._next_vehicle_id = 1
        self.total_spawned = 0
        self.total_cleared = 0
        self.completed_wait_sum = 0.0
        self.spawned_by_dir = {d: 0 for d in DIRECTIONS}
        self.cleared_by_dir = {d: 0 for d in DIRECTIONS}
        self.spawned_by_type = {vt: 0 for vt in VEHICLE_TYPES}
        self.history = []
        self._last_history_time = -10.0
        self._rl_green_duration_override = None
        self._rl_consecutive_green = 0.0
        self.last_ai_decision = None
        self.ai_decision_count = 0

        self.lanes = {
            (direction, lane_idx): []
            for direction in DIRECTIONS
            for lane_idx in range(self.config.lanes_per_direction)
        }
        self._record_history_point(force=True)
        return self.get_state()

    def current_phase_spec(self) -> dict[str, Any]:
        return SIGNAL_PHASES[self.phase_index]

    def set_controller_mode(self, mode: str, agent: Any = None) -> dict[str, Any]:
        """Switch live controller between 'fixed_time' and trained 'q_learning' agent."""
        if mode == "q_learning":
            if agent is None:
                raise ValueError("A trained Q-Learning agent must be loaded before enabling AI mode.")
            self._rl_agent = agent
            self.controller_mode = "q_learning"
            self._rl_consecutive_green = self.phase_elapsed if self.phase_index in (0, 3) else 0.0
            self._rl_green_duration_override = None
        else:
            self.controller_mode = "fixed_time"
            self._rl_agent = None
            self._rl_green_duration_override = None
            self._rl_consecutive_green = 0.0
            self.last_ai_decision = None
        return self.get_state()

    def current_phase_duration(self) -> float:
        spec = self.current_phase_spec()
        if (
            self.controller_mode == "q_learning"
            and spec["name"] in ("NS_GREEN", "EW_GREEN")
            and self._rl_green_duration_override is not None
        ):
            return float(self._rl_green_duration_override)
        key = spec["duration_key"]
        return float(getattr(self.config, key))

    def get_signals(self) -> dict[str, str]:
        return dict(self.current_phase_spec()["signals"])

    def update_config(
        self,
        *,
        density: str | None = None,
        green_sec: float | None = None,
        yellow_sec: float | None = None,
        all_red_sec: float | None = None,
        speed_multiplier: float | None = None,
    ) -> dict[str, Any]:
        """Apply live configuration changes safely without corrupting active vehicles."""
        if density is not None and density in DENSITY_PRESETS:
            self.config.density = density
        if green_sec is not None:
            self.config.green_sec = float(green_sec)
        if yellow_sec is not None:
            self.config.yellow_sec = float(yellow_sec)
        if all_red_sec is not None:
            self.config.all_red_sec = float(all_red_sec)
        if speed_multiplier is not None:
            self.config.speed_multiplier = float(speed_multiplier)
        self.config.validate()
        return self.get_state()

    def start(self) -> dict[str, Any]:
        self.running = True
        return self.get_state()

    def pause(self) -> dict[str, Any]:
        self.running = False
        return self.get_state()

    def _pick_vehicle_color(self, vehicle_type: str) -> str:
        if vehicle_type == "car":
            return str(self._rng.choice(CAR_COLORS))
        if vehicle_type == "bus":
            return str(self._rng.choice(BUS_COLORS))
        if vehicle_type == "truck":
            return str(self._rng.choice(TRUCK_COLORS))
        return str(self._rng.choice(MOTO_COLORS))

    def _spawn_vehicles(self, dt: float) -> None:
        rates = DENSITY_PRESETS[self.config.density]["arrival_rates"]
        for direction in DIRECTIONS:
            arrival_prob = float(rates[direction]) * dt
            if self._rng.random() >= arrival_prob:
                continue

            # Choose lane with fewest active vehicles (randomized tie-breaking)
            candidate_lanes = list(range(self.config.lanes_per_direction))
            self._rng.shuffle(candidate_lanes)
            candidate_lanes.sort(key=lambda idx: len(self.lanes[(direction, idx)]))

            for lane_idx in candidate_lanes:
                lane_vehicles = self.lanes[(direction, lane_idx)]
                if len(lane_vehicles) >= self.config.max_active_per_lane:
                    continue

                vtype = str(self._rng.choice(VEHICLE_TYPES, p=VEHICLE_WEIGHTS))
                spec = VEHICLE_SPECS[vtype]
                spawn_front_s = 0.0

                # Anti-collision spawn guard behind the rearmost vehicle in this lane
                if lane_vehicles:
                    rearmost = min(lane_vehicles, key=lambda v: v.s)
                    rearmost_rear = rearmost.s - rearmost.length
                    if rearmost_rear < spawn_front_s + MIN_SPAWN_CLEARANCE:
                        continue

                vehicle = Vehicle(
                    id=self._next_vehicle_id,
                    direction=direction,
                    lane=lane_idx,
                    vehicle_type=vtype,
                    color=self._pick_vehicle_color(vtype),
                    length=float(spec["length"]),
                    width=float(spec["width"]),
                    max_speed=float(spec["max_speed"]),
                    accel=float(spec["accel"]),
                    decel=float(spec["decel"]),
                    safe_gap=float(spec["safe_gap"]),
                    s=spawn_front_s,
                    speed=float(spec["max_speed"]) * 0.72,
                )
                self._next_vehicle_id += 1
                lane_vehicles.append(vehicle)
                self.total_spawned += 1
                self.spawned_by_dir[direction] += 1
                self.spawned_by_type[vtype] += 1
                break

    def _consult_rl_agent(self, active_phase_idx: int) -> tuple[int, float]:
        """Query the attached trained Q-Learning agent for the next safe phase & green duration."""
        from ai.environment.rl_env import (
            ACTION_LABELS,
            RL_ACTIONS,
            encode_traffic_state,
            format_state_label,
        )

        # Count current waiting/approaching vehicles per corridor for state discretization
        queues = {"north": 0, "south": 0, "east": 0, "west": 0}
        for (direction, _), lane_vehicles in self.lanes.items():
            for v in lane_vehicles:
                if not v.crossed_stop:
                    queues[direction] += 1

        state = encode_traffic_state(
            queues["north"],
            queues["south"],
            queues["east"],
            queues["west"],
            active_phase_idx,
        )

        # Anti-starvation safety guard: force switch if same corridor held >= 60s
        if self._rl_consecutive_green >= 60.0:
            opposing = 1 - active_phase_idx
            valid_actions = [i for i, (p, _) in enumerate(RL_ACTIONS) if p == opposing]
        else:
            valid_actions = list(range(len(RL_ACTIONS)))

        action_idx = self._rl_agent.select_action(state, valid_actions, training=False)
        target_phase, chosen_dur = RL_ACTIONS[action_idx]
        # Respect min/max safety bounds
        safe_dur = float(np.clip(chosen_dur, 10.0, 30.0))
        q_vals = self._rl_agent.get_q_values(state)
        self.ai_decision_count += 1
        self.last_ai_decision = {
            "decision_num": self.ai_decision_count,
            "sim_time_sec": round(self.sim_time, 1),
            "state": list(state),
            "state_label": format_state_label(state),
            "queues_snapshot": queues,
            "action_index": int(action_idx),
            "action_label": ACTION_LABELS[action_idx],
            "chosen_phase": "NS_GREEN" if target_phase == 0 else "EW_GREEN",
            "chosen_green_sec": int(safe_dur),
            "switched": target_phase != active_phase_idx,
            "q_values": [round(float(v), 3) for v in q_vals],
        }
        return target_phase, safe_dur

    def _advance_signals(self, dt: float) -> None:
        self.phase_elapsed += dt
        spec = self.current_phase_spec()
        if spec["name"] in ("NS_GREEN", "EW_GREEN"):
            self._rl_consecutive_green += dt

        duration = self.current_phase_duration()
        if self.phase_elapsed >= duration - 1e-9:
            self.phase_elapsed = max(0.0, self.phase_elapsed - duration)

            # In Q-Learning mode, consult the trained agent at the end of a green phase.
            # Mandatory yellow + all-red clearance is ALWAYS enforced before switching!
            if (
                self.controller_mode == "q_learning"
                and self._rl_agent is not None
                and spec["name"] in ("NS_GREEN", "EW_GREEN")
            ):
                active_idx = 0 if spec["name"] == "NS_GREEN" else 1
                target_phase, chosen_dur = self._consult_rl_agent(active_idx)
                self._rl_green_duration_override = chosen_dur
                if target_phase == active_idx:
                    # Safe HOLD: extend current green with chosen duration
                    self.phase_switches += 0
                    return
                # Safe SWITCH: enter mandatory yellow clearance next!
                self._rl_consecutive_green = 0.0
                self.phase_index = 1 if active_idx == 0 else 4  # NS_YELLOW or EW_YELLOW
                self.phase_switches += 1
                return

            self.phase_index = (self.phase_index + 1) % len(SIGNAL_PHASES)
            self.phase_switches += 1

    def _advance_vehicles(self, dt: float) -> None:
        signals = self.get_signals()

        for (direction, lane_idx), vehicles in self.lanes.items():
            if not vehicles:
                continue

            # Process leader-first (descending front-bumper s)
            vehicles.sort(key=lambda v: v.s, reverse=True)
            sig = signals[direction]
            remaining: list[Vehicle] = []
            leader: Vehicle | None = None

            for v in vehicles:
                # 1. Leader car-following hard constraint
                max_front_leader = EXIT_WORLD_S + 200.0
                if leader is not None:
                    max_front_leader = leader.s - leader.length - v.safe_gap

                # 2. Traffic signal stop-line constraint (only before crossing stop line)
                must_stop_at_line = False
                if not v.crossed_stop:
                    dist_to_stop = STOP_LINE_S - v.s
                    if sig == "red" and dist_to_stop >= -2.0:
                        must_stop_at_line = True
                    elif sig == "yellow" and dist_to_stop > 0.0:
                        # Stop if vehicle has sufficient braking distance; else clear intersection safely
                        braking_dist = (v.speed ** 2) / (2.0 * max(v.decel, 1.0))
                        if dist_to_stop >= braking_dist * 0.75:
                            must_stop_at_line = True

                max_front_s = min(max_front_leader, STOP_LINE_S) if must_stop_at_line else max_front_leader
                gap = max_front_s - v.s

                # 3. Compute desired speed from braking curve
                if gap <= 0.5:
                    target_speed = 0.0
                elif gap < 120.0:
                    safe_approach_speed = float(np.sqrt(max(0.0, 2.0 * v.decel * (gap - 0.5))))
                    target_speed = min(v.max_speed, safe_approach_speed)
                else:
                    target_speed = v.max_speed

                if target_speed > v.speed:
                    v.speed = min(target_speed, v.speed + v.accel * dt)
                else:
                    v.speed = max(target_speed, v.speed - v.decel * dt)

                # 4. Advance position and clamp strictly to guarantee zero collisions
                next_s = v.s + v.speed * dt
                if next_s > max_front_s:
                    next_s = max_front_s
                    v.speed = 0.0
                v.s = max(v.s, next_s)

                if v.s > STOP_LINE_S + 2.0:
                    v.crossed_stop = True

                # 5. Accurate queue & waiting time accounting
                if not v.crossed_stop and v.speed < 8.0 and v.s > 10.0:
                    v.waiting = True
                    v.wait_time += dt
                else:
                    v.waiting = False

                # 6. Check exit boundary
                if v.s - v.length > EXIT_WORLD_S:
                    self.total_cleared += 1
                    self.cleared_by_dir[direction] += 1
                    self.completed_wait_sum += v.wait_time
                    continue

                remaining.append(v)
                leader = v

            self.lanes[(direction, lane_idx)] = remaining

    def _record_history_point(self, force: bool = False) -> None:
        if not force and (self.sim_time - self._last_history_time) < 1.0:
            return
        self._last_history_time = self.sim_time
        metrics = self._compute_metrics()
        self.history.append(
            {
                "t": round(self.sim_time, 1),
                "queues": metrics["queues"],
                "total_queue": metrics["total_queue"],
                "avg_wait": metrics["avg_wait_time_sec"],
            }
        )
        # Keep rolling 60 samples (last ~60s of simulated time)
        if len(self.history) > 60:
            self.history = self.history[-60:]

    def step(self, substeps: int = 1) -> dict[str, Any]:
        """Advance simulation by one or more fixed time-steps."""
        safe_steps = max(1, min(int(substeps), 10))
        dt = self.config.dt
        for _ in range(safe_steps):
            self._advance_signals(dt)
            self._spawn_vehicles(dt)
            self._advance_vehicles(dt)
            self.sim_time = round(self.sim_time + dt, 3)
            self.step_count += 1
            self._record_history_point()
        return self.get_state()

    def _compute_metrics(self) -> dict[str, Any]:
        active_by_dir = {d: 0 for d in DIRECTIONS}
        queues = {d: 0 for d in DIRECTIONS}
        active_by_type = {vt: 0 for vt in VEHICLE_TYPES}
        active_wait_sum = 0.0
        total_active = 0
        vehicles_in_box = 0

        for (direction, _), lane_vehicles in self.lanes.items():
            for v in lane_vehicles:
                total_active += 1
                active_by_dir[direction] += 1
                active_by_type[v.vehicle_type] += 1
                active_wait_sum += v.wait_time
                if v.waiting:
                    queues[direction] += 1
                if STOP_LINE_S < v.s and (v.s - v.length) < CLEAR_BOX_S:
                    vehicles_in_box += 1

        total_queue = sum(queues.values())
        total_wait_samples = self.total_cleared + total_active
        avg_wait = (
            (self.completed_wait_sum + active_wait_sum) / total_wait_samples
            if total_wait_samples > 0
            else 0.0
        )

        return {
            "active_by_dir": active_by_dir,
            "queues": queues,
            "total_queue": total_queue,
            "total_active": total_active,
            "total_spawned": self.total_spawned,
            "total_cleared": self.total_cleared,
            "avg_wait_time_sec": round(avg_wait, 2),
            "active_by_type": active_by_type,
            "spawned_by_type": dict(self.spawned_by_type),
            "spawned_by_dir": dict(self.spawned_by_dir),
            "cleared_by_dir": dict(self.cleared_by_dir),
            "vehicles_in_box": vehicles_in_box,
        }

    def detect_collisions(self) -> int:
        """Self-audit helper checking for any overlapping vehicles in the same lane."""
        overlaps = 0
        for lane_vehicles in self.lanes.values():
            ordered = sorted(lane_vehicles, key=lambda v: v.s, reverse=True)
            for i in range(len(ordered) - 1):
                leader = ordered[i]
                follower = ordered[i + 1]
                if follower.s > leader.s - leader.length + 0.01:
                    overlaps += 1
        return overlaps

    def get_state(self) -> dict[str, Any]:
        """Return complete serializable simulation snapshot."""
        phase = self.current_phase_spec()
        duration = self.current_phase_duration()
        remaining = max(0.0, duration - self.phase_elapsed)
        vehicles = [
            v.to_dict()
            for lane_vehicles in self.lanes.values()
            for v in lane_vehicles
        ]
        metrics = self._compute_metrics()

        return {
            "controller": self.controller_mode,
            "controller_label": (
                "Q-Learning Agent (Live AI Control)"
                if self.controller_mode == "q_learning"
                else "Fixed-Time Baseline Controller"
            ),
            "ai_decision": self.last_ai_decision,
            "ai_decision_count": self.ai_decision_count,
            "running": self.running,
            "sim_time_sec": round(self.sim_time, 1),
            "step_count": self.step_count,
            "dt": self.config.dt,
            "world_size": WORLD_SIZE,
            "stop_line_s": STOP_LINE_S,
            "lanes_per_direction": self.config.lanes_per_direction,
            "phase": {
                "name": phase["name"],
                "duration_sec": round(duration, 1),
                "elapsed_sec": round(self.phase_elapsed, 1),
                "remaining_sec": round(remaining, 1),
                "switches": self.phase_switches,
            },
            "signals": self.get_signals(),
            "config": {
                "density": self.config.density,
                "density_label": DENSITY_PRESETS[self.config.density]["label"],
                "green_sec": self.config.green_sec,
                "yellow_sec": self.config.yellow_sec,
                "all_red_sec": self.config.all_red_sec,
                "speed_multiplier": self.config.speed_multiplier,
                "seed": self.config.seed,
                "intersection_code": self.config.intersection_code,
                "intersection_name": self.config.intersection_name,
            },
            "metrics": metrics,
            "vehicles": vehicles,
            "history": self.history[-40:],
        }
