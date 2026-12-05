"""Sonda mínima del juego del dinosaurio: abre chrome://dino/, arranca la partida
y reporta el estado leyendo el singleton `Runner` y los píxeles del canvas.

    python dino.py            # 20 s de muestreo cada 0.25 s
    python dino.py -t 60 -i .1
"""

from __future__ import annotations

import argparse
import time

from selenium import webdriver
from selenium.common.exceptions import WebDriverException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait

DINO_URL = "chrome://dino/"

# Chrome expone el juego como `Runner` (clase con singleton). El estado interno es
# la fuente principal; la franja del canvas delante del dino sirve de verificación.
STATE_JS = r"""
// `Runner` es un binding léxico de nivel superior: existe, pero no vive en `window`.
const R = typeof Runner !== 'undefined' ? Runner : null;
const r = R && (R.getInstance ? R.getInstance() : R.instance_);
if (!r) return null;

const canvas = r.canvas;
const scale = r.dimensions.width ? canvas.width / r.dimensions.width : 1;
const obstacles = (r.horizon.obstacles || []).map(function (o) {
  return {
    type: (o.typeConfig && o.typeConfig.type) || 'obstacle',
    x: Math.round(o.xPos),
    width: Math.round(o.width)
  };
});
const next = obstacles.length
  ? obstacles.reduce(function (a, b) { return b.x < a.x ? b : a; })
  : null;

// Tinta (píxeles oscuros) en la franja de 60-180 px delante del dino: allí solo
// puede haber un obstáculo (las nubes y el suelo quedan fuera de la franja).
const band = {
  x: Math.round((r.tRex.xPos + 60) * scale),
  y: Math.round(60 * scale),
  w: Math.round(120 * scale),
  h: Math.round(65 * scale)
};
let ink = -1;
try {
  const img = canvas.getContext('2d').getImageData(band.x, band.y, band.w, band.h).data;
  ink = 0;
  for (let i = 0; i < img.length; i += 4) {
    if (img[i + 3] > 0 && img[i] < 120) ink++;
  }
} catch (e) {
  ink = -1;
}

return {
  playing: r.playing,
  crashed: r.crashed,
  paused: r.paused,
  activated: r.activated,
  score: r.distanceMeter && r.distanceMeter.getActualDistance
    ? r.distanceMeter.getActualDistance(r.distanceRan)
    : null,
  distance: Math.round(r.distanceRan),
  speed: Math.round(r.currentSpeed * 100) / 100,
  best: r.distanceMeter && r.distanceMeter.getActualDistance
    ? r.distanceMeter.getActualDistance(r.highestScore || 0)
    : null,
  dino: {
    x: Math.round(r.tRex.xPos),
    y: Math.round(r.tRex.yPos),
    jumping: r.tRex.jumping,
    ducking: r.tRex.ducking
  },
  obstacles: obstacles,
  next: next,
  ink: ink
};
"""


def press(driver, key: str = " ") -> None:
    ActionChains(driver).key_down(key).key_up(key).perform()


def read_state(driver) -> dict | None:
    return driver.execute_script(STATE_JS)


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
        threat = f"  <- {st['next']['type']} a {distance}px"
    return (
        f"{status:<5} score={st['score']!s:>5}  dist={st['distance']:>5}  v={st['speed']:>5}  "
        f"obs={len(st['obstacles'])}  dino=({dino['x']},{dino['y']}){extra}  "
        f"ink={st['ink']:>5}{threat}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Reporta el estado del juego del dino de Chrome.")
    parser.add_argument(
        "-t", "--seconds", type=float, default=0,
        help="duración del muestreo en segundos; 0 (default) = indefinido",
    )
    parser.add_argument("-i", "--interval", type=float, default=0.25, help="segundos entre muestras")
    parser.add_argument(
        "--keep-open", action="store_true",
        help="deja la ventana de Chrome abierta al terminar (Ctrl+C corta el muestreo)",
    )
    args = parser.parse_args()

    opts = Options()
    opts.add_argument("--window-size=980,620")
    if args.keep_open:
        opts.add_experimental_option("detach", True)
    driver = webdriver.Chrome(options=opts)
    try:
        try:
            driver.get(DINO_URL)
        except WebDriverException:
            pass  # la página del dino se sirve como página de error offline, pero carga
        WebDriverWait(driver, 10).until(
            lambda d: d.execute_script(
                "return typeof Runner !== 'undefined'"
                " && !!document.querySelector('canvas.runner-canvas')"
            )
        )
        print(f"# chrome {driver.capabilities['browserVersion']} · {DINO_URL}")

        press(driver)  # inicia la partida
        start = time.time()
        try:
            while args.seconds <= 0 or time.time() - start < args.seconds:
                st = read_state(driver)
                print(f"[{time.time() - start:5.2f}s] {format_state(st)}", flush=True)
                if st and not st["playing"]:
                    press(driver)  # reanuda tras pausa o reinicia tras choque
                time.sleep(args.interval)
        except KeyboardInterrupt:
            pass

        st = read_state(driver) or {}
        print(f"# fin: score={st.get('score')} dist={st.get('distance')} récord={st.get('best')}")
    finally:
        if args.keep_open:
            # `detach` + stop(): muere chromedriver pero la ventana (y el juego) siguen vivos.
            driver.service.stop()
        else:
            driver.quit()


if __name__ == "__main__":
    main()
