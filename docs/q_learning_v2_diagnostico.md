# Diagnóstico: por qué la v2 no despega

Análisis de las seis corridas de `QAgentV2` del 2026-12-09 (`logs/qagentv2_*.csv`, 244
episodios en total) y de la tabla resultante (`learning/q_table_v2.json`). La conclusión
corta: **el agente no está limitado por la tabla, sino porque nunca llega a los estados donde
está lo difícil**, y ese techo se refuerza a sí mismo.

## Resumen de las corridas

| Corrida | Eps. | Filas al empezar | Filas al acabar | Período real | Pasos (mediana) | v máx | Penalización |
|---|---:|---:|---:|---:|---:|---:|---:|
| 22:19:26 | 69 | 3 | **36** | 0,112 s | 137 | 11,72 | −10 |
| 22:49:02 | 7 | 36 | 36 | **0,461 s** | **10** | 6,66 | −10 |
| 22:49:57 | 43 | 36 | 36 | 0,059 s | 94 | 6,77 | −10 |
| 22:55:33 | 34 | **6** | 20 | 0,059 s | 128 | 8,13 | −10 |
| 23:03:13 | 3 | 20 | 20 | 0,059 s | 105 | 7,25 | **−20** |
| 23:03:52 | 88 | **3** | 24 | 0,063 s | 217 | 8,24 | **−20** |

`Filas` es `filas_aprendidas` del CSV; `Período real` es `duration_s / steps`, o sea cuánto
tarda de verdad cada iteración del bucle.

## Hallazgo 1 — Nunca ve un pterodáctilo

La tabla actual tiene **24 filas con valor y son exactamente las 24 de cactus**: las 24 de
`bird_high` / `bird_mid` / `bird_low` están a `0.00`. En la última corrida:

```
episodios con vmax >= 8.0: 18 de 88
episodios con vmax >= 8.2:  2 de 88
episodios con vmax >= 8.5:  0 de 88   ← los pterodáctilos aparecen a partir de aquí
```

El juego no deja salir pájaros por debajo de cierta velocidad (≈8,5), así que **si el agente no
sobrevive lo suficiente para acelerar, esos estados no existen**: no es que la tabla no los
aprenda, es que no los visita ni una vez en 88 episodios.

## Hallazgo 2 — El techo de cobertura es 36, no 48

Los pájaros solo aparecen a velocidad alta, así que las 12 filas `bird_* | low`
(3 tipos × 2 distancias × 2 de aire) son **inalcanzables por diseño**: el máximo real es
**36 de 48**. Coincide con la primera corrida, que se quedó justo en 36 tras llegar a v=11,72.

Consecuencia práctica: `filas_aprendidas` es una métrica engañosa. `24/48` no es "50 % del
trabajo", es **"100 % del cactus y 0 % del pájaro"**. La comparación honesta es
`filas_aprendidas / 36`.

## Hallazgo 3 — `cactus_group` es una categoría envenenada (y por eso no pasa de v≈8,2)

En la tabla aprendida, las tres clases de cactus no se comportan igual:

| Fila | none | jump | duck | Acción |
|---|---:|---:|---:|---|
| `cactus_small` near low ground | −1,47 | **+3,92** | +0,32 | jump ✔ |
| `cactus_large` near low ground | −0,79 | **+4,05** | +0,36 | jump ✔ |
| `cactus_group` near low ground | −1,23 | −0,96 | **+0,41** | **duck ✘** |
| `cactus_group` near high ground | −1,73 | **+1,23** | +0,00 | jump ✔ |

**Agacharse no evita un cactus.** La política aprendida para los racimos a velocidad baja es
morir seguro, y los racimos son frecuentes: es el cuello de botella que impide superar v≈8,2 y,
por tanto, el que impide ver pájaros (hallazgo 1). Es un bucle cerrado:

```
racimo → duck → choque → no acelera → no ve pájaros → no aprende pájaros
```

