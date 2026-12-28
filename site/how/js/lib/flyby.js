// The program's own measure, live on the page: how much of a heard line lies on the curve that a plane would draw at a
// place, what such a match is worth, and what a plane costs that nobody heard. The rules and numbers are those of
// flyby/match.py, notes.py, sweep.py and solve.py; the lines, tables and flights come from one real run (site/tools/search.py).
//
// A place is a pin, [east, north] in metres from the real microphone. A time is in seconds since midnight UTC, and `start`
// is when the recording began. Pitches are rows of half a percent, counted from a plane's own note.
import {json, bytes} from './data.js';

export const START = 73050;                                     // 20:17:30: when the recording began, as good as we know it
export const FOUND = {pin: [-33, -34], start: START + .2};      // the program's answer (places.json)
export const SIDE = 100, SHIFTS = 90, ROW = .005, LONG = 2 * SIDE + 1;      // a line: seconds each way, and rows each way
export const REACH = 7000, FARTHEST = 8000;                    // m: planes that vote, and planes that count at all
/** Who may vote for a start: every plane that may have been heard, or, as in the program's first and rougher round, fewer. */
export const OPEN = {least: 3, reach: 8700, faint: -6, steepness: 1.2}, STRICT = {least: 1, reach: REACH, faint: -1.4, steepness: .5};
// m: the program begins a little beside a place, up to so far, and tries the planes that pass within FARTHEST of that spot. On the page all
// that may be among them count. So plane 4, 8.4 km away, does here, and in the program's own answer it happened not to
const BESIDE = 700;
const SOUND = 343, M_LAT = 110950, EAR = -28, LEVELS = 40, UNSEEN = .35, AGAIN = 100;
const PITCH = .7, SHIFT = .03, TOLERANCES = [[3, 4], [2, 2], [.5, .5], [1, .8], [2, .8], [4, .8]], JUDGE = [2, 3, 4, 5];
const ENGINES = [33, 50, 70, 94, 205].map(Math.log);           // Hz: classes of engine notes
const KINDS = 4, ROWS = 123, TIMES = 16;                       // kinds of engine; notes.bin: rows for each line and type, points x 16
const PRIOR = 500, PRIOR_START = 20, WIDE = 200;               // m, s; points of a curve

const pitch = new Float64Array(WIDE), when = new Float64Array(WIDE), count = new Float64Array(420);
const off = new Float64Array(WIDE), slope = new Float64Array(WIDE), error = new Float64Array(WIDE), heavy = new Float64Array(WIDE);
const {abs, exp, floor, hypot, log, max, min, sqrt} = Math;

/** ln(odds) that a plane is heard as a line: distance and height at its closest point (m) and speed (m/s). */
export function odds(distance, height, speed) {
  const d = log(distance), elevation = max(-2.3, log(max(height, 1)) - d - log(.2));
  return min(3.5, max(-6, -.2 - 3 * (d - log(3000)) + 2.4 * elevation + 3 * log(max(speed, 20) / 55)));
}
export const chanceOf = o => 1 / (1 + exp(-o));                // ln(odds) as a chance, 0 to 1
/** What a plane costs that should have been heard with these ln(odds) and wasn't: points, a positive number. */
export const silence = o => Math.log1p(exp(o));

let loaded = null;
/** Loads the data once and gives the measure for it. */
export const flyby = () => loaded ??= Promise.all([json('lines.json'), bytes('near.bin'), bytes('notes.bin')])
  .then(([data, near, notes]) => make(data, new Int16Array(near), new Int8Array(notes)));

