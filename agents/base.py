"""Shared contract for the agents that control the dinosaur game.

On every tick the loop in `dino.py` calls, in this order:

1. `learn(reward, new_state, done)`: hands over the transition of the previous step — the
   reward (+1 while alive, -10 on a crash), the state it led to and whether the episode
   ended — so the agent can learn from it.
2. `act(state)`: asks for the action to run on this tick.

`reset()` is called at the start of every episode.

- `reward`: reward of the last step (+1 while alive, -10 on a crash).
- `new_state`: the `GameState` that step produced (the same one `act` will receive).
- `done`: `True` when the episode ended (the dino crashed); the action of that tick is
  ignored, but `learn` is used to close the episode.

`act` returns an action: `JUMP`, `DUCK` or `NONE`.

`save_learning` and `load_learning` are optional and the loop never calls them: they keep
what was learned across runs, and agents without learning inherit them empty.

`stats` is optional too: it returns the agent's own metrics (`epsilon`, network size...)
that the loop appends to the per-episode log.
"""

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
    """Interface of an agent that controls the game."""

    # Filename where `save_learning`/`load_learning` persist, inside `learning/`. Each
    # agent uses its own so two versions never overwrite each other.
    learning_filename = "learning.json"

    # Training recipe the agent expects. The loop takes `TICK` and `CRASH_PENALTY` from
    # here: the Q value depends on how many ticks are rewarded before a crash, so changing
    # the cadence without changing the penalty throws the learning out of alignment.
    tick = 0.10
    crash_penalty = -20.0

    def reset(self) -> None:
        """Called at the start of every episode; by default there is nothing to clear."""

    def learn(self, reward: float, new_state: GameState | None, done: bool = False) -> None:
        """Receives the previous step's transition: reward, new state and episode end.

        This is where a learning agent updates its policy; by default it does nothing, so
        agents without learning do not need to implement it.
        """

    def save_learning(self, path: str | Path) -> None:
        """Save what was learned to `path`; by default there is nothing to save.

        The format is up to each agent, but `load_learning` should accept whatever this
        method writes.
        """

    def load_learning(self, path: str | Path) -> bool:
        """Load what was learned from `path`; by default there is nothing to load.

        Returns `True` if the agent loaded something, so the caller can tell a learning
        agent apart from one that ignores the path.
        """
        return False

    def stats(self) -> dict[str, float]:
        """The agent's own metrics for the per-episode log (e.g. `epsilon` or network size).

        The loop appends them as extra CSV columns, so every method shows its progress
        without the logger knowing anything about the agent. By default it adds none.
        """
        return {}

    @abstractmethod
    def act(self, state: GameState | None) -> str:
        """Return the action to run on this tick: `jump`, `duck` or `none`."""
