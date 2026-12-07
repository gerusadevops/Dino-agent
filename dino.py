from __future__ import annotations

import time

from selenium import webdriver
from selenium.common.exceptions import WebDriverException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.action_chains import ActionChains

from agents import AGENTS, ACTIONS, DUCK, JUMP
from dino_state import format_state, read_state, show_overlay, wait_ready

DINO_URL = "chrome://dino/"

# Configuración del experimento: estas constantes sustituyen a la línea de comandos.
AGENT = "random"  # agente que controla el juego: "random" o "idle"
TICK = 0.25  # segundos entre lecturas del estado
SEED = None  # semilla del agente "random"; None = distinta en cada ejecución
EPISODES = 0  # partidas a jugar antes de salir; 0 = sin límite

# Recompensa de cada tick: +1 por seguir vivo, penalización al chocar.
ALIVE_REWARD = 1.0
CRASH_PENALTY = -1.0

# La flecha abajo debe quedarse pulsada entre ticks, pero `ActionChains` suelta las teclas
# al terminar cada `perform()`; para mantenerla se envía por CDP.
_ARROW_DOWN = {
    "windowsVirtualKeyCode": 40,
    "nativeVirtualKeyCode": 40,
    "code": "ArrowDown",
    "key": "ArrowDown",
}


def press(driver, key: str) -> None:
    """Pulsa y suelta una tecla (un toque)."""
    ActionChains(driver).key_down(key).key_up(key).perform()


def duck(driver, held: bool) -> None:
    """Mantiene pulsada (`held=True`) o suelta la flecha abajo."""
    event = dict(_ARROW_DOWN, type="rawKeyDown" if held else "keyUp")
    driver.execute_cdp_cmd("Input.dispatchKeyEvent", event)


def main() -> None:
    interval = TICK
    agent = AGENTS[AGENT](seed=SEED) if AGENT == "random" else AGENTS[AGENT]()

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
        print(
            f"# chrome {driver.capabilities['browserVersion']} · {DINO_URL} · "
            f"agente {AGENT}",
            flush=True,
        )

        start = time.time()
        episode = 0
        try:
            while EPISODES <= 0 or episode < EPISODES:
                episode += 1
                agent.reset()
                duck(driver, False)  # suelta el agachado que quedó de la partida anterior

                # Reinicia la partida: pulsa espacio hasta que el juego vuelva a correr.
                deadline = time.monotonic() + 3.0
                while time.monotonic() < deadline:
                    press(driver, " ")
                    st = read_state(driver)
                    if st and not st["crashed"]:
                        break
                    time.sleep(0.05)
                else:
                    print("# no se pudo reiniciar el juego", flush=True)
                    return

                steps = 0
                total = 0.0
                while True:
                    st = read_state(driver)
                    if st is None:
                        time.sleep(interval)
                        continue
                    done = st["crashed"]
                    reward = CRASH_PENALTY if done else ALIVE_REWARD
                    action = agent.act(st, reward, done)
                    steps += 1
                    total += reward
                    print(
                        f"[{time.time() - start:5.2f}s] {format_state(st)}  act={action}",
                        flush=True,
                    )
                    if done:
                        print(
                            f"# episodio {episode}: score={st['score']} dist={st['distance']} "
                            f"pasos={steps} recompensa={total:.0f}",
                            flush=True,
                        )
                        break
                    if action not in ACTIONS:
                        valid = ", ".join(sorted(ACTIONS))
                        raise ValueError(f"acción desconocida: {action!r}; válidas: {valid}")
                    if st["playing"]:
                        duck(driver, action == DUCK)
                        if action == JUMP:
                            press(driver, " ")
                    else:
                        press(driver, " ")  # reanuda tras una pausa
                    time.sleep(interval)
        except KeyboardInterrupt:
            pass

        st = read_state(driver) or {}
        print(f"# fin: score={st.get('score')} dist={st.get('distance')} récord={st.get('best')}")
    finally:
        driver.quit()


if __name__ == "__main__":
    main()
