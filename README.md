# dino-code

Experimento: leer el estado del juego del dinosaurio de Chrome desde fuera, con Selenium,
y controlarlo con un agente.

[`dino.py`](./dino.py) abre Chrome en `chrome://dino/` y ejecuta un bucle: lee el estado del
juego, se lo pasa al agente y aplica la acción que devuelve. Al chocar reinicia la partida.
El agente es intercambiable: hoy hay uno de prueba que actúa al azar y uno que no hace nada;
la idea es conectar después una red neuronal que aprenda a jugar.

## Uso

```bash
python3 -m venv .venv
./.venv/bin/pip install -r requirements.txt

./.venv/bin/python dino.py
```

No hay opciones de línea de comandos: la configuración son las constantes de arriba de
[`dino.py`](./dino.py), que se editan antes de ejecutar.

| Constante | Default | Significado |
|---|---|---|
| `AGENT` | `RandomAgent()` | agente que controla el juego (instancia: cámbiala por `IdleAgent()`) |
| `TICK` | `0.25` | segundos entre lecturas del estado |
| `EPISODES` | `0` | partidas a jugar antes de salir; `0` = sin límite |

La semilla del agente aleatorio se pasa al construirlo: `AGENT = RandomAgent(seed=7)`.

Salida típica:

```
# chrome 158.0.8127.108 · chrome://dino/ · agente RandomAgent
[ 8.02s] paso=1    RUN   score=   11  dist=  440  v= 6.08  obs=0  dino=(23,93)  ink=    0  act=duck
[ 8.13s] paso=2    RUN   score=   12  dist=  482  v= 6.08  obs=0  dino=(23,93) agachado  ink=    0  act=none
[11.31s] paso=42   CRASH score=   41  dist= 1637  v= 6.27  obs=2  dino=(23,93)  ink=  128  <- cactusLarge a 38px  act=none
# episodio 2: score=41 dist=1637 pasos=42 recompensa=40
```

## Agentes

[`agents/`](./agents) es un paquete con un módulo por agente; [`agents/base.py`](./agents/base.py)
define el contrato y [`agents/__init__.py`](./agents/__init__.py) expone todo. El bucle llama
`reset()` al empezar cada partida y `act(state, reward, done)` en cada tick:

```python
class Agent(ABC):
    def reset(self) -> None: ...          # limpiar estado entre partidas

    @abstractmethod
    def act(self, state, reward=0.0, done=False) -> str: ...
```

- `state`: el `GameState` de [`dino_state.py`](./dino_state.py) (`None` si aún no hay juego).
- `reward`: `+1` por cada tick vivo y `-1` al chocar.
- `done`: `True` en el tick del choque; la acción devuelta en ese tick se ignora.
- Retorno: `"jump"`, `"duck"` o `"none"`.

Incluidos:

- [`agents/idle.py`](./agents/idle.py): `IdleAgent`, no hace nada.
- [`agents/random_agent.py`](./agents/random_agent.py): `RandomAgent(p_jump=0.15, p_duck=0.2, seed=None)`,
  que en cada tick salta, se agacha o no hace nada al azar.

Para conectar la red neuronal basta con crear un módulo en el paquete y heredar de `Agent`:

```python
# agents/red.py
from .base import NONE, Agent


class RedAgent(Agent):
    def act(self, state, reward=0.0, done=False):
        accion = self.red(state)   # decidir con la red
        return "jump" if accion else NONE
```

y en [`dino.py`](./dino.py) instanciarlo en la constante `AGENT`: `AGENT = RedAgent()`.

## Acciones y bucle

Todo el programa está explícito en [`dino.py`](./dino.py): abrir Chrome, esperar el juego,
reiniciar la partida, y el bucle que lee el estado, llama al agente y pulsa las teclas.

- `jump`: `press(driver, " ")`, un toque de espacio.
- `duck`: `duck(driver, True)` mantiene pulsada la flecha abajo y `duck(driver, False)` la
  suelta. Se envía por CDP (`Input.dispatchKeyEvent`) porque `ActionChains` suelta las
  teclas al terminar cada `perform()` y el juego deja de agacharse con el `keyup`.
- `none`: suelta la flecha abajo y no hace nada más.

La recompensa se calcula en el bucle: `+1` por tick vivo y `-1` al chocar.

## De dónde sale la información

- El sondeo en JS vive en [`dino_state.js`](./dino_state.js); [`dino_state.py`](./dino_state.py)
  lo lee al arrancar y lo ejecuta con `driver.execute_script(...)`. El mismo archivo atiende
  tres acciones: `"ready"` (espera a que cargue el juego), `"state"` (estado actual) y
  `"overlay"` (HUD de depuración sobre el canvas, refrescado a 60 fps con
  `requestAnimationFrame`).
- [`dino_state.py`](./dino_state.py) concentra todo lo relativo al estado: carga el script
  de sondeo, define las dataclasses `GameState`, `Dino` y `Obstacle` (el dict crudo del JS
  solo vive dentro de `read_state`) y expone sus cuatro acciones, `wait_ready` (esperar a
  que cargue el juego), `read_state` (leer el estado), `show_overlay` (inyectar el HUD) y
  `format_state` (formatearlo para consola). [`dino.py`](./dino.py) usa el estado y ejecuta
  las teclas (`press` para el espacio y `duck` para la flecha abajo) dentro de su bucle.
- **Estado del juego**: la página deja el runner en un binding léxico global `Runner`
  (la clase), con el singleton en `Runner.getInstance()` — en versiones anteriores,
  `Runner.instance_`. De ahí se leen `playing`, `crashed`, `paused`, la velocidad, la
  distancia, el récord y la lista `horizon.obstacles` (tipo, `xPos`, `yPos`, ancho,
  alto y distancia al dino) que usa el juego para detectar colisiones. La distancia se
  calcula como `xPos - tRex.xPos` (negativa si el dino ya lo pasó). `yPos` es la altitud
  del sprite: los cactus la tienen fija, pero el pterodáctilo vuela a una de varias
  (`100`, `75` o `50`; cuanto menor, más alto). Por eso cada obstáculo lleva `y`,
  `height` y `variableY` (este último indica que el tipo tiene varias alturas), y el HUD
  lo muestra como `<- pterodactyl y=50 a Npx`.
- **Canvas**: se leen los píxeles (`getImageData`) de la franja de 60–180 px delante
  del dino y se cuentan los píxeles oscuros (`ink`). En esa franja solo cabe un
  obstáculo, así que `ink > 0` equivale a "hay algo dibujado delante"; compararlo con
  `obs=...`/`<- cactus... a Npx` verifica que lo pintado coincide con el estado interno.
- `chrome://dino/` *es* la página de error offline de Chrome: esperar su carga lanza
  `net::ERR_INTERNET_DISCONNECTED`, así que el driver se crea con
  `page_load_strategy = "none"` y `driver.get` no espera (ni lanza).

## Notas

- No se usa `chromedriver` a mano: Selenium Manager resuelve el driver.
- Al chocar el bucle reinicia la partida pulsando espacio; si el juego queda en pausa,
  también pulsa espacio para reanudarlo.
- El bucle es indefinido salvo que `EPISODES` limite las partidas; al terminar se imprime
  el resumen y se cierra Chrome. `Ctrl+C` corta el programa sin limpieza (no hay
  `try/finally`, a propósito).
