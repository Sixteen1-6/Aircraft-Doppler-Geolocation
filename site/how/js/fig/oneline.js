// The one line of maths as a moving picture. An invented hour with two planes: for every place, both planes would draw
// a line in the picture of the sound. Where the lines lie on the bright ones, the sum is highest.
import {stage, calm, C, text, line, dot, plane, colour} from '../lib/stage.js';
import {h, readout} from '../lib/ui.js';
import {hear, at, where, random, clamp, mix} from '../lib/physics.js';

/** Lights up what belongs together: everything in home with the same data-piece, by mouse, finger or keyboard.
 *  change(name or null) is told what is lit. */
export function pieces(home, change = () => {}) {
  const all = [...home.querySelectorAll('[data-piece]')];
  let lit = null;
  const show = name => {
    if (name === lit) return;
    lit = name;
    for (const e of all) e.classList.toggle('on', e.dataset.piece === name);
    change(name);
  };
  const of = e => e.target.closest?.('[data-piece]')?.dataset.piece || null;
  home.addEventListener('pointerover', e => { if (e.pointerType === 'mouse') show(of(e)); });
  home.addEventListener('pointerleave', e => { if (e.pointerType === 'mouse') show(null); });
  home.addEventListener('click', e => show(of(e)));
  home.addEventListener('focusin', e => { if (of(e)) show(of(e)); });
}

// Two invented flights, straight and level, as tracks in metres.
const flight = (when, x, y, turn, v, z) => Array.from({length: 141}, (_, i) => {
  const t = i * 2 - 40, s = (t - when) * v;
  return [t, x + Math.sin(turn) * s, y + Math.cos(turn) * s, z];
});
const PLANES = [{track: flight(48, -900, 900, 1.05, 95, 800), f0: 118}, {track: flight(142, 1500, -300, -.35, 88, 700), f0: 104}];
const TRUE = [500, -500], T = [0, 200], F = [66, 186], NX = 300, NY = 130, HALF = 34, REACH = 3600;

const heard = place => PLANES.map(p => ({...hear(p.track, [...place, 5]), f0: p.f0}));
const mid = p => { let best = 1; for (let i = 1; i < p.g.length; i++) if (Math.abs(p.g[i] - 1) < Math.abs(p.g[best] - 1)) best = i; return p.t[best]; };

// The picture of the sound: noise, and a bright line for each plane as heard at the true place.
function sound() {
  const r = random(5), px = new Uint8Array(NX * NY), lines = heard(TRUE), mids = lines.map(mid);
  for (let i = 0; i < NX; i++) {
    const t = mix(...T, (i + .5) / NX), at0 = lines.map(l => l.f0 * at(l, t)), loud = mids.map(m => Math.exp(-(((t - m) / 42) ** 2)));
    for (let j = 0; j < NY; j++) {
      const f = mix(F[1], F[0], (j + .5) / NY), n = 26 + 34 * r() ** 3 * 2;
      const b = at0.reduce((s, a, k) => s + loud[k] * (150 + 90 * r()) * Math.exp(-(((f - a) / 1.7) ** 2)), 0);
      px[j * NX + i] = Math.min(255, n + b);
    }
  }
  return px;
}

