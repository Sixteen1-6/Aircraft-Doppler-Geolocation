// Chapter "play", the search: from falling curves and a flight log to one place and one start time. It is given the
// picture of the sound, the log and the hours in which the recording may have begun. It never sees the pin.
import {hear, at, clamp, random, SOUND} from '../lib/physics.js';
import {WORLD} from './play-world.js';

export const GRID = {step: 500, nx: 128, ny: 72};
const [WEST, SOUTH] = WORLD.box, LONG = WORLD.minutes * 60, CUT = 14, TOL = 11, SLACK = 300;
export const place = cell => [WEST + (cell % GRID.nx + .5) * GRID.step, SOUTH + (Math.floor(cell / GRID.nx) + .5) * GRID.step];

/** The log with a position every 24 s, which is enough to find closest points quickly. */
const prepare = sky => sky.map(({v, h, track}, id) => {
  const pick = track.filter((_, i) => i % 6 === 0 || i === track.length - 1);
  return {id, v, h, track, t: Float64Array.from(pick, p => p[0]), x: Float64Array.from(pick, p => p[1]), y: Float64Array.from(pick, p => p[2])};
});

/** When and how far away flight f is closest to x, y, starting to look at piece k of its path. Fills o {d, t, k}. */
function closest(f, x, y, k, o) {
  const n = f.t.length - 1;
  let best = Infinity, way = 0;
  k = Math.min(Math.max(k, 0), n - 1);
  for (;;) {
    const ax = f.x[k], ay = f.y[k], ux = f.x[k + 1] - ax, uy = f.y[k + 1] - ay, q = ((x - ax) * ux + (y - ay) * uy) / (ux * ux + uy * uy), u = q < 0 ? 0 : q > 1 ? 1 : q;
    const dx = ax + u * ux - x, dy = ay + u * uy - y, dd = dx * dx + dy * dy;
    if (dd < best) { best = dd; o.k = k; o.t = f.t[k] + u * (f.t[k + 1] - f.t[k]); }
    const go = q < 0 ? -1 : q > 1 ? 1 : 0;
    if (!go || go === -way || k + go < 0 || k + go >= n) break;                       // reached it, or turning back
    way = go; k += go;
  }
  const h = f.h - WORLD.ear;
  o.d = Math.sqrt(best + h * h);
  o.heard = o.t + o.d / SOUND;
  return o;
}

/** How far a flight is from a curve in speed and distance, counted in the curve's own uncertainty (squared). */
const unlike = (c, v, d) => { const a = Math.log(v / c.v), b = Math.log(d / c.d); return c.inv[0] * a * a + 2 * c.inv[1] * a * b + c.inv[2] * b * b; };

/** Every flight at every place, for all curves: which ones would have sounded right, and when the recording would then
 *  have begun. Yields after every few flights. */
