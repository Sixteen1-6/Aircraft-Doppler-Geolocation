// Chapter "play", the ear: from sound to a picture, and from the picture to falling curves. Knows nothing about flights.
import {spectrogram, whiten, unsteady, ridge} from '../lib/dsp.js';
import {pass, fitPass, solve, clamp, SOUND} from '../lib/physics.js';
import {WORLD} from './play-world.js';

// What counts as a propeller plane going by
export const KEEP = {note: [68, 148], speed: [30, 170], distance: [150, 9000], points: 25, off: .0045, seen: .4, bright: 3.6};

/** The sound as a picture (see chapter "picture"), in pieces: columns, then background, then steady notes. Returns the raw
 *  picture (dB, usual: its middle level), flat (dB above the background) and clean (without steady notes). */
export function* look(sound) {
  const {rate} = WORLD, opts = {win: 1, hop: .5, lo: 45, hi: 250}, hop = opts.hop * rate, nt = Math.floor((sound.length - rate) / hop) + 1;
  let S = null;
  for (let a = 0; a < nt; a += 40) {
    const n = Math.min(40, nt - a), part = spectrogram(sound.subarray(a * hop, (a + n - 1) * hop + rate), rate, opts);
    S ||= {...part, nt, v: new Float32Array(nt * part.nf)};
    S.v.set(part.v, a * S.nf);
    yield;
  }
  const flat = {...S, v: new Float32Array(S.v.length)}, long = Math.round(120 / S.dt);
  for (let a = 0; a < nt; a += long) {
    const n = Math.min(long, nt - a);
    flat.v.set(whiten({...S, nt: n, v: S.v.subarray(a * S.nf, (a + n) * S.nf)}, 1e9).v, a * S.nf);
    yield;
  }
  const clean = {...S, v: new Float32Array(S.v.length)}, few = 12;
  for (let j = 0; j < S.nf; j += few) {
    const m = Math.min(few, S.nf - j), v = new Float32Array(nt * m);
    for (let i = 0; i < nt; i++) for (let k = 0; k < m; k++) v[i * m + k] = flat.v[i * S.nf + j + k];
    const u = unsteady({...S, nf: m, v});
    for (let i = 0; i < nt; i++) for (let k = 0; k < m; k++) clean.v[i * S.nf + j + k] = u.v[i * m + k];
    yield;
  }
  return {raw: {...S, usual: S.v.filter((_, i) => i % 211 === 0).sort()[Math.floor(S.v.length / 422)]}, flat, clean};
}

// ---- finding curves: every shape of fall is laid on every spot of the picture

const FINE = .006, SLOW = 3;                                 // one step of pitch is 0.6 %, one step of time three columns

/** The picture with pitch in equal steps of percent, where the same fall has the same shape at every note. Given L, only
 *  its rows from to to are worked out again. */
function coarse(S, L = null, from = 0, to = Infinity) {
  const nt = Math.floor(S.nt / SLOW), nl = Math.floor(Math.log((S.f0 + (S.nf - 2) * S.df) / S.f0) / FINE);
  const at = Int32Array.from({length: nl}, (_, l) => Math.max(1, Math.round(S.f0 * (Math.exp(l * FINE) - 1) / S.df))), first = !L;
  L ||= {nt, nl, v: new Float32Array(nt * nl), mean: 0, sd: 1, row: f => Math.round(Math.log(f / S.f0) / FINE), note: l => S.f0 * Math.exp(l * FINE)};
  for (let i = Math.max(0, from); i < Math.min(nt, to); i++) for (let l = 0; l < nl; l++) {
    let x = 0;
    for (let c = i * SLOW; c < (i + 1) * SLOW; c++) { const a = c * S.nf + at[l]; x += clamp(Math.max(S.v[a - 1], S.v[a], S.v[a + 1]), 0, 16); }
    L.v[i * nl + l] = (x - L.mean) / L.sd;
  }
  if (first) {
    let sum = 0, sq = 0;
    for (const x of L.v) { sum += x; sq += x * x; }
    L.mean = sum / L.v.length; L.sd = Math.sqrt(sq / L.v.length - L.mean ** 2);
    for (let i = 0; i < L.v.length; i++) L.v[i] = (L.v[i] - L.mean) / L.sd;
  }
  return L;
}

const SHAPES = [];
for (const v of [55, 75, 100, 130]) for (const tau of [7, 11, 18, 28, 44, 66]) if (v * tau < 9000) {
  const half = Math.round(clamp(2 * tau, 15, 60) / 1.5), steps = [];
  for (let k = -half; k <= half; k++) steps.push(Math.round(Math.log(pass(k * 1.5 + v * tau / SOUND, {v, d: v * tau}).f) / FINE));
  SHAPES.push({v, d: v * tau, half, steps});
}

