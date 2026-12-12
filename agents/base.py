from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dino_state import GameState

JUMP = "jump"
DUCK = "duck"
NONE = "none"
ACTIONS = frozenset({JUMP, DUCK, NONE})


class Agent(ABC):
    # Display name for the HUD and console.
    name = ""

    # File (inside `learning/`) used by save_learning/load_learning.
    learning_filename = "learning.json"

    # Training recipe the loop reads: TICK, ALIVE_REWARD and CRASH_PENALTY must stay
    # consistent, since the Q values depend on them.
    tick = 0.10
    alive_reward = 1.0
    crash_penalty = -20.0

    def __init__(self, name: str | None = None) -> None:
        if name and name.strip():
            self.name = name.strip()

    @property
    def display_name(self) -> str:
        return self.name or type(self).__name__

    def reset(self) -> None:
        pass

    def learn(self, reward: float, new_state: GameState | None, done: bool = False) -> None:
        pass

    def save_learning(self, path: str | Path) -> None:
        pass

    def load_learning(self, path: str | Path) -> bool:
        return False

    def stats(self) -> dict[str, float]:
        return {}

    @abstractmethod
    def act(self, state: GameState | None) -> str:
        pass