function* gather(curves, flights, [from, to]) {
  let size = 1 << 17, n = 0, cell = new Uint16Array(size), curve = new Uint8Array(size), flight = new Uint16Array(size);
  let start = new Float64Array(size), off = new Float32Array(size);
  const tight = curves.map(() => new Float64Array(29)), o = {};                       // how many fit how well: half steps up to CUT
  for (const f of flights) {
    if (f.t.at(-1) < from - 30 || f.t[0] > to + LONG) continue;
    const mine = [];
    curves.forEach((c, j) => {                               // which distances would suit, at this flight's speed?
      const a = Math.log(f.v / c.v), rest = CUT - (c.inv[0] - c.inv[1] ** 2 / c.inv[2]) * a * a;
      if (rest <= 0) return;
      const mid = -c.inv[1] * a / c.inv[2], half = Math.sqrt(rest / c.inv[2]);
      mine.push([j, c, c.d * Math.exp(mid - half) - SLACK, c.d * Math.exp(mid + half) + SLACK, c.d * Math.exp(mid)]);
    });
    if (!mine.length) continue;
    const hi = Math.max(...mine.map(m => m[3]));
    let row = f.t.length >> 1;
    for (let b = 0; b < GRID.ny; b++) {
      o.k = row;
      for (let a = 0; a < GRID.nx; a++) {
        const x = WEST + (a + .5) * GRID.step, y = SOUTH + (b + .5) * GRID.step;
        closest(f, x, y, o.k, o);
        if (!a) row = o.k;
        if (o.d > hi) continue;
        for (const [j, c, d0, d1, ideal] of mine) {
          if (o.d < d0 || o.d > d1) continue;
          const s = o.heard - c.heard;
          if (s < from - 8 || s > to + 8) continue;
          const exact = unlike(c, f.v, o.d), near = unlike(c, f.v, o.d + clamp(ideal - o.d, -SLACK, SLACK));      // near: the best spot inside this square
          if (exact < CUT) tight[j][Math.floor(exact * 2)]++;
          if (n === size) {
            size *= 2;
            const more = (T, x) => { const y = new T(size); y.set(x); return y; };
            cell = more(Uint16Array, cell); curve = more(Uint8Array, curve); flight = more(Uint16Array, flight); start = more(Float64Array, start); off = more(Float32Array, off);
          }
          cell[n] = b * GRID.nx + a; curve[n] = j; flight[n] = f.id; start[n] = s; off[n++] = near;
        }
      }
    }
    yield;
  }
  // sorted by square, then by curve, then by start time
  const J = curves.length, first = new Uint32Array(GRID.nx * GRID.ny * J + 1), order = new Uint32Array(n);
  for (let i = 0; i < n; i++) first[cell[i] * J + curve[i] + 1]++;
  for (let i = 1; i < first.length; i++) first[i] += first[i - 1];
  yield;
  const fill = first.slice(), out = {first, tight};
  for (let i = 0; i < n; i++) order[fill[cell[i] * J + curve[i]]++] = i;
  for (let c = 0; c < first.length - 1; c++) {
    if (first[c + 1] - first[c] > 1) order.subarray(first[c], first[c + 1]).sort((a, b) => start[a] - start[b]);
    if (c % 4096 === 0) yield;
  }
  for (const [name, x] of Object.entries({flight, start, off})) { out[name] = Float64Array.from(order, i => x[i]); yield; }
  return out;
}

/** How rarely luck does it: for each curve, the logarithm of one over the chance that some plane of this log, at a random
 *  place and a random start time, fits at least as well (misfit c, moment included). A table over c in half steps. */
const rarity = (curves, tight, [from, to]) => curves.map((c, j) => Float64Array.from({length: 2 * CUT + 1}, (_, k) => {
  let many = 0;
  tight[j].forEach((count, i) => {
    const left = Math.max(1, k / 2) - (i + .5) / 2;          // what the misfit in speed and distance leaves for the moment
    if (left > 0) many += count * Math.min(1, 2 * c.time * Math.sqrt(left) / Math.max(60, to - from));
  });
  return -Math.log(-Math.expm1(-(many + .5) / (GRID.nx * GRID.ny)));
}));
const worth = (table, c) => c >= CUT ? 0 : Math.max(0, table[Math.max(2, Math.round(c * 2))]);

/** The search itself, for curves heard at the moments they were (or, with later, at wrong ones: later[j] seconds are added
 *  to every start time curve j asks for). In every square it looks for the start time that the most curves agree on.
 *  Returns the best squares. For the picture it can also be told in which order to count the curves: maps[k] is then filled
 *  with the best total of every square after k + 1 of them, and behind[k] with the flights that make it up. */
function* sweep(all, value, later, {order = [...later.keys()], maps = null, behind = null, keep = 150} = {}) {
  const {first, flight, start} = all, J = order.length, late = Float64Array.from(order, j => later[j]), top = [];
  const next = new Uint32Array(J), end = new Uint32Array(J), best = new Float64Array(J), who = new Int32Array(J), pick = new Int32Array(J);
  let floor = 0;
  for (let c = 0; c < GRID.nx * GRID.ny; c++) {
    let live = 0, good = 0;
    for (let j = 0; j < J; j++) { const at = c * later.length + order[j]; next[j] = first[at]; end[j] = first[at + 1]; if (end[j] > next[j]) live++; }
    while (live) {
      let s0 = Infinity, lead = 0;                           // the earliest start time not looked at yet, of any curve
      for (let j = 0; j < J; j++) if (next[j] < end[j] && start[next[j]] + late[j] < s0) { s0 = start[next[j]] + late[j]; lead = j; }
      let sum = 0;
      for (let j = 0; j < J; j++) {
        best[j] = 0; who[j] = -1;
        for (let i = next[j]; i < end[j] && start[i] + late[j] <= s0 + TOL; i++) if (value[i] > best[j]) { best[j] = value[i]; who[j] = i; }
        sum += best[j];
        if (maps && sum > maps[j][c]) { maps[j][c] = sum; for (let k = 0; k <= j; k++) behind[j][c * J + k] = who[k] < 0 ? -1 : flight[who[k]]; }
      }
      if (sum > good) { good = sum; pick.set(who); }
      if (++next[lead] === end[lead]) live--;
    }
    if (good > floor && !maps) {
      top.push({cell: c, score: good, pairs: Array.from(pick, (i, j) => i < 0 ? null : [j, flight[i]]).filter(Boolean)});
      if (top.length > 3 * keep) { top.sort((p, q) => q.score - p.score); top.length = keep; floor = top.at(-1).score; }
    }
    if (c % 512 === 0) yield;
  }
  return top.sort((p, q) => q.score - p.score).slice(0, keep);
}

