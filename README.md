# dino-code

Experimento: leer el estado del juego del dinosaurio de Chrome desde fuera, con Selenium.

[`dino.py`](./dino.py) abre Chrome en `chrome://dino/`, arranca la partida con la barra
espaciadora, muestra el estado del juego en consola y en un HUD superpuesto, y reinicia
cuando el dino choca.

## Uso

```bash
python3 -m venv .venv
./.venv/bin/pip install -r requirements.txt

./.venv/bin/python dino.py        # actualiza cada 250 ms
./.venv/bin/python dino.py 100    # actualiza cada 100 ms
```

Salida típica:

```
# chrome 158.0.8127.108 · chrome://dino/
[ 5.14s] RUN   score=   43  dist= 1739  v= 6.62  obs=2  dino=(25,93)  ink= 1412  <- cactusSmall a 130px
[ 5.65s] CRASH score=   46  dist= 1838  v= 6.65  obs=2  dino=(25,93)  ink=  332  <- cactusSmall a 34px
```

## De dónde sale la información

- El sondeo en JS vive en [`dino_probe.js`](./dino_probe.js); [`dino_state.py`](./dino_state.py)
  lo lee al arrancar y lo ejecuta con `driver.execute_script(...)`. El mismo archivo atiende
  tres acciones: `"ready"` (espera a que cargue el juego), `"state"` (estado actual) y
  `"overlay"` (HUD de depuración sobre el canvas, refrescado a 60 fps con
  `requestAnimationFrame`).
- [`dino_state.py`](./dino_state.py) concentra todo lo relativo al estado: carga el script
  de sondeo y expone sus cuatro acciones, `wait_ready` (esperar a que cargue el juego),
  `read_state` (leer el estado), `show_overlay` (inyectar el HUD) y `format_state`
  (formatearlo para consola). [`dino.py`](./dino.py) queda con el control del navegador:
  abrir Chrome, pulsar teclas y el bucle de muestreo.
- **Estado del juego**: la página deja el runner en un binding léxico global `Runner`
  (la clase), con el singleton en `Runner.getInstance()` — en versiones anteriores,
  `Runner.instance_`. De ahí se leen `playing`, `crashed`, `paused`, la velocidad, la
  distancia, el récord y la lista `horizon.obstacles` (tipo, `xPos`, ancho) que usa el
  juego para detectar colisiones.
- **Canvas**: se leen los píxeles (`getImageData`) de la franja de 60–180 px delante
  del dino y se cuentan los píxeles oscuros (`ink`). En esa franja solo cabe un
  obstáculo, así que `ink > 0` equivale a "hay algo dibujado delante"; compararlo con
  `obs=...`/`<- cactus... a Npx` verifica que lo pintado coincide con el estado interno.
- La navegación lanza `net::ERR_INTERNET_DISCONNECTED` porque `chrome://dino/` *es* la
  página de error offline de Chrome; el script ignora esa excepción y sigue.

## Notas

- No se usa `chromedriver` a mano: Selenium Manager resuelve el driver.
- Al chocar (o si el juego queda en pausa) el script pulsa espacio para reintentar.
- El muestreo es indefinido; `Ctrl+C` imprime el resumen y cierra Chrome.
- El único parámetro es la tasa de actualización en milisegundos (default 250).