/** How well one shape sits with its middle at time step i, for n notes from l0 on: the brightness under it, in units of
 *  luck. Into sum. (No shape reaches past the edges of the picture's pitches.) */
function lay(L, {half, steps}, i, l0, n, sum) {
  const a = Math.max(0, i - half), b = Math.min(L.nt - 1, i + half), v = L.v;
  sum.fill(0);
  for (let k = a; k <= b; k++) {
    const row = k * L.nl + l0 + steps[k - i + half];
    for (let l = 0; l < n; l++) sum[l] += v[row + l];
  }
  const many = b - a + 1, scale = many > half ? 1 / Math.sqrt(many) : 0;
  for (let l = 0; l < n; l++) sum[l] *= scale;
  return sum;
}

/** Follows the bright line near curve p, half seconds to each side: the best path in a strip of ± wide rows. */
function follow(S, p, half, wide) {
  const T = p.tc + p.d / SOUND, a = clamp(Math.round((T - half - S.t0) / S.dt), 0, S.nt - 1), b = clamp(Math.round((T + half - S.t0) / S.dt), 0, S.nt), nf = 2 * wide + 1;
  if (b - a < 20) return [];
  const v = new Float32Array((b - a) * nf), mid = new Float32Array(b - a);
  for (let i = a; i < b; i++) {
    mid[i - a] = (pass(S.t0 + i * S.dt, p).f - S.f0) / S.df;
    for (let o = 0; o < nf; o++) { const j = Math.round(mid[i - a]) + o - wide; if (j >= 0 && j < S.nf) v[(i - a) * nf + o] = S.v[i * S.nf + j]; }
  }
  const {path} = ridge({nt: b - a, nf, v}, {drop: 1, rise: 1, cost: .8}), pts = [];
  for (let i = 0; i < b - a; i++) {
    const o = path[i], at = i * nf + o, y = v[at];
    if (y < 6 || o < 1 || o > nf - 2) continue;
    const bend = v[at - 1] - 2 * y + v[at + 1], off = bend < 0 ? clamp(.5 * (v[at - 1] - v[at + 1]) / bend, -.5, .5) : 0;
    pts.push([S.t0 + (a + i) * S.dt, S.f0 + (Math.round(mid[i]) + o - wide + off) * S.df, y]);
  }
  return pts;
}

/** Mean brightness (dB) of a picture along a curve, half seconds to each side of its middle. */
export function along(S, p, half) {
  const T = p.tc + p.d / SOUND, a = Math.max(0, Math.round((T - half - S.t0) / S.dt)), b = Math.min(S.nt - 1, Math.round((T + half - S.t0) / S.dt));
  let sum = 0;
  for (let i = a; i <= b; i++) { const j = Math.round((pass(S.t0 + i * S.dt, p).f - S.f0) / S.df); if (j >= 0 && j < S.nf) sum += clamp(S.v[i * S.nf + j], -5, 20); }
  return b > a ? sum / (b - a + 1) : 0;
}

const inside = (x, [a, b]) => x >= a && x <= b;

/** The share of the time around the middle in which the line can really be seen on the curve. */
function seen(S, pts, p) {
  const T = p.tc + p.d / SOUND, half = clamp(1.5 * p.d / p.v, 12, 60), span = Math.min(S.nt * S.dt, T + half) - Math.max(0, T - half);
  return pts.filter(([t, f]) => Math.abs(t - T) < half && Math.abs(f - pass(t, p).f) < .8).length * S.dt / span;
}

/** How sure the fitted numbers are: the spread of ln v, ln d and of the moment it is heard closest, from how much each
 *  one moves the points. Returns {inv: the inverse spread of (ln v, ln d) as [a, b, c] for a x² + 2 b x y + c y², time}. */
function spread(pts, p) {
  const f = q => pts.map(([t]) => pass(t, q).f), base = f(p), h = 1e-3, sd = Math.max(p.rms, .25);
  const near = [{...p, v: p.v * (1 + h)}, {...p, d: p.d * (1 + h), tc: p.tc - p.d * h / SOUND}, {...p, tc: p.tc + h}, {...p, f0: p.f0 + h}];
  const J = near.map(q => f(q).map((x, i) => (x - base[i]) / h));
  const N = J.map(a => J.map(b => a.reduce((s, x, i) => s + x * b[i], 0) * .5 / sd ** 2));                       // neighbours overlap: half count
  const cov = [0, 1, 2].map(i => solve(N, [0, 1, 2, 3].map(j => +(i === j))));
  if (cov.some(c => !c)) return null;
  const vv = cov[0][0] + .015 ** 2, dd = cov[1][1] + .04 ** 2, vd = cov[0][1], det = vv * dd - vd * vd;            // a floor, for gentle turns
  return {inv: [dd / det, -vd / det, vv / det], time: Math.sqrt(cov[2][2] + .25)};
}