Por qué `jump` acaba negativo en esa fila: `cactus_group` **mezcla anchos que no son
equivalentes** (34, 50, 51 y 75 px). Si una minoría de esos casos no se libra saltando, su
−20 arrastra el Q medio de la fila por debajo de `duck`, y entonces el agente deja de saltar
**también en los racimos que sí se libraban**. Es el riesgo que ya estaba anotado en
[`q_learning.md`](./q_learning.md#limitaciones-conocidas): separar "suelto" de "racimo" no
basta; lo que decide es **cuántos cactus** lleva el racimo.

> La geometría exacta del salto no se puede medir desde los logs actuales (no se registra el
> ancho del obstáculo del choque). Ver [Instrumentación](#instrumentación-necesaria) para
> confirmarlo con datos.

## Hallazgo 4 — La recompensa por tick hace rentable "postergar y morir"

La recompensa es `+1` por tick y el castigo solo se aplica en el tick del choque. Valor de
"sobrevivir k ticks y chocar", con `gamma = 0.9` y la penalización `P`:

```
Q ≈ Σ_{i=0}^{k-2} 0.9^i  −  P · 0.9^(k-1)
```

| Ticks en la banda `near` | P = −10 | P = −20 |
|---:|---:|---:|
| 4 (TICK = 0,10) | −4,6 | −11,9 |
| 8 (TICK = 0,05) | **+0,4** | −4,3 |
| 12 | **+3,7** | **+0,6** |

Dos cosas se ven aquí:

1. **Bajar `TICK` de 0,10 a 0,05 duplicó los ticks cobrados por obstáculo** (la banda `near` de
   150 px pasa de ~4 a ~8 muestras por obstáculo). Con `P=−10` eso hizo que morir despacio
   fuera **rentable** (+0,4), que es justo cuando se ve `duck` ganando filas.
2. **Subir la penalización a −20 a la vez compensó en parte, pero no del todo**: el valor de
   `duck` en `cactus_group near low` quedó en **+0,41**, positivo. Con 8 ticks y `P=−20` la
   cuenta daría −4,3, así que o el agente cobra más ticks de los estimados, o **hay casos en
   los que el castigo no llega a esa fila** (ver instrumentación).

El efecto es el mismo: `duck` (una acción inútil contra un cactus) queda empatada o por delante
de `jump` en las filas de racimo.

## Hallazgo 5 — La configuración cambió a mitad de campaña

| Constante | docs / inicio | usado en las corridas 5-6 |
|---|---|---|
| `TICK` | 0,10 | **0,05** |
| `CRASH_PENALTY` | −10 | **−20** |

Las cuatro primeras corridas usan −10 y las dos últimas −20 (se deduce del CSV:
`reward − (steps − 1)`). Por tanto **las tablas no son comparables entre sí**, y la
documentación actual (que dice `0.10` y `−10`) está desfasada respecto a [`dino.py`](../dino.py).

## Hallazgo 6 — Se entrenó desde cero dos veces

`filas_aprendidas` en el episodio 1 de cada corrida: `3, 36, 36, 6, 20, 3`. Es decir, el
archivo `learning/q_table_v2.json` se borró **antes de la 4.ª y de la 6.ª corrida**. Lo
aprendido se tiró dos veces: las 244 líneas del CSV son cuatro experimentos independientes
(69, 90, 3 y 88 episodios), no una campaña.

## Hallazgo 7 — La tasa de control real no es la configurada

`duration_s / steps` varía entre **0,059 s y 0,461 s** entre corridas. En la corrida de
0,461 s el agente muestreaba cada ~164 px: la banda `near` de 150 px cabe **entera entre dos
muestras**, así que el bucle no puede reaccionar a tiempo y los episodios duran 10 pasos con
`score=46`. Esos episodios no miden la política, y sus transiciones contaminan la tabla.

El CSV no registra `TICK` ni el período real, así que hoy **no se puede distinguir "corrida
lenta" de "política mala"** mirando los logs.

## Hallazgo 8 — `duck` y `none` son indistinguibles en `far`

En las filas `far` ambas valen casi lo mismo (p. ej. `cactus_large far low ground`:
`none=+6,11`, `duck=+7,34`), porque ninguna mata: el agente cobra `+1` igual. La acción
ganadora queda decidida por ruido y aparece `duck` en filas donde no aporta nada. Inofensivo
para sobrevivir, pero hace la política ilegible y roba muestras a `jump`.

## Segunda corrida de la v3 (23:43 → 23:55): el salto en `far`

Primera corrida con `TICK=0.05` y `P=−40` (69 episodios, `logs/qagentv3_20261209-234351.csv`):

| Métrica | Valor |
|---|---|
| `filas_aprendidas` | 4 → **21 de 54**, meseta desde el episodio 19 |
| Pasos mediana / máx | 105 / 554 |
| Episodios < 100 pasos | **31 de 69** |
| `score` máx · `vmax` | 356 · 8,03 (0 episodios ≥ 8,5 → otra vez sin pájaros) |
| Período real · penalización | 0,061 s · −40 |

La tabla mostró la causa:

```
cactus_1  far   ground -> jump   (none +4,07  jump +4,42  duck +3,91)   ← ruido
cactus_1  far   air    -> jump   (none +4,24  jump +4,26  duck +4,01)
cactus_1  close ground -> jump   (none −15,92 jump −10,00 duck −13,36)  ← todo negativo
```

**`jump` gana en `far` por 0,35 de diferencia.** En `far` las tres acciones dejan el estado
igual (sigue `far`, en el suelo), así que todos los Q convergen al mismo valor y el argmax
acaba decidido por ruido. El problema es que saltar ahí **sí tiene consecuencias que el estado
no ve**: el dino aterriza en algún punto impredecible del acercamiento y, si el obstáculo llega
con el salto a medias, muere. De ahí que 31 episodios mueran siempre en el mismo sitio
(~76 pasos), con la tabla ya saturada de valores negativos en `close`.

Dos causas de fondo:

1. **Acciones sin efecto que se aprenden igual.** En `far` saltar no cambia el estado; en el
   aire saltar no hace nada (el juego ignora el salto si ya está saltando). Ambas son ruido.
2. **`gamma` dejó de corresponder a `TICK`.** El horizonte en segundos es `TICK / (1 − gamma)`:
   con `TICK=0,10` y `γ=0,9` eran 1,0 s; al bajar `TICK` a 0,05 pasó a **0,5 s**. El agente se
   volvió el doble de miope justo cuando el salto paga a ~0,5 s vista, que es lo que hace que
   "esperar y morir" compita con "saltar".

Corregido en la v3 (versión 4 del JSON, para no mezclar tablas con distinta semántica):
`allowed_actions` enmascara las acciones sin efecto (`far` → solo `none`; en el aire → sin
`jump`) y `gamma` sube a **0.95**, que recupera el horizonte de 1 s. El CSV ahora registra
`tick`, `period_s`, `crash_action`, `crash_type`, `crash_width` y `crash_distance`.

## Tercera iteración (00:09): la distancia en píxeles no era comparable

Con la máscara de acciones y `gamma=0.95`, la corrida `logs/qagentv3_20261210-000904.csv` (24
episodios) siguió atascada: `vmax` 8,00, 19 filas vivas de 48, y la tabla ya parecía correcta
(`far → none`, `near → none`, `close → jump`). El CSV, ahora instrumentado, mostró por qué:

| Dato | Valor | Lectura |
|---|---|---|
| `crash_action` | **duck 11 · none 9** · jump 4 | el agente moría **sin haber saltado** |
| `crash_distance` | −13 … 40 (mediana 29) | el choque no ocurre en 0: el hitbox del dino mide ~44 px |
| px por tick | 22,6 | con `TICK=0.05` el dino avanza ~22 px entre decisiones |
| banda `close` (44-70 px) | **1,2 ticks** | en la práctica no había decisión que tomar |
| banda `near` (70-150 px) | 3,5 ticks | ídem, muy pocas oportunidades |

Dos defectos de medir la cercanía en píxeles:

1. **`distance` incluye el ancho del dino.** El juego reporta `xPos - tRex.xPos`, de borde a
   borde: cuando el hueco real es 0, `distance` vale ~44 y el choque se declara en ~33. Con
   umbrales en píxeles, la banda útil queda comida por ese offset.
2. **El mismo umbral significa cosas distintas según la velocidad.** El salto dura un número
   fijo de *frames*, así que lo que decide si libra es el **tiempo hasta el contacto**. 120 px
   son 12 frames a velocidad 6,3 y 5,8 frames a 13: a una velocidad es "lejos" y a la otra
   "cerca", y con una sola frontera el agente no puede aprender un salto que sirva para ambas.

**Corrección (v3, versión 5 del JSON)**: el estado mide **frames hasta el contacto**,
`frames = max(0, distance − DINO_WIDTH) / speed`, con bandas `impact` ≤2, `close` ≤5,
`near` ≤10, `far` >10. La velocidad deja de ser una dimensión (queda normalizada dentro de
`frames`), así que la tabla son 6 tipos × 4 bandas × 2 de aire = **48 filas, todas
alcanzables**. En una simulación con la nueva clave el agente aprende a esperar en `far`/`near`
y saltar en `close`/`impact`, y deja de morir en el primer obstáculo.

## Cuarta iteración: `duck` en el aire cancelaba el salto

Comparando las 14 corridas, el rendimiento cae justo cuando crece la tabla:

| Versión | Filas | Mejor corrida | Mejor `vmax` |
|---|---:|---|---:|
| v1 (una clase de cactus, `near`/`far` en px) | 24 | `score` **1474**, 944 pasos | **12,41** |
| v2 (tres clases de cactus) | 48 | `score` 1265 → después ~400 | 11,72 → 8,24 |
| v3 anterior (tres cactus + bandas en frames) | 48 | ~350 | 8,0 |

Y la tabla de la última v3 mostró el fallo concreto, que no era la distancia:

```
cactus_1  close air -> duck   (duck +1,02, none +0,00)
cactus_2  close air -> duck   (duck +0,86, none +0,23)
```

**Agacharse en el aire cancela el salto**: el juego aplica `SPEED_DROP_COEFFICIENT` y el dino
cae de golpe. Como esas filas se aprenden después de saltar (el dino está en el aire con el
obstáculo cerca), el agente pulsaba `duck` a mitad de salto y se estrellaba contra el cactus
que acababa de esquivar. Encaja con los datos: **el 95 % de los choques** (37 de 39) tenían la
última acción en `none`/`duck` y solo 2 en `jump`.

Era un problema de acciones sin efecto, no de cercanía. `jump` en el aire tampoco hace nada
(el juego lo ignora), pero `duck` es activamente dañino y estaba disponible.

**Corrección (v3, versión 6 del JSON)**: se vuelve a la abstracción de la v1 —una sola clase
de cactus, `near`/`far` a 150 px, `low`/`high`, `ground`/`air`, y su receta `TICK=0.10`,
`gamma=0.9`, `P=−10`— y se conservan solo tres correcciones que **no** añaden filas:

1. En el aire solo se permite `none` (ni `duck`, que cancela el salto, ni `jump`, que se ignora).
2. En `far` solo se permite `none` (saltar ahí no cambia el estado y descoloca la fase del salto).
3. Fuera las 8 filas `bird_* | low`, que nunca se visitan: quedan **16 filas, todas alcanzables**.

En una simulación con la geometría real del salto (altura frente a la altura del cactus, y
`duck` en el aire cancelando el salto), la v3 nueva aprende exactamente la política de la v1
—`near`/`ground` → `jump`, `far` → `none`, aire → `none`— y sobrevive los 200 pasos del tope
desde el primer bloque, mientras la v1 sin máscaras se autosabotea y se queda en ~100-150.

Las ideas que **no** funcionaron quedan aquí como referencia: separar el cactus por tamaño o
por número de troncos, y medir la cercanía en frames hasta el contacto. Ambas son correctas en
teoría pero cuestan muestras por fila, y con episodios de 100-500 pasos cada fila nueva se paga
con un Q ruidoso. Cuando las partidas sean de miles de pasos, vale la pena reintentarlas.

## Correcciones aplicadas en la v3

[`QAgentV3`](../agents/q_learning_3.py) implementa los puntos 1, 2, 4 (parcial) y elimina las
filas muertas del hallazgo 2. Detalle en
[`q_learning.md`](./q_learning.md#v3-las-correcciones-del-diagnóstico).

| Hallazgo | Corrección en v3 |
|---|---|
| 1 y 2 (pájaros inalcanzables) | fuera las 12 filas `bird_* | low`: 54 filas, todas alcanzables |
| 3 (`cactus_group` mezcla anchos) | `cactus_1` / `cactus_2` / `cactus_3` por extensión horizontal |
| 3 y la falta de control de tiempo | banda `close` (≤70 px) además de `near` / `far` |
| 4 (postergar y morir rentable) | `RECOMMENDED_CRASH_PENALTY = -40` para `TICK=0.05`; hay que aplicarlo en `dino.py` |
| 6 (reinicios desde cero) | no es código: no borrar `learning/q_table_v3.json` |
| 7 (tasa de control) | pendiente: registrar `tick` y `period_s` en el CSV |
| 8 (`duck` = `none` en `far`) | no corregido; la banda `close` lo hace menos relevante |

## Qué arreglaría cada cosa

Ordenado por impacto esperado sobre "llegar más lejos", que es lo que falta:

1. **Dar control de tiempo al salto.** Hoy el agente salta en la primera muestra de `near`
   (≤150 px) y no tiene forma de decir "salta 30 px más tarde", que es justo lo que distingue
   librar un racimo de no librarlo. Opciones: añadir una banda `close` (p. ej. 40–110 px), que
   lleva la tabla a 72 filas, o bajar `NEAR_DISTANCE` a ~110–120 y comprobar si basta.
2. **Separar los racimos por número de cactus** (`cactus_2`, `cactus_3`, o bins de ancho), no
   solo "suelto vs racimo". Mientras un ancho no librable comparta fila con uno librable, el
   Q se vuelve negativo para todos.
3. **Alinear la recompensa con `TICK`**: al bajar `TICK` hay que bajar también el castigo
   (p. ej. `−40` con `TICK=0.05`), o mejor, dejar de premiar el paso del tiempo y premiar
   **obstáculos superados**. Esto ataca de raíz que `duck`/`none` sean rentables.
4. **No borrar la tabla entre corridas** y bajar `epsilon_decay` a ~0,98: con 36 filas útiles y
   episodios de ~200 pasos, 88 episodios no dan para visitarlo todo con ε llegando a 0,01 en el
   episodio 45.
5. **Registrar `TICK`, período real y el obstáculo del choque** en el CSV (ver abajo). Sin eso,
   los hallazgos 3, 4 y 7 quedan como hipótesis.

## Instrumentación necesaria

Para cerrar los puntos abiertos, el CSV debería llevar por episodio:

| Columna | De dónde sale |
|---|---|
| `tick` | constante de `dino.py` |
| `period_s` | `duration_s / steps` (ya calculable, pero explícito) |
| `crash_type` | `st.next.type` del último estado antes del choque |
| `crash_width` | `st.next.width` |
| `crash_distance` | `st.next.distance` |

Con `crash_width` se confirma de una vez si los choques se concentran en los racimos de 3
(`width=75`) y si `cactus_group` está mezclando casos librables con no librables. Con `period_s`
se descartan las corridas injugables antes de comparar.

## Reproducir este análisis

```python
import csv, glob, statistics as st

for f in sorted(glob.glob("logs/qagentv2_*.csv")):
    rows = list(csv.DictReader(open(f)))
    if not rows:
        continue
    pen = {round(float(r["reward"]) - (int(r["steps"]) - 1), 1) for r in rows}
    per = [float(r["duration_s"]) / int(r["steps"]) for r in rows]
    print(f"{f}  eps={len(rows)}  filas={float(rows[0]['filas_aprendidas']):.0f}"
          f"->{float(rows[-1]['filas_aprendidas']):.0f}  periodo={st.median(per):.3f}s"
          f"  vmax={max(float(r['top_speed']) for r in rows):.2f}  P={sorted(pen)}")
```

Y para ver qué filas están sin tocar:

```python
import json
q = json.load(open("learning/q_table_v2.json"))["q"]
vivas = {k for k, v in q.items() if any(v.values())}
print(len(vivas), "de", len(q), "| pájaros vivos:", {k for k in vivas if "bird" in k})
```
