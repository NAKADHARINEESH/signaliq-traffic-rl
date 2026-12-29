"""Thread-safe per-operator session manager wrapping the TrafficSimulation engine."""

from __future__ import annotations

import threading
from typing import Any

from ai.environment.traffic_simulation import (
    DENSITY_PRESETS,
    SimulationConfig,
    TrafficSimulation,
)
from backend.models.intersection import get_active_intersection

_LOCK = threading.RLock()
_SIMULATIONS: dict[int, TrafficSimulation] = {}


def _build_default_simulation() -> TrafficSimulation:
    active = get_active_intersection()
    cfg = SimulationConfig(
        density="medium",
        green_sec=float(active["min_green_sec"]) if active and active["min_green_sec"] >= 10 else 12.0,
        yellow_sec=float(active["yellow_sec"]) if active else 3.0,
        all_red_sec=float(active["all_red_sec"]) if active and active["all_red_sec"] >= 1 else 2.0,
        speed_multiplier=1.0,
        lanes_per_direction=2,
        intersection_code=active["code"] if active else "INT-MAIN-01",
        intersection_name=active["name"] if active else "Central Avenue & Harbor Boulevard",
    )
    return TrafficSimulation(config=cfg)


def get_user_simulation(user_id: int) -> TrafficSimulation:
    """Return existing TrafficSimulation for the operator or initialize a fresh one."""
    with _LOCK:
        sim = _SIMULATIONS.get(user_id)
        if sim is None:
            sim = _build_default_simulation()
            _SIMULATIONS[user_id] = sim
        return sim


def get_simulation_state(user_id: int) -> dict[str, Any]:
    with _LOCK:
        return get_user_simulation(user_id).get_state()


def start_simulation(user_id: int, options: dict[str, Any] | None = None) -> dict[str, Any]:
    with _LOCK:
        sim = get_user_simulation(user_id)
        if options:
            _apply_options(sim, options)
        return sim.start()


def pause_simulation(user_id: int) -> dict[str, Any]:
    with _LOCK:
        return get_user_simulation(user_id).pause()


def step_simulation(user_id: int, substeps: int = 1) -> dict[str, Any]:
    with _LOCK:
        sim = get_user_simulation(user_id)
        return sim.step(substeps=substeps)


def configure_simulation(user_id: int, options: dict[str, Any]) -> dict[str, Any]:
    with _LOCK:
        sim = get_user_simulation(user_id)
        return _apply_options(sim, options)


def reset_simulation(user_id: int, options: dict[str, Any] | None = None) -> dict[str, Any]:
    with _LOCK:
        sim = get_user_simulation(user_id)
        seed = None
        if options:
            _apply_options(sim, options)
            if options.get("seed") is not None:
                try:
                    seed = int(options["seed"])
                except (TypeError, ValueError):
                    seed = None
        return sim.reset(seed=seed)


def _apply_options(sim: TrafficSimulation, options: dict[str, Any]) -> dict[str, Any]:
    density = options.get("density")
    if density is not None and density not in DENSITY_PRESETS:
        density = None

    def _opt_float(key: str) -> float | None:
        val = options.get(key)
        if val is None or val == "":
            return None
        try:
            return float(val)
        except (TypeError, ValueError):
            return None

    return sim.update_config(
        density=density,
        green_sec=_opt_float("green_sec"),
        yellow_sec=_opt_float("yellow_sec"),
        all_red_sec=_opt_float("all_red_sec"),
        speed_multiplier=_opt_float("speed_multiplier"),
    )


def clear_user_simulation(user_id: int) -> None:
    """Drop an operator's in-memory simulation instance (e.g. during tests)."""
    with _LOCK:
        _SIMULATIONS.pop(user_id, None)
