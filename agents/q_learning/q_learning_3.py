from __future__ import annotations

import json
import random
from pathlib import Path
from typing import TYPE_CHECKING

from ..base import DUCK, JUMP, NONE, Agent
from . import config

if TYPE_CHECKING:
    from dino_state import GameState, Obstacle

# Q table columns, in order: this is how ties are resolved in `act`.
ACTIONS = (NONE, JUMP, DUCK)

CACTUS_SMALL = "cactus_small"
CACTUS_LARGE = "cactus_large"
CACTUS_GROUP = "cactus_group"

BIRD_HIGH = "bird_high"
BIRD_MID = "bird_mid"
BIRD_LOW = "bird_low"

OBSTACLES = (CACTUS_SMALL, CACTUS_LARGE, CACTUS_GROUP, BIRD_HIGH, BIRD_MID, BIRD_LOW)

CLOSE = "close"
NEAR = "near"
DISTANCES = (CLOSE, NEAR)

LOW = "low"
M1 = "m1"
M2 = "m2"
FAST = "fast"
SPEEDS = (LOW, M1, M2, FAST)

GROUND = "ground"
AIR = "air"
AIRBORNE = (GROUND, AIR)

LEARNING_VERSION = 7  # 7: two distance bands and four speed bands

# Discretization thresholds: they are part of the resolution each agent declares.
CLOSE_DISTANCE = 70.0  # px: only ducking a bird is still possible here at top speed
NEAR_DISTANCE = 150.0  # px: beyond this there is no state
LOW_SPEED = 8.0  # px/frame: pterodactyls start around 8.5
M1_SPEED = 9.25
M2_SPEED = 10.5
CACTUS_GROUP_WIDTH = 30.0  # a single cactus is 17-25 px wide; a cluster is 34-75

# Pterodactyl flight heights and their category: 100 flies low, 50 high.
BIRD_LEVELS = ((100, BIRD_LOW), (75, BIRD_MID), (50, BIRD_HIGH))


def bird_kind(y: int | None) -> str:
    # Flight height closest to `y`; with no height the lowest one is assumed.
    if y is None:
        return BIRD_LOW
    return min(BIRD_LEVELS, key=lambda level: abs(y - level[0]))[1]


def cactus_kind(obstacle: Obstacle) -> str:
    # `cactus_group` if the width is that of a cluster; otherwise by the game `type`.
    if obstacle.width > CACTUS_GROUP_WIDTH:
        return CACTUS_GROUP
    return CACTUS_LARGE if "large" in obstacle.type.lower() else CACTUS_SMALL


def obstacle_kind(obstacle: Obstacle) -> str:
    # Classify the obstacle as one of the six kinds of the table.
    name = obstacle.type.lower()
    if obstacle.variable_y or "ptero" in name or "bird" in name:
        return bird_kind(obstacle.y)
    return cactus_kind(obstacle)


def speed_band(speed: float) -> str:
    if speed >= M2_SPEED:
        return FAST
    if speed >= M1_SPEED:
        return M2
    return M1 if speed >= LOW_SPEED else LOW


def distance_band(distance: float) -> str:
    return CLOSE if distance <= CLOSE_DISTANCE else NEAR


def airborne_band(jumping: bool) -> str:
    return AIR if jumping else GROUND


class QAgentV3(Agent):
    # `epsilon` is the probability of exploring (a random action) instead of exploiting the
    # table; every `reset()` multiplies it by `epsilon_decay` down to `epsilon_min`.

    name = "Q3"  # default display name; the constructor can override it
    tick = config.TICK
    alive_reward = config.ALIVE_REWARD
    crash_penalty = config.CRASH_PENALTY
    learning_version = LEARNING_VERSION
    learning_filename = "q_table_v3.json"

    def __init__(
        self,
        alpha: float = config.ALPHA,
        gamma: float = config.GAMMA,
        epsilon: float = config.EPSILON,
        epsilon_min: float = config.EPSILON_MIN,
        epsilon_decay: float = config.EPSILON_DECAY,
        seed: int | None = None,
        name: str | None = None,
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
            for obstacle in OBSTACLES
            for distance in DISTANCES
            for speed in SPEEDS
            for altitude in AIRBORNE
        }
        self._rng = random.Random(seed)
        self._last: tuple[tuple[str, str, str, str], str] | None = None
        super().__init__(name)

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
        # In the air only `none`: ducking cancels the jump and jumping does nothing.
        if key[3] != GROUND:
            return (NONE,)
        return ACTIONS

    def _state_key(self, state: GameState | None) -> tuple[str, str, str, str] | None:
        # Table row for this tick, or `None` when there is no obstacle nearby.
        if state is None or state.crashed or not state.playing:
            return None
        obstacle = state.next
        if obstacle is None or obstacle.distance <= 0 or obstacle.distance > NEAR_DISTANCE:
            return None
        return (
            obstacle_kind(obstacle),
            distance_band(obstacle.distance),
            speed_band(state.speed),
            airborne_band(state.dino.jumping),
        )

    def stats(self) -> dict[str, float]:
        # Table progress: hyperparameters, exploration and how much has been learned.
        return {
            "alpha": self.alpha,
            "gamma": self.gamma,
            "epsilon": self.epsilon,
            "filas_aprendidas": float(sum(1 for row in self.q.values() if any(row.values()))),
            "q_max": max(max(row.values()) for row in self.q.values()),
        }

    def save_learning(self, path: str | Path) -> None:
        # Write the Q table as JSON, with each row flattened as `obstacle|distance|speed|air`.
        data = {
            "version": self.learning_version,
            "q": {"|".join(key): row for key, row in self.q.items()},
        }
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    def load_learning(self, path: str | Path) -> bool:
        # Hyperparameters (alpha, gamma, epsilon) are not read from the file: they stay as given
        # to the constructor. A file from another version, or with different rows, fails with
        # `ValueError` instead of being half applied.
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
