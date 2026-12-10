"""Q-learning agent: in-memory Q table and ε-greedy action selection.

Each table row is a `(obstacle, distance, speed, airborne)` combination — the last field
says whether the dino is on the ground (`ground`) or jumping (`air`) — and stores the Q
value of the three actions. `learn` applies the Q-learning update
(`Q += alpha * (r + gamma * max Q(s') - Q)`, no bootstrap when the episode ended) and `act`
picks the best action unless it explores with probability `epsilon`.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import TYPE_CHECKING

from .base import DUCK, JUMP, NONE, Agent

if TYPE_CHECKING:
    from dino_state import GameState, Obstacle

# Q table columns, in order: this is how ties are resolved in `act`.
ACTIONS = (NONE, JUMP, DUCK)

CACTUS = "cactus"
BIRD_UP = "bird_up"
BIRD_DOWN = "bird_down"
OBSTACLES = (CACTUS, BIRD_UP, BIRD_DOWN)

NEAR = "near"
FAR = "far"
DISTANCES = (NEAR, FAR)

LOW = "low"
HIGH = "high"
SPEEDS = (LOW, HIGH)

GROUND = "ground"
AIR = "air"
AIRBORNE = (GROUND, AIR)

LEARNING_VERSION = 1  # version of the Q table JSON

# Discretization thresholds for the continuous game state.
NEAR_DISTANCE = 150.0  # px: at this distance or less the obstacle is `near`
HIGH_SPEED = 8.0  # the game starts at ~6 and reaches ~13, so 8 splits the range in two
BIRD_DOWN_Y = 90  # pterodactyl y: the larger, the lower it flies (`100`, `75` or `50`)


def obstacle_kind(obstacle: Obstacle) -> str:
    """Classify the obstacle as `cactus`, `bird_up` or `bird_down`.

    The pterodactyl is the only one with `variableY` (it flies at several heights); if the
    type carries the name it is also recognized that way. A bird with unknown height is
    taken as low.
    """
    name = obstacle.type.lower()
    if not (obstacle.variable_y or "ptero" in name or "bird" in name):
        return CACTUS
    if obstacle.y is None or obstacle.y >= BIRD_DOWN_Y:
        return BIRD_DOWN
    return BIRD_UP


def distance_band(distance: float) -> str:
    return NEAR if distance <= NEAR_DISTANCE else FAR


def speed_band(speed: float) -> str:
    return HIGH if speed >= HIGH_SPEED else LOW


def airborne_band(jumping: bool) -> str:
    return AIR if jumping else GROUND


class QAgent(Agent):
    """Tabular agent: learns the Q value of each action for the discretized state.

    `alpha` is the learning rate, `gamma` the discount and `epsilon` the probability of
    exploring (a random action) instead of exploiting the table; every `reset()` multiplies
    `epsilon` by `epsilon_decay` down to `epsilon_min`. Without that decay, constant
    exploration makes it impossible to survive hundreds of ticks in a row, which is what it
    takes to reach `high` speed and see pterodactyls. With `seed` exploration is
    reproducible. The table starts at zero, so the first ticks are almost pure chance.

    Subclasses change the table by overriding `obstacle_kinds`, `distance_kinds` and
    `speed_kinds` (which rows exist) and `obstacle_kind`/`distance_band` (how a state is
    classified); everything else is inherited.
    """

    obstacle_kinds = OBSTACLES
    distance_kinds = DISTANCES
    speed_kinds = SPEEDS
    learning_version = LEARNING_VERSION
    learning_filename = "q_table.json"
    tick = 0.10  # cadence this table was trained with
    crash_penalty = -10.0

    def __init__(
        self,
        alpha: float = 0.1,
        gamma: float = 0.9,
        epsilon: float = 0.1,
        epsilon_min: float = 0.01,
        epsilon_decay: float = 0.95,
        seed: int | None = None,
    ) -> None:
        if not 0 < alpha <= 1:
            raise ValueError("alpha debe estar en (0, 1]")
        if not 0 <= gamma <= 1:
            raise ValueError("gamma debe estar entre 0 y 1")
        if not 0 <= epsilon <= 1:
            raise ValueError("epsilon debe estar entre 0 y 1")
        if epsilon > 0 and epsilon_min > epsilon:
            raise ValueError("epsilon_min no puede superar a epsilon")
        if not 0 < epsilon_decay <= 1:
            raise ValueError("epsilon_decay debe estar en (0, 1]")
        self.alpha = alpha
        self.gamma = gamma
        self.epsilon = epsilon
        self.epsilon_min = epsilon_min
        self.epsilon_decay = epsilon_decay
        self.q: dict[tuple[str, str, str, str], dict[str, float]] = {
            (obstacle, distance, speed, altitude): {NONE: 0.0, JUMP: 0.0, DUCK: 0.0}
            for obstacle in self.obstacle_kinds
            for distance in self.distance_kinds
            for speed in self.speed_kinds
            for altitude in AIRBORNE
        }
        self._rng = random.Random(seed)
        self._last: tuple[tuple[str, str, str, str], str] | None = None

    def reset(self) -> None:
        self._last = None  # the first `learn` of each episode has no previous step
        if self.epsilon > 0:  # with epsilon=0 (pure policy) it never explores
            self.epsilon = max(self.epsilon_min, self.epsilon * self.epsilon_decay)

    def learn(self, reward: float, new_state: GameState | None, done: bool = False) -> None:
        if self._last is None:
            return
        key, action = self._last
        self._last = None
        next_key = None if done else self._state_key(new_state)
        target = reward if next_key is None else reward + self.gamma * max(self.q[next_key].values())
        row = self.q[key]
        row[action] += self.alpha * (target - row[action])

    def act(self, state: GameState | None) -> str:
        key = self._state_key(state)
        if key is None:
            return NONE
        row = self.q[key]
        actions = self.allowed_actions(key)
        if self._rng.random() < self.epsilon:
            action = self._rng.choice(actions)
        else:
            action = max(actions, key=row.__getitem__)
        self._last = (key, action)
        return action

    def allowed_actions(self, key: tuple[str, str, str, str]) -> tuple[str, ...]:
        """Actions that have an effect on this row; subclasses mask the useless ones.

        Restricting here (and not in `learn`) keeps a no-op action from being explored or
        exploited, since otherwise it wins rows on noise: in a state where the three
        actions lead to the same place, every Q converges to the same value and the argmax
        is a coin flip.
        """
        return ACTIONS

    def obstacle_kind(self, obstacle: Obstacle) -> str:
        """Obstacle type for the row; subclasses override it to be more specific."""
        return obstacle_kind(obstacle)

    def distance_band(self, distance: float) -> str:
        """Distance band; subclasses may add intermediate bands."""
        return distance_band(distance)

    def _state_key(self, state: GameState | None) -> tuple[str, str, str, str] | None:
        """Table row for this tick, or `None` when there is no obstacle ahead."""
        if state is None or state.crashed or not state.playing:
            return None
        obstacle = state.next
        if obstacle is None or obstacle.distance <= 0:
            return None
        return (
            self.obstacle_kind(obstacle),
            self.distance_band(obstacle.distance),
            speed_band(state.speed),
            airborne_band(state.dino.jumping),
        )

    def stats(self) -> dict[str, float]:
        """Table progress: hyperparameters, exploration and how much has been learned."""
        return {
            "alpha": self.alpha,
            "gamma": self.gamma,
            "epsilon": self.epsilon,
            "filas_aprendidas": float(sum(1 for row in self.q.values() if any(row.values()))),
            "q_max": max(max(row.values()) for row in self.q.values()),
        }

    def save_learning(self, path: str | Path) -> None:
        """Write the Q table as JSON, with each row flattened as `obstacle|distance|speed|air`."""
        data = {
            "version": self.learning_version,
            "q": {"|".join(key): row for key, row in self.q.items()},
        }
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    def load_learning(self, path: str | Path) -> bool:
        """Replace the Q table with the one in the JSON, requiring the exact same format.

        Hyperparameters (`alpha`, `gamma`, `epsilon`) are not read from the file: they stay
        as given to the constructor. A file from another version, or with different rows,
        fails with `ValueError` instead of being half applied.
        """
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if data.get("version") != self.learning_version:
            raise ValueError(f"tabla Q de versión desconocida: {data.get('version')!r}")
        q = {tuple(key.split("|")): row for key, row in data["q"].items()}
        missing = sorted(set(self.q) - set(q))
        extra = sorted(set(q) - set(self.q))
        if missing or extra:
            raise ValueError(f"tabla Q incompatible: faltan {missing}, sobran {extra}")
        values = {}
        for key, row in q.items():
            if set(row) != set(ACTIONS):
                raise ValueError(f"acciones incompletas en {key}: {sorted(row)}")
            values[key] = {action: float(value) for action, value in row.items()}
        for key, row in values.items():  # only now is the table touched: all or nothing
            self.q[key].update(row)
        self._last = None
        return True