/** All falling curves in a recording, in time order: [{v, d, f0, tc, heard, points, rms, bright, inv, time}, …]. They are
 *  found where steady notes are taken out (clean), and measured where they are still in (flat): taking them out also
 *  nibbles at the ends of a curve, where its note hardly changes. */
export function* trace({flat, clean}) {
  const S = {...clean, v: Float32Array.from(clean.v)}, F = {...flat, v: Float32Array.from(flat.v)}, found = [];
  const L = coarse(S), l0 = L.row(KEEP.note[0]), n = L.row(KEEP.note[1]) - l0 + 1;
  const best = new Float32Array(L.nt * n), shape = new Uint8Array(L.nt * n), z = new Float32Array(n), one = new Float32Array(1);
  yield;
  for (let s = 0; s < SHAPES.length; s++) {
    for (let i = 4; i < L.nt - 4; i++) {
      lay(L, SHAPES[s], i, l0, n, z);
      for (let l = 0, at = i * n; l < n; l++, at++) if (z[l] > best[at]) { best[at] = z[l]; shape[at] = s; }
    }
    yield;
  }
  const peaks = [];
  for (let i = 4; i < L.nt - 4; i++) for (let l = 1; l < n - 1; l++) {
    const z = best[i * n + l];
    if (z < 6.5) continue;
    let top = true;
    for (let a = -3; a <= 3 && top; a++) for (let b = -3; b <= 3 && top; b++) top = best[clamp(i + a, 0, L.nt - 1) * n + clamp(l + b, 0, n - 1)] <= z;
    if (top) peaks.push([z, i, l + l0, shape[i * n + l]]);
  }
  peaks.sort((a, b) => b[0] - a[0]);
  for (const [, i, l, s] of peaks.slice(0, 160)) {
    if (found.length >= 9) break;
    const q = SHAPES[s];
    if (lay(L, q, i, l, 1, one)[0] < 6.5) continue;                     // it was part of a curve already taken out
    let p = {v: q.v, d: q.d, f0: L.note(l), tc: (i * SLOW + 1) * S.dt + S.t0 - q.d / SOUND}, pts = [];
    for (const [from, half, wide] of [[S, 1.5, 12], [S, 2.5, 8], [F, 3, 5], [F, 3.5, 4]]) {
      pts = follow(from, p, clamp(half * p.d / p.v, 18, 75), wide);
      if (pts.length < KEEP.points) break;
      p = fitPass(pts.filter((_, k) => k % 2 === 0), p, {steps: 14, soft: .8});
      if (p.d > 12000 || p.d < 60 || p.v > 250) break;
    }
    yield;
    const T = p.tc + p.d / SOUND, bright = along(F, p, clamp(p.d / p.v, 12, 40)), sure = pts.length >= KEEP.points && spread(pts, p);
    if (!sure || !inside(p.v, KEEP.speed) || !inside(p.d, KEEP.distance) || !inside(p.f0, KEEP.note) || p.rms > KEEP.off * p.f0 || bright < KEEP.bright
      || !inside(T, [6, S.nt * S.dt - 6]) || seen(S, pts, p) < KEEP.seen || Math.min(pts.filter(x => x[0] < T).length, pts.filter(x => x[0] > T).length) < 6) continue;
    found.push({v: p.v, d: p.d, f0: p.f0, tc: p.tc, heard: T, rms: p.rms, bright, points: pts, ...sure});
    for (let k = 1; k <= 3; k++) for (const x of [S, F]) wipe(x, {...p, f0: p.f0 * k});
    const mid = (T - S.t0) / S.dt / SLOW, far = 200 / S.dt / SLOW;
    coarse(S, L, Math.floor(mid - far), Math.ceil(mid + far));
    yield;
  }
  return found.sort((a, b) => a.heard - b.heard);
}

/** Takes a curve that has been found out of the picture, so that the next search finds the next one. */
function wipe(S, p) {
  for (let i = 0; i < S.nt; i++) {
    const t = S.t0 + i * S.dt, a = (pass(t - .5, p).f - S.f0) / S.df, b = (pass(t + .5, p).f - S.f0) / S.df;
    if (Math.abs(t - p.tc - p.d / SOUND) > 200) continue;
    for (let j = Math.max(0, Math.round(b) - 4); j <= Math.min(S.nf - 1, Math.round(a) + 4); j++) S.v[i * S.nf + j] = 0;
  }
}
