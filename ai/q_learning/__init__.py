"""Tabular Q-Learning agent & training pipeline — implemented in Phase 4."""

from ai.q_learning.agent import QLearningAgent
from ai.q_learning.trainer import evaluate_policy_vs_fixed, train_q_learning

MODULE_PHASE = 4
MODULE_STATUS = "implemented"

__all__ = [
    "QLearningAgent",
    "train_q_learning",
    "evaluate_policy_vs_fixed",
]
