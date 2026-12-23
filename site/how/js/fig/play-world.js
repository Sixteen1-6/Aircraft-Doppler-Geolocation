// The invented sky of chapter "play": propeller planes that never flew, over a real coast, and what a microphone below
// them records. Everything follows from the seed, so a sky looks the same on every visit.
import {random, SOUND} from '../lib/physics.js';

export const WORLD = {box: [-32000, -17000, 32000, 19000], minutes: 20, rate: 1000, step: 4, edge: 9000, ear: 5};

// share of the traffic, speed (m/s), height (m), own note (Hz: blades times turns a second)
const KINDS = [
  {share: .4, v: [48, 70], h: [400, 1500], f: [74, 88]},     // small planes, two blades
  {share: .3, v: [65, 95], h: [600, 2600], f: [106, 130]},   // faster ones, three blades
  {share: .3, v: [92, 138], h: [900, 3800], f: [96, 142]},   // turboprops, four or five blades
];

/** The flight log: [{v, h, f, loud, track: [[t, east, north, height], …]}, …], t in seconds from the start of the log.
 *  perHour planes an hour for hours hours, straight or gently turning, a third of them on a few shared routes. */
export function makeSky({seed = 1, perHour = 75, hours = 6}) {
  const r = random(seed * 7919 + 17), [w, s, e, n] = WORLD.box, out = [];
  const spot = () => [r.between(w, e), r.between(s, n)];
  const routes = Array.from({length: 5}, () => ({at: spot(), to: r.between(0, 2 * Math.PI)}));
  const inside = (x, y) => x > w - WORLD.edge && x < e + WORLD.edge && y > s - WORLD.edge && y < n + WORLD.edge;
  const count = Math.round(perHour * (hours + .6));
  for (let i = 0; i < count; i++) {
    let u = r(), kind = KINDS[0];
    for (const k of KINDS) { kind = k; if ((u -= k.share) < 0) break; }
    const v = r.between(...kind.v), h = r.between(...kind.h), route = r() < .33 ? r.pick(routes) : null;
    let [x, y] = route ? route.at : spot(), to = route ? route.to + (r() < .5 ? Math.PI : 0) + .04 * r.normal() : r.between(0, 2 * Math.PI);
    if (route) { const off = 700 * r.normal(); x += off * Math.cos(to); y -= off * Math.sin(to); }
    const bend = r() < .5 ? 0 : v * Math.max(-1, Math.min(1, r.normal())) / 70000;          // turn, radians a second
    const t0 = r.between(-1100, hours * 3600 + 1100), dt = WORLD.step, half = (sign, list) => {
      let a = x, b = y, c = to;
      for (let t = t0; inside(a, b) && list.length < 900;) {
        c += sign * bend * dt / 2; a += sign * v * dt * Math.sin(c); b += sign * v * dt * Math.cos(c); c += sign * bend * dt / 2;
        t += sign * dt;
        list.push([t, a, b, h]);
      }
      return list;
    };
    out.push({v, h, f: r.between(...kind.f), loud: 10 ** (r.between(-2, 2) / 20), track: [...half(-1, []).reverse(), [t0, x, y, h], ...half(1, [])]});
  }
  return out.sort((a, b) => a.track[0][0] - b.track[0][0]);
}

/** What a microphone at [east, north] records from second start of the log on: WORLD.minutes of sound, rate samples a
 *  second. Every plane sounds its own note and its multiples, late by the way the sound had to go, fainter with distance.
 *  hiss: how loud the noise is (1 = normal). A generator, so that it can also run in small slices. */
export function* record(sky, [x, y], start, {hiss = 1, seed = 1} = {}) {
  const {rate, minutes, ear} = WORLD, n = minutes * 60 * rate, out = new Float32Array(n), r = random(seed * 104729 + 3);
  for (let i = 0; i < n; i += 2) {                           // hiss: two bell-curve numbers at a time
    const a = hiss * Math.sqrt(-2 * Math.log(1 - r())), b = 2 * Math.PI * r();
    out[i] = a * Math.cos(b); out[i + 1] = a * Math.sin(b);
    if (i % 60000 === 0) yield;
  }
  for (const [f, a] of [[60, .35], [120, .22], [97.3, .2]]) {                                  // three steady notes: mains, and a pump
    add(out, 0, n, 2 * Math.PI * f / rate, {re: Math.cos(7 * r()), im: Math.sin(7 * r())}, a, a, [1]);
  }
  yield;
  const block = rate / 10;                                   // ten times a second: how far, how loud, how fast
  for (const {f, loud, track} of sky) {
    if (track.at(-1)[0] < start - 60 || track[0][0] > start + minutes * 60) continue;
    const turn = {re: 1, im: 0};
    let sent = start - 60, k = 0, was = 0, a0 = 0;
    const far = t => {                                       // distance to where the plane was at t
      while (k < track.length - 2 && track[k + 1][0] <= t) k++;
      while (k > 0 && track[k][0] > t) k--;
      const p = track[k], q = track[k + 1], u = (t - p[0]) / (q[0] - p[0]);
      return Math.hypot(p[1] + u * (q[1] - p[1]) - x, p[2] + u * (q[2] - p[2]) - y, p[3] + u * (q[3] - p[3]) - ear);
    };
    for (let i = 0; i <= n; i += block) {
      const t = start + i / rate;
      let d = 0;
      for (let j = 0; j < (i ? 3 : 40); j++) { d = far(sent); sent = t - d / SOUND; }
      const a = sent >= track[0][0] && sent <= track.at(-1)[0] ? 1.7 * loud * 1000 / d * Math.exp(-d / 12000) : 0;
      if (i && (a > .05 || a0 > .05)) {
        const heard = f * (sent - was) / (block / rate);
        add(out, i - block, i, 2 * Math.PI * heard / rate, turn, a0, a, heard < 160 ? [1, .6, .4] : [1, .6]);
      }
      was = sent; a0 = a;
    }
    yield;
  }
  return out;
}

/** Adds a note to samples from to to: w radians a sample, loudness from a to b, parts = its multiples. turn carries the
 *  phase from one piece to the next, so that nothing clicks. */
function add(out, from, to, w, turn, a, b, parts) {
  const c = Math.cos(w), s = Math.sin(w), da = (b - a) / (to - from), [p1, p2 = 0, p3 = 0] = parts;
  let {re, im} = turn;
  for (let i = from; i < to; i++, a += da) {
    const x = re * c - im * s;
    im = re * s + im * c; re = x;
    out[i] += a * im * (p1 + 2 * p2 * re + p3 * (3 - 4 * im * im));                       // sin 1, sin 2 and sin 3 of one angle
  }
  const m = Math.hypot(re, im);
  turn.re = re / m; turn.im = im / m;
}

/** The sound turned down (in place) until a loudspeaker can play it. */
export function soft(x) {
  let top = 0;
  for (const v of x) top = Math.max(top, Math.abs(v));
  for (let i = 0; i < x.length; i++) x[i] *= .9 / top;
  return x;
}

/** Runs a generator to its end and gives back what it returns. */
export function finish(steps) {
  let x = steps.next();
  while (!x.done) x = steps.next();
  return x.value;
}
