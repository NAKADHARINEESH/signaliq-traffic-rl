"""Traffic simulation environment module — implemented in Phase 3.

Provides `TrafficSimulation` and `SimulationConfig`: a pure Python/NumPy
4-way discrete-time intersection engine with four vehicle types, collision-free
car-following physics, and safe fixed-time signal transitions.

NOTE: Reinforcement Learning control (Q-Learning agent) is NOT implemented yet
and is scheduled for Phase 4.
"""

from ai.environment.traffic_simulation import (
    DENSITY_PRESETS,
    DIRECTIONS,
    SIGNAL_PHASES,
    VEHICLE_SPECS,
    VEHICLE_TYPES,
    SimulationConfig,
    TrafficSimulation,
    Vehicle,
)

MODULE_PHASE = 3
MODULE_STATUS = "implemented"

__all__ = [
    "DENSITY_PRESETS",
    "DIRECTIONS",
    "SIGNAL_PHASES",
    "VEHICLE_SPECS",
    "VEHICLE_TYPES",
    "SimulationConfig",
    "TrafficSimulation",
    "Vehicle",
]
