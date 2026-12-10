# Q-learning — primer approach

Estado del agente tabular [`QAgent`](../agents/q_learning.py) tras el primer entrenamiento
real (46 episodios, ~21 minutos, corrida `logs/qagent_20261208-213440.csv`). Describe qué
tabla recibe el agente, cómo se construye cada fila, cómo aprende y qué dicen los datos.

## Resumen

| Pieza | Valor actual |
|---|---|
| Tipo | Q-learning tabular, sin red ni función de aproximación |
| Estado | 4 campos discretos → 24 filas (3 × 2 × 2 × 2) |
| Acciones | `none`, `jump`, `duck` |
| Hiperparámetros | `alpha=0.1`, `gamma=0.9`, `epsilon=0.1 → 0.01` (×0.95 por episodio) |
| Recompensa | `+1` por tick vivo, `−10` al chocar en la corrida documentada (hoy `dino.py` usa `−20`) |
| Persistencia | [`learning/q_table.json`](../learning/q_table.json) al cerrar cada episodio |
| Registro | un CSV por corrida en [`logs/`](../logs), una fila por episodio |

## La tabla que recibe el agente

Estas son las 24 filas tal como las define el código: todas a cero, sin ninguna noción
previa de qué acción sirve para cada obstáculo (si existe `learning/q_table.json`, el agente
arranca con los valores guardados en lugar de esto). Como todo empata, el desempate va a la primera columna
(`none`), y de ahí que al principio se quede quieto hasta que `jump` acumula valor.

| # | Obstáculo | Distancia | Velocidad | Aire | Q(none) | Q(jump) | Q(duck) |
|---:|---|---|---|---|---:|---:|---:|
| 1 | cactus | near | low | ground | 0.0 | 0.0 | 0.0 |
| 2 | cactus | near | low | air | 0.0 | 0.0 | 0.0 |
| 3 | cactus | near | high | ground | 0.0 | 0.0 | 0.0 |
| 4 | cactus | near | high | air | 0.0 | 0.0 | 0.0 |
| 5 | cactus | far | low | ground | 0.0 | 0.0 | 0.0 |
| 6 | cactus | far | low | air | 0.0 | 0.0 | 0.0 |
| 7 | cactus | far | high | ground | 0.0 | 0.0 | 0.0 |
| 8 | cactus | far | high | air | 0.0 | 0.0 | 0.0 |
| 9 | bird_up | near | low | ground | 0.0 | 0.0 | 0.0 |
| 10 | bird_up | near | low | air | 0.0 | 0.0 | 0.0 |
| 11 | bird_up | near | high | ground | 0.0 | 0.0 | 0.0 |
| 12 | bird_up | near | high | air | 0.0 | 0.0 | 0.0 |
| 13 | bird_up | far | low | ground | 0.0 | 0.0 | 0.0 |
| 14 | bird_up | far | low | air | 0.0 | 0.0 | 0.0 |
| 15 | bird_up | far | high | ground | 0.0 | 0.0 | 0.0 |
| 16 | bird_up | far | high | air | 0.0 | 0.0 | 0.0 |
| 17 | bird_down | near | low | ground | 0.0 | 0.0 | 0.0 |
| 18 | bird_down | near | low | air | 0.0 | 0.0 | 0.0 |
| 19 | bird_down | near | high | ground | 0.0 | 0.0 | 0.0 |
| 20 | bird_down | near | high | air | 0.0 | 0.0 | 0.0 |
| 21 | bird_down | far | low | ground | 0.0 | 0.0 | 0.0 |
| 22 | bird_down | far | low | air | 0.0 | 0.0 | 0.0 |
| 23 | bird_down | far | high | ground | 0.0 | 0.0 | 0.0 |
| 24 | bird_down | far | high | air | 0.0 | 0.0 | 0.0 |

La fila se calcula en cada tick con `QAgent._state_key` y sale de cuatro recortes del
`GameState`; el juego en sí es continuo, así que todo el detalle fino se pierde aquí:

