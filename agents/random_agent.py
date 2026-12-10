"""Test agent: acts at random on every tick."""

from __future__ import annotations

import random
from typing import TYPE_CHECKING

from .base import DUCK, JUMP, NONE, Agent

if TYPE_CHECKING:
    from dino_state import GameState


class RandomAgent(Agent):
    """On every tick it jumps, ducks or does nothing at random.

    `p_jump` and `p_duck` are the per-tick probabilities; the rest is `none`. With `seed`
    the sequence is reproducible, which helps when debugging.
    """

    def __init__(self, p_jump: float = 0.15, p_duck: float = 0.2, seed: int | None = None) -> None:
        if not 0 <= p_jump <= 1 or not 0 <= p_duck <= 1:
            raise ValueError("las probabilidades deben estar entre 0 y 1")
        if p_jump + p_duck > 1:
            raise ValueError("p_jump + p_duck no puede superar 1")
        self.p_jump = p_jump
        self.p_duck = p_duck
        self._rng = random.Random(seed)

    def act(self, state: GameState | None) -> str:
        if state and state.crashed:
            return NONE
        draw = self._rng.random()
        if draw < self.p_jump:
            return JUMP
        if draw < self.p_jump + self.p_duck:
            return DUCK
        return NONE
