"""Interfaz de estado del juego del dinosaurio de Chrome.

Concentra el script de sondeo (`dino_state.js`), las dataclasses que describen el
estado (`GameState`, `Dino`, `Obstacle`) y sus acciones: esperar a que el juego cargue
(`wait_ready`), leer el estado (`read_state`), mostrarlo como HUD sobre el canvas
(`show_overlay`) y formatearlo para consola (`format_state`).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from selenium.webdriver.support.ui import WebDriverWait

_STATE_JS = Path(__file__).resolve().with_name("dino_state.js").read_text(encoding="utf-8")


@dataclass(frozen=True)
class Obstacle:
    """Obstáculo del horizonte; `distance` es su separación horizontal al dino
    (negativa si ya lo pasó) y `variable_y` marca los que vuelan a varias alturas."""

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
    """Foto del juego en un tick."""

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
