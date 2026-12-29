"""Abstract contracts defining Phase 2 (Environment) and Phase 3 (Agent) boundaries."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

StateKey = tuple[int, ...]


class TrafficEnvironmentInterface(ABC):
    """Contract for discrete-time signalized intersection environments (Phase 2)."""

    @abstractmethod
    def reset(self, seed: int | None = None) -> StateKey:
        """Reset intersection queues and signal phase; return initial discrete state."""

    @abstractmethod
    def step(self, action: int) -> tuple[StateKey, float, bool, dict[str, Any]]:
        """Advance environment by one decision step.

        Returns:
            (next_state, reward, done, info)
        """

    @abstractmethod
    def valid_actions(self) -> list[int]:
        """Return currently permitted signal control actions respecting min/max green."""


class RLAgentInterface(ABC):
    """Contract for reinforcement learning signal control agents (Phase 3)."""

    @abstractmethod
    def select_action(
        self,
        state: StateKey,
        valid_actions: list[int],
        training: bool = True,
    ) -> int:
        """Choose an action (0=HOLD, 1=SWITCH) using current policy."""

    @abstractmethod
    def update(
        self,
        state: StateKey,
        action: int,
        reward: float,
        next_state: StateKey,
        next_valid_actions: list[int],
        done: bool,
    ) -> float:
        """Update value estimates from transition; return TD error."""

    @abstractmethod
    def decay_exploration(self) -> float:
        """Decay exploration rate at end of episode and return updated epsilon."""

    @abstractmethod
    def save(self, filepath: Path) -> None:
        """Persist learned policy artifact to disk."""

    @abstractmethod
    def load(self, filepath: Path) -> None:
        """Load learned policy artifact from disk."""
