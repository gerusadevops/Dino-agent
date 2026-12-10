"""Q-learning v3: the v1 table plus the fixes that cost no performance.

Comparing their runs, the earlier versions left one clear conclusion: the more dimensions in
the state, the worse the performance, because there are fewer samples per row and Q turns
into noise. v1 (a single cactus kind, 24 rows) reached `score=1474` and speed 12.4; v2 (three
cactus kinds) reached 1265 and then 400; the previous v3 (three cacti + frame bands) stalled
around 350 and never went past speed 8.

So this version goes back to the v1 abstraction —cactus, `bird_up`, `bird_down` ×
`near`/`far` (150 px) × `low`/`high` × `ground`/`air`— and keeps only three safe fixes, none
of which adds rows:

- **Actions masked in the air**: the bug that sank the previous v3. Ducking in the air
  **cancels the jump** (the game applies `SPEED_DROP_COEFFICIENT` and the dino drops like a
  stone), and jumping in the air does nothing. That version's table ended up choosing `duck`
  on `cactus_1 close air`, so the agent cut its own jumps short and 95 % of the crashes
  happened with the last action on `none`/`duck`. Here, only `none` is allowed in the air.
- **Actions masked in `far`**: jumping while the obstacle is far does not change the state,
  so all three actions tie and the argmax is decided by noise; jumping there throws the jump
  phase off. In `far` the agent just waits.
- **No dead rows**: pterodactyls only show up at high speed, so the 8 rows `bird_* | low`
  are dropped and **16 rows remain, all reachable**.

The recipe also goes back to the v1 one (`tick=0.10`, `crash_penalty=-10`, `gamma=0.9`),
the only configuration that got past speed 12. `dino.py` takes it from here, so nothing else
needs touching.

What was tried and did not work (distance bands in frames, cactus by width) and why is
documented in [`docs/q_learning_v2_diagnostico.md`](../docs/q_learning_v2_diagnostico.md):
with episodes this size, every new row is paid for with fewer samples.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .base import NONE
from .q_learning import (
    ACTIONS,
    DISTANCES,
    GROUND,
    LOW,
    OBSTACLES,
    SPEEDS,
    QAgent,
)

if TYPE_CHECKING:
    from dino_state import GameState

BIRD_UP = "bird_up"
BIRD_DOWN = "bird_down"
BIRDS = (BIRD_UP, BIRD_DOWN)

RECOMMENDED_TICK = 0.10
RECOMMENDED_CRASH_PENALTY = -10.0


class QAgentV3(QAgent):
    """The v1 table with the no-op actions masked out."""

    obstacle_kinds = OBSTACLES
    distance_kinds = DISTANCES
    speed_kinds = SPEEDS
    learning_version = 6  # semantics changed: never mix it with older tables
    learning_filename = "q_table_v3.json"
    tick = RECOMMENDED_TICK
    crash_penalty = RECOMMENDED_CRASH_PENALTY

    def __init__(
        self,
        alpha: float = 0.1,
        gamma: float = 0.9,
        epsilon: float = 0.1,
        epsilon_min: float = 0.01,
        epsilon_decay: float = 0.95,
        seed: int | None = None,
    ) -> None:
        super().__init__(
            alpha=alpha,
            gamma=gamma,
            epsilon=epsilon,
            epsilon_min=epsilon_min,
            epsilon_decay=epsilon_decay,
            seed=seed,
        )
        # Birds only show up at high speed: their `low` rows are never visited.
        self.q = {
            key: row
            for key, row in self.q.items()
            if not (key[0] in BIRDS and key[2] == LOW)
        }

    def allowed_actions(self, key: tuple[str, str, str, str]) -> tuple[str, ...]:
        """Leave only the actions that do something on this row.

        - In the air only `none`: ducking **cancels the jump** (the game applies
          `SPEED_DROP_COEFFICIENT` and the dino drops like a stone) and jumping does nothing.
        - In `far` only `none`: jumping does not change the state, so all three actions tie
          and the argmax is decided by noise, throwing the jump phase off.
        """
        if key[3] != GROUND:
            return (NONE,)
        if key[1] == "far":
            return (NONE,)
        return ACTIONS

    def _state_key(self, state: GameState | None) -> tuple[str, str, str, str] | None:
        key = super()._state_key(state)
        if key is not None and key not in self.q:
            # Bird at low speed: that row does not exist; if the game ever showed one, reuse
            # the `high` row values instead of failing.
            key = (key[0], key[1], "high", key[3])
        return key
