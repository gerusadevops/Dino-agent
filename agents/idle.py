"""Agent that never intervenes: useful to watch the game."""

from __future__ import annotations

from .base import NONE, Agent


class IdleAgent(Agent):
    """Does nothing."""

    def act(self, state: dict | None) -> str:
        return NONE
