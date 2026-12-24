// Which places could have heard this flight like this? A microphone to drag, the curve it would hear next to the
// measured one, and all places at once: with the start of the recording known, and with only the date known.
import {stage, C, text, line, dot, plane, pin, axes, colour, calm} from '../lib/stage.js';
import {row, choice, button, toggle, tries, says, tells, h} from '../lib/ui.js';
import {hear, compare, nearest, clamp, clock, ease, median} from '../lib/physics.js';
import {view, coast, scale} from '../lib/maps.js';
import {json} from '../lib/data.js';
import {byHand} from '../stamps.js';
import {HEARD, MIC, NAMES, moving, bars, square, touch} from './side.js';

const STEP = 4, REACH = 45;                                   // start times are tried every 4 s, up to 45 steps (3 minutes) either way
const NX = 96, NY = 69, SOFT = 3.7;                           // the grid of places, and how fast the colour fades with the misfit, Hz
const FITS = [1.3, 3];                                        // Hz off: up to the first a place fits, up to the second it is close
const PINK = Uint8ClampedArray.from({length: 1024}, (_, i) => [255, 106, 169, 225 * ((i >> 2) / 255) ** .9][i & 3]);

/** The measured points on an even grid of time, and room for the answers. */
function prepare(p, i) {
  const t0 = p.heard[0][0], n = Math.floor((p.heard.at(-1)[0] - t0) / STEP) + 1, f = [], j = [];
  for (let k = 0; k < n; k++) {
    const near = p.heard.filter(([t]) => Math.abs(t - t0 - k * STEP) <= STEP / 2).map(q => q[1]);
    if (near.length) { f.push(median(near)); j.push(k); }
  }
  return {
    ...p, i, t0, n, f: Float64Array.from(f), j: Int16Array.from(j), g: new Float64Array(n + 2 * REACH),
    off: new Float32Array(NX * NY * (2 * REACH + 1)), done: 0, floor: i ? 1.7 : .92, best: new Float32Array(NX * NY), wide: -1, picture: null, tried: [],
  };
}

/** How far off the points are (rms, Hz) at one place, for every start time: later by (s - REACH) * STEP seconds. */
function misfits(p, x, y, out, from = 0) {
  const c = hear(p.track, [x, y, MIC]), {g, f, j, n} = p;
  for (let k = 0, a = 1; k < g.length; k++) {
    const t = p.t0 + (k - REACH) * STEP;
    while (a < c.t.length - 1 && c.t[a] < t) a++;
    g[k] = c.g[a - 1] + (c.g[a] - c.g[a - 1]) * clamp((t - c.t[a - 1]) / (c.t[a] - c.t[a - 1]), 0, 1);
  }
  let ff = 0;
  for (let k = 0; k < f.length; k++) ff += f[k] * f[k];
  for (let s = 0; s <= 2 * REACH; s++) {                       // the plane's own note that suits the points best drops out
    let fg = 0, gg = 0;
    for (let k = 0; k < f.length; k++) { const e = g[j[k] + s]; fg += f[k] * e; gg += e * e; }
    out[from + s] = Math.sqrt(Math.max(0, ff - fg * fg / gg) / f.length);
  }
}
/** The box round words that begin (side 1) or end (side -1) at x, y: [left, top, right, bottom]. */
const around = (x, y, side, long) => [side > 0 ? x : x - long, y - 13, side > 0 ? x + long : x, y + 4];
// floor: what is left at the best place of all, the noise of the points themselves.
const bright = (p, off) => Math.exp(-Math.max(0, off * off - p.floor * p.floor) / (SOFT * SOFT));

