// How well each pair of speed and distance explains plane 1's points, with the best moment and own note for each pair.
import {stage, C, text, line, dot, axes, lut, colour} from '../lib/stage.js';
import {readout, h} from '../lib/ui.js';
import {fitPass, clamp, mix} from '../lib/physics.js';
import {json} from '../lib/data.js';

const V = [90, 190], D = [1000, 15000], NX = 48, NY = 42;
const loose = d => .15 + 350 / d;                             // flyby/sweep.py: how far the logarithms of the steepest falls may be apart

/** How steeply the note falls at its steepest, for a plane at v metres a second that passes d metres away: v²/d times what the
 *  sound's own travelling adds. */
function steep(v, d) {
  const b = v / 343, s = (Math.sqrt(9 - 8 * b * b) - 3) / (2 * b);                    // the sine of the direction in which it is steepest
  return v * v / d * (1 - s * s) ** 1.5 / (1 + b * s) ** 2;
}
/** The speed at which a plane d metres away makes a fall as steep as k. */
function speedAt(k, d) {
  let low = 5, high = 340;
  for (let i = 0; i < 24; i++) { const v = (low + high) / 2; if (steep(v, d) < k) low = v; else high = v; }
  return low;
}

export default async function mount(root) {
  const p = (await json('planes.json')).planes[0], all = p.heard.map(([t, f]) => [t - p.closest, f]), pts = all.filter((_, i) => i % 5 === 0);
  const best = fitPass(all, {v: 120, d: 5000, f0: 115, tc: -15}), you = {v: 120, d: 9000};      // the same best pair as in the picture above
  const grid = new Float32Array(NX * NY).fill(NaN), px = new Uint8Array(NX * NY);
  const misfit = (v, d) => fitPass(pts, {v, d, f0: best.f0, tc: best.tc + (best.d - d) / 343}, {fixed: ['v', 'd'], steps: 7, soft: 0}).rms;
  const least = misfit(best.v, best.d), as = steep(best.v, best.d), far = Array.from({length: 57}, (_, i) => D[0] + i * 250);
  const edge = side => far.map(d => [speedAt(as * Math.exp(side * loose(d)), d), d]), edges = [edge(-1), edge(1)];       // as steep as the heard line
  let picture = null, B = null;

  const box = h('div');
  root.append(box);
  const s = stage(box, {ratio: 1.25, narrow: 1.05, draw, label: 'Map of how well speed and distance fit together: a long narrow strip from slow and close to fast and far.'});
  function draw(g, w, h) {
    const P = {x: 52, y: 34, w: w - 68, h: h - 84};
    if (picture) { g.imageSmoothingEnabled = true; g.drawImage(picture, P.x, P.y, P.w, P.h); }
    B = axes(g, {...P, tr: V, fr: D, fy: y => y / 1000, yName: 'Closest distance, km', xName: 'Speed, m/s', grid: false});
    g.save();
    g.beginPath(); g.rect(P.x, P.y, P.w, P.h); g.clip();
    for (const e of edges) line(g, e, {X: B.X, Y: B.Y, color: C.ink, width: 1.5, dash: [5, 5]});
    g.restore();
    const y = B.Y(12600), x = B.X(speedAt(as * Math.exp(-loose(12600)), B.F(y + 18))) - 10;                    // beside the upper edge
    text(g, 'as steep as', x, y, {size: 12, align: 'right', halo: C.bg});
    text(g, 'the heard line', x, y + 16, {size: 12, align: 'right', halo: C.bg});
    dot(g, B.X(best.v), B.Y(best.d), 5, C.ink, C.bg);
    text(g, 'best', B.X(best.v) - 10, B.Y(best.d) - 6, {bold: true, align: 'right', halo: C.bg});
    dot(g, B.X(you.v), B.Y(you.d), 10, C.you, C.ink);
  }
  const off = readout('This pair is off by', 'you'), k = readout('v²/d', 'you');
  root.append(h('div', {class: 'readouts'}, off, k), h('figcaption', {}, 'For each pair we take the own note and the moment that fit best. '
    + `Stray points count in full here, so even the best pair is ${least.toFixed(1)} Hz off.`));
  const show = () => {
    const r = misfit(you.v, you.d);
    off.set(`${r.toFixed(1)} Hz`, `${you.v.toFixed(0)} m/s, ${(you.d / 1000).toFixed(1)} km`);
    k.set(`${(you.v ** 2 / you.d).toFixed(1)} m/s²`, `best pair: ${(best.v ** 2 / best.d).toFixed(1)}`);
  };
  s.handle({
    at: () => B ? [B.X(you.v), B.Y(you.d)] : [0, 0], label: 'A pair of speed and distance', hint: true,
    value: () => `${you.v.toFixed(0)} m/s, ${(you.d / 1000).toFixed(1)} km, off by ${misfit(you.v, you.d).toFixed(1)} hertz`,
    move: (x, y) => { you.v = clamp(B.T(x), V[0] + 3, V[1] - 3); you.d = clamp(B.F(y), D[0] + 300, D[1] - 400); show(); },
  });
  show();

  const table = lut([[0, 10, 40, 80], [.35, 52, 46, 98], [.75, 178, 72, 130], [1, 255, 176, 209]]);
  let i = 0;
  const some = () => {                                        // a few at a time, so the page stays quick
    const t0 = performance.now();
    while (i < NX * NY && performance.now() - t0 < 10) {
      const v = mix(...V, (i % NX + .5) / NX), d = mix(D[1], D[0], (Math.floor(i / NX) + .5) / NY);
      grid[i] = misfit(v, d);
      px[i] = 255 * Math.exp(-((Math.max(0, grid[i] - least) / .9) ** 1.2));
      i++;
    }
    picture = colour(px, NX, NY, table);
    s.redraw();
    if (i < NX * NY) requestAnimationFrame(some);
  };
  requestAnimationFrame(some);
}