/** From a square to the exact spot: moves x, y until the distances and moments of all its planes agree best with the
 *  curves (least squares, a few Gauss-Newton steps). heard[j]: when curve j is heard, seconds into the recording. */
function settle({cell, pairs, x, y}, curves, heard, flights) {
  if (cell !== undefined) [x, y] = place(cell);
  const o = {}, roots = curves.map(c => { const l = Math.sqrt(c.inv[2]); return [c.inv[1] / l, l, Math.sqrt(Math.max(0, c.inv[0] - c.inv[1] ** 2 / c.inv[2]))]; });
  const errors = (x, y) => {
    let sw = 0, s = 0;
    const out = [], when = pairs.map(([j, i]) => {
      const f = flights[i], c = curves[j], w = 1 / c.time ** 2;
      closest(f, x, y, f.t.length >> 1, o);
      out.push(roots[j][0] * Math.log(f.v / c.v) + roots[j][1] * Math.log(o.d / c.d), roots[j][2] * Math.log(f.v / c.v));
      sw += w; s += w * (o.heard - heard[j]);
      return o.heard - heard[j];
    });
    s /= sw;
    pairs.forEach(([j], k) => out.push((when[k] - s) / curves[j].time));
    return {r: out, s, sum: out.reduce((a, e) => a + e * e, 0)};
  };
  let now = errors(x, y), damp = .01;
  for (let it = 0; it < 12; it++) {
    const h = 15, ex = errors(x + h, y).r.map((e, i) => (e - now.r[i]) / h), ey = errors(x, y + h).r.map((e, i) => (e - now.r[i]) / h);
    let a = 0, b = 0, c = 0, p = 0, q = 0;
    now.r.forEach((e, i) => { a += ex[i] ** 2; b += ex[i] * ey[i]; c += ey[i] ** 2; p += ex[i] * e; q += ey[i] * e; });
    a *= 1 + damp; c *= 1 + damp;
    const det = a * c - b * b || 1e-12;
    let dx = (b * q - c * p) / det, dy = (b * p - a * q) / det;
    const far = Math.hypot(dx, dy);
    if (far > 1500) { dx *= 1500 / far; dy *= 1500 / far; }
    const next = errors(x + dx, y + dy);
    if (next.sum < now.sum) {
      const done = now.sum - next.sum < 1e-3 || far < 3;
      x += dx; y += dy; now = next; damp /= 4;
      if (done) break;
    } else if ((damp = damp * 8 + .01) > 1e4) break;
  }
  return {x, y, start: now.s};
}

// A plane nobody heard: only where it would have been this loud (dB), and not within these seconds of a curve that could hide it
export const QUIET = {level: 11.5, near: 35, cost: 3.5};

/** The full score of one place and start time: what every curve is worth there, minus the planes nobody heard. */
function weigh({x, y, start}, curves, heard, table, flights, box = WORLD.box) {
  if (x < box[0] || x > box[2] || y < box[1] || y > box[3]) return {x, y, start, score: -99, pairs: [], silent: []};
  const J = curves.length, off = new Float64Array(J).fill(CUT), who = new Int32Array(J).fill(-1), by = [], o = {};
  for (const f of flights) {
    if (f.t.at(-1) < start || f.t[0] > start + LONG) continue;
    closest(f, x, y, f.t.length >> 1, o);
    if (o.d > 9500) continue;
    const t = o.heard - start;
    by.push({flight: f.id, d: o.d, t});
    for (let j = 0; j < J; j++) {
      const late = (t - heard[j]) / curves[j].time;
      if (Math.abs(late) > 4) continue;
      const u = unlike(curves[j], f.v, o.d) + late * late;
      if (u < off[j]) { off[j] = u; who[j] = f.id; }
    }
  }
  const pairs = [], loud = [];
  let score = 0;
  for (let j = 0; j < J; j++) if (who[j] >= 0) {
    const e = worth(table[j], off[j]), {d} = by.find(b => b.flight === who[j]);
    if (e <= 0) continue;
    pairs.push([j, who[j], e]);
    score += e;
    loud.push(curves[j].bright + 20 * Math.log10(d / 1000) + .72 * d / 1000);
  }
  // How loud would the others have been? Judged by the ones that were heard.
  loud.sort((a, b) => a - b);
  const one = loud.length ? Math.min(28, loud[loud.length >> 1]) : 26;
  const silent = by.filter(b => b.t > 25 && b.t < LONG - 25 && one - 20 * Math.log10(b.d / 1000) - .72 * b.d / 1000 > QUIET.level
    && !pairs.some(p => p[1] === b.flight) && !heard.some(h => Math.abs(h - b.t) < QUIET.near));
  return {x, y, start, score: score - QUIET.cost * silent.length, pairs, silent};
}
/** Same answer: closer than 1.5 km and less than a minute apart. */
const same = (a, b) => Math.hypot(a.x - b.x, a.y - b.y) < 1500 && Math.abs(a.start - b.start) < 60;

