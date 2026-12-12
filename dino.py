from __future__ import annotations

import sys
import time
from datetime import datetime
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.action_chains import ActionChains

from agents import DUCK, JUMP, NONE, QAgent, QAgentV2, QAgentV3
from dino_state import format_state, read_state, show_overlay, wait_ready
from stats import EpisodeLog



# URL OF THE GAME
DINO_URL = "chrome://dino/"


# GAME AND AGENT

AGENTS = {"q": QAgent, "q2": QAgentV2, "q3": QAgentV3}
AGENT_KEY = sys.argv[1] if len(sys.argv) > 1 else "q2"  # se elige por terminal: q, q2 o q3
if AGENT_KEY not in AGENTS:
    raise SystemExit(f"agente desconocido: {AGENT_KEY!r}; usa uno de {', '.join(AGENTS)}")
AGENT = AGENTS[AGENT_KEY]()
TICK = AGENT.tick  # each agent declares the cadence it was trained with
EPISODES = 0 

# Learned tables are saved here; each agent contributes its own filename.
LEARNING_DIR = Path(__file__).resolve().parent / "learning"
LEARNING_PATH = LEARNING_DIR / AGENT.learning_filename


# RL REWARD SETTINGS

# The recipe is declared by the agent; the Q agents share theirs through
# agents/q_learning/config.py. The penalty is tuned for `TICK` (more rewarded ticks before a
# crash make it worth more). See docs/q_learning_v2_diagnostico.md (finding 4).
ALIVE_REWARD = AGENT.alive_reward
CRASH_PENALTY = AGENT.crash_penalty


def press(driver, key: str) -> None:
    ActionChains(driver).key_down(key).key_up(key).perform()


def duck(driver, held: bool) -> None:
    # Goes through CDP because `ActionChains` releases the keys at the end of every
    # `perform()` and the game stops ducking on the `keyup`.
    event = {
        "type": "rawKeyDown" if held else "keyUp",
        "windowsVirtualKeyCode": 40,
        "nativeVirtualKeyCode": 40,
        "code": "ArrowDown",
        "key": "ArrowDown",
    }
    driver.execute_cdp_cmd("Input.dispatchKeyEvent", event)


def open_game_in_browser(driver) -> None:
    driver.get(DINO_URL)
    wait_ready(driver)
    show_overlay(driver, AGENT.display_name, TICK, ALIVE_REWARD, CRASH_PENALTY)
    print(f"# chrome {driver.capabilities['browserVersion']} · {DINO_URL} · agente {AGENT.display_name}", flush=True)


def main() -> None:
    opts = Options()
    opts.add_argument("--window-size=980,620")
    opts.page_load_strategy = "none"  # chrome://dino/ is the offline error page: `get` would raise while waiting for the load
    driver = webdriver.Chrome(options=opts)
    open_game_in_browser(driver)
    if LEARNING_PATH.exists():
        try:
            if AGENT.load_learning(LEARNING_PATH):
                print(f"# aprendizaje cargado de {LEARNING_PATH}", flush=True)
        except ValueError as error:
            print(f"# tabla incompatible en {LEARNING_PATH.name} ({error}): se entrena desde cero",
                  flush=True)
    log = EpisodeLog(AGENT)
    print(f"# log: {log.path}", flush=True)

    start = time.time()
    episode = 0
    while EPISODES <= 0 or episode < EPISODES:
        episode += 1
        AGENT.reset()
        duck(driver, False)  # release the duck still held from the previous episode

        # Restart the game: press space until it runs again.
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
        top_speed = 0.0
        last_action = NONE
        started = time.monotonic()
        while True:
            st = read_state(driver)
            if st is None:
                time.sleep(TICK)
                continue
            done = st.crashed
            reward = CRASH_PENALTY if done else ALIVE_REWARD
            AGENT.learn(reward, st, done)
            action = AGENT.act(st)
            steps += 1
            total += reward
            top_speed = max(top_speed, st.speed)
            print(f"[{time.time() - start:5.2f}s] paso={steps:<4} {format_state(st)}  act={action}", flush=True)
            if done:
                duration = time.monotonic() - started
                crashed_into = st.next  # the obstacle that was hit, if the game still reports it
                print(f"# episodio {episode}: score={st.score} dist={st.distance} pasos={steps} "
                      f"recompensa={total:.0f} vmax={top_speed:.2f} "
                      f"choque={crashed_into.type if crashed_into else '?'}"
                      f"{f' w={crashed_into.width}' if crashed_into else ''} tras {last_action}",
                      flush=True)
                log.write(
                    stats=AGENT.stats(),
                    episode=episode,
                    timestamp=datetime.now().isoformat(timespec="seconds"),
                    steps=steps,
                    score=st.score,
                    distance=st.distance,
                    reward=total,
                    top_speed=round(top_speed, 2),
                    duration_s=round(duration, 2),
                    period_s=round(duration / steps, 3) if steps else "",
                    tick=TICK,
                    crash_action=last_action,
                    crash_type=crashed_into.type if crashed_into else "",
                    crash_width=crashed_into.width if crashed_into else "",
                    crash_distance=crashed_into.distance if crashed_into else "",
                )
                AGENT.save_learning(LEARNING_PATH)  # per episode: Ctrl+C exits without cleanup
                break
            if st.playing:
                last_action = action
                duck(driver, action == DUCK)
                if action == JUMP:
                    press(driver, " ")
            else:
                press(driver, " ")  # resume after a pause
            time.sleep(TICK)

    st = read_state(driver)
    print(f"# fin: score={st.score if st else None} dist={st.distance if st else None} "
          f"récord={st.best if st else None}")
    log.close()
    driver.quit()


if __name__ == "__main__":
    main()
