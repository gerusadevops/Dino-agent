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
| `AGENT` | `QAgentV3()` | agente que controla el juego (`QAgent()`, `QAgentV2()`, `RandomAgent()`, `IdleAgent()`) |
| `TICK` | `AGENT.tick` | segundos entre lecturas del estado; lo declara el agente (v3: 0.05) |
| `EPISODES` | `0` | partidas a jugar antes de salir; `0` = sin límite |
| `LEARNING_PATH` | `learning/<learning_filename>` | dónde se guarda lo aprendido; el nombre lo pone el agente |

Los hiperparámetros se pasan al construirlo: `AGENT = QAgent(alpha=0.2, seed=7)`.

Cada agente declara su `learning_filename`, así que cambiar de versión no pisa la tabla de la
otra: `QAgentV3` (default) → `learning/q_table_v3.json`, `QAgentV2` → `q_table_v2.json`,
`QAgent` → [`learning/q_table.json`](./learning). También declara `tick` y `crash_penalty`, de
donde `dino.py` toma `TICK` y `CRASH_PENALTY` (v3: 0.05 y −40), para que la cadencia y la
recompensa no se desalineen al cambiar de versión. Para entrenar desde cero hay que borrar el archivo del agente; si
existe, se carga al arrancar y continúa desde esa tabla.

Salida típica:

```
# chrome 158.0.8127.108 · chrome://dino/ · agente QAgent
# log: logs/qagent_20261208-210055.csv
[ 8.02s] paso=1    RUN   score=   11  dist=  440  v= 6.08  obs=0  dino=(23,93)  ink=    0  act=duck
[ 8.13s] paso=2    RUN   score=   12  dist=  482  v= 6.08  obs=0  dino=(23,93) agachado  ink=    0  act=none
[11.31s] paso=42   CRASH score=   41  dist= 1637  v= 6.27  obs=2  dino=(23,93)  ink=  128  <- cactusLarge a 38px  act=none
# episodio 2: score=41 dist=1637 pasos=42 recompensa=40 vmax=6.27
```

## Agentes

[`agents/`](./agents) es un paquete con un módulo por agente; [`agents/base.py`](./agents/base.py)
define el contrato y [`agents/__init__.py`](./agents/__init__.py) expone todo. El bucle llama
`reset()` al empezar cada partida y, en cada tick, primero `learn(reward, new_state, done)` y
después `act(state)`:

```python
class Agent(ABC):
    def reset(self) -> None: ...          # limpiar estado entre partidas

    def learn(self, reward, new_state, done=False) -> None: ...   # aprender del paso anterior

    def save_learning(self, path) -> None: ...   # opcional: persistir lo aprendido
    def load_learning(self, path) -> bool: ...   # opcional: recuperarlo; True si cargó algo
    def stats(self) -> dict: ...                 # opcional: métricas para el log

    @abstractmethod
    def act(self, state) -> str: ...
```

- `reward`: `+1` por cada tick vivo y `AGENT.crash_penalty` al chocar (v3: `-40`); es la recompensa del paso anterior.
- `new_state`: el `GameState` resultante de ese paso (el mismo que recibe `act`).
- `done`: `True` en el tick del choque; la acción devuelta en ese tick se ignora.
- Retorno de `act`: `"jump"`, `"duck"` o `"none"`.
- `save_learning`/`load_learning`: opcionales, el bucle no las llama. `dino.py` carga
  `LEARNING_PATH` al arrancar si existe y la guarda al cerrar cada episodio (no al final,
  porque `Ctrl+C` corta sin limpieza); los agentes sin aprendizaje las heredan vacías y
  `load_learning` devuelve `False`. Por defecto apunta a [`learning/`](./learning), que se
  mantiene en git con un `.gitkeep`; el `q_table.json` generado no se ignora, así que se
  puede versionar o añadir a `.gitignore` según convenga.

Incluidos:

- [`agents/idle.py`](./agents/idle.py): `IdleAgent`, no hace nada.
- [`agents/random_agent.py`](./agents/random_agent.py): `RandomAgent(p_jump=0.15, p_duck=0.2, seed=None)`,
  que en cada tick salta, se agacha o no hace nada al azar.
