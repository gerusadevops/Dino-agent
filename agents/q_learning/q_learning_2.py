"""Q-learning v2: the same table as `q_learning.py`, with better separated obstacles.

Only the obstacle classification changes, not the algorithm (which is inherited from
`QAgent`):

- **Cactus**: from a single `cactus` to three kinds. `cactus_small` / `cactus_large` come
  from the `type` the game reports, and `cactus_group` detects clusters by the drawn width
  (a single cactus is 17-25 px; a cluster of 2-3 is 34-75 px). It matters because a cluster
  forces you to jump earlier and higher.
- **Pterodactyl**: from two heights to the three the game has, `bird_high` (y=50),
  `bird_mid` (y=75) and `bird_low` (y=100). In v1, `75` and `50` shared a row and the table
  could not be right for both.

That is 6 obstacle kinds × 2 distances × 2 speeds × 2 airborne = 48 rows, saved to
`learning/q_table_v2.json` so the v1 table is not overwritten.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .q_learning import QAgent

if TYPE_CHECKING:
    from dino_state import Obstacle

CACTUS_SMALL = "cactus_small"
CACTUS_LARGE = "cactus_large"
CACTUS_GROUP = "cactus_group"

BIRD_HIGH = "bird_high"
BIRD_MID = "bird_mid"
BIRD_LOW = "bird_low"

OBSTACLES = (CACTUS_SMALL, CACTUS_LARGE, CACTUS_GROUP, BIRD_HIGH, BIRD_MID, BIRD_LOW)

# px: a single cactus is 17 (`cactusSmall`) or 25 (`cactusLarge`); the narrowest cluster is
# two small ones, 34. The cut at 30 separates "single" from "cluster" regardless of type.
CACTUS_GROUP_WIDTH = 30.0

# Pterodactyl flight heights and their category: 100 flies low, 50 high.
BIRD_LEVELS = ((100, BIRD_LOW), (75, BIRD_MID), (50, BIRD_HIGH))


def bird_kind(y: int | None) -> str:
    """Flight height closest to `y`; with no height the lowest one is assumed."""
    if y is None:
        return BIRD_LOW
    return min(BIRD_LEVELS, key=lambda level: abs(y - level[0]))[1]


def cactus_kind(obstacle: Obstacle) -> str:
    """`cactus_group` if the width is that of a cluster; otherwise by the game `type`."""
    if obstacle.width > CACTUS_GROUP_WIDTH:
        return CACTUS_GROUP
    return CACTUS_LARGE if "large" in obstacle.type.lower() else CACTUS_SMALL


def obstacle_kind(obstacle: Obstacle) -> str:
    """Classify the obstacle as one of the six kinds of the v2 table."""
    name = obstacle.type.lower()
    if obstacle.variable_y or "ptero" in name or "bird" in name:
        return bird_kind(obstacle.y)
    return cactus_kind(obstacle)


class QAgentV2(QAgent):
    """`QAgent` with finer cactus and pterodactyl kinds; keeps its own table."""

    obstacle_kinds = OBSTACLES
    learning_version = 2
    learning_filename = "q_table_v2.json"
    tick = 0.05  # cadence of its last runs
    crash_penalty = -20.0

    def obstacle_kind(self, obstacle: Obstacle) -> str:
        return obstacle_kind(obstacle)
