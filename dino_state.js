// Sonda del juego del dinosaurio de Chrome.
//
// `dino_state.py` la envía con driver.execute_script(_STATE_JS, action): el cuerpo de
// este archivo se evalúa como el cuerpo de una función, así que puede usar
// `return` y leer el argumento en `arguments[0]`. Acciones:
//   "ready"   -> true cuando el Runner y el canvas ya existen.
//   "state"   -> estado actual del juego (default).
//   "overlay" -> inyecta un HUD que se refresca solo con requestAnimationFrame.

const action = arguments[0] || 'state';

if (action === 'ready') {
  return typeof Runner !== 'undefined'
    && !!document.querySelector('canvas.runner-canvas');
}

function getRunner() {
  // `Runner` es un binding léxico de nivel superior: existe, pero no vive en `window`.
  const R = typeof Runner !== 'undefined' ? Runner : null;
  return R && (R.getInstance ? R.getInstance() : R.instance_);
}

function readState() {
  const r = getRunner();
  if (!r) return null;

  const canvas = r.canvas;
  const scale = r.dimensions.width ? canvas.width / r.dimensions.width : 1;
  const obstacles = (r.horizon.obstacles || []).map(function (o) {
    const cfg = o.typeConfig || {};
    return {
      type: cfg.type || 'obstacle',
      x: Math.round(o.xPos),
      y: typeof o.yPos === 'number' ? Math.round(o.yPos) : null,
      width: Math.round(o.width),
      height: typeof cfg.height === 'number' ? cfg.height : null,
      // El pterodáctilo vuela a una de varias alturas: su `typeConfig.yPos` es un array.
      variableY: Array.isArray(cfg.yPos)
    };
  });
  const next = obstacles.length
    ? obstacles.reduce(function (a, b) { return b.x < a.x ? b : a; })
    : null;

  // Tinta (píxeles oscuros) en la franja de 60-180 px delante del dino: allí solo
  // puede haber un obstáculo (las nubes y el suelo quedan fuera de la franja).
  const band = {
    x: Math.round((r.tRex.xPos + 60) * scale),
    y: Math.round(60 * scale),
    w: Math.round(120 * scale),
    h: Math.round(65 * scale)
  };
  let ink = -1;
  try {
    const img = canvas.getContext('2d').getImageData(band.x, band.y, band.w, band.h).data;
    ink = 0;
    for (let i = 0; i < img.length; i += 4) {
      if (img[i + 3] > 0 && img[i] < 120) ink++;
    }
  } catch (e) {
    ink = -1;
  }

  return {
    playing: r.playing,
    crashed: r.crashed,
    paused: r.paused,
    activated: r.activated,
    score: r.distanceMeter && r.distanceMeter.getActualDistance
      ? r.distanceMeter.getActualDistance(r.distanceRan)
      : null,
    distance: Math.round(r.distanceRan),
    speed: Math.round(r.currentSpeed * 100) / 100,
    best: r.distanceMeter && r.distanceMeter.getActualDistance
      ? r.distanceMeter.getActualDistance(r.highestScore || 0)
      : null,
    dino: {
      x: Math.round(r.tRex.xPos),
      y: Math.round(r.tRex.yPos),
      jumping: r.tRex.jumping,
      ducking: r.tRex.ducking
    },
    obstacles: obstacles,
    next: next,
    ink: ink
  };
}

function formatState(st) {
  if (!st) return 'sin estado del juego';
  const status = st.crashed ? 'CRASH'
    : st.paused ? 'PAUSA'
    : !st.playing ? 'IDLE'
    : st.activated ? 'RUN' : 'INIT';
  const dino = st.dino;
  let extra = dino.jumping ? ' saltando' : '';
  extra += dino.ducking ? ' agachado' : '';
  let threat = '';
  if (st.next) {
    const alt = st.next.variableY && st.next.y !== null ? ' y=' + st.next.y : '';
    threat = '  <- ' + st.next.type + alt + ' a ' + (st.next.x - dino.x) + 'px';
  }
  return status.padEnd(5) +
    ' score=' + String(st.score).padStart(5) +
    '  dist=' + String(st.distance).padStart(5) +
    '  v=' + String(st.speed).padStart(5) +
    '  obs=' + st.obstacles.length +
    '  dino=(' + dino.x + ',' + dino.y + ')' + extra +
    '  ink=' + String(st.ink).padStart(5) + threat;
}

function startOverlay() {
  const id = '__dino_debug_overlay__';
  let el = document.getElementById(id);
  if (!el) {
    el = document.createElement('div');
    el.id = id;
    el.style.cssText = 'position:fixed;top:8px;left:8px;z-index:2147483647;' +
      'pointer-events:none;font:12px/1.45 monospace;color:#0f0;' +
      'background:rgba(0,0,0,.7);padding:6px 8px;border-radius:4px;white-space:pre;';
    document.body.appendChild(el);
  }
  cancelAnimationFrame(el.__dinoRaf || 0);
  const tick = function () {
    el.textContent = formatState(readState());
    el.__dinoRaf = requestAnimationFrame(tick);
  };
  tick();
  return true;
}

if (action === 'overlay') {
  return startOverlay();
}

if (action !== 'state') {
  throw new Error('acción desconocida: ' + action);
}

return readState();