/** The best answers of one sweep, worked out exactly and weighed, best first, one for each place. */
function* rank(squares, curves, heard, table, flights) {
  const list = [];
  for (const [k, q] of squares.entries()) {
    let a = weigh(settle(q, curves, heard, flights), curves, heard, table, flights);
    if (a.pairs.length > 1) { const b = weigh(settle({...a, cell: undefined}, curves, heard, flights), curves, heard, table, flights); if (b.score > a.score) a = b; }
    list.push(a);
    if (k % 12 === 11) yield;
  }
  list.sort((a, b) => b.score - a.score);
  const out = [];
  for (const a of list) if (out.length < 12 && !out.some(b => same(a, b))) out.push(a);
  return out;
}

/** From curves to ranked answers. Returns {answers, …} and what luck() and retell() need to do it all again. */
export function* search(curves, sky, range) {
  const J = curves.length, flights = prepare(sky), heard = curves.map(c => c.heard), all = yield* gather(curves, flights, range), table = rarity(curves, all.tight, range);
  const value = new Float32Array(all.off.length);            // what every single match is worth
  for (let c = 0; c < all.first.length - 1; c++) for (let i = all.first[c]; i < all.first[c + 1]; i++) value[i] = worth(table[c % J], all.off[i]);
  const squares = yield* sweep(all, value, curves.map(() => 0));
  return {answers: yield* rank(squares, curves, heard, table, flights), all, value, table, flights, heard};
}

const RACE = 5;                                              // a square is still in the race with this many points less than the best

/** The search told again for the picture, one curve after the other: the curves that speak for the best answer, the weakest
 *  first. For each: the best total of every square so far, how many are still in the race, and the flights behind them. */
export function* retell(curves, {answers, all, value}) {
  const pairs = answers[0]?.pairs || [], order = pairs.length ? [...pairs].sort((a, b) => a[2] - b[2]).map(p => p[0]) : [...curves.keys()], J = order.length;
  const maps = order.map(() => new Float32Array(GRID.nx * GRID.ny)), behind = order.map(() => new Int32Array(GRID.nx * GRID.ny * J).fill(-1));
  yield* sweep(all, value, curves.map(() => 0), {order, maps, behind});
  return maps.map((map, k) => {
    const top = Math.max(...map), flights = new Set();
    let squares = 0;
    map.forEach((x, c) => { if (x > 0 && x >= top - RACE) { squares++; for (let j = 0; j <= k; j++) if (behind[k][c * J + j] >= 0) flights.add(behind[k][c * J + j]); } });
    return {curve: order[k], map, top, squares, flights: [...flights]};
  });
}

/** Luck: the same search again and again, each time with every curve moved to a wrong moment, so that nothing it finds can
 *  be right. Returns the best score of each. */
export function* luck(curves, {all, value, table, flights, heard}, {tries = 24, seed = 5} = {}) {
  const r = random(seed), best = [];
  for (let k = 0; k < tries; k++) {
    const wrong = curves.map(() => (r() < .5 ? -1 : 1) * r.between(60, 500));
    const list = yield* rank(yield* sweep(all, value, wrong), curves, heard.map((h, j) => h - wrong[j]), table, flights);
    best.push(list[0]?.score ?? 0);
  }
  return best;
}

// ---- the last step: against the picture itself