export default async function mount(root) {
  const {planes, land, box} = await json('planes.json');
  const flights = planes.slice(0, 2).map(prepare), one = new Float32Array(2 * REACH + 1);
  const mic = {x: 11500, y: -6500};
  let p = flights[1], date = false, filled = false, why = false, now = null, V = null, M = null, ring = null, spread = 0, job = 0;

  listen();
  const host = h('div');
  root.classList.add('hold');
  root.append(host);
  const s = stage(host, {ratio: 2.02, narrow: .67, draw, label: 'Left, a map with one flight and a microphone to move. Right, the curve heard there next to the measured one.'});

  // ---- what the microphone hears where it stands now
  function listen() {
    misfits(p, mic.x, mic.y, one);
    let k = REACH;
    if (date) for (let i = 0; i <= 2 * REACH; i++) if (one[i] < one[k]) k = i;
    let late = (k - REACH) * STEP;
    if (date && k > 0 && k < 2 * REACH) {                      // between two steps: the bottom of the parabola
      const [a, b, c] = [one[k - 1], one[k], one[k + 1]], q = a - 2 * b + c;
      if (q > 0) late += STEP * clamp((a - c) / q / 2, -.5, .5);
    }
    const heard = p.heard.map(([t, f]) => [t + late, f]), at = [mic.x, mic.y, MIC];
    now = {...compare(p.track, heard, at), late, close: nearest(p.track, at), glow: bright(p, one[k])};
  }

  // ---- the drawing
  function draw(g, w, h) {
    const small = w < 560;
    M = small ? {w, h: h * .54} : {w: w * .62, h};
    V = view(box, M.w, M.h);
    g.save();
    g.beginPath(); g.rect(0, 0, M.w, M.h); g.clip();
    map(g, small);
    g.restore();
    const R = small ? {x: 42, y: M.h + 62, w: w - 54, h: h - M.h - 88} : {x: M.w + 54, y: 92, w: w - M.w - 72, h: h - 134};
    curve(g, R, small);
  }

  function map(g, small) {
    const c = now.close, at = moving(p.track, c.t), px = V.X(at.p[0]), py = V.Y(at.p[1]), mx = V.X(mic.x), my = V.Y(mic.y);
    const [, ex, ey] = p.track[p.i ? 30 : 118], title = `Plane ${p.i + 1}${M.w < 480 ? '' : `, a ${p.name}`}`, out = p.i ? 1 : -1;
    const nx = clamp(V.X(ex) + 12 * out, 8, M.w - 8), ny = clamp(V.Y(ey), 40, M.h - 60), plate = around(nx, ny, out, 7.2 * title.length);
    const bx = (mx + px) / 2, by = (my + py) / 2, under = (mx - px) * (my - py) > 0 ? -1 : 1;
    const spots = [[under, 20], [-under, -10]].map(([side, y]) => ({x: bx + 6 * side, y: by + y, side, box: around(bx + 6 * side, by + y, side, 60)}));
    const km = !why && Math.hypot(mx - px, my - py) > 74 && spots.find(q => !touch(q.box, plate) && q.box[0] > 6 && q.box[2] < M.w - 6);     // under the line, or above it
    const taken = [plate, [mx - 18, my - 46, mx + 18, my + 4], ...km ? [km.box] : []];

    coast(g, land, V, M.w, M.h);
    for (const [name, x, y] of NAMES[p.i]) {                    // where nothing covers them
      const half = 3.4 * name.length, box = around(V.X(x) - half, V.Y(y), 1, 2 * half);
      if (box[1] > 0 && !taken.some(b => touch(b, box))) text(g, name, V.X(x), V.Y(y), {size: 12, color: C.soft, align: 'center'});
    }
    if (filled && p.picture) {
      g.save();
      if (ring) { g.beginPath(); g.arc(ring.x, ring.y, ring.r, 0, 7); g.clip(); }
      g.imageSmoothingEnabled = true;
      g.drawImage(p.picture, V.X(box[0]), V.Y(box[3]), (box[2] - box[0]) * V.k, (box[3] - box[1]) * V.k);
      g.restore();
      if (ring) { g.strokeStyle = C.line; g.lineWidth = 1.5; g.beginPath(); g.arc(ring.x, ring.y, ring.r, 0, 7); g.stroke(); }
    }
    line(g, p.track.map(q => [V.X(q[1]), V.Y(q[2])]), {color: C.know, width: 1.6, alpha: .8});
    if (why) reason(g);
    const shade = u => `rgba(255, ${Math.round(255 - 149 * u)}, ${Math.round(255 - 86 * u)}, ${.28 + .72 * u})`;       // from faint white to full pink
    for (const q of p.tried) if (q.date === date) dot(g, V.X(q.x), V.Y(q.y), 2.2 + 1.6 * q.glow, shade(q.glow));

    if (!why) {
      line(g, [[mx, my], [px, py]], {color: C.you, width: 2, dash: [6, 5]});
      square(g, V, at, mic.x, mic.y, {color: C.you, size: 11});
    }
    plane(g, px, py, Math.atan2(at.u[0], at.u[1]), {size: 34});
    if (km) text(g, `${(c.d / 1000).toFixed(1)} km`, km.x, km.y, {color: C.you, bold: true, align: km.side < 0 ? 'right' : 'left', halo: C.sea});
    text(g, title, nx, ny, {size: 13, bold: true, align: p.i ? 'left' : 'right', halo: C.sea});
    pin(g, mx, my, {});
    const low = my > M.h - 14, wide = 10000 * V.k;             // low: the pin stands among the words at the lower edge, which make room for it
    scale(g, V, 10000, low && mx < wide + 34 ? mx + 24 : 16, M.h - 16);
    if (small && !(low && mx > M.w - 160)) text(g, 'Drag the microphone', M.w - 12, M.h - 13, {size: 12, color: C.soft, align: 'right', halo: C.sea});
  }

  /** Why these places: the plane at the moment it was heard closest, and the bars at its sides; with only the date, the
   *  same for every half minute the recording may have begun earlier or later. */
  function reason(g) {
    const {t, k} = HEARD[p.i], steps = date ? Array.from({length: 13}, (_, i) => (i - 6) * 30) : [0];
    for (const later of steps) {
      const v0 = moving(p.track, t + later), d = v0.v ** 2 / ((k[0] + k[1]) / 2), m = moving(p.track, t + later - d / 343);
      if (!date) {
        const n = [-m.u[1] * 40000, m.u[0] * 40000];
        line(g, [[V.X(m.p[0] - n[0]), V.Y(m.p[1] - n[1])], [V.X(m.p[0] + n[0]), V.Y(m.p[1] + n[1])]], {color: C.know, width: 1.2, dash: [3, 5], alpha: .8});
      }
      bars(g, V, m, k, {width: date ? 6 : 9, alpha: date ? .7 : .85});
      if (!date) square(g, V, m, m.p[0] - m.u[1] * 1000, m.p[1] + m.u[0] * 1000, {size: 12});
      if (date && later) plane(g, V.X(m.p[0]), V.Y(m.p[1]), Math.atan2(m.u[0], m.u[1]), {size: 18, alpha: .7});
    }
  }

  function curve(g, R, small) {
    const tr = [p.heard[0][0] - 5, p.heard.at(-1)[0] + 5], fs = p.heard.map(q => q[1]), fr = [Math.min(...fs) - 14, Math.max(...fs) + 14];
    text(g, `Off by ${now.miss.toFixed(1)} Hz`, small ? 14 : R.x - 40, R.y - (small ? 50 : 58), {size: small ? 21 : 25, head: true, color: C.you, base: 'top'});
    text(g, words(), small ? 14 : R.x - 40, R.y - (small ? 25 : 26), {size: 14, base: 'top'});
    const y = R.y + (small ? 6 : 24), H = R.h - (small ? 6 : 24);
    const xs = [0, 1, 2, 3].map(i => (Math.ceil(tr[0] / 60) + i) * 60).filter(t => t < tr[1] - 8);
    const {X, Y} = axes(g, {x: R.x, y, w: R.w, h: H, tr, fr, fx: clock, xs, yName: small ? '' : 'Pitch, Hz'});
    for (const [t, f] of p.heard) dot(g, X(t), Y(f), small ? 1.8 : 2.3, C.hear);
    g.save();
    g.beginPath(); g.rect(R.x, y, R.w, H); g.clip();
    line(g, Array.from(now.t, (t, i) => [t - now.late, now.f0 * now.g[i]]), {X, Y, color: C.you, width: 3});
    g.restore();
    const at = now.close.heard - now.late;
    if (at > tr[0] + 4 && at < tr[1] - 4) {                    // the moment that belongs to the right angle on the map
      dot(g, X(at), Y(now.f0), 5, C.you, C.ink);
      const room = X(at) + 62 < R.x + R.w;                     // the curve falls: above it on the right, below it on the left
      text(g, 'closest', X(at) + (room ? 10 : -10), Y(now.f0) + (room ? -8 : 18), {size: 12, color: C.you, align: room ? 'left' : 'right', halo: C.bg});
    }
  }
  const words = () => {
    const l = Math.round(now.late);
    if (now.miss > FITS[1]) return 'It would not sound like this here.';
    if (now.miss > FITS[0]) return 'Close.';
    return date && Math.abs(l) > 2 ? `Fits, if it began ${Math.abs(l)} s ${l > 0 ? 'later' : 'earlier'}.` : 'This place fits.';
  };

  // ---- all places at once
  function work() {                                            // a few places at a time, so the page stays quick
    if (job) return;
    const some = () => {
      const t0 = performance.now(), q = p;
      while (q.done < NX * NY && performance.now() - t0 < 9) {
        const x = box[0] + (q.done % NX + .5) / NX * (box[2] - box[0]), y = box[3] - (Math.floor(q.done / NX) + .5) / NY * (box[3] - box[1]);
        misfits(q, x, y, q.off, q.done++ * (2 * REACH + 1));
      }
      job = p.done < NX * NY ? requestAnimationFrame(some) : 0;
      if (!job) paint();
    };
    job = requestAnimationFrame(some);
  }
  function paint() {                                           // the best start time within spread steps, for every place
    if (p.done < NX * NY) return;
    const n = 2 * REACH + 1, k = Math.round(spread), px = new Uint8Array(NX * NY);
    if (p.wide > k || p.wide < 0) { p.best.fill(Infinity); p.wide = -1; }
    for (let d = p.wide + 1; d <= k; d++) for (let i = 0; i < NX * NY; i++) p.best[i] = Math.min(p.best[i], p.off[i * n + REACH - d], p.off[i * n + REACH + d]);
    p.wide = k;
    for (let i = 0; i < NX * NY; i++) px[i] = 255 * bright(p, p.best[i]);
    p.picture = colour(px, NX, NY, PINK);
    s.redraw();
  }
  const running = {};                                          // the microphone, the ring and the colour each move on their own
  function animate(what, ms, f, end = () => {}) {
    cancelAnimationFrame(running[what]);
    if (calm.matches) { f(1); end(); s.redraw(); return; }
    const t0 = performance.now(), step = t => {
      const u = clamp((t - t0) / ms, 0, 1);
      f(u);
      s.redraw();
      if (u < 1) running[what] = requestAnimationFrame(step); else end();
    };
    running[what] = requestAnimationFrame(step);
  }
  function reveal() {                                          // from the microphone outwards
    filled = true;
    const x = V.X(mic.x), y = V.Y(mic.y), far = Math.hypot(M.w, M.h);
    animate('ring', 1500, u => { ring = {x, y, r: far * ease(u)}; }, () => { ring = null; });
    tell();
  }
  function slide(to) {                                         // the start time runs away from the true one, and the patches with it
    const from = spread;
    animate('spread', to > from ? 2600 : 500, u => { spread = from + (to - from) * u; paint(); });
  }

  // ---- controls
  const know = choice({label: 'What we know', value: 'start', options: [['start', 'When the recording started'], ['date', 'Only the date']], change: v => setDate(v === 'date')});
  const which = choice({label: 'Which flight', value: '1', options: [['1', 'Plane 2, low'], ['0', 'Plane 1, high up']], change: v => pick(+v)});
  const fill = button('Colour in all places', () => { if (filled) { filled = false; tell(); s.redraw(); } else reveal(); }, {main: true});
  const reasons = toggle({label: 'Show why', change: on => { why = on; tell(); s.redraw(); }});
  const say = says();
  root.append(tells(say), row(fill, know, which, reasons), tries([
    ['Stand on the other side of its path', () => go(p.i ? [-5770, 3740] : [2390, -3880])],
    ['Follow the line for 9 km', () => { if (!date) { know.value = 'date'; setDate(true); } go(p.i ? [-5920, -6730] : [7900, 4340]); }],
    ['Go to the real microphone', () => go([0, 0])],
  ]), h('figcaption', {}, 'Blue: the pitch measured in the recording as this plane flew by. Pink: what a microphone at the pin would have heard '
    + 'of the same flight. The map, the flight and the points are real.'));

  function setDate(on) {
    date = on;
    listen();
    if (on && !filled) { filled = true; ring = null; }
    slide(on ? REACH : 0);
    tell();
  }
  function pick(i) {
    p = flights[i];
    spread = date ? REACH : 0;
    listen();
    work();
    paint();
    tell();
    s.redraw();
  }
  /** What the picture says at this moment, and what to do next. */
  function answer() {
    const name = `plane ${p.i + 1}`;
    if (why && date) return `The same for every half minute that the recording may have begun earlier or later. Small planes: where ${name} was then. Blue: where you could be.`;
    if (why) return 'Dotted: the line at a right angle to the path. You must be somewhere on it. Blue: the part that is as far away as the steepness of the curve asks for.';
    if (date) return p.i ? 'Two lines, one on each side of the path, blurred where the plane turned. Here the start may be up to 3 minutes off. '
        + 'With a whole day, the lines follow the whole flight.'
      : 'One broad band under the path. Here the start may be up to 3 minutes off. With a whole day, the band follows the whole flight.';
    if (filled) return p.i ? 'Pink: every place that fits. There are two, one on each side of the path. The sound alone can’t tell them apart. '
        + 'Now choose “Only the date” and watch them grow into two lines.'
      : `Pink: every place that fits. Plane 1 flew ${(p.height / 1000).toFixed(1)} km up, so left and right nearly meet below it and run together into one strip across its path.`;
    if (now.miss > FITS[1]) return `Here ${name} would have sounded different. Drag the microphone until the pink curve runs through the blue points.`;
    if (now.miss > FITS[0]) return 'Nearly. A little further, and the pink curve runs through the blue points.';
    return `Here ${name} would have sounded the same. This is not the only such place: try the other side of the path, or colour in all places at once.`;
  }
  function tell() {
    fill.textContent = filled ? 'Clear the colour' : 'Colour in all places';
    say.set(answer());
  }
  function move(x, y) {
    mic.x = clamp(x, box[0], box[2]);
    mic.y = clamp(y, box[1], box[3]);
    listen();
    const last = p.tried.at(-1);
    if (!last || last.date !== date || Math.hypot(last.x - mic.x, last.y - mic.y) > 420) p.tried.push({...mic, glow: now.glow, date});
    if (p.tried.length > 600) p.tried.shift();
    tell();
    s.redraw();
  }
  const put = byHand('places', () => now.miss <= FITS[0], (x, y) => {
    cancelAnimationFrame(running.mic);
    move(V.E(clamp(x, 14, M.w - 14)), V.N(clamp(y, 44, M.h - 5)));                             // all of the pin stays in the map
  });
  function go([x, y]) {
    const a = {...mic};
    animate('mic', 1100, u => move(a.x + (x - a.x) * ease(u), a.y + (y - a.y) * ease(u)));
  }
  s.handle({
    at: () => V ? [V.X(mic.x), V.Y(mic.y) - 16] : [0, 0], label: 'Microphone', hint: true,
    value: () => `${(mic.x / 1000).toFixed(1)} km east, ${(mic.y / 1000).toFixed(1)} km north, off by ${now.miss.toFixed(1)} Hz`,
    move: (x, y) => put(x, y + 16),
    nudge: (dx, dy, big) => put(V.X(mic.x + dx * (big ? 2000 : 250)), V.Y(mic.y - dy * (big ? 2000 : 250))),
  });
  s.tap((x, y) => { if (x < M.w && y < M.h) put(x, y); });

  tell();
  work();
}