- [`agents/q_learning.py`](./agents/q_learning.py): `QAgent(alpha=0.1, gamma=0.9, epsilon=0.1,
  epsilon_min=0.01, epsilon_decay=0.95, seed=None)`, tabular. Guarda en memoria una tabla Q
  de 24 filas — obstáculo (`cactus`, `bird_up`,
  `bird_down`) × distancia (`near`, `far`) × velocidad (`low`, `high`) × aire (`ground`,
  `air`, según `dino.jumping`) — con el valor de `none`, `jump` y `duck`. `learn` aplica
  `Q(s,a) += alpha * (r + gamma * max Q(s') - Q(s,a))` (sin bootstrap si `done`),
  recordando la fila y la acción del tick anterior. `act` explota la mejor acción y con
  probabilidad `epsilon` explora al azar; en empate gana la primera columna (`none`), así
  que al principio salta poco hasta que `jump` acumula valor. `epsilon` baja en cada
  `reset()` multiplicándose por `epsilon_decay` hasta `epsilon_min`: sin eso la exploración
  constante mata las partidas antes de llegar a `high` y ver pterodáctilos. El estado
  continuo se discretiza con los umbrales `NEAR_DISTANCE` (150 px), `HIGH_SPEED` (8) y
  `BIRD_DOWN_Y` (90: el pterodáctilo vuela a `100`, `75` o `50`). `save_learning` escribe la
  tabla en JSON (`version` + filas `"cactus|near|low|ground"`) y `load_learning` la
  reemplaza, fallando con `ValueError` si el archivo trae otra versión u otras filas; los
  hiperparámetros no se guardan, siguen siendo los del constructor.
- [`agents/q_learning_2.py`](./agents/q_learning_2.py): `QAgentV2`, el mismo algoritmo con la
  clasificación más fina. Hereda de `QAgent` y solo cambia el obstáculo: **tres cactus**
  (`cactus_small`, `cactus_large` por el `type` del juego, y `cactus_group` cuando el ancho
  pasa de 30 px, es decir un racimo de 2-3) y **tres alturas de pterodáctilo**
  (`bird_high` y=50, `bird_mid` y=75, `bird_low` y=100, en vez de dos). Son 6 × 2 × 2 × 2 =
  48 filas y guarda en su propio `learning/q_table_v2.json` (versión 2 del JSON, así que
  `load_learning` rechaza el archivo de la v1 y viceversa).

- [`agents/q_learning_3.py`](./agents/q_learning_3.py): `QAgentV3`, la v2 con las correcciones
  del [diagnóstico](./docs/q_learning_v2_diagnostico.md). Vuelve a la tabla de la v1 —una sola
  clase de cactus, `near`/`far` a 150 px, `low`/`high`, `ground`/`air`, `TICK=0.10`,
  `γ=0.9`— con **16 filas** (sin las 8 `bird_* | low`, que nunca se visitan) y dos máscaras de
  acción: **en el aire solo `none`** (agacharse a mitad de salto lo cancela: el juego aplica
  `SPEED_DROP_COEFFICIENT` y el dino cae de golpe) y **en `far` solo `none`** (saltar ahí no
  cambia el estado y el argmax lo decide el ruido). Guarda en `learning/q_table_v3.json`
  (versión 6 del JSON).

- [`stats/`](./stats): la instrumentación y el análisis de las corridas.
  [`stats/run_log.py`](./stats/run_log.py) define `EpisodeLog`, que escribe un CSV por
  ejecución en [`logs/`](./logs) con una fila por episodio —columnas fijas del bucle más las
  que aporte `Agent.stats()`, sin pisarlas— y vacía a disco en cada fila para que `Ctrl+C` no
  pierda la última. [`stats/plot_learning.py`](./stats/plot_learning.py) lee esos CSV y
  dibuja las curvas de las tres versiones en [`docs/`](./docs).

