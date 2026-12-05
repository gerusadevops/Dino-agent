# dino-code

Experimento: leer el estado del juego del dinosaurio de Chrome desde fuera, con Selenium.

[`dino.py`](./dino.py) abre Chrome en `chrome://dino/`, arranca la partida con la barra
espaciadora y muestra el estado del juego en consola, reiniciando cuando el dino choca.

## Uso

```bash
python3 -m venv .venv
./.venv/bin/pip install -r requirements.txt

./.venv/bin/python dino.py -i 1                   # indefinido, 1 muestra por segundo
./.venv/bin/python dino.py -t 60 -i 0.1    # limitado a 60 s, 10 muestras/s
./.venv/bin/python dino.py -i 1 --keep-open  # al cortar con Ctrl+C, Chrome queda abierto
```

Salida típica:

```
# chrome 158.0.8127.108 · chrome://dino/
[ 5.14s] RUN   score=   43  dist= 1739  v= 6.62  obs=2  dino=(25,93)  ink= 1412  <- cactusSmall a 130px
[ 5.65s] CRASH score=   46  dist= 1838  v= 6.65  obs=2  dino=(25,93)  ink=  332  <- cactusSmall a 34px
```

## De dónde sale la información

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
- `-t 0` (default) muestrea indefinidamente; `Ctrl+C` imprime el resumen y cierra Chrome.
- `--keep-open` deja la ventana abierta al salir. Internamente necesita
  `detach` + `driver.service.stop()`: con `driver.quit()` Chrome se cerraría igual.