| Campo | Regla | Constante |
|---|---|---|
| Obstáculo | pterodáctilo (`variableY` o nombre con "ptero"/"bird") → `bird_*`; el resto → `cactus` | – |
| Distancia | `distance <= 150 px` → `near`; si no → `far` | `NEAR_DISTANCE = 150` |
| Velocidad | `speed >= 8` → `high`; si no → `low` | `HIGH_SPEED = 8` |
| Aire | `dino.jumping` → `air`; si no → `ground` | – |

Y el pterodáctilo se parte en dos por su altura (`y`): `y >= 90` → `bird_down` (vuela bajo,
de los tres niveles `100`, `75`, `50`), `y < 90` → `bird_up`.

Consecuencias de esta discretización:

- **Todos los cactus son un solo tipo**: `cactusSmall`, `cactusLarge` y los racimos de 1-3
  comparten las 8 filas de `cactus`. El ancho del obstáculo (`Obstacle.width`) no entra en
  la clave, así que el salto aprendido tiene que servir para el más ancho.
- **Dos de las tres alturas del pájaro comparten fila** (`75` y `50` → `bird_up`).
- **Solo se mira `state.next`** (el obstáculo más cercano). La lista `obstacles` y el `ink`
  del canvas no forman parte del estado.
- **Agachado no es una dimensión**: el estado solo lleva `dino.jumping`, así que estar
  agachado cuenta como `ground`.

## Cómo aprende

El bucle de [`dino.py`](../dino.py) entrega la transición del paso anterior con
`learn(reward, new_state, done)` y después pide `act(state)`; el agente recuerda el par
`(fila, acción)` en `_last` porque la interfaz no lo recibe:

```
Q(s, a) += alpha * (r + gamma * max Q(s') - Q(s, a))
```

- Si `done` (choque), el objetivo es solo `r` (sin bootstrap).
- Si el estado nuevo no tiene obstáculo por delante (`s'` = `None`), también cierra sin
  bootstrap.
- `act` explota la mejor acción y explora al azar con probabilidad `epsilon`; en empate
  gana `none`.
- `epsilon` se multiplica por `0.95` en cada `reset()` hasta `0.01`. Sin ese decaimiento la
  exploración constante mata las partidas antes de que el juego acelere: para llegar a
  velocidad `high` hacen falta cientos de ticks vivos seguidos.

## Resultados del último entrenamiento

Corrida `qagent_20261208-213440`, 46 episodios entre las 21:34:46 y las 21:56:02
(21.3 min de reloj, 20.5 min de partidas):

| Métrica | Valor |
|---|---|
| Episodios | 46 |
| `steps` media / mediana / máx | 238 / 172 / **944** (ep. 45) |
| `score` media / mediana / máx | 292 / 190 / **1474** (ep. 45) |
| `top_speed` máxima | **12.41** (ep. 45); 15 episodios pasan de 8 |
| Primeros 10 episodios | 151 pasos y score 168 de media |
| Últimos 10 episodios | 366 pasos y score 491 de media |
| `filas_aprendidas` | 2 → **16** (de 24), meseta desde el ep. 29 |
| `q_max` | 0.80 → 5.80 (techo teórico 10) |
| `epsilon` | 0.095 → 0.010 (llega al mínimo en el ep. 45) |

Progresión de `filas_aprendidas`, que marca los "saltos" de aprendizaje:

| Episodio | Filas | Qué se está aprendiendo |
|---:|---:|---|
| 1 | 2 | primeras filas de cactus a velocidad baja |
| 2 | 4 | más filas de cactus a velocidad baja |
| 5 | 6 | primeras filas de velocidad `high` (el ep. 5 llega a v=8.02) |
| 9 | 11 | pájaros: el ep. 9 llega a v=8.62 y aparecen los `bird_*` |
| 18 | 12 | – |
| 26 | 15 | más filas de pájaro |
| 29 | 16 | última fila alcanzable |

La curva es muy bimodal: 13 episodios duran menos de 100 pasos y 15 pasan de 300. Los
cortos no son un fallo del modelo sino el coste de explorar (ε) y de arrancar con la
casilla `near` aún sin resolver; los largos son los "descubrimientos" (ep. 3, 9, 18, 26, 38,
45), donde una fila cambia de `none` a `jump` y el episodio se dispara.

### Política aprendida

