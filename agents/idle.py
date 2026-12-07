"""Agente que no interviene: útil para observar el juego."""

from __future__ import annotations

from .base import NONE, Agent


class IdleAgent(Agent):
    """No hace nada."""

    def act(self, state: dict | None, reward: float = 0.0, done: bool = False) -> str:
        return NONE
