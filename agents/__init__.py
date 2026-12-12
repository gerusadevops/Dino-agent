from __future__ import annotations

from .base import ACTIONS, DUCK, JUMP, NONE, Agent
from .idle import IdleAgent
from .q_learning import QAgent, QAgentV2, QAgentV3
from .random_agent import RandomAgent

__all__ = [
    "ACTIONS",
    "DUCK",
    "JUMP",
    "NONE",
    "Agent",
    "IdleAgent",
    "QAgent",
    "QAgentV2",
    "QAgentV3",
    "RandomAgent",
]
