// What a flight says about where you were: you are at its side, on the line at a right angle to its path, as far away
// as its curve asks for. Shared by the chapters "line" and "cross".
import {C, line} from '../lib/stage.js';
import {where, SOUND} from '../lib/physics.js';

/** What the sound alone gives for planes 1 and 2, from the curve that runs best through the points of each line: the
 *  moment each is heard closest (seconds into the recording), its distance then (m), and the limits for
 *  speed²/distance (m/s²). */
export const HEARD = [{t: 2155.5, d: 6302, k: [2.04, 4.15]}, {t: 3074.1, d: 3001, k: [2.43, 4.93]}];
export const GAP = HEARD[1].t - HEARD[0].t;                  // 918.6 s: 15 minutes and 19 seconds
export const SLACK = 12;                                     // how far off the gap may be, s
const LEFT = HEARD.map(e => e.t - e.d / SOUND);              // when that sound left the planes, s
export const MIC = 5;                                        // the microphone's height, m above the sea

/** A plane at time t: its place p = [east, north, height], its direction u (length one) and its speed v over ground. */
export function moving(track, t, half = 12) {
  const a = where(track, t - half), b = where(track, t + half), n = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1e-9;
  return {t, p: where(track, t), u: [(b[0] - a[0]) / n, (b[1] - a[1]) / n], v: n / (2 * half)};
}

/** The nearest and the farthest distance over ground, to either side, at which speed²/distance stays inside k. */
export const asked = (m, k) => k.map(x => m.v ** 2 / x).sort((a, b) => a - b).map(d => Math.sqrt(Math.max(0, d * d - (m.p[2] - MIC) ** 2)));

/** The one place that is at a right angle to both planes, and what follows from it: the distances d1 and d2, the
 *  moments its sound is heard, speed²/distance, and det, the sine of the angle between the two paths. */
export function meet(a, b) {
  const p = a.p[0] * a.u[0] + a.p[1] * a.u[1], q = b.p[0] * b.u[0] + b.p[1] * b.u[1], det = a.u[0] * b.u[1] - a.u[1] * b.u[0];
  const x = (p * b.u[1] - q * a.u[1]) / det, y = (a.u[0] * q - b.u[0] * p) / det;
  const d1 = Math.hypot(x - a.p[0], y - a.p[1], a.p[2] - MIC), d2 = Math.hypot(x - b.p[0], y - b.p[1], b.p[2] - MIC);
  return {x, y, d1, d2, p, q, det, heard1: a.t + d1 / SOUND, heard2: b.t + d2 / SOUND, k1: a.v ** 2 / d1, k2: b.v ** 2 / d2};
}

/** Two flights, if the recording had started s seconds later than it did: where they were at the two moments the sound
 *  gives, the place that is at a right angle to both, and how well it suits the sound. want: the distances each curve
 *  allows, [near, far]; off: how far d1, d2 and the gap are from what is wanted, where -1 to 1 is allowed. */
export function lockAt(one, two, s) {
  const a = moving(one, LEFT[0] + s), b = moving(two, LEFT[1] + s), m = meet(a, b), gap = m.heard2 - m.heard1;
  const want = [a, b].map((q, i) => [q.v ** 2 / HEARD[i].k[1], q.v ** 2 / HEARD[i].k[0]]);
  const off = [...[m.d1, m.d2].map((d, i) => Math.log(d * d / want[i][0] / want[i][1]) / Math.log(want[i][1] / want[i][0])), (gap - GAP) / SLACK];
  const fits = off.map(x => Math.abs(x) <= 1);
  return {...m, s, a, b, gap, want, off, fits, open: fits.every(Boolean)};
}

/** Draws the blue bars at a plane's sides: every place on them is as far away as the curve asks for. v: a map view. */
export function bars(g, v, m, k, {width = 9, alpha = .75} = {}) {
  const [near, far] = asked(m, k), x = m.p[0], y = m.p[1], nx = -m.u[1], ny = m.u[0];
  const run = (a, b) => line(g, [[v.X(x + nx * a), v.Y(y + ny * a)], [v.X(x + nx * b), v.Y(y + ny * b)]], {color: C.hear, width, alpha});
  if (near < 60) run(-far, far); else { run(near, far); run(-far, -near); }
}

/** The small square that marks a right angle at x, y, between the direction u and the direction to tx, ty (metres). */
export function square(g, v, m, tx, ty, {size = 9, color = C.ink} = {}) {
  const x = v.X(m.p[0]), y = v.Y(m.p[1]), n = Math.hypot(tx - m.p[0], ty - m.p[1]) || 1;
  const a = [m.u[0] * size, -m.u[1] * size], b = [(tx - m.p[0]) / n * size, -(ty - m.p[1]) / n * size];
  line(g, [[x + a[0], y + a[1]], [x + a[0] + b[0], y + a[1] + b[1]], [x + b[0], y + b[1]]], {color, width: 1.5});
}

/** Whether two boxes [left, top, right, bottom] touch: used to keep words clear of each other. */
export const touch = (a, b) => a[0] < b[2] && a[2] > b[0] && a[1] < b[3] && a[3] > b[1];

/** Room for words, long x high px, in a corner between a plane's path and the line at a right angle to it: the middle of
 *  the words, seen from the plane, when they stay gap px clear of both. e, n: along the path in the picture; i, j: 1 or
 *  -1, for ahead or behind and for the one side or the other. */
export function corner([e, n], i, j, long, high, gap) {
  const [a, b] = [[i * e, i * n], [-j * n, j * e]].map(([x, y]) => { const r = gap + (long * Math.abs(x) + high * Math.abs(y)) / 2; return [x * r, y * r]; });
  return [a[0] + b[0], a[1] + b[1]];
}

/** The three names that help to read the map, for each of the two planes where its path leaves room. */
const names = (...sound) => [['Connecticut', -19500, 18200], ['Long Island Sound', ...sound], ['Long Island', -3000, -15500]];
export const NAMES = [names(2500, 13500), names(16500, 9000)];