Valores de [`learning/q_table.json`](../learning/q_table.json). Las ocho filas
`bird_up`/`bird_down` con velocidad `low` están **vacías**: en el juego los pterodáctilos
solo aparecen por encima de `HIGH_SPEED`, así que esos estados nunca ocurren.

| Obstáculo | Distancia | Velocidad | Aire | none | jump | duck | Acción |
|---|---|---|---|---:|---:|---:|---|
| cactus | near | low | ground | +1.28 | **+2.89** | +1.74 | jump |
| cactus | near | low | air | +0.54 | **+2.01** | −0.22 | jump |
| cactus | near | high | ground | −0.51 | **+2.67** | −0.22 | jump |
| cactus | near | high | air | **+0.81** | +0.19 | −1.90 | none |
| cactus | far | low | ground | **+5.39** | +4.43 | +4.74 | none |
| cactus | far | low | air | **+5.48** | +1.51 | +2.34 | none |
| cactus | far | high | ground | **+4.50** | +2.36 | +2.33 | none |
| cactus | far | high | air | **+5.39** | +0.47 | +0.30 | none |
| bird_up | near | high | ground | −0.82 | **+1.87** | +0.00 | jump |
| bird_up | near | high | air | −0.83 | **+1.15** | −0.91 | jump |
| bird_up | far | high | ground | **+3.85** | +0.00 | +0.63 | none |
| bird_up | far | high | air | **+4.46** | +0.00 | +0.00 | none |
| bird_down | near | high | ground | −0.82 | **+1.11** | +0.00 | jump |
| bird_down | near | high | air | **+0.93** | +0.00 | +0.00 | none |
| bird_down | far | high | ground | **+3.05** | +0.00 | +0.19 | none |
| bird_down | far | high | air | **+2.61** | +0.00 | +0.00 | none |

Lectura:

- **Lo esencial está aprendido**: en la banda `near` salta (cactus y pájaros), en `far` no
  hace nada, y **en el aire no vuelve a saltar** (`cactus near high air` → `none`), que era
  justamente para lo que se añadió la dimensión.
- **`duck` está prácticamente muerta**: en casi todas las filas de pájaro vale exactamente
  `+0.00`, señal de que nunca se probó (la excepción es `bird_up far high ground`, `+0.63`),
  y en el resto queda por debajo de `none`/`jump`. El agente resolvió los pájaros saltando,
  no agachándose.
- **`bird_up` con `none = −0.82`** es la señal de que una de las dos alturas de esa fila
  (la `75`) sí exige acción mientras la otra (`50`) no: la fila está condenada a elegir una.
- **`q_max = 5.8` está lejos del techo** `1/(1−0.9) = 10`, que solo se alcanzaría
  sobreviviendo indefinidamente. Con la recompensa de esa corrida (`+1` por tick y `−10`),
  un Q de ~5.4 en las filas `far` equivale a una vida de unos **15 ticks**:
  `Σ_{i=0}^{13} 0.9^i − 10·0.9^14 ≈ 5.42`. Es decir, el agente "ve" como mucho ~1.5 s de
  futuro; es lo esperable mientras las partidas terminen pronto por exploración o por filas
  sin resolver.

## Limitaciones conocidas

1. **8 filas inalcanzables** (`bird_*` con velocidad `low`): nunca se visitan porque los
   pterodáctilos aparecen solo a alta velocidad. Se pueden eliminar (tabla de 16 filas).
2. **Dos alturas de pájaro en una fila** (`75` y `50`): si piden acciones distintas, la fila
   no puede acertar en ambas. Partir en tres alturas llevaría la tabla a 36 filas.
3. **Cactus sin distinguir tamaño ni grupo**: 1 vs 3 cactus cambian el ancho y el timing del
   salto. Añadir el ancho (p. ej. `narrow`/`wide`) sumaría 8 filas.
4. **`duck` sin explorar**: mientras ε explore poco en las filas de pájaro, la acción queda
   muerta; conviene revisar si el pájaro bajo exige agacharse de verdad.
