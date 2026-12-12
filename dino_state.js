// Probe for the Chrome dinosaur game.
//
// `dino_state.py` sends it with driver.execute_script(_STATE_JS, action): this file's body
// is evaluated as a function body, so it may use `return` and read its argument from
// `arguments[0]`. Actions:
//   "ready"   -> true once the Runner and the canvas exist.
//   "state"   -> current game state (default).
//   "overlay" -> inject a HUD that refreshes itself with requestAnimationFrame; its first
//                line shows the optional arguments: agent name, tick, alive reward and
//                crash penalty.

const action = arguments[0] || 'state';
const agentName = typeof arguments[1] === 'string' ? arguments[1] : '';
const agentTick = typeof arguments[2] === 'number' ? arguments[2] : null;
const aliveReward = typeof arguments[3] === 'number' ? arguments[3] : null;
const crashPenalty = typeof arguments[4] === 'number' ? arguments[4] : null;

if (action === 'ready') {
  return typeof Runner !== 'undefined'
    && !!document.querySelector('canvas.runner-canvas');
}

function getRunner() {
  // `Runner` is a top-level lexical binding: it exists, but it does not live on `window`.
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
      // The pterodactyl flies at one of several heights: its `typeConfig.yPos` is an array.
      variableY: Array.isArray(cfg.yPos)
    };
  });
  const next = obstacles.length
    ? obstacles.reduce(function (a, b) { return b.x < a.x ? b : a; })
    : null;

  // Ink (dark pixels) in the 60-180 px band ahead of the dino: only an obstacle can be
  // there (clouds and the ground fall outside the band).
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

function signed(value) {
  return (value > 0 ? '+' : '') + value;
}

function formatState(st, name, tickSeconds, reward, penalty) {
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
  const titleParts = [];
  if (name) titleParts.push('agente ' + name);
  if (typeof tickSeconds === 'number' && isFinite(tickSeconds)) {
    titleParts.push('tick=' + tickSeconds + 's');
  }
  if (typeof reward === 'number' && isFinite(reward)) {
    titleParts.push('reward=' + signed(reward));
  }
  if (typeof penalty === 'number' && isFinite(penalty)) {
    titleParts.push('castigo=' + signed(penalty));
  }
  const title = titleParts.length ? titleParts.join(' · ') + '\n' : '';
  return title + status.padEnd(5) +
    ' score=' + String(st.score).padStart(5) +
    '  v=' + String(st.speed).padStart(5) +
    '  obs=' + st.obstacles.length +
    '  dino=(' + dino.x + ',' + dino.y + ')' + extra +
    threat;
}

function startOverlay(name, tickSeconds, reward, penalty) {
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
  el.__dinoAgent = name || '';
  el.__dinoTick = tickSeconds;
  el.__dinoReward = reward;
  el.__dinoPenalty = penalty;
  cancelAnimationFrame(el.__dinoRaf || 0);
  const tick = function () {
    el.textContent = formatState(readState(), el.__dinoAgent, el.__dinoTick,
      el.__dinoReward, el.__dinoPenalty);
    el.__dinoRaf = requestAnimationFrame(tick);
  };
  tick();
  return true;
}

if (action === 'overlay') {
  return startOverlay(agentName, agentTick, aliveReward, crashPenalty);
}

if (action !== 'state') {
  throw new Error('acción desconocida: ' + action);
}

return readState();
