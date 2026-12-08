"""Interfaz de estado del juego del dinosaurio de Chrome.

Concentra el script de sondeo (`dino_state.js`) y todas sus acciones: esperar a que
el juego cargue (`wait_ready`), leer el estado (`read_state`), mostrarlo como HUD
sobre el canvas (`show_overlay`) y formatearlo para consola (`format_state`).
"""

from __future__ import annotations

from pathlib import Path

from selenium.webdriver.support.ui import WebDriverWait

_STATE_JS = Path(__file__).resolve().with_name("dino_state.js").read_text(encoding="utf-8")


def wait_ready(driver) -> None:
    WebDriverWait(driver, 10).until(lambda d: d.execute_script(_STATE_JS, "ready"))


def read_state(driver) -> dict | None:
    return driver.execute_script(_STATE_JS, "state")


def show_overlay(driver) -> None:
    driver.execute_script(_STATE_JS, "overlay")


def format_state(st: dict | None) -> str:
    if not st:
        return "sin estado del juego"
    if st["crashed"]:
        status = "CRASH"
    elif st["paused"]:
        status = "PAUSA"
    elif not st["playing"]:
        status = "IDLE"
    else:
        status = "RUN" if st["activated"] else "INIT"
    dino = st["dino"]
    extra = " saltando" if dino["jumping"] else ""
    extra += " agachado" if dino["ducking"] else ""
    threat = ""
    if st["next"]:
        distance = st["next"]["x"] - dino["x"]
        alt = ""
        if st["next"].get("variableY") and st["next"].get("y") is not None:
            alt = f" y={st['next']['y']}"
        threat = f"  <- {st['next']['type']}{alt} a {distance}px"
    return (
        f"{status:<5} score={st['score']!s:>5}  dist={st['distance']:>5}  v={st['speed']:>5}  "
        f"obs={len(st['obstacles'])}  dino=({dino['x']},{dino['y']}){extra}  "
        f"ink={st['ink']:>5}{threat}"
    )
