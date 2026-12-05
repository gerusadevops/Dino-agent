"""Sonda mínima del juego del dinosaurio: abre chrome://dino/, arranca la partida,
reporta el estado en consola y muestra un HUD de depuración sobre el juego.

    python dino.py       # actualiza cada 250 ms
    python dino.py 100   # actualiza cada 100 ms
"""

from __future__ import annotations

import argparse
import time

from selenium import webdriver
from selenium.common.exceptions import WebDriverException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.action_chains import ActionChains

from dino_state import format_state, read_state, show_overlay, wait_ready

DINO_URL = "chrome://dino/"


def press(driver, key: str = " ") -> None:
    ActionChains(driver).key_down(key).key_up(key).perform()


def main() -> None:
    parser = argparse.ArgumentParser(description="Reporta el estado del juego del dino de Chrome.")
    parser.add_argument(
        "interval_ms", type=float, nargs="?", default=250,
        help="tasa de actualización del estado en milisegundos (default: 250)",
    )
    args = parser.parse_args()
    if args.interval_ms <= 0:
        parser.error("la tasa de actualización debe ser mayor que 0 ms")
    interval = args.interval_ms / 1000

    opts = Options()
    opts.add_argument("--window-size=980,620")
    driver = webdriver.Chrome(options=opts)
    try:
        try:
            driver.get(DINO_URL)
        except WebDriverException:
            pass  # la página del dino se sirve como página de error offline, pero carga
        wait_ready(driver)
        show_overlay(driver)
        print(f"# chrome {driver.capabilities['browserVersion']} · {DINO_URL}")

        press(driver)  # inicia la partida
        start = time.time()
        try:
            while True:
                st = read_state(driver)
                print(f"[{time.time() - start:5.2f}s] {format_state(st)}", flush=True)
                if st and not st["playing"]:
                    press(driver)  # reanuda tras pausa o reinicia tras choque
                time.sleep(interval)
        except KeyboardInterrupt:
            pass

        st = read_state(driver) or {}
        print(f"# fin: score={st.get('score')} dist={st.get('distance')} récord={st.get('best')}")
    finally:
        driver.quit()


if __name__ == "__main__":
    main()
