// The heart of the search. Stand anywhere on the map: from there each of the five planes would have drawn a certain curve. The real
// sound is cut out along that curve and pulled straight. At the right place five level, bright bars are left. Beside them the points
// that the strips earn are piled up. All of it is the program's own measure (lib/flyby.js), worked out while you drag.
import {stage, calm, watch, C, FONT, text, line, dot, plane, pin, lut} from '../lib/stage.js';
import {row, button, tries, says, readout, tells, live, h} from '../lib/ui.js';
import {where, clamp, clock, ease, mix} from '../lib/physics.js';
import {json, stacks} from '../lib/data.js';
import {flyby, START, SIDE, LONG} from '../lib/flyby.js';
import {view, scale} from '../lib/maps.js';
import {byHand} from '../stamps.js';

const FROM = [3000, -4000], ANSWER = [-27, -38];              // m east and north of the microphone: where the reader begins, and what the program found
const FRAME = [-9600, -6500, 8800, 11300], CLOSER = 3, WARM = 14;         // the map, m; how much closer it comes, and from how many points on
const HIGH = 18, SLOT = 3.5, TALL = 49;                       // rows of pitch (half a percent) each way in a strip and between its rails; its pixels
const SUITS = [4, 2, 3, 2, 2], WIDTH = {2: [.5, .5], 3: [1, .8], 4: [2, .8]};         // the tolerance that suits each plane at the right place (match.py)
const MOST = 42, CELL = 250, CELLS = 96;                      // points of the best place; the map of where you have been: m a cell, cells a side
const NAMES = {'Piper Twin Comanche': 'Twin Comanche', 'Robinson R44 helicopter': 'R44 helicopter'};
const GO = 'Let the computer do it', BEAT = 230;              // ms for one of its steps
const VOTES = 'So the search has to begin near the right place, and the votes see to that.';
const NOTE = 'Each strip is three minutes and 20 seconds long, and white where the line lies on the curve. The start of the recording may move by up to six seconds, '
  + 'and the best one counts. The two marks at the tower stand at 42 points, the most that any place in the country has earned.';

const earned = m => m.value > 0 ? Math.max(0, m.worth) : 0;
const pm = s => { const t = Math.round(s) - 72000; return `4:${String(Math.floor(t / 60)).padStart(2, '0')}:${String(t % 60).padStart(2, '0')} pm`; };       // UTC to New York
/** So many points as "times likelier", with two digits that count. */
const times = v => { const n = Math.exp(v), p = 10 ** Math.max(0, Math.floor(Math.log10(n)) - 1); return (Math.round(n / p) * p).toLocaleString('en-US'); };
const list = a => a.length > 1 ? `${a.slice(0, -1).join(', ')} and ${a.at(-1)}` : `${a[0]}`;
const part = (u, a, b) => clamp((u - a) / (b - a), 0, 1);

/** The land as one path in metres. In the data the coast is a chain of long straight pieces: with its corners cut off twice it is a coast again. */
function shore(rings) {
  const path = new Path2D();
  for (let ring of rings) {
    for (let n = 0; n < 2; n++) ring = ring.flatMap(([x, y], i) => {
      const [a, b] = ring[(i + 1) % ring.length], u = Math.min(.25, 350 / (Math.hypot(a - x, b - y) || 1));
      return [[mix(x, a, u), mix(y, b, u)], [mix(x, a, 1 - u), mix(y, b, 1 - u)]];
    });
    ring.forEach(([x, y], i) => i ? path.lineTo(x, y) : path.moveTo(x, y));
    path.closePath();
  }
  return path;
}

