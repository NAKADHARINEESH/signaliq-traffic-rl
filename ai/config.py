"""Validated hyperparameter configuration for Tabular Q-Learning."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class RLHyperparameters:
    """Immutable, mathematically validated Q-Learning hyperparameters."""

    alpha: float = 0.10
    gamma: float = 0.95
    epsilon_start: float = 1.00
    epsilon_end: float = 0.05
    epsilon_decay: float = 0.995
    episodes: int = 200
    wait_penalty: float = 1.0
    switch_penalty: float = 2.0

    def __post_init__(self) -> None:
        if not (0.0 < self.alpha <= 1.0):
            raise ValueError(f"alpha must be in (0, 1], got {self.alpha}")
        if not (0.0 <= self.gamma < 1.0):
            raise ValueError(f"gamma must be in [0, 1), got {self.gamma}")
        if not (0.0 <= self.epsilon_start <= 1.0):
            raise ValueError(f"epsilon_start must be in [0, 1], got {self.epsilon_start}")
        if not (0.0 <= self.epsilon_end <= self.epsilon_start):
            raise ValueError(
                f"epsilon_end ({self.epsilon_end}) must be in [0, epsilon_start ({self.epsilon_start})]"
            )
        if not (0.0 < self.epsilon_decay < 1.0):
            raise ValueError(f"epsilon_decay must be in (0, 1), got {self.epsilon_decay}")
        if self.episodes < 1:
            raise ValueError(f"episodes must be >= 1, got {self.episodes}")
        if self.wait_penalty < 0.0 or self.switch_penalty < 0.0:
            raise ValueError("Reward penalty weights must be non-negative.")

    @classmethod
    def from_settings_map(cls, settings: dict) -> "RLHyperparameters":
        """Construct validated hyperparameters from SQLite system_settings map."""
        return cls(
            alpha=float(settings.get("rl_alpha", 0.10)),
            gamma=float(settings.get("rl_gamma", 0.95)),
            epsilon_start=float(settings.get("rl_epsilon_start", 1.00)),
            epsilon_end=float(settings.get("rl_epsilon_end", 0.05)),
            epsilon_decay=float(settings.get("rl_epsilon_decay", 0.995)),
            episodes=int(settings.get("rl_default_episodes", 200)),
            wait_penalty=float(settings.get("reward_wait_penalty", 1.0)),
            switch_penalty=float(settings.get("reward_switch_penalty", 2.0)),
        )

    def to_dict(self) -> dict:
        return asdict(self)
