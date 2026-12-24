// The last act of "The places left" (left.js): one long dive, from the whole country to the last 400 metres around the microphone.
import {C, text, pin} from '../lib/stage.js';
import {mix} from '../lib/physics.js';
import {json} from '../lib/data.js';
import {GROUND, LAND, kept, still, lay, glowing, slow, part} from './night.js';
import {closer, northeast, piece, shade, dust} from './left-map.js';

const RAD = Math.PI / 180, UNIT = 4900.8;                     // m in one unit of the country's map
const FOUND = [39, -99], MID = [19.5, -49.5];                 // m east and north of the microphone: the program's answer, and what the camera goes to
const LAST = 400;                                             // m across at the end
const START = .8, DIVE = 7, END = START + DIVE;               // s
// names on the map: m east and north, and between which widths of the picture (m) they show
const NAMES = [['New York', -40500, -18000, 700e3, 110e3], ['Long Island', 11000, -9500, 230e3, 16e3], ['Oyster Bay', -1300, 500, 11e3, 1500]];

/** Where a place lies on the 975 x 610 map: Albers' projection, as in site/tools/day.py. */
function albers(lat, lon) {
  const a = Math.sin(29.5 * RAD), n = (a + Math.sin(45.5 * RAD)) / 2, c = 1 - a * a + 2 * n * a;
  const raw = (lat, lon) => { const r = Math.sqrt(c - 2 * n * Math.sin(lat * RAD)) / n; return [r * Math.sin(n * lon * RAD), -r * Math.cos(n * lon * RAD)]; };
  const [x, y] = raw(lat, lon + 96), [u, v] = raw(38.7, -.6);
  return [487.5 + 1300 * (x - u), 305 - 1300 * (y - v)];
}

// The coast in the data is a chain of straight pieces. Cutting off its corners twice makes it a coast again (as in sea.js).
function round(ring) {
  let pts = ring.slice(String(ring[0]) === String(ring.at(-1)) ? 1 : 0);
  for (let n = 0; n < 2; n++) pts = pts.flatMap(([x, y], i) => {
    const [a, b] = pts[(i + 1) % pts.length], u = Math.min(.25, 350 / Math.hypot(a - x, b - y));
    return [[mix(x, a, u), mix(y, b, u)], [mix(x, a, 1 - u), mix(y, b, 1 - u)]];
  });
  return pts;
}

// How far down the dive is, 0 to 1: it gathers speed, runs steadily, and slows down for the landing.
function glide(u) {
  const a = .22, b = .42, v = 1 / (1 - a / 2 - b / 2);
  return u < a ? v * u * u / 2 / a : u < 1 - b ? v * (u - a / 2) : 1 - v * (1 - u) ** 2 / 2 / b;
}

export async function dive({spots, top, land}) {
  const [{land: rings, origin}, coast] = await Promise.all([json('planes.json'), northeast()]);
  const onMap = (e, n) => albers(origin[0] + n / 110950, origin[1] + e / (111320 * Math.cos(origin[0] * RAD)));
  const o = onMap(0, 0), east = onMap(1000, 0).map((v, i) => (v - o[i]) / 1000), north = onMap(0, 1000).map((v, i) => (v - o[i]) / 1000);
  const metres = new DOMMatrix([...east, ...north, ...o]), up = new DOMMatrix([1 / UNIT, 0, 0, -1 / UNIT, 0, 0]).multiply(new DOMMatrix([...east, ...north, 0, 0]).inverse());
  const pieces = [coast, piece(rings.map(round), [-32500, -25500, 32500, 21500], metres, 6)], goal = metres.transformPoint({x: MID[0], y: MID[1]});
  const other = top.find(p => p.third && p.km > 1);

  // The camera goes to the middle between the microphone and the answer. On the way it turns, until north is up.
  const flight = kept(V => {
    const steps = Math.log2(V.free / LAST * UNIT / V.k), x0 = V.x0 + V.k * goal.x, y0 = V.y0 + V.k * goal.y;
    const view = e => {
      const k = V.k * 2 ** (e * steps), turn = slow(part(e, .3, .5)), home = slow(part(e, 0, .55));
      const a = k * mix(1, up.a, turn), b = k * mix(0, up.b, turn), c = k * mix(0, up.c, turn), d = k * mix(1, up.d, turn);
      return new DOMMatrix([a, b, c, d, mix(x0, V.free / 2, home) - a * goal.x - c * goal.y, mix(y0, V.h / 2, home) - b * goal.x - d * goal.y]);
    };
    return {view, map: closer(land, pieces, V, view, steps)};
  });
  const before = still((g, V) => { lay(g, V, V.sheet); dust(g, V, flight(V).view(0), spots); });

  return {
    long: END + 2.4,
    label: 'A dive from the map of the United States to Long Island and on to the last 400 metres. The answer lies 110 metres from the real microphone.',
    count: t => t < END + .3 ? '2' : `${Math.round(110 * slow(part(t, END + .3, 1.2)))} m`,
    words: t => t < END + .3 ? 'places left' : 'from the microphone',
    draw(g, V, t) {
      const {view, map} = flight(V), e = glide(part(t, START, DIVE)), m = view(e), at = m.multiply(metres), scale = Math.hypot(at.a, at.b), across = V.free / scale;
      const spot = (x, y) => { const q = at.transformPoint({x, y}); return [q.x, q.y]; }, p = m.transformPoint({x: other.x, y: other.y}), thin = part(across, 12e3, 60e3);
      if (e) { map.draw(g, e); if (thin) dust(g, V, m, spots, .2 * thin); } else { lay(g, V, before(V)); map.ready(); }
      grid(g, V, spot, scale, across);
      shade(g, V, 40 * e);
      for (const [name, x, y, from, to] of NAMES) {
        const on = Math.min(1 - part(across, .7 * from, .3 * from), part(across, to, .5 * to));
        g.globalAlpha = .85 * on;
        if (on) text(g, name, ...spot(x, y), {size: V.small ? 13 : 15, color: C.soft, align: 'center', halo: LAND});
      }
      g.globalAlpha = 1;
      if (p.x > -20) glowing(g, p.x, p.y, V.small ? 3.6 : 5.5);
      marks(g, V, spot(0, 0), spot(...FOUND), across, t);
      bar(g, V, scale);
    },
  };
}

