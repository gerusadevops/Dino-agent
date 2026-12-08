from __future__ import annotations

import time

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.action_chains import ActionChains

from agents import DUCK, JUMP, RandomAgent
from dino_state import format_state, read_state, show_overlay, wait_ready



#URL DEL JUEGO
DINO_URL = "chrome://dino/"


# JUEGO y AGENTE

AGENT = RandomAgent()
TICK = 0.10  
EPISODES = 0 


# RL REWARD SETTINGS

ALIVE_REWARD = 1.0
CRASH_PENALTY = -1.0


def press(driver, key: str) -> None:
    """Pulsa y suelta una tecla (un toque)."""
    ActionChains(driver).key_down(key).key_up(key).perform()


def duck(driver, held: bool) -> None:
    """Mantiene pulsada (`held=True`) o suelta la flecha abajo.

    Va por CDP porque `ActionChains` suelta las teclas al terminar cada `perform()` y el
    juego deja de agacharse con el `keyup`.
    """
    event = {
        "type": "rawKeyDown" if held else "keyUp",
        "windowsVirtualKeyCode": 40,
        "nativeVirtualKeyCode": 40,
        "code": "ArrowDown",
        "key": "ArrowDown",
    }
    driver.execute_cdp_cmd("Input.dispatchKeyEvent", event)


def open_game_in_browser(driver) -> None:
    """Abre el juego, espera a que cargue, muestra el HUD y reporta la sesión."""
    driver.get(DINO_URL)
    wait_ready(driver)
    show_overlay(driver)
    print(f"# chrome {driver.capabilities['browserVersion']} · {DINO_URL} · agente {type(AGENT).__name__}", flush=True)


def main() -> None:
    opts = Options()
    opts.add_argument("--window-size=980,620")
    opts.page_load_strategy = "none"  # chrome://dino/ es la página de error offline: `get` lanzaría al esperar la carga
    driver = webdriver.Chrome(options=opts)
    open_game_in_browser(driver)

    start = time.time()
    episode = 0
    while EPISODES <= 0 or episode < EPISODES:
        episode += 1
        AGENT.reset()
        duck(driver, False)  # suelta el agachado que quedó de la partida anterior

        # Reinicia la partida: pulsa espacio hasta que el juego vuelva a correr.
        deadline = time.monotonic() + 3.0
        while time.monotonic() < deadline:
            press(driver, " ")
            st = read_state(driver)
            if st and not st.crashed:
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
                time.sleep(TICK)
                continue
            done = st.crashed
            reward = CRASH_PENALTY if done else ALIVE_REWARD
            action = AGENT.act(st, reward, done)
            steps += 1
            total += reward
            print(f"[{time.time() - start:5.2f}s] paso={steps:<4} {format_state(st)}  act={action}", flush=True)
            if done:
                print(f"# episodio {episode}: score={st.score} dist={st.distance} pasos={steps} recompensa={total:.0f}", flush=True)
                break
            if st.playing:
                duck(driver, action == DUCK)
                if action == JUMP:
                    press(driver, " ")
            else:
                press(driver, " ")  # reanuda tras una pausa
            time.sleep(TICK)

    st = read_state(driver)
    print(f"# fin: score={st.score if st else None} dist={st.distance if st else None} "
          f"récord={st.best if st else None}")
    driver.quit()


if __name__ == "__main__":
    main()