export default function mount(root) {
  const px = sound(), image = colour(px, NX, NY), me = {x: -2300, y: 1500, lines: [], mids: [], parts: [0, 0], sum: 0};
  const bright = (t, f) => { const i = Math.floor((t - T[0]) / (T[1] - T[0]) * NX), j = Math.floor((F[1] - f) / (F[1] - F[0]) * NY); return i < 0 || j < 0 || i >= NX || j >= NY ? 0 : px[j * NX + i] / 255; };
  const mean = (l, m) => { let s = 0; for (let k = 0; k <= 68; k++) { const t = m - HALF + k * HALF / 34; s += bright(t, l.f0 * at(l, t)); } return s / 69; };
  const seen = document.createElement('canvas'), N = 160;     // the places tried so far: pinker where the sum was higher
  seen.width = seen.height = N;
  const paint = seen.getContext('2d'), im = paint.createImageData(N, N), pink = new Float32Array(N * N);
  const best = heard(TRUE).reduce((n, l) => n + mean(l, mid(l)), 0);
  let lit = null, mine = false, M = null, top = 0;

  function go(x, y) {
    me.x = clamp(x, -REACH, REACH); me.y = clamp(y, -REACH, REACH);
    me.lines = heard([me.x, me.y]); me.mids = me.lines.map(mid);
    me.parts = me.lines.map((l, k) => mean(l, me.mids[k])); me.sum = me.parts[0] + me.parts[1];
    top = Math.max(top, me.sum);
    const u = .1 + .9 * clamp((me.sum - .3) / (best - .3), 0, 1) ** 1.5, a = (me.x + REACH) / (2 * REACH) * N, b = (REACH - me.y) / (2 * REACH) * N;
    for (let j = Math.max(0, Math.floor(b - 10)); j < Math.min(N, b + 10); j++) for (let i = Math.max(0, Math.floor(a - 10)); i < Math.min(N, a + 10); i++) {
      const v = u * Math.exp(-((i - a) ** 2 + (j - b) ** 2) / 20), n = j * N + i;
      if (v > pink[n]) { pink[n] = v; im.data.set([255, 106, 169, 225 * v], 4 * n); }
    }
    paint.putImageData(im, 0, 0);
  }

  const box = h('div'), sum = readout('Sum of the two averages', 'you');
  root.append(box, h('div', {class: 'readouts'}, sum), h('figcaption', {}, 'An invented example with two planes. The place moves by itself. Drag it, and find where the sum is highest.'));
  const s = stage(box, {draw, auto: true, ratio: 1.85, narrow: .92, label: 'Left a map with two flights and a moving place. Right the picture of the sound with two bright lines, and the lines the planes would draw at that place.'});
  const words = () => sum.set(me.sum.toFixed(2), me.sum > .95 * best ? 'Here both lines lie on the bright ones.' : `highest so far: ${top.toFixed(2)}`);

  let lastWords = 0;
  function draw(g, w, H, t) {
    if (!mine && !calm.matches) {                             // wander over the map, and come by the true place each round
      const q = t * .45 + 2.3, far = 1500 * (1 - Math.cos(q)), turn = 2.5 - q * .77;
      go(TRUE[0] + far * Math.sin(turn), TRUE[1] + far * Math.cos(turn));
      if (performance.now() - lastWords > 250) { words(); lastWords = performance.now(); }
    }
    const small = w < 560, side = small ? H * .5 : H, P = small ? {x: 0, y: 0, w, h: H * .5} : {x: H, y: 0, w: w - H, h: H};
    M = small ? {x: (w - side) / 2, y: H * .5, s: side} : {x: 0, y: 0, s: side};
    const X = a => M.x + (a + REACH) / (2 * REACH) * M.s, Y = b => M.y + (REACH - b) / (2 * REACH) * M.s;
    const PX = a => P.x + (a - T[0]) / (T[1] - T[0]) * P.w, PY = f => P.y + (F[1] - f) / (F[1] - F[0]) * P.h;

    // the map
    g.save();
    g.beginPath(); g.rect(small ? 0 : M.x, M.y, small ? w : M.s, M.s); g.clip();
    g.fillStyle = C.sea; g.fillRect(0, M.y, small ? w : M.s, M.s);
    g.imageSmoothingEnabled = true;
    g.drawImage(seen, M.x, M.y, M.s, M.s);
    PLANES.forEach((p, k) => {
      line(g, p.track.map(q => [X(q[1]), Y(q[2])]), {width: 1.6, alpha: .7});
      const now = me.mids[k] + ((t * 9) % 60) - 30, [a, b] = where(p.track, now), [c, d] = where(p.track, now + 1);
      plane(g, X(a), Y(b), Math.atan2(c - a, d - b), {size: 24});
    });
    const big = ['answer', 'best'].includes(lit);
    dot(g, X(me.x), Y(me.y), big ? 11 : 8, C.you, C.ink);
    text(g, 'the place x', X(me.x) + (me.x > 1500 ? -15 : 15), Y(me.y) + 5, {color: C.you, bold: true, halo: C.sea, align: me.x > 1500 ? 'right' : 'left'});
    g.restore();

    // the picture of the sound and the two lines for this place
    g.imageSmoothingEnabled = true;
    g.globalAlpha = lit && lit !== 'picture' && lit !== 'mean' ? .72 : 1;
    g.drawImage(image, P.x, P.y, P.w, P.h);
    g.globalAlpha = 1;
    me.lines.forEach((l, k) => {
      const pts = [];
      for (let i = 0; i <= 60; i++) { const a = me.mids[k] - HALF + i * HALF / 30; pts.push([PX(a), PY(l.f0 * at(l, a))]); }
      g.save();
      g.beginPath(); g.rect(P.x, P.y, P.w, P.h); g.clip();
      if (lit === 'line' || lit === 'mean') line(g, pts, {color: C.you, width: 11, alpha: .35});
      line(g, pts, {color: C.you, width: 2.6});
      const [x, y] = pts[34];
      text(g, me.parts[k].toFixed(2), clamp(x + 12, P.x + 8, P.x + P.w - 44), clamp(y - 2, P.y + 46, P.y + P.h - 12), {size: lit === 'sum' || lit === 'mean' ? 19 : 15, head: true, color: C.you, halo: C.bg});
      g.restore();
    });
    text(g, 'The picture of the sound', P.x + 14, P.y + 22, {color: lit === 'picture' ? C.ink : C.soft, halo: C.bg});
    text(g, 'The map', small ? 14 : M.x + 14, M.y + 22, {color: C.soft, halo: C.sea});
    if (!small) { g.fillStyle = C.bg; g.fillRect(P.x - 1, 0, 2, H); }
  }
  s.handle({
    label: 'The place', hint: true, at: () => M ? [M.x + (me.x + REACH) / (2 * REACH) * M.s, M.y + (REACH - me.y) / (2 * REACH) * M.s] : [0, 0],
    value: () => `sum ${me.sum.toFixed(2)}`,
    move: (x, y) => { mine = true; go((x - M.x) / M.s * 2 * REACH - REACH, REACH - (y - M.y) / M.s * 2 * REACH); words(); },
  });
  if (calm.matches) go(TRUE[0] - 900, TRUE[1] + 700); else go(me.x, me.y);
  words();
  pieces(root.closest('section'), name => { lit = name; s.redraw(); });
}
