"""Game state interface for the Chrome dinosaur.

It bundles the probe script (`dino_state.js`), the dataclasses that describe the state
(`GameState`, `Dino`, `Obstacle`) and the actions around them: wait for the game to load
(`wait_ready`), read the state (`read_state`), draw it as a HUD over the canvas
(`show_overlay`) and format it for the console (`format_state`).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from selenium.webdriver.support.ui import WebDriverWait

_STATE_JS = Path(__file__).resolve().with_name("dino_state.js").read_text(encoding="utf-8")


@dataclass(frozen=True)
class Obstacle:
    """Obstacle on the horizon; `distance` is its horizontal gap to the dino
    (negative once it has gone past) and `variable_y` marks the ones that fly at
    several heights."""

    type: str
    x: int
    distance: int
    y: int | None
    width: int
    height: int | None
    variable_y: bool


@dataclass(frozen=True)
class Dino:
    x: int
    y: int
    jumping: bool
    ducking: bool


@dataclass(frozen=True)
class GameState:
    """Snapshot of the game at one tick."""

    playing: bool
    crashed: bool
    paused: bool
    activated: bool
    score: int | None
    distance: int
    speed: float
    best: int | None
    dino: Dino
    obstacles: list[Obstacle]
    next: Obstacle | None
    ink: int


def _obstacle(raw: dict, dino_x: int) -> Obstacle:
    return Obstacle(
        type=raw["type"],
        x=raw["x"],
        distance=raw["x"] - dino_x,
        y=raw["y"],
        width=raw["width"],
        height=raw["height"],
        variable_y=raw["variableY"],
    )


def wait_ready(driver) -> None:
    WebDriverWait(driver, 10).until(lambda d: d.execute_script(_STATE_JS, "ready"))


def read_state(driver) -> GameState | None:
    raw = driver.execute_script(_STATE_JS, "state")
    if not raw:
        return None
    dino = raw["dino"]
    dino_x = dino["x"]
    return GameState(
        playing=raw["playing"],
        crashed=raw["crashed"],
        paused=raw["paused"],
        activated=raw["activated"],
        score=raw["score"],
        distance=raw["distance"],
        speed=raw["speed"],
        best=raw["best"],
        dino=Dino(x=dino["x"], y=dino["y"], jumping=dino["jumping"], ducking=dino["ducking"]),
        obstacles=[_obstacle(o, dino_x) for o in raw["obstacles"]],
        next=_obstacle(raw["next"], dino_x) if raw["next"] else None,
        ink=raw["ink"],
    )


def show_overlay(driver) -> None:
    driver.execute_script(_STATE_JS, "overlay")


def format_state(st: GameState | None) -> str:
    if not st:
        return "sin estado del juego"
    if st.crashed:
        status = "CRASH"
    elif st.paused:
        status = "PAUSA"
    elif not st.playing:
        status = "IDLE"
    else:
        status = "RUN" if st.activated else "INIT"
    dino = st.dino
    extra = " saltando" if dino.jumping else ""
    extra += " agachado" if dino.ducking else ""
    threat = ""
    if st.next:
        alt = f" y={st.next.y}" if st.next.variable_y and st.next.y is not None else ""
        threat = f"  <- {st.next.type}{alt} a {st.next.distance}px"
    return (
        f"{status:<5} score={st.score!s:>5}  dist={st.distance:>5}  v={st.speed:>5}  "
        f"obs={len(st.obstacles)}  dino=({dino.x},{dino.y}){extra}  "
        f"ink={st.ink:>5}{threat}"
    )