5. **Recompensa por tick**: el `+1` constante hace que "no hacer nada" parezca bueno hasta
   que choca, y retrasa el descubrimiento de `jump`; el castigo del choque es lo que termina
   de invertir las filas `near`. Y es frágil: si baja `TICK`, sube el número de ticks que se
   cobran antes de morir, y "postergar y morir" puede volverse rentable. Está medido en el
   [diagnóstico de la v2](./q_learning_v2_diagnostico.md#hallazgo-4--la-recompensa-por-tick-hace-rentable-postergar-y-morir).
6. **Solo el obstáculo más cercano**: no hay estado para "dos obstáculos seguidos" ni para
   el canvas (`ink`).

## v2: obstáculos más finos

[`QAgentV2`](../agents/q_learning_2.py) hereda todo el algoritmo y cambia solo la
clasificación del obstáculo. Sirve para comparar si la distinción extra paga el coste de
tener más filas que llenar. Elegir versión es cambiar una línea en `dino.py`:

Es el agente que `dino.py` instancia por defecto; para volver a la v1, `AGENT = QAgent()`.

| Dimensión | v1 (`QAgent`) | v2 (`QAgentV2`) |
|---|---|---|
| Cactus | 1 tipo (`cactus`) | 3: `cactus_small`, `cactus_large`, `cactus_group` |
| Pterodáctilo | 2 alturas (`bird_up`, `bird_down`) | 3: `bird_high` (y=50), `bird_mid` (y=75), `bird_low` (y=100) |
| Filas totales | 24 | 48 |
| JSON | `learning/q_table.json` (version 1) | `learning/q_table_v2.json` (version 2) |
| Log por corrida | `logs/qagent_*.csv` | `logs/qagentv2_*.csv` |

Resultados de las corridas de la v2 y sus problemas: ver
[`q_learning_v2_diagnostico.md`](./q_learning_v2_diagnostico.md).

Reglas nuevas de v2:

- `cactus_group` cuando `width > 30 px`: un cactus suelto mide 17 (`cactusSmall`) o 25
  (`cactusLarge`), y el racimo más angosto son dos pequeños, 34. Si el `type` trae "large" y
  no es racimo → `cactus_large`; cualquier otro cactus → `cactus_small`.
- `bird_kind` elige la altura de vuelo más cercana de `{100, 75, 50}`, sin umbrales
  arbitrarios (un `y` de 88 cae en `bird_low` porque 100 es el nivel más próximo).

Lo que **no** cambia: el algoritmo, los hiperparámetros por defecto, la recompensa, la
discretización de distancia/velocidad/aire y el formato del CSV. Las dos versiones escriben
archivos distintos, así que se pueden entrenar y comparar en paralelo sin pisarse.

## v3: la v1 con las acciones sin efecto enmascaradas

[`QAgentV3`](../agents/q_learning_3.py) no añade dimensiones: vuelve a la tabla de la v1 y
solo corrige el manejo de acciones. Es la versión que `dino.py` instancia por defecto.

| Dimensión | v1 | v3 |
|---|---|---|
| Obstáculo | `cactus`, `bird_up`, `bird_down` | igual |
| Distancia | `near` (≤150 px), `far` | igual |
| Velocidad · aire | `low`/`high` · `ground`/`air` | igual |
| Acciones | las tres en toda fila | **enmascaradas**: en el aire solo `none`, en `far` solo `none` |
| Filas | 24 (8 inalcanzables) | **16, todas alcanzables** |
| Receta | `TICK=0.10`, `γ=0.9`, `P=−10` | igual |
| JSON | `q_table.json` (v1) | `q_table_v3.json` (versión 6) |

Por qué se abandonaron las ideas de la v2 y de la v3 anterior (cactus por ancho o por número
de troncos, distancia en frames hasta el contacto): todas añaden filas y, con episodios de
100-500 pasos, el coste de muestras por fila pesa más que la información extra. El ranking de
las corridas lo muestra: v1 (24 filas) llegó a `score=1474` y velocidad 12,4; v2 (48 filas) a
1265 y luego ~400; la v3 anterior (48 filas) se quedó en ~350. Está medido en el
[diagnóstico](./q_learning_v2_diagnostico.md#cuarta-iteración-duck-en-el-aire-cancelaba-el-salto).

Lo que sí se corrige, porque no cuesta filas:

- **`duck` en el aire**: agacharse a mitad de salto **cancela el salto** (el juego aplica
  `SPEED_DROP_COEFFICIENT` y el dino cae de golpe). La v3 anterior aprendió `duck` en
  `cactus_* close air` y el 95 % de sus choques ocurrían con la última acción en
  `none`/`duck`. En el aire ahora solo se permite `none`.
- **`jump` en `far`**: saltar con el obstáculo lejos no cambia el estado, así que las tres
  acciones empatan y el argmax lo decide el ruido; peor aún, deja la fase del salto sin control
  cuando el obstáculo llega. En `far` solo se espera.
- **Filas muertas**: los pterodáctilos solo aparecen a velocidad alta, así que las 8 filas
  `bird_* | low` se descartan y `filas_aprendidas` pasa a medirse sobre 16.

## Curvas de aprendizaje

Las dos figuras salen de los CSV de [`logs/`](../logs) con
[`stats/plot_learning.py`](../stats/plot_learning.py)
(`./.venv/bin/python -m stats.plot_learning`); se regeneran solas al añadir corridas.

![Cómo fue aprendiendo cada versión](./aprendizaje_versiones.jpg)

*Fig. 1 — Una columna por versión, con `score`, `top_speed` y filas aprendidas por episodio.
La línea fina es cada episodio y la gruesa la mediana móvil de 21. Los cortes verticales
separan corridas y en rojo las que arrancaron con la tabla vacía (el aprendizaje anterior se
perdió); en la v3, el corte negro separa la v3 anterior —48 filas, acciones sin enmascarar— de
la v3 actual, que es la corrida larga del 10-12.*

Lo que muestran:

- **v1**: la mediana es baja (112) porque la primera corrida pasó ~50 episodios muriendo
  en el primer cactus, pero al completar las 16 filas alcanzables sube a `score≈400` con picos
  de **1474** y velocidad 12,4 en solo 110 episodios; la v3 necesitó 459 para superar ese pico
  (2075).
- **v2**: se recupera igual de rápido (36/36 filas en ~40 episodios, pico de 1265), pero
  **cada reinicio de la tabla la devuelve al principio** y las corridas 4-6 ya no pasan de
  ~400: el `cactus_group` aprendido con `duck` corta la escalada.
- **v3**: la v3 anterior no pasa de ~350 con 21-22 de 48 filas; la corrida larga llega a 16/16
  filas en el episodio 6 y se queda ahí. Todas las filas están aprendidas, pero el `score`
  mediano se estanca en ~750 y no hay tendencia en 459 episodios (r = −0,007): el techo ya no
  es la tabla, es el timing del salto y la ceguera en el aire.

![La última corrida de la v3](./aprendizaje_v3_corrida.jpg)

*Fig. 2 — La corrida larga de la v3 (459 episodios, 8,5 h, `TICK=0,10`, `P=−10`). El récord
(2075) se fija en el episodio 92 y no se mueve; `q_max` se satura en 5,6 y ε llega al mínimo
(0,01) en el episodio 45. Los paneles de `score` y velocidad no muestran tendencia: lo que se
aprende en los primeros episodios es todo lo que se va a aprender.*

> Las corridas de una misma versión no siempre son el mismo experimento: la v2 mezcla
> `P=−10` (primeras cuatro corridas) con `TICK=0,05` y `P=−20` (las dos últimas), y la v3
> anterior usa `TICK=0,05` con `P=−40` (salvo la del 00:09, con `P=−20`). Las curvas sirven
> para ver la forma del aprendizaje, no para sumar episodios entre configuraciones.

## Reproducir

```bash
rm -f learning/q_table_v3.json  # entrenar desde cero (el nombre cambia por versión)
./.venv/bin/python dino.py      # Ctrl+C cuando quieras: guarda y registra por episodio
ls logs/                        # un CSV por corrida, con las métricas del agente
```

Para comparar corridas, se juntan los CSV (detalle en el [README](../README.md#registro-de-progreso)):
`score`, `steps` y `top_speed` por episodio, más las columnas que aporta `Agent.stats()`
(`epsilon`, `filas_aprendidas`, `q_max`).
