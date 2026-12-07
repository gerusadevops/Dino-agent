"""Agentes que controlan el juego del dinosaurio.

Cada agente vive en su propio módulo y hereda de `Agent` (`agents/base.py`). Para conectar
uno nuevo (por ejemplo, una red neuronal) basta con crear el módulo y registrarlo en
`AGENTS`, que es lo que usa `dino.py` para resolver la constante `AGENT`.
"""

from __future__ import annotations

from .base import ACTIONS, DUCK, JUMP, NONE, Agent
from .idle import IdleAgent
from .random_agent import RandomAgent

__all__ = [
    "ACTIONS",
    "DUCK",
    "JUMP",
    "NONE",
    "AGENTS",
    "Agent",
    "IdleAgent",
    "RandomAgent",
]

# Agentes disponibles por nombre en la constante `AGENT` de `dino.py`.
AGENTS = {
    "idle": IdleAgent,
    "random": RandomAgent,
}