El detalle de este primer approach — la tabla completa, la discretización y los resultados
del primer entrenamiento — está en [`docs/q_learning.md`](./docs/q_learning.md). El análisis de
las corridas de la v2 y por qué no despega, en
[`docs/q_learning_v2_diagnostico.md`](./docs/q_learning_v2_diagnostico.md).

Para conectar la red neuronal basta con crear un módulo en el paquete y heredar de `Agent`:

```python
# agents/red.py
from .base import NONE, Agent


class RedAgent(Agent):
    def learn(self, reward, new_state, done=False):
        self.red.aprender(reward, new_state, done)   # actualizar con la transición

    def act(self, state):
        accion = self.red(state)   # decidir con la red
        return "jump" if accion else NONE
```

y en [`dino.py`](./dino.py) instanciarlo en la constante `AGENT`: `AGENT = RedAgent()`.

## Registro de progreso

Cada ejecución escribe [`logs/`](./logs)`/<agente>_<AAAAMMDD-HHMMSS>.csv`, con una fila por
episodio. Las columnas fijas son `episode`, `timestamp`, `steps`, `score`, `distance`,
`reward`, `top_speed`, `duration_s`, `period_s` (el período real del bucle), `tick`,
`crash_action`, `crash_type`, `crash_width` y `crash_distance` (con qué se chocó y tras qué
acción); detrás van las que devuelva `Agent.stats()`. `QAgent`
aporta `alpha`, `gamma`, `epsilon`, `filas_aprendidas` (filas con algún valor distinto de
cero) y `q_max`, que es la curva de aprendizaje de la tabla; `IdleAgent` y `RandomAgent` no
aportan ninguna y dejan solo las columnas fijas.

```
episode,timestamp,steps,score,distance,reward,top_speed,duration_s,alpha,epsilon,filas_aprendidas,gamma,q_max
1,2026-12-08T21:00:55,3,42,1637,-8.0,9.4,0.21,0.1,0.095,2.0,0.9,0.1
2,2026-12-08T21:00:56,3,42,1637,-8.0,9.4,0.21,0.1,0.09,2.0,0.9,0.19
```

Una corrida = un archivo, así que comparar métodos es juntar los CSV:

```python
import glob
import pandas as pd

df = pd.concat([pd.read_csv(f).assign(agente=f) for f in glob.glob("logs/*.csv")])
df.groupby("agente")[["score", "steps", "top_speed"]].mean()
```

Cada fila se escribe y se vacía al momento, así que `Ctrl+C` no pierde lo registrado, y
[`logs/`](./logs) ya está en `.gitignore`.

Las curvas de todas las corridas —`score`, velocidad y filas aprendidas por versión— se
dibujan con [`stats/plot_learning.py`](./stats/plot_learning.py) y quedan en
[`docs/aprendizaje_versiones.jpg`](./docs/aprendizaje_versiones.jpg) (las tres versiones) y
[`docs/aprendizaje_v3_corrida.jpg`](./docs/aprendizaje_v3_corrida.jpg) (la última corrida de
la v3):

```bash
./.venv/bin/python -m stats.plot_learning   # --logs y --out por omisión: logs/ y docs/
```

## Acciones y bucle

Todo el programa está explícito en [`dino.py`](./dino.py): abrir Chrome, esperar el juego,
reiniciar la partida, y el bucle que lee el estado, llama al agente y pulsa las teclas.

- `jump`: `press(driver, " ")`, un toque de espacio.
- `duck`: `duck(driver, True)` mantiene pulsada la flecha abajo y `duck(driver, False)` la
  suelta. Se envía por CDP (`Input.dispatchKeyEvent`) porque `ActionChains` suelta las
  teclas al terminar cada `perform()` y el juego deja de agacharse con el `keyup`.
- `none`: suelta la flecha abajo y no hace nada más.

La recompensa se calcula en el bucle: `+1` por tick vivo y `AGENT.crash_penalty` al chocar. Se entrega junto
al estado nuevo con `learn(reward, new_state, done)` y la acción se pide aparte con
`act(state)`.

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