export default async function mount(root) {
  const [{land}, F, S] = await Promise.all([json('planes.json'), flyby(), stacks()]), coast = shore(land);

  // ---- the measure
  /** The five planes against their lines at a place, if the recording began at `start`: {start, sum, each}. */
  function at(pin, start) {
    const each = F.pairs(pin, start).map(m => ({...m, points: earned(m)}));
    return {start, each, sum: each.reduce((s, m) => s + m.points, 0)};
  }
  /** The same with the start that suits the place best, within 6 seconds of the right one. */
  function measure(pin) {
    let top = at(pin, START);
    const look = start => { const m = at(pin, start); if (m.sum > top.sum) top = m; };
    for (const d of [-2, 2, -4, 4, -6, 6]) look(START + d);
    for (const d of [1, .5]) { const c = top.start; look(c - d); look(c + d); }
    return top;
  }
  const best = measure(ANSWER).each.map(m => m.points), level = (m, k) => m.points > best[k] / 2, five = () => now.each.every(level);
  let mic = [...FROM], now = measure(mic);

  const picture = tall => {
    const cv = h('canvas', {width: LONG, height: tall}), g = cv.getContext('2d'), image = g.createImageData(LONG, tall);
    return {cv, g, image, px: new Uint32Array(image.data.buffer)};
  };
  const strips = now.each.map(({l, f}, k) => {
    const on = x => l.strength[x] > 0, loud = l.strength.filter(v => v > 0).sort((a, b) => a - b);
    const even = l.level.map((_, x) => {                      // the line, without its steps
      const near = [x - 2, x - 1, x, x + 1, x + 2].filter(on);
      return near.length ? near.reduce((sum, i) => sum + l.level[i], 0) / near.length : NaN;
    });
    return {l, f, on, even, ...picture(TALL), sound: S.sheet(l.j).px, way: F.way(f), name: NAMES[f.type] || f.type,
      gain: clamp(6 / Math.sqrt(loud[loud.length >> 1]), 1, 1.7), tolerance: WIDTH[SUITS[k]].map(v => v * v)};
  });
  const big = picture(S.h);                                   // the whole sheet of one line, from which its strip is cut
  /** How much of its line lies on each plane's curve. */
  const share = k => F.judge(strips[k].l, strips[k].f, mic, now.start, SUITS[k]).share;

  // ---- what is on the screen follows what is true within a tenth of a second, so that nothing jumps
  const shown = {start: now.start, notes: now.each.map(m => m.note), points: now.each.map(m => m.points)};
  let open = 0, wide = calm.matches ? 0 : 1, unfold = !calm.matches;            // the strip that is opened to its whole sheet, how far (0 to 1), and whether it is to be
  let traced = 0, last = 0, flash = -1e9;                     // how much of the curve is drawn on that sheet; the last frame; when all five became level
  function follow(ms) {
    const dt = calm.matches ? 9 : Math.min(.05, (ms - last) / 1000), some = 1 - Math.exp(-dt / .08);
    let still = true;
    const to = (a, b, enough) => { if (Math.abs(b - a) < enough) return b; still = false; return a + (b - a) * some; };
    last = ms;
    shown.start = to(shown.start, now.start, .02);
    now.each.forEach((m, k) => { shown.notes[k] = to(shown.notes[k], m.note, .05); shown.points[k] = to(shown.points[k], m.points, .02); });
    if (wide !== +unfold) { wide = clamp(wide + (unfold ? dt / .7 : -dt / 1.7), 0, 1); still = false; }
    if (seen && traced < 1) { traced = Math.min(1, traced + dt / .9); still = false; }
    if (zoom.u < 1) { zoom.u = Math.min(1, zoom.u + dt / .55); still = false; }
    return still && ms - flash > 900;
  }

  const box = h('div');
  root.append(box);
  addEventListener('beforeprint', () => { wide = 0; unfold = false; });         // on paper the strips lie side by side
  const s = stage(box, {ratio: 1.83, narrow: .6, draw});
  let seen = calm.matches;

  function draw(g, w, hh) {
    const still = follow(performance.now()), P = plan(w, hh);
    map(g, P);
    strips.forEach((p, k) => { if (!wide || k !== open) strip(g, k, P, part(wide, .25, 0)); });
    if (wide) sheet(g, open, P);
    tower(g, P);
    if (!still) s.redraw();
  }
  /** Where things stand: the map M, the strips A (the first one; `next` further down is the second), a whole sheet B in their place, the tower T
   *  with k pixels a point. On a phone the strips are on top, where the hand on the map doesn't hide them. */
  function plan(w, h) {
    const small = w < 560, top = small ? 8 : 16, high = small ? Math.round(h * .5) : h - 30, next = high / 5, head = small ? 17 : Math.min(26, next * .24), foot = small ? 7 : 10;
    const M = small ? {x: 0, y: top + high + 6, w, h: h - top - high - 6} : {x: 0, y: 0, w: Math.round(w * .41), h};
    const wide = small ? 48 : clamp(w * .075, 60, 88), right = w - (small ? 10 : 24), left = small ? 10 : M.w + 28, gap = small ? 12 : 40, long = right - wide - gap - left;
    const A = {x: left, y: top + head, w: long, h: next - head - foot}, B = {...A, h: high - head - foot}, base = top + high - foot;
    return {small, M, A, B, next, head, T: {x: right - wide, w: wide, base, k: (base - top - (small ? 34 : 48)) / MOST}};
  }

  // ---- the strips
  // the ink: every brightness in sixteen steps, from blue (heard, but not on the curve) to white (on it), each colour as one number
  const STEPS = 16, ink = new Uint32Array(STEPS * 256);
  const blue = [[0, 10, 40, 80], [.3, 17, 60, 114], [.62, 74, 138, 220], [1, 125, 184, 255]];
  const white = [[0, 10, 40, 80], [.3, 60, 100, 160], [.62, 236, 244, 255], [1, 255, 255, 255]];
  for (let i = 0; i < STEPS; i++) ink.set(new Uint32Array(lut(blue.map((p, n) => p.map((v, c) => mix(v, white[n][c], i / (STEPS - 1))))).buffer), i * 256);
  /** The curve of plane k at this place, as a row of its sheet for every second. */
  function curve(k) {
    const {pts} = F.drawn(strips[k].l, strips[k].f, mic, shown.start, shown.notes[k]), out = new Float32Array(LONG).fill(NaN);
    for (let x = 0, i = 1; x < LONG; x++) {
      while (i < pts.length - 1 && pts[i][0] < x - SIDE) i++;
      const a = pts[i - 1], b = pts[i], u = b ? (x - SIDE - a[0]) / (b[0] - a[0]) : NaN;
      if (u > -.3 && u < 1.3) out[x] = mix(a[1], b[1], u);
    }
    return out;
  }
  /** Paints the sound around a middle row for every second, `half` rows each way. The line that was heard is bright, and white where it lies on
   *  the curve as closely as the share asks for. The rest is dimmed. */
  function paint({cv, g, image, px}, k, path, middle, half) {
    const {on, even, sound, gain, tolerance: [a2, b2]} = strips[k], tall = cv.height, step = 2 * half / (tall - 1), zero = shown.notes[k] + now.each[k].closest, top = S.h - 1;
    px.fill(ink[0]);
    for (let x = 0; x < LONG; x++) {
      const mid = middle(x), c = path[x], line = even[x];
      if (mid !== mid) continue;                              // here nothing is known about the plane
      const slope = on(x) ? Math.min(8, Math.abs((even[x + 1] ?? line) - (even[x - 1] ?? line)) / 2) : 0;
      const fit = on(x) && c === c ? Math.exp(-.5 * (line - c) ** 2 / (a2 * (.7 + .03 * Math.abs(c - zero)) ** 2 + b2 * slope * slope)) : 0;
      for (let y = 0, r = mid + half, q = x; y < tall; y++, r -= step, q += LONG) {
        if (r < 0 || r >= top) continue;
        const i = r | 0, o = (top - i) * LONG + x, v = sound[o] + (sound[o - LONG] - sound[o]) * (r - i), d = (r - line) / 6;
        if (!(d * d < 1)) { px[q] = ink[v * .55 | 0]; continue; }
        const near = (1 - d * d) ** 2;
        px[q] = ink[(fit * near * (STEPS - 1) + .5 | 0) * 256 + Math.min(255, v * (.55 + (gain - .55) * near) | 0)];
      }
    }
    g.putImageData(image, 0, 0);
  }
  /** The words above a strip, as many as there is room for. */
  function title(g, k, y, {A, small}) {
    const on = level(now.each[k], k), size = small ? 12 : 14, base = y - (small ? 5 : 7), {name, l} = strips[k], part = `${Math.round(share(k) * 100)} %`;
    const long = (words, bold) => { g.font = `${bold ? 700 : 400} ${small ? 12 : bold ? 14 : 13}px ${FONT}`; return g.measureText(words).width; };
    const left = A.x + text(g, `Plane ${k + 1}`, A.x, base, {size, bold: true}) + 8, room = A.x + A.w - left - 12;
    const all = `${part} on the curve`, who = `${name}, heard at ${clock(l.near)}`;
    const share1 = !k && long(name) + long(all, true) < room ? all : part;
    text(g, share1, A.x + A.w, base, {size, align: 'right', color: on ? C.ink : C.soft, bold: on});
    text(g, !small && long(who) + long(share1, true) < room ? who : name, left, base, {size: small ? 12 : 13, color: C.soft});
  }

  function strip(g, k, P, alpha) {
    if (!alpha) return;
    const {A, next, small} = P, y = A.y + k * next, on = level(now.each[k], k), path = curve(k), mid = y + A.h / 2, rail = SLOT / HIGH * A.h / 2;
    paint(strips[k], k, path, x => path[x], HIGH);
    g.save();
    g.globalAlpha = alpha;
    title(g, k, y, P);
    g.beginPath(); g.roundRect(A.x, y, A.w, A.h, 4); g.clip();
    g.drawImage(strips[k].cv, A.x, y, A.w, A.h);
    for (const d of [-rail, rail]) line(g, [[A.x, mid + d], [A.x + A.w, mid + d]], {color: on ? C.you : C.youDim, width: on && !small ? 1.8 : 1.2});
    const sweep = (performance.now() - flash) / 800;
    if (sweep < 1) {                                          // all five are level: a light runs through them
      const x = A.x + mix(-.3, 1.1, sweep) * A.w, light = g.createLinearGradient(x, 0, x + A.w * .3, 0);
      light.addColorStop(0, '#ffffff00'); light.addColorStop(.5, '#ffffff66'); light.addColorStop(1, '#ffffff00');
      g.fillStyle = light; g.fillRect(A.x, y, A.w, A.h);
    }
    g.restore();
  }
  /** The whole sheet of plane k, the falling line on it and the curve over it. While it closes, the strip along the curve is cut out, pulled
   *  straight and put in its place among the others. */
  function sheet(g, k, P) {
    const {A, B, next, small} = P, path = curve(k), out = part(wide, 1, .72), u = ease(part(wide, .74, 0)), px = B.h / (S.h - 1), middle = (S.h - 1) / 2;
    const Y = r => B.y + (S.h - 1 - r) * px, slot = A.y + k * next, col = B.w / LONG, half = mix(HIGH * px, A.h / 2, u), rail = mix(SLOT * px, SLOT / HIGH * A.h / 2, u);
    const at = r => mix(Y(r), slot + A.h / 2, u);
    paint(big, k, path, () => middle, middle);
    title(g, k, mix(B.y, slot, u), P);
    g.save();
    g.beginPath(); g.rect(B.x, B.y, B.w, B.h); g.clip();
    g.globalAlpha = .6 * (1 - out);
    g.drawImage(big.cv, B.x, B.y, B.w, B.h);
    g.globalAlpha = 1;
    path.forEach((r, x) => { if (r === r) g.drawImage(big.cv, x, S.h - .5 - r - HIGH, 1, 2 * HIGH, B.x + x * col, at(r) - half, col + .7, 2 * half); });
    const show = Math.ceil(ease(traced) * LONG);
    for (const d of [-rail, rail]) line(g, Array.from(path, (r, x) => [B.x + (x + .5) * col, x < show ? at(r) + d : NaN]), {color: C.you, width: small ? 1.3 : 1.8});
    if (out < 1) {                                            // a falling curve leaves two corners free
      g.globalAlpha = 1 - out;
      const size = small ? 13 : 15;
      text(g, small ? 'heard' : 'what was heard', B.x + B.w - 10, B.y + 24, {size, bold: true, color: C.hear, align: 'right', halo: C.bg});
      g.globalAlpha *= part(traced, .5, 1);
      text(g, small ? 'expected here' : 'what plane 1 would sound like here'.replace('1', k + 1), B.x + 10, B.y + B.h - 14, {size, bold: true, color: C.you, halo: C.bg});
    }
    g.restore();
  }

  // ---- the tower
  function tower(g, {A, T, next, small}) {
    const sum = shown.points.reduce((a, b) => a + b, 0), gap = 2, top = T.base - sum * T.k, goal = T.base - MOST * T.k, flow = part(wide, .3, 0);
    let y = top;
    shown.points.forEach((v, k) => {
      const high = v * T.k, on = level(now.each[k], k), y0 = A.y + k * next, x0 = A.x + A.w + 3, x1 = T.x - 3, xm = (x0 + x1) / 2;
      if (high > .5) {
        g.globalAlpha = small ? 0 : flow * (on ? .34 : .2);               // each strip pays into the tower
        g.fillStyle = C.you;
        g.beginPath(); g.moveTo(x0, y0); g.bezierCurveTo(xm, y0, xm, y, x1, y);
        g.lineTo(x1, y + high - gap); g.bezierCurveTo(xm, y + high - gap, xm, y0 + A.h, x0, y0 + A.h); g.fill();
        g.globalAlpha = 1;
        g.fillStyle = on ? C.you : C.youDim; g.fillRect(T.x, y, T.w, Math.max(1, high - gap));
        if (high > 17) text(g, v.toFixed(1), T.x + T.w / 2, y + high / 2, {size: small ? 12 : 14, bold: true, align: 'center', base: 'middle', color: on ? C.deep : C.ink});
      }
      y += high;
    });
    g.fillStyle = C.line; g.fillRect(T.x - 4, T.base, T.w + 8, 1.5);
    g.fillStyle = C.ink;                                      // two marks: as many points as the best place of all has
    for (const [x, d] of [[T.x - 1, -1], [T.x + T.w + 1, 1]]) {
      const a = small ? 5 : 8;
      g.beginPath(); g.moveTo(x, goal); g.lineTo(x + d * a, goal - a * .7); g.lineTo(x + d * a, goal + a * .7); g.fill();
    }
    if (sum < 31) text(g, `${MOST}`, T.x + T.w / 2, goal, {size: 12, align: 'center', base: 'middle', color: C.soft});
    text(g, sum.toFixed(1), T.x + T.w / 2, top - (small ? 6 : 9), {size: small ? 20 : 30, head: true, align: 'center', color: C.you});
    text(g, 'points', T.x + T.w / 2, top - (small ? 23 : 37), {size: 12, align: 'center', color: C.soft});
  }

  // ---- the map
  let V = null, aim = null, size = '', near = false;          // the view, and the one it goes to; whether that is the closer one
  let real = false, walk = [];                                // whether the real microphone is shown; the computer's steps
  const zoom = {u: 1, from: null};
  /** The view in which a place lies at the pixel x, y. */
  const viewed = (k, [e, n], x, y) => ({k, X: a => x + (a - e) * k, Y: b => y - (b - n) * k, E: a => e + (a - x) / k, N: b => n - (b - y) / k});
  function come(close) {                                      // the map comes closer around the pin, or goes back
    if (close === near || !V) return;
    near = close; zoom.from = V; zoom.u = 0; aim = null;
    s.redraw();
  }
  function look(M) {
    const whole = view(FRAME, M.w, M.h, {cover: false}), a = zoom.from;
    if (size !== `${M.w}x${M.h}`) { size = `${M.w}x${M.h}`; aim = null; zoom.u = 1; }
    aim ||= near ? viewed(whole.k * CLOSER, mic, clamp(whole.X(mic[0]), 70, M.w - 70), clamp(whole.Y(mic[1]), 90, M.h - 50)) : whole;
    if (zoom.u >= 1) return aim;
    const u = ease(zoom.u);
    return viewed(a.k ** (1 - u) * aim.k ** u, mic, mix(a.X(mic[0]), aim.X(mic[0]), u), mix(a.Y(mic[1]), aim.Y(mic[1]), u));
  }

  const heat = h('canvas', {width: CELLS, height: CELLS}), warm = heat.getContext('2d'), felt = new Float32Array(CELLS * CELLS);
  /** The map remembers where you have been, the brighter the more points there were. */
  function remember() {
    const [x, y] = [mic[0] / CELL + CELLS / 2, CELLS / 2 - mic[1] / CELL], v = clamp(now.sum / MOST, .03, 1);
    for (let j = Math.floor(y) - 2; j <= y + 2; j++) for (let i = Math.floor(x) - 2; i <= x + 2; i++) {
      const w = v * Math.max(0, 1 - ((i + .5 - x) ** 2 + (j + .5 - y) ** 2) / 5), o = j * CELLS + i;
      if (i < 0 || j < 0 || i >= CELLS || j >= CELLS || !(w > felt[o])) continue;
      felt[o] = w;
      warm.clearRect(i, j, 1, 1); warm.fillStyle = `rgb(255 106 169 / ${(.08 + .8 * w).toFixed(3)})`; warm.fillRect(i, j, 1, 1);
    }
  }

  const ground = h('canvas'), under = ground.getContext('2d');
  let laid = '';
  /** Land, sea and flight paths, drawn once for a view. */
  function lay(M) {
    const k = Math.min(2, devicePixelRatio || 1), key = [M.w, M.h, k, V.k, V.X(0), V.Y(0)].join();
    if (key === laid) return;
    laid = key;
    ground.width = M.w * k; ground.height = M.h * k;
    under.scale(k, k);
    under.fillStyle = C.sea; under.fillRect(0, 0, M.w, M.h);
    under.save();
    under.transform(V.k, 0, 0, -V.k, V.X(0), V.Y(0));
    under.fillStyle = C.land; under.fill(coast);
    under.strokeStyle = C.coast; under.lineWidth = .8 / V.k; under.globalAlpha = .7; under.stroke(coast);
    under.restore();
    for (const p of strips) line(under, p.way.map(q => [V.X(q[1]), V.Y(q[2])]), {color: C.know, width: 1.5, alpha: .55});
  }

  function map(g, {M, small}) {
    V = look(M);
    lay(M);
    const half = CELL * CELLS / 2, x = V.X(mic[0]), y = V.Y(mic[1]);
    g.save();
    g.beginPath(); g.rect(M.x, M.y, M.w, M.h); g.clip();
    g.translate(M.x, M.y);
    g.drawImage(ground, 0, 0, M.w, M.h);
    g.drawImage(heat, V.X(-half), V.Y(half), 2 * half * V.k, 2 * half * V.k);
    const closest = now.each.map((m, k) => {                  // where each plane was when it was nearest
      const t = m.at - m.near / 343, [e, n] = where(strips[k].way, t), a = where(strips[k].way, t - 4), b = where(strips[k].way, t + 4);
      return {X: V.X(e), Y: V.Y(n), turn: Math.atan2(b[0] - a[0], b[1] - a[1]), on: level(m, k)};
    });
    for (const {X, Y, on} of closest) line(g, [[x, y], [X, Y]], {color: C.you, width: on ? 2.2 : 1.2, dash: on ? null : [3, 6], alpha: on ? 1 : .7});
    closest.forEach(({X, Y, turn}, k) => {
      const far = Math.hypot(X - x, Y - y) || 1, off = small ? 20 : 24;
      plane(g, X, Y, turn, {size: small ? 24 : 30});
      text(g, `${k + 1}`, X + (X - x) / far * off, Y + (Y - y) / far * off, {size: small ? 13 : 15, bold: true, align: 'center', base: 'middle', halo: C.sea});
    });
    if (walk.length > 1) {
      line(g, walk, {X: V.X, Y: V.Y, color: C.ink, width: 1.5});
      for (const [e, n] of walk) dot(g, V.X(e), V.Y(n), 2.2, C.ink);
    }
    if (real) dot(g, V.X(0), V.Y(0), 7, null, C.ink);
    const ring = (performance.now() - flash) / 900;
    if (ring < 1) { g.globalAlpha = 1 - ring; dot(g, x, y, 10 + 70 * ring, null, C.you); g.globalAlpha = 1; }
    pin(g, x, y, {size: small ? 1 : 1.2});
    const bar = near ? 1000 : 5000;
    scale(g, V, bar, M.w - 14 - bar * V.k, M.h - 14);
    g.restore();
  }

  // ---- moving
  let state = 'free', trip = 0, busy = false, rest = 0;       // what goes on; the number of the last movement; whether the computer walks; a timer
  function put(e, n, start = null) {
    const before = five();
    mic = [e, n];
    now = start === null ? measure(mic) : at(mic, start);
    remember();
    if (!before && five() && !calm.matches) flash = performance.now();
    s.redraw();
  }
  const away = () => { const d = Math.hypot(...mic); return d < 950 ? `${Math.max(10, Math.round(d / 10) * 10)} metres` : `${(d / 1000).toFixed(1)} km`; };
  let told = 0, soon = 0;
  /** The words under the picture follow a little more slowly than the picture: writing them costs the most time. */
  function tell() { clearTimeout(soon); soon = setTimeout(words, told + 180 - performance.now()); }
  function words() {
    clearTimeout(soon); told = performance.now();
    const on = now.each.map(level).map((v, k) => v ? k + 1 : 0).filter(Boolean), off = [1, 2, 3, 4, 5].filter(k => !on.includes(k));
    start.set(pm(now.start));
    say.set(state === 'walk' ? 'The computer takes small steps. Each one goes where the five lines lie closer to their curves.'
      : state === 'made' ? `Found in ${walk.length - 1} steps. All five strips are level, and the microphone stood ${away()} from here.`
        : state === 'stuck' ? `Stuck, ${away()} from the microphone. Small steps lead no further from here. ${VOTES}`
          : state === 'shown' ? 'Here the recording was made. All five strips are straight and level, though they come from five different moments of the hour.'
            : on.length === 5 ? `All five strips are straight and level. The microphone stood ${away()} from here.`
              : on.length === 4 ? `Four strips are level. Only plane ${off[0]}’s isn’t yet, so the right place must be close.`
                : on.length > 1 ? `The strips of planes ${list(on)} are level. Those of planes ${list(off)} still bend.`
                  : on.length ? `Only plane ${on[0]}’s strip is level. From here the other four would have sounded different.`
                    : 'No strip is level. From here all five planes would have sounded different.');
    const bill = {product: `${Math.floor(now.sum / Math.LN10) + 1} digits`, sum: now.sum.toFixed(1)};             // in the fold below
    now.each.forEach(({points}, k) => { bill[`q${k + 1}`] = `${Math.round(share(k) * 100)} %`; bill[`r${k + 1}`] = times(points); bill[`p${k + 1}`] = points.toFixed(1); });
    live(root, bill);
    s.say(`A map with a microphone you can move and five planes. Beside it five strips of the recording, one for each plane. ${now.sum.toFixed(1)} points. ${say.textContent}`);
  }

  function free() { trip++; busy = false; state = 'free'; walk = []; real = false; go.textContent = GO; clearTimeout(rest); }           // whatever was going on ends
  /** When the hand rests, the map comes closer if most strips are nearly level, or goes back. */
  function settled() { clearTimeout(rest); rest = setTimeout(() => { if (!grip.held && !busy) come(now.sum > WARM); }, 260); }
  /** Calls f with 0 to 1 for so many milliseconds. False if the reader did something else meanwhile. */
  const over = (ms, f = () => {}) => new Promise(done => {
    const mine = trip, t0 = performance.now();
    const step = t => {
      if (mine !== trip) { done(false); return; }
      const u = calm.matches ? 1 : clamp((t - t0) / ms, 0, 1);
      f(u);
      s.redraw();
      if (u < 1) requestAnimationFrame(step); else done(true);
    };
    requestAnimationFrame(step);
  });
  const glide = (e, n, ms = 900) => { const a = [...mic]; return over(ms, u => put(mix(a[0], e, ease(u)), mix(a[1], n, ease(u)))); };
  function show() { unfold = false; if (s.w < 560) box.scrollIntoView({block: 'nearest'}); }         // on a phone some buttons are far below the picture
  async function stand(e, n, then = 'free') {
    free(); show(); come(false);
    if (!await glide(e, n)) return;
    state = then; real = then === 'shown';
    words(); settled();
  }
  async function computer(from = null) {
    free(); show();
    busy = true; go.textContent = 'Stop';
    if (from) { come(false); if (!await glide(...from)) return; }
    state = 'walk'; words(); come(true);
    const path = F.settle([...mic], now.start);
    walk = [[...mic]];
    if (!await over(600)) return;
    for (const q of path.slice(1)) {
      const [e, n] = mic, t = now.start;
      if (!await over(BEAT, u => put(mix(e, q.pin[0], ease(u)), mix(n, q.pin[1], ease(u)), mix(t, q.start, u)))) return;
      walk.push(q.pin);
    }
    busy = false; go.textContent = GO; real = true;
    state = five() ? 'made' : 'stuck';
    words();
    s.redraw();
  }

  const hand = f => byHand('judge', five, f), into = (x, y) => { const {M} = plan(s.w, s.h); return [V.E(clamp(x - M.x, 14, M.w - 14)), V.N(clamp(y - M.y, 40, M.h - 6))]; };
  const grip = s.handle({
    at: () => { const {M} = plan(s.w, s.h); return V ? [M.x + V.X(mic[0]), M.y + V.Y(mic[1]) - 26] : [0, 0]; }, label: 'Microphone', hint: true, size: 56,
    value: () => `${now.sum.toFixed(1)} points, ${now.each.filter(level).length} of 5 strips level`,
    move: hand((x, y) => { free(); put(...into(x, y + 26)); tell(); settled(); }),
    nudge: hand((dx, dy, big) => { free(); const m = (big ? 40 : 4) / V.k; put(mic[0] + dx * m, mic[1] - dy * m); tell(); settled(); }),
  });
  for (const end of ['pointerup', 'pointercancel']) grip.el.addEventListener(end, settled);
  /** Opens a strip to the sheet it is cut from, or closes it. */
  function peep(k) { if (unfold) unfold = false; else { open = k; unfold = true; traced = 1; } s.redraw(); }
  s.tap(hand(async (x, y) => {
    const {M, A, next, head} = plan(s.w, s.h);
    if (x > A.x && x < A.x + A.w && (s.w >= 560 || y < M.y)) { peep(clamp(Math.floor((y - A.y + head) / next), 0, 4)); return; }
    if (x > M.x + M.w || y < M.y) return;
    const [e, n] = into(x, y);
    free();
    if (await glide(e, n, 600)) { words(); settled(); }
  }));

  const go = button(GO, () => { if (busy) { free(); words(); settled(); s.redraw(); } else computer(); }, {main: true}), say = says(), start = readout('Best start for this spot');
  root.append(tells(say, start), row(go, button('Show the place', () => stand(0, 0, 'shown'))), tries([
    ['See where a strip is cut out', () => { if (s.w < 560) box.scrollIntoView({block: 'nearest'}); peep(unfold ? open : 1); }],
    ['Stand half a kilometre off', () => stand(-27, 460)],
    ['Start the computer too far away', () => computer([2600, 900])],
  ]), h('figcaption', {}, NOTE));
  words();
  remember();
  const eye = watch(box, -Math.round(innerHeight * .4), on => {              // the first strip is cut out before the reader's eyes
    if (!on || calm.matches) return;
    eye.disconnect();
    seen = true;
    s.redraw();
    setTimeout(() => { unfold = false; s.redraw(); }, 2800);
  });
}