// Lines every 100 km, 10 km, 1 km and 100 m: each set comes out of the night as it opens up.
function grid(g, V, spot, scale, across) {
  g.strokeStyle = '#8fbdf5'; g.lineWidth = 1;
  for (const step of [1e5, 1e4, 1e3, 100]) {
    const gap = step * scale, n = Math.ceil(1.3 * across / step), l = n * step;
    if (gap < 24 || gap > 3 * V.w) continue;
    g.globalAlpha = .1 * part(gap, 24, 160);
    g.beginPath();
    for (let i = -n; i <= n; i++) { g.moveTo(...spot(i * step, -l)); g.lineTo(...spot(i * step, l)); g.moveTo(...spot(-l, i * step)); g.lineTo(...spot(l, i * step)); }
    g.stroke();
  }
  g.globalAlpha = 1;
}

function marks(g, V, mic, it, across, t) {
  const on = slow(1 - part(across, 1600, 1600)), long = slow(part(t, END + .3, 1.2)), size = V.small ? 13 : 15;
  if (long) {
    pitch(g, V, mic, it, part(t, END + 1.4, .8));
    g.strokeStyle = C.know; g.lineWidth = 1.5; g.setLineDash([2, 5]); g.lineCap = 'round';
    g.beginPath(); g.moveTo(...mic); g.lineTo(mix(mic[0], it[0], long), mix(mic[1], it[1], long)); g.stroke();
    g.setLineDash([]); g.lineCap = 'butt';
  }
  glowing(g, ...it, V.small ? 4.5 : 6.5);
  if (on) pin(g, ...mic, {size: on * (V.small ? .9 : 1.1), color: C.know, edge: GROUND});
  g.globalAlpha = slow(part(t, END - .3, .6));
  text(g, 'the microphone', mic[0] + 18, mic[1] - 20, {size, bold: true, halo: LAND});
  text(g, 'the answer', it[0] + 16, it[1] + 5, {size, bold: true, color: C.you, halo: LAND});
  g.globalAlpha = 1;
}

// A football pitch of 105 by 68 metres lies between the two, for comparison.
function pitch(g, V, a, b, on) {
  if (!on) return;
  const k = V.free / LAST, box = (x, y, w, h) => g.strokeRect(k * x, k * y, k * w, k * h);
  g.save(); g.globalAlpha = .34 * on; g.strokeStyle = C.know; g.lineWidth = 1;
  g.translate((a[0] + b[0]) / 2, (a[1] + b[1]) / 2); g.rotate(Math.atan2(b[1] - a[1], b[0] - a[0]));
  box(-52.5, -34, 105, 68); box(-52.5, -20.2, 16.5, 40.3); box(36, -20.2, 16.5, 40.3);
  g.beginPath(); g.moveTo(0, -34 * k); g.lineTo(0, 34 * k); g.moveTo(9.15 * k, 0); g.arc(0, 0, 9.15 * k, 0, 6.2832); g.stroke();
  g.restore();
}

// A scale bar, as long as the next round number of metres.
function bar(g, V, scale) {
  const most = (V.small ? 90 : 130) / scale, p = 10 ** Math.floor(Math.log10(most)), m = most / p >= 5 ? 5 * p : most / p >= 2 ? 2 * p : p;
  const x = V.small ? 18 : 26, y = V.h - (V.small ? 26 : 28);
  g.strokeStyle = C.know; g.lineWidth = 1.5;
  g.beginPath(); g.moveTo(x, y - 5); g.lineTo(x, y); g.lineTo(x + m * scale, y); g.lineTo(x + m * scale, y - 5); g.stroke();
  text(g, m < 1000 ? `${m} m` : `${(m / 1000).toLocaleString('en-GB')} km`, x + 1, y - 11, {size: 13, halo: GROUND});
}