/** How bright the picture is along the lines these planes would draw at x, y (dB, mean over the planes). Every plane's own
 *  note is free within one per cent. lines: [{track, from, to, f0}, …]. */
function shine(S, lines, x, y, start) {
  let sum = 0;
  for (const l of lines) {
    const curve = hear(l.track, [x, y, WORLD.ear]), g = [], cols = [];
    for (let i = l.from; i <= l.to; i += 2) { g.push(at(curve, start + S.t0 + i * S.dt)); cols.push(i); }
    let best = -Infinity;
    for (let u = -5; u <= 5; u++) {
      const f0 = l.f0 * (1 + u * .0008);
      let s = 0;
      for (let k = 0; k < g.length; k++) {
        const b = (f0 * g[k] - S.f0) / S.df, j = Math.floor(b), w = b - j;
        if (j >= 0 && j < S.nf - 1) s += clamp(S.v[cols[k] * S.nf + j] * (1 - w) + S.v[cols[k] * S.nf + j + 1] * w, 0, 25);
      }
      if (s > best) { best = s; l.now = f0; }
    }
    sum += best / g.length;
  }
  return sum / lines.length;
}

/** Climbs from an answer to the brightest spot: looks one step to every side and one step in time, goes where it is
 *  brighter, halves the step when nothing is. Returns the way there and the hill around the top. */
export function* climb(S, answer, curves, sky) {
  const lines = answer.pairs.map(([j, i]) => {
    const c = curves[j], half = clamp(1.6 * c.d / c.v, 15, 60), {track} = sky[i], t = answer.start + c.heard;
    return {track: track.filter(p => p[0] > t - half - 60 && p[0] < t + half + 40), f0: c.f0, curve: j, flight: i,
      from: clamp(Math.round((c.heard - half - S.t0) / S.dt), 0, S.nt - 1), to: clamp(Math.round((c.heard + half - S.t0) / S.dt), 0, S.nt - 1)};
  }).filter(l => l.track.length > 8 && l.to - l.from > 20);
  let now = {x: answer.x, y: answer.y, start: answer.start}, step = 320, tick = 1.6;
  const value = p => shine(S, lines, p.x, p.y, p.start), way = [];
  if (!lines.length) return {...now, way, lines: []};
  now.bright = value(now);
  way.push({...now});
  for (const l of lines) l.f0 = l.now;
  while (step > 8) {
    let best = now;
    for (const [a, b, c] of LOOK) {
      const p = {x: now.x + a * step, y: now.y + b * step, start: now.start + c * tick};
      p.bright = value(p);
      if (p.bright > best.bright) best = p;
    }
    if (best === now) { step /= 2; tick /= 2; } else { now = best; way.push({...now}); value(now); for (const l of lines) l.f0 = l.now; }
    yield;
  }
  value(now);
  const lit = lines.map(l => ({curve: l.curve, flight: l.flight, f0: l.now, from: l.from, to: l.to}));
  const n = 41, size = 1500, hill = new Float32Array(n * n), off = i => (i / (n - 1) - .5) * 2 * size;
  for (let i = 0; i < n * n; i++) {
    hill[i] = shine(S, lines, now.x + off(i % n), now.y + off(Math.floor(i / n)), now.start);
    if (i % 60 === 0) yield;
  }
  return {...now, way, lines: lit, hill, n, size};
}
const LOOK = [-1, 0, 1].flatMap(a => [-1, 0, 1].flatMap(b => [-1, 0, 1].map(c => [a, b, c]))).filter(p => p.some(x => x));

export const BAR = {luck: .01, lead: 4};

/** Could it be luck, and does any other place come close? Says so in one word. */
export function judge(answers, lucky) {
  const matched = answers[0]?.pairs.length ?? 0;
  if (matched < 2 || !lucky.length) return {verdict: 'Not located'};
  const best = answers[0].score, next = answers[1]?.score ?? 0, mean = lucky.reduce((a, b) => a + b, 0) / lucky.length;
  const sd = Math.max(1, Math.sqrt(lucky.reduce((a, b) => a + (b - mean) ** 2, 0) / lucky.length)), beta = sd * Math.sqrt(6) / Math.PI;
  const chance = -Math.expm1(-Math.exp(-(best - mean + .5772 * beta) / beta));                // the best of many tries follows Gumbel's law
  const verdict = chance > .3 ? 'Not located' : chance < BAR.luck && best - next > BAR.lead && matched > 2 ? 'Located' : 'Ambiguous';
  return {verdict, best, next, mean, chance};
}
