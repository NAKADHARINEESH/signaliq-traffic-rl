"""AI & Reinforcement Learning package.

Phase 1 provides strictly typed, mathematically validated hyperparameter configs
and abstract base interfaces for the traffic simulation environment (Phase 2)
and tabular Q-Learning agent (Phase 3). No mock or synthetic AI logic resides here.
"""

from ai.config import RLHyperparameters
from ai.interfaces import RLAgentInterface, TrafficEnvironmentInterface

__all__ = [
    "RLHyperparameters",
    "RLAgentInterface",
    "TrafficEnvironmentInterface",
]
