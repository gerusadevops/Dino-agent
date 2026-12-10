"""Agents that control the dinosaur game.

Each agent lives in its own module and inherits from `Agent` (`agents/base.py`). To plug in
a new one (a neural network, for instance) just create the module and expose it here;
`dino.py` instantiates it directly in the `AGENT` constant.
"""

from __future__ import annotations

from .base import ACTIONS, DUCK, JUMP, NONE, Agent
from .idle import IdleAgent
from .q_learning import QAgent
from .q_learning_2 import QAgentV2
from .q_learning_3 import QAgentV3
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
