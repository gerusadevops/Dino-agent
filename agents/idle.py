
from __future__ import annotations

from .base import NONE, Agent

class IdleAgent(Agent):

    def act(self, state: dict | None) -> str:
        return NONE