function make(data, raw, tones) {
  const n = raw.length / 6, [lat0] = data.mic, first = [], cos = north => Math.cos((lat0 + north / M_LAT) * Math.PI / 180);
  const X = new Float64Array(n), Y = new Float64Array(n), H = new Float64Array(n), VX = new Float64Array(n), VY = new Float64Array(n), VZ = new Float64Array(n), T = new Float64Array(n);
  for (let i = 0; i < n; i++) { X[i] = raw[6 * i] / .7; Y[i] = raw[6 * i + 1] / .7; H[i] = raw[6 * i + 2] / 2; VX[i] = raw[6 * i + 3] / 100; VY[i] = raw[6 * i + 4] / 100; VZ[i] = raw[6 * i + 5] / 100; }
  // flights: a, b: its first sample and the one after its last; t0, t1; type; kind: of its engine, or from KINDS on one of the types
  // whose notes the program knows; line: the one it explains; plane: whose flight it is
  let at = 0;
  const flights = data.flights.map(([t, m, type, kind, line, plane], id) => {
    for (let i = 0; i < m; i++) T[at + i] = 4 * (t + i);
    first.push(at);
    return {id, a: at, b: at += m, t0: 4 * t, t1: 4 * (t + m - 1), type: data.types[type], kind, line, plane};
  });
  const lines = data.lines.map((l, j) => {
    const on = l.strength.map((s, i) => s > 0 ? i : -1).filter(i => i >= 0), total = l.strength.reduce((a, b) => a + b, 0);
    return {...l, j, first: on[0], last: on.at(-1), total, spacingLog: l.spacing > 0 ? log(l.spacing) : 0};
  });

  /** The pin as the measure needs it: where it is, and how high the ear is there. */
  function ear([east, north]) {
    const c = cos(north), x = east / c, {row, column, h} = data.ground, y = (lat0 - 24) * M_LAT + north;
    const r = Math.round(y / 500), k = Math.round((x + (data.mic[1] + 125) * 111320) * Math.cos((24 + r * 500 / M_LAT) * Math.PI / 180) / 500);
    return {x, y: north, c, ear: (h[r - row]?.[k - column] ?? 0) + EAR};
  }

  /** What flight f sounds like at p = ear(pin) between two times, into pitch[] and when[]. */
  function curve(f, p, from, to) {
    let a = f.a, m = 0, near = 1e12, c = 0;
    while (a < f.b - 1 && T[a] < from - 25) a++;
    if (a > f.a && T[a] > from - 25) a--;
    for (let k = a; k < f.b && T[k] < to + 2 && m < WIDE; k++, m++) {
      const dx = (X[k] - p.x) * p.c, dy = Y[k] - p.y, dz = H[k] - p.ear, far = sqrt(dx * dx + dy * dy + dz * dz);
      pitch[m] = -Math.log1p((dx * VX[k] + dy * VY[k] + dz * VZ[k]) / far / SOUND) / ROW;
      when[m] = T[k] + far / SOUND;
      if (far < near) { near = far; c = m; }
    }
    const k = a + c;
    return {m, a, near, i: k, closest: pitch[c], height: H[k] - p.ear, speed: hypot(VX[k], VY[k]), at: when[c]};
  }
  const stands = (u, m) => .5 * (when[min(u + 1, m - 1)] - when[max(u - 1, 0)]);

  /** Lays the curve in pitch[] and when[] on line l, whose second 0 is at `begin`. */
  function lay(l, m, closest, begin) {
    let k = 0, covered = 0, low = 1000, high = 0;
    count.fill(0);
    for (let u = 0; u < m; u++) {
      const s = when[u] - begin, a = floor(s);
      if (a < l.first || a + 1 > l.last || l.strength[a] <= 0) continue;
      const rise = l.level[a + 1] - l.level[a], o = l.level[a] + (s - a) * rise - pitch[u], w = l.strength[a] * stands(u, m);
      off[k] = o; slope[k] = min(8, abs(rise)) ** 2; error[k] = (PITCH + SHIFT * abs(pitch[u] - closest)) ** 2; heavy[k] = w;
      covered += w; k++;
      const b = floor(o + .5) + 210;
      if (b >= 14 && b < 406) { count[b] += w; low = min(low, b); high = max(high, b); }
    }
    if (high < low) return {k: 0, covered: 0, note: 0};
    let best = -1, b0 = low, b1 = low, s = 0;                  // the seven rows that hold the most
    for (let b = low - 3; b < high + 4; b++) {
      s += count[b + 3] - count[b - 4];
      if (s > best * 1.0001) { best = s; b0 = b1 = b; } else if (s >= best * .9999 && b === b1 + 1) b1 = b;
    }
    return {k, covered, note: .5 * (b0 + b1) - 210};
  }

  /** The part of the line that lies on the curve, and the engine's own note (rows) that makes it largest. */
  function share(l, {k, covered, note}, [pt, tt]) {
    if (k <= 0) return [0, 0];
    const p2 = pt * pt, t2 = tt * tt;
    let got = 0;
    for (let turn = 0; turn < 4; turn++) {                     // from three times the tolerance down to once
      const c = turn === 0 ? .5 / 9 : turn === 1 ? .5 / 2.89 : .5;
      let weight = 0, pull = 0;
      got = 0;
      for (let u = 0; u < k; u++) {
        const e = off[u] - note, v = 1 / (p2 * error[u] + t2 * slope[u]), z = c * e * e * v;
        if (z > 40) continue;
        const w = exp(-z) * heavy[u];
        got += w; weight += w * v; pull += w * v * e;
      }
      if (turn < 3 && weight > 0) note += pull / weight;
    }
    return [min(1, got / l.total + UNSEEN * max(0, 1 - covered / l.total)), note];
  }
  function look(table, s) {
    const z = min(LEVELS - 1.001, max(0, s * LEVELS - .5)), k = floor(z);
    return table[k] + (z - k) * (table[k + 1] - table[k]);
  }
  function engine(l, note) {                                   // the class of the engine's note, without the motion; -1: none
    if (!l.spacingLog) return -1;
    const at = l.spacingLog + (note - SHIFTS) * ROW;
    let c = -1;
    for (const edge of ENGINES) if (at >= edge) c++;
    return c < 4 ? c : -1;
  }
  /** What the notes of line l add for a plane of this kind whose own pitch lies in this row: points. */
  function sounds(kind, l, note) {
    if (kind < KINDS) { const c = engine(l, note); return c < 0 ? 0 : data.engines[kind][c]; }
    const z = min(ROWS - 1.001, max(0, note - SHIFTS + (ROWS >> 1))), k = floor(z), at = (l.j * data.sorts + kind - KINDS) * ROWS + k;
    return (tones[at] + (z - k) * (tones[at + 1] - tones[at])) / TIMES;
  }
  /** What a plane is, is one fact, however often it passes: so much of what line l's notes add was known by its other lines. odds:
   *  how likely each kind and type is by those, data.share without any; keep: line l is one of them from now on. */
  function known(kind, l, note, odds, keep) {
    if (kind === 0) return 0;
    const c = kind < KINDS ? engine(l, note) : 0;
    let total = 0;
    for (let t = kind < KINDS ? 1 : KINDS; t < (kind < KINDS ? KINDS : odds.length); t++) {
      const mean = kind >= KINDS ? data.mean[l.j][t - KINDS] : c >= 0 ? exp(data.engines[t][c]) : 1;
      total += odds[t] * mean;
      if (keep) odds[t] *= mean;
    }
    return log(total);
  }

  /** What the curve in pitch[] and when[] is worth on line l, whose second 0 is at `begin`, for a plane of this kind: value
   *  (points, without the odds that such a plane is heard), share, note, and the tolerance that suits it best. */
  function weigh(l, kind, m, closest, begin, tolerance) {
    const laid = lay(l, m, closest, begin);
    let value, best, s, note;
    if (tolerance !== null) {
      best = tolerance;
      [s, note] = share(l, laid, TOLERANCES[best]);
      value = look(l.worth[best], s);
    } else {
      let total = 0, top = -1e9;
      for (const t of JUDGE) {
        const [a, b] = share(l, laid, TOLERANCES[t]), v = look(l.worth[t], a);
        total += exp(v) / JUDGE.length;
        if (v > top) { top = v; s = a; note = b; best = t; }
      }
      value = log(total);
    }
    const sound = sounds(kind, l, note);
    return {value: value + sound, sound, share: s, note, best};
  }
  /** Line l against flight f at p = ear(pin), if the recording began at `start`. tolerance: null judges as the program does
   *  at the end, 0 or 1 is one of the wide ones it searches with. value: what the match is worth to a place that has it
   *  instead of a silent plane; worth: what it adds to the place's points; sound: the part of both that the aircraft's own notes
   *  bring. share: how much of the line lies on the curve;
   *  note: the plane's own note, in rows of the line. */
  function judge(l, f, p, start, tolerance = null) {
    const begin = start + l.middle - SIDE, q = curve(f, p, begin + l.first, begin + l.last);
    if (q.m < 3) return {value: -1, worth: -1, sound: 0, chance: 0, share: 0, note: 0, best: 0, ...q};
    const chance = odds(q.near, q.height, q.speed), w = weigh(l, f.kind, q.m, q.closest, begin, tolerance), value = w.value + chance;
    return {...w, value, worth: value - silence(chance), chance, ...q};
  }

  /** The same curve as points to draw: [[seconds from the middle of the line, rows of the line], …], and how much of the
   *  line lies within 1 % of it (0 to 1). */
  function drawn(l, f, p, start, note, half = SIDE) {
    const begin = start + l.middle - SIDE, {m} = curve(f, p, begin + SIDE - half, begin + SIDE + half), pts = [];
    let on = 0, all = 0;
    for (let u = 0; u < m; u++) {
      const s = when[u] - begin, a = floor(s);
      pts.push([s - SIDE, pitch[u] + note]);
      if (a < l.first || a + 1 > l.last || l.strength[a] <= 0) continue;
      const w = l.strength[a] * stands(u, m);
      all += w;
      if (abs(l.level[a] + (s - a) * (l.level[a + 1] - l.level[a]) - pitch[u] - note) <= 2) on += w;
    }
    return {pts, within: all ? on / l.total : 0};
  }

  const apart = (i, p) => ((X[i] - p.x) * p.c) ** 2 + (Y[i] - p.y) ** 2 + (H[i] - p.ear) ** 2;
  /** Flights near p between two times, the closest first, at most twelve. */
  function around(p, from, to) {
    const out = [];
    for (const f of flights) {
      if (f.t1 < from || f.t0 > to) continue;
      let best = (FARTHEST + BESIDE) ** 2, i = -1;
      for (let k = f.a + max(0, Math.ceil((from - f.t0) / 4)); k < f.b && T[k] < to; k++) { const d = apart(k, p); if (d < best) { best = d; i = k; } }
      if (i >= 0) out.push([best, f, i]);
    }
    return out.sort((a, b) => a[0] - b[0]).slice(0, 12);
  }

  /** Planes to lines, best match first: a line has one plane, and one pass makes one line. A further line of a plane is worth what it
   *  adds to the ones that it has. */
  function handOut(p, start, tolerance = null) {
    let all = [];
    for (const l of lines) {
      const begin = start + l.middle - SIDE;
      for (const [, f, i] of around(p, begin + l.first - 30, begin + l.last + 5)) {
        const m = judge(l, f, p, start, tolerance);
        if (m.value > 0) all.push({...m, l, f, t: T[i]});
      }
    }
    const out = [], total = new Map(all.map(m => [m, m.value]));
    while (all.length) {
      const m = all.reduce((a, b) => b.value > a.value ? b : a);
      if (m.value <= 0) break;
      out.push({...m, worth: m.worth - (total.get(m) - m.value)});
      const odds = [...data.share], its = out.filter(o => o.f.plane === m.f.plane);
      let before = 0;
      for (const o of its) before = known(m.f.kind, o.l, o.note, odds, true);
      before = its.length > 1 ? max(0, before) : 0;            // together never worth more than one by one
      all = all.filter(o => o.l !== m.l && !(o.f === m.f && abs(o.t - m.t) < AGAIN));
      for (const o of all) if (o.f.plane === m.f.plane) o.value = total.get(o) + before - max(0, known(o.f.kind, o.l, o.note, odds, false));
    }
    return out.sort((a, b) => a.l.j - b.l.j);
  }

  /** Planes that passed the pin during the recording and explain no line: [{f, near, height, speed, at, chance, cost}, …]. */
  function unheard(p, start, matches) {
    const all = [];
    for (const f of flights) {
      if (f.t1 < start - 30 || f.t0 > start + data.length) continue;
      for (let i = f.a + 1; i < f.b - 1; i++) {
        const d2 = apart(i, p);
        if (d2 > FARTHEST ** 2 || d2 > apart(i - 1, p) || d2 >= apart(i + 1, p)) continue;
        const height = H[i] - p.ear, speed = hypot(VX[i], VY[i]), near = sqrt(d2), at = T[i] + near / SOUND - start;
        if (height < 30 || speed < 15 || at < 10 || at > data.length - 10) continue;
        if (matches.some(m => m.f === f && abs(m.t - T[i]) < AGAIN)) continue;
        const chance = odds(near, height, speed);
        all.push({f, i, near, height, speed, at, t: T[i], chance, cost: silence(chance)});
      }
    }
    all.sort((a, b) => b.chance - a.chance);                   // a plane that circles counts once, at its best moment
    return all.filter((a, k) => !all.slice(0, k).some(b => b.f === a.f && abs(b.t - a.t) < AGAIN));
  }

  /** The whole account of a pin and a start: {points, matches, silent, cost}. */
  function place(pin, start) {
    const p = ear(pin), matches = handOut(p, start), silent = unheard(p, start, matches), cost = silent.reduce((s, v) => s + v.cost, 0);
    return {points: matches.reduce((s, m) => s + m.worth, 0) - cost, matches, silent, cost, start, pin};
  }

  const five = lines.filter(l => l.plane).sort((a, b) => a.plane - b.plane).map(l => [l, flights.find(f => f.line === l.j + 1)]);
  /** Only the five planes that the program found, each against its own line, in the order of their numbers on the page. Fast enough
   *  to follow a finger. */
  const pairs = (pin, start) => { const p = ear(pin); return five.map(([l, f]) => ({...judge(l, f, p, start), l, f})); };
  /** The start within so many seconds around the given one that suits these five planes best. */
  function clock(pin, start, within = 6, step = 1) {
    let best = start, top = -1e9;
    for (let d = -within; d <= within; d += step) {
      const sum = pairs(pin, start + d).reduce((s, m) => s + Math.max(0, m.value > 0 ? m.worth : 0), 0);
      if (sum > top) { top = sum; best = start + d; }
    }
    return best;
  }

  /** What one line says about the place and the start: adds to the equations n * (east, north, start) = b. */
  function pull(m, p, start, note, wide, n, b) {
    const {l, f, best} = m, begin = start + l.middle - SIDE, q = curve(f, p, begin + l.first, begin + l.last), [pt, tt] = TOLERANCES[best], scale = 10 / l.total;
    let w0 = 0, r0 = 0;
    const s = [0, 0, 0], r = [0, 0, 0], sq = [0, 0, 0, 0, 0, 0];
    for (let u = 0; u < q.m; u++) {
      const at = when[u] - begin, k = floor(at);
      if (k < l.first || k + 1 > l.last || l.strength[k] <= 0) continue;
      const rise = l.level[k + 1] - l.level[k], o = l.level[k] + (at - k) * rise - pitch[u] - note, sl = min(8, max(-8, rise));
      const variance = ((pt * (PITCH + SHIFT * abs(pitch[u] - q.closest))) ** 2 + (sl * tt) ** 2) * wide * wide;
      if (o * o > 25 * variance) continue;
      const i = q.a + u, dx = (X[i] - p.x) * p.c, dy = Y[i] - p.y, dz = H[i] - p.ear, far = sqrt(dx * dx + dy * dy + dz * dz);
      const v = (dx * VX[i] + dy * VY[i] + dz * VZ[i]) / far, per = 1 / (far * (1 + v / SOUND)) / (SOUND * ROW);
      const by = [-sl * dx / (far * SOUND) - (VX[i] - v * dx / far) * per, -sl * dy / (far * SOUND) - (VY[i] - v * dy / far) * per, -sl];
      const w = scale * l.strength[k] * stands(u, q.m) * exp(-.5 * o * o / variance) / variance;
      w0 += w; r0 += w * o;
      for (let a = 0; a < 3; a++) { s[a] += w * by[a]; r[a] -= w * by[a] * o; }
      sq[0] += w * by[0] * by[0]; sq[1] += w * by[1] * by[1]; sq[2] += w * by[2] * by[2];
      sq[3] += w * by[0] * by[1]; sq[4] += w * by[0] * by[2]; sq[5] += w * by[1] * by[2];
    }
    if (w0 <= 0) return null;
    [[0, 0], [1, 1], [2, 2], [0, 1], [0, 2], [1, 2]].forEach(([a, c], i) => { const v = sq[i] - s[a] * s[c] / w0; n[a][c] += v; if (a !== c) n[c][a] += v; });
    for (let a = 0; a < 3; a++) b[a] += r[a] + s[a] * r0 / w0;
    return {w0, r0, s};
  }

  /** From a rough place to the exact one, as the program does it: planes are handed to lines, then place, start and notes move to
   *  where the lines lie closest to the curves, and again. Returns every step, [{pin, start}, …], the last one is the end. */
  function settle(pin, start) {
    let [e, nn] = pin, east = 0, north = 0, later = 0, before = '';
    const path = [{pin: [e, nn], start}];
    for (let turn = 0; turn < 5; turn++) {
      const matches = handOut(ear([e, nn]), start, turn < 2 ? turn : null), who = matches.map(m => `${m.l.j}:${m.f.id}`).join();
      if (!matches.length || turn === 4 || who === before && turn > 2) break;
      before = who;
      const notes = matches.map(m => m.note);
      for (let step = 0; step < 4; step++) {
        const n = [[1 / PRIOR ** 2, 0, 0], [0, 1 / PRIOR ** 2, 0], [0, 0, 1 / PRIOR_START ** 2]], b = [-east / PRIOR ** 2, -north / PRIOR ** 2, -later / PRIOR_START ** 2];
        const p = ear([e, nn]), follow = matches.map((m, i) => pull(m, p, start, notes[i], step ? 1 : 1.5, n, b));
        let [de, dn, ds] = three(n, b);
        const part = min(1, 300 / max(1e-9, hypot(de, dn)), 6 / max(1e-9, abs(ds)));
        de *= part; dn *= part; ds *= part;
        follow.forEach((q, i) => { if (q) notes[i] += (q.r0 + q.s[0] * de + q.s[1] * dn + q.s[2] * ds) / q.w0; });
        e += de; nn += dn; start += ds; east += de; north += dn; later += ds;
        path.push({pin: [e, nn], start});
        if (abs(de) + abs(dn) < 2 && abs(ds) < .03) break;
      }
    }
    return path;
  }

  // every moment at which a flight was nearest to p: [flight, sample, distance]
  function* passes(p, reach) {
    for (const f of flights) for (let i = f.a + 1; i < f.b - 1; i++) {
      const d2 = apart(i, p);
      if (d2 <= reach * reach && d2 <= apart(i - 1, p) && d2 < apart(i + 1, p)) yield [f, i, sqrt(d2)];
    }
  }
  /** The votes of a pin: which plane of the whole day would have drawn one of the lines here, and when would the recording have begun
   *  then? [{start, l, f, share, value, at, near}, …] in order of start. least: what a match must be worth. Judged as exactly as the
   *  program does in its last round. Its first round is stricter about who may vote: planes up to 7 km away (reach) that are heard at
   *  least one time in five (faint: ln(odds)) and fall about as fast as the line (steepness: ln). See STRICT. */
  function votes(pin, {least, reach, faint, steepness} = OPEN) {
    const p = ear(pin), out = [];
    for (const [f, i, near] of passes(p, reach)) {
      const height = H[i] - p.ear, speed = hypot(VX[i], VY[i]), chance = odds(near, height, speed);
      if (height < 30 || speed < 15 || chance < faint) continue;
      const at = T[i] + near / SOUND, q = curve(f, p, at - 130, at + 130);
      let steep = 0, moment = at;                              // when its note falls fastest
      for (let u = 1; u < q.m - 1; u++) if (abs(when[u] - at) < 60) {
        const v = (pitch[u - 1] - pitch[u + 1]) / (when[u + 1] - when[u - 1]);
        if (v > steep) { steep = v; moment = when[u]; }
      }
      steep *= ROW * SOUND;                                    // m/s per s, like a line's fall
      for (const l of lines) {
        const guess = moment - l.t, begin = l.middle - SIDE;   // guess: the recording's start, if this plane drew this line
        if (abs(log(steep / l.fall)) > steepness || guess < -8 || guess > 86408) continue;
        // slow planes far away have no sharp steepest moment: there the start is looked for further around the guess
        const wide = 6 + .15 * near / speed;
        let start = guess, most = .3, best = null;
        for (let d = -wide; d <= wide; d += 3) { const [s] = share(l, lay(l, q.m, q.closest, guess + d + begin), TOLERANCES[1]); if (s > most) { most = s; start = guess + d; } }
        if (most <= .3) continue;
        for (const step of [2, 1]) for (const d of best ? [-step, step] : [-step, 0, step]) {
          const m = weigh(l, f.kind, q.m, q.closest, start + d + begin, null);
          if (!best || m.value > best.value) best = {...m, start: start + d};
        }
        if (best.value >= least) out.push({start: best.start, l, f, share: best.share, value: best.value, at, near, height});
      }
    }
    return out.sort((a, b) => a.start - b.start);
  }
  /** Where the votes of different lines and different planes agree best: {votes: […], sum, start}, or null. within: s. */
  function agreement(list, within = 14) {
    let best = null;
    for (let a = 0; a < list.length; a++) {
      const by = new Map(), of = new Map();
      for (let b = a; b < list.length && list[b].start <= list[a].start + within; b++) if (!(by.get(list[b].f)?.value >= list[b].value)) by.set(list[b].f, list[b]);
      for (const v of by.values()) if (!(of.get(v.l)?.value >= v.value)) of.set(v.l, v);
      const sum = [...of.values()].reduce((s, v) => s + v.value, 0);
      if (of.size > 1 && !(best?.sum >= sum)) best = {votes: [...of.values()], sum, start: list[a].start};
    }
    return best;
  }

  return {...data, lines, flights, ear: pin => ear(pin), judge: (l, f, pin, start, tolerance) => judge(l, f, ear(pin), start, tolerance),
    drawn: (l, f, pin, start, note, half) => drawn(l, f, ear(pin), start, note, half), place, pairs, clock, settle, votes, agreement,
    /** A flight's way over the ground, [[t, east, north, height above the sea (m)], …], between two times. */
    way: (f, from = -1e9, to = 1e9) => { const out = []; for (let i = f.a; i < f.b; i++) if (T[i] >= from && T[i] <= to) out.push([T[i], X[i] * cos(Y[i]), Y[i], H[i] + 30]); return out; },
    /** A curve given as pitches (rows) at evenly spaced times, against line l: value, share, note. The curve's middle falls `late` s
     *  after the steepest moment of the line. For the random planes of crowd.bin. */
    lay(l, rows, every, late) {
      const begin = -(l.t - l.middle + SIDE), m = rows.length;
      for (let u = 0; u < m; u++) { pitch[u] = rows[u]; when[u] = (u - (m - 1) / 2) * every + late; }
      const laid = lay(l, m, 0, begin);
      let total = 0, best = [0, 0], top = -1e9;
      for (const t of JUDGE) { const s = share(l, laid, TOLERANCES[t]), v = look(l.worth[t], s[0]); total += exp(v) / JUDGE.length; if (v > top) { top = v; best = s; } }
      return {value: log(total), share: best[0], note: best[1]};
    },
    near: pin => { const p = ear(pin); return flights.map(f => { let best = 1e18, i = -1; for (let k = f.a; k < f.b; k++) { const d = apart(k, p); if (d < best) { best = d; i = k; } } return {f, near: sqrt(best), t: T[i]}; }); },
  };
}

/** Solves the symmetric equations n * v = b for three unknowns. */
function three(n, b) {
  const [[a, d, e], [, f, g], [, , h]] = n, c00 = f * h - g * g, c01 = e * g - d * h, c02 = d * g - e * f, det = a * c00 + d * c01 + e * c02;
  if (!(det > 0)) return [0, 0, 0];
  const c11 = a * h - e * e, c12 = d * e - a * g, c22 = a * f - d * d;
  return [(c00 * b[0] + c01 * b[1] + c02 * b[2]) / det, (c01 * b[0] + c11 * b[1] + c12 * b[2]) / det, (c02 * b[0] + c12 * b[1] + c22 * b[2]) / det];
}
