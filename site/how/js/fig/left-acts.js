// The first four acts of "The places left" (left.js), on the map of the whole country.
import {C, plane, text} from '../lib/stage.js';
import {mix, random} from '../lib/physics.js';
import {GROUND, HAZE, LAND, haze, kept, still, lay, dots, glowing, slow, part} from './night.js';
import {closer, northeast, shade, dust} from './left-map.js';

const TURN = 6.2832, round = n => n.toLocaleString('en-GB'), numbers = list => list.map((_, i) => i);

/** n things happen between two moments, few at first and few at the end: when number i does, and how many have by the time t. */
const crowd = (n, from, to) => ({
  when: i => from + (to - from) * (.5 - Math.sin(Math.asin(1 - 2 * (i + .5) / n) / 3)),
  done: t => Math.round(n * slow(part(t, from, to - from))),
});
const sorted = (list, key) => list.map(i => [i, key(i)]).sort((a, b) => a[1] - b[1]).map(([i]) => i);

/** Those of a list, in the order of their times, that have room: no other one within `near` units of the map and `soon` seconds. */
function roomy(spots, list, time, near, soon) {
  const out = [];
  for (const i of list) {
    const [x, y] = spots[i];
    let j = out.length - 1;
    while (j >= 0 && time[i] - time[out[j]] < soon && Math.hypot(x - spots[out[j]][0], y - spots[out[j]][1]) > near) j--;
    if (j < 0 || time[i] - time[out[j]] >= soon) out.push(i);
  }
  return out;
}

const glow = list => kept(V => haze(V.at, list, V.w, V.h, V.soft));
const gone = (g, V, list, test) => { g.fillStyle = C.soft; g.globalAlpha = .2; dots(g, V.at, list, V.r * .7, test); };        // what is left of the places that are out
const pink = (g, V, list, test) => { g.fillStyle = C.you; g.globalAlpha = .9; dots(g, V.at, list, V.r, test); };
/** What a sign on the map stands for, in the corner below it. sign(x, y) draws it, around that point. */
function key(g, {small, h}, words, on, sign) {
  if (!on) return;
  const x = small ? 24 : 34, y = h - (small ? 26 : 32);
  g.globalAlpha = on;
  sign(x, y);
  text(g, words, x + 12, y + 5, {size: small ? 12.5 : 14, color: C.soft, halo: GROUND});
  g.globalAlpha = 1;
}
function ring(g, at, i, r, alpha) { g.globalAlpha = alpha; g.beginPath(); g.arc(at[2 * i], at[2 * i + 1], r, 0, TURN); g.stroke(); }

// ---- "Thousands of places fit by coincidence": they rain down onto the map, a shower that moves from west to east
export function rain({spots}) {
  const n = spots.length, all = numbers(spots), r = random(11), drops = crowd(n, .3, 5), time = new Float32Array(n);
  const order = sorted(all, i => spots[i][0] / 975 * .6 + r());
  order.forEach((i, j) => { time[i] = drops.when(j); });
  const splash = roomy(spots, order, time, 16, .3), light = glow(all);
  return {
    long: 5.6, count: t => round(drops.done(t)),
    label: 'Map of the United States. 4,299 places that fit both curves rain down onto it.',
    draw(g, V, t) {
      const {at, small, h} = V, fast = 2.3 * h, tail = small ? 13 : 22, wide = small ? 1 : 1.3;
      lay(g, V, V.sheet); lay(g, V, light(V), HAZE * drops.done(t) / n);
      g.save(); g.transform(1, 0, -.12, 1, 0, 0);             // they fall a little aslant
      g.fillStyle = C.you; g.globalAlpha = .55;
      for (let i = 0; i < n; i++) {
        const y = at[2 * i + 1] - (time[i] - t) * fast;
        if (time[i] > t && y > 0) g.fillRect(at[2 * i] + .12 * at[2 * i + 1] - .5, y - tail, wide, tail);
      }
      g.restore();
      pink(g, V, all, i => time[i] <= t);
      g.strokeStyle = C.you; g.lineWidth = wide;
      for (const i of splash) { const u = (t - time[i]) / .6; if (u > 0 && u < 1) ring(g, at, i, V.r + (small ? 8 : 12) * u, .8 * (1 - u)); }
      g.globalAlpha = 1;
    },
  };
}

// ---- "Planes nobody heard count too": a plane passes over 1,255 of the places, and they burst
export function pops({spots}) {
  const all = numbers(spots), out = all.filter(i => !spots[i][2]), stay = all.filter(i => spots[i][2]);
  const r = random(5), bursts = crowd(out.length, .8, 5.2), time = new Float32Array(spots.length), way = Float32Array.from(all, () => r() * TURN);
  const order = sorted(out, () => r());
  order.forEach((i, j) => { time[i] = bursts.when(j); });
  const seen = roomy(spots, order, time, 15, .3), planes = roomy(spots, seen, time, 60, .6);
  const before = glow(all), after = glow(stay), stayed = still((g, V) => pink(g, V, stay));
  return {
    long: 5.8, count: t => round(spots.length - bursts.done(t)),
    label: 'Map of the United States. At 1,255 of the 4,299 places a plane passed that nobody heard. They burst, and 3,044 are left.',
    draw(g, V, t) {
      const {at, small} = V, u = bursts.done(t) / out.length, wide = small ? 9 : 13;
      lay(g, V, V.sheet); lay(g, V, before(V), HAZE * (1 - u)); lay(g, V, after(V), HAZE * u);
      gone(g, V, out, i => t > time[i]);
      lay(g, V, stayed(V)); pink(g, V, out, i => t <= time[i]);
      g.strokeStyle = '#ffd3e5'; g.lineWidth = small ? 1 : 1.3;
      for (const i of seen) { const u = (t - time[i]) / .5; if (u > 0 && u < 1) ring(g, at, i, V.r + wide * u * (2 - u), 1 - u); }
      g.globalAlpha = 1;
      for (const i of planes) {
        const age = (t - time[i]) / .7, d = age * (small ? 34 : 52), x = at[2 * i] + d * Math.sin(way[i]), y = at[2 * i + 1] - d * Math.cos(way[i]);
        if (Math.abs(age) < 1) plane(g, x, y, way[i], {size: small ? 11 : 15, edge: null, alpha: Math.min(1, 3 * (1 - Math.abs(age)))});
      }
      key(g, V, 'a plane nobody heard', Math.min(part(t, .4, .5), 1 - part(t, 5.2, .5)), (x, y) => plane(g, x, y, .8, {size: 15, edge: null}));
    },
  };
}

// ---- "The recording is the judge": on every place stands how loud the sound is along both of its curves, and the quiet ones go
export function bars({spots, top}) {
  const all = numbers(spots), stay = all.filter(i => spots[i][2]);
  const far = (p, i) => Math.hypot(spots[i][0] - p.x, spots[i][1] - p.y) + Math.abs(spots[i][4] - p.start);
  const best = new Set(top.map(p => stay.reduce((a, i) => far(p, i) < far(p, a) ? i : a)));
  const rest = sorted(stay.filter(i => !best.has(i)), i => spots[i][3] ?? 0);
  const falls = crowd(rest.length, 1.9, 5.3), time = new Float32Array(spots.length).fill(5.4), places = kept(V => apart(top, V));
  rest.forEach((i, j) => { time[i] = falls.when(j); });
  const loud = Float32Array.from(spots, p => ((p[3] ?? 1.5) / 24.4) ** 2.2), old = still((g, V) => gone(g, V, all.filter(i => !spots[i][2])));
  return {
    long: 6.6, count: t => round(stay.length - falls.done(t)),
    label: 'Map of the United States. Of 3,044 places, the 25 where the recording sounds best are left.',
    draw(g, V, t) {
      const {at, small} = V, high = small ? 26 : 40, wide = small ? .8 : 1.1;
      lay(g, V, V.sheet); lay(g, V, old(V));
      gone(g, V, rest, i => t > time[i]);
      pink(g, V, rest, i => t <= time[i]);
      g.fillStyle = C.hear; g.globalAlpha = .6;
      for (const i of stay) {
        const up = high * loud[i] * slow(part(t, .3 + .8 * at[2 * i] / V.free, .7)) * (1 - slow(part(t, time[i], .3)));
        if (up > .5) g.fillRect(at[2 * i] - wide / 2, at[2 * i + 1] - up, wide, up);
      }
      key(g, V, 'the score of each place', Math.min(part(t, .4, .5), 1 - part(t, 5.2, .5)), (x, y) => { g.fillStyle = C.hear; g.fillRect(x, y - 9, 1.6, 18); });
      const grow = slow(part(t, 5.1, 1));
      places(V).forEach(([x, y, a, b]) => glowing(g, mix(a, x, grow), mix(b, y, grow), mix(V.r, big(V), grow), grow));
    },
  };
}

// ---- "Could it be luck?": 23 of the 25 blink out, the best one last. The two that are left are 134 km apart
export async function blinks({spots, top, land}) {
  const pair = top.filter(p => p.third), order = top.filter(p => !p.third).reverse(), time = new Map(order.map((p, i) => [p, .7 + 3 * (i / 22) ** .8]));
  const mid = [(pair[0].x + pair[1].x) / 2, (pair[0].y + pair[1].y) / 2], fine = [await northeast()], places = kept(V => apart(top, V));
  const flight = kept(V => {
    const steps = Math.log2(Math.min(V.free * .42, 250) / 27 / V.k);
    const view = e => {
      const k = V.k * 2 ** (e * steps), x = mix(V.x0 + V.k * mid[0], V.free / 2, e), y = mix(V.y0 + V.k * mid[1], V.h / 2, e);
      return new DOMMatrix([k, 0, 0, k, x - k * mid[0], y - k * mid[1]]);
    };
    return {view, map: closer(land, fine, V, view, steps)};
  });
  const before = still((g, V) => { lay(g, V, V.sheet); dust(g, V, flight(V).view(0), spots); });
  return {
    long: 7, count: t => String(25 - order.filter(p => t > time.get(p) + .3).length),
    label: 'Map of the United States. 23 of the 25 places blink out. The two that are left are 134 km apart.',
    draw(g, V, t) {
      const {view, map} = flight(V), e = slow(part(t, 4.2, 1.8)), m = view(e), all = places(V), home = slow(part(t, 3.9, .5)), long = slow(part(t, 5.8, .8));
      if (e) { map.draw(g, e); dust(g, V, m, spots); shade(g, V, 40 * e); } else { lay(g, V, before(V)); map.ready(); }
      const ends = pair.map(p => { const [x, y] = all[top.indexOf(p)]; return [mix(x, m.a * p.x + m.e, home), mix(y, m.d * p.y + m.f, home)]; });
      if (long) between(g, V, m, ends, long, part(t, 6.3, .5));
      top.forEach((p, i) => {
        const since = p.third ? -1 : t - time.get(p), [x, y] = p.third ? ends[pair.indexOf(p)] : all[i];
        if (since < .3) glowing(g, x, y, big(V), since < 0 ? 1 : [.15, 1, .3][Math.floor(since * 10)]);
      });
    },
  };
}

/** The line from one of the two places to the other, with its length written along it, and the city that lies near it. */
function between(g, V, m, [a, b], long, words) {
  g.globalAlpha = .85 * words;
  text(g, 'New York', m.a * 869.7 + m.e, m.d * 215.7 + m.f + 10, {size: V.small ? 13 : 15, color: C.soft, align: 'center', halo: LAND});
  g.globalAlpha = 1;
  g.strokeStyle = C.know; g.lineWidth = 1.2;
  g.beginPath(); g.moveTo(...a); g.lineTo(mix(a[0], b[0], long), mix(a[1], b[1], long)); g.stroke();
  g.save(); g.globalAlpha = words;
  g.translate((a[0] + b[0]) / 2, (a[1] + b[1]) / 2); g.rotate(Math.atan((b[1] - a[1]) / (b[0] - a[0])));
  text(g, '134 km', 0, -9, {size: V.small ? 14 : 16, bold: true, align: 'center', halo: LAND});
  g.restore();
}

const big = V => V.small ? 3.6 : 5.5;

/** Where the large discs of some places go, so that none hides another: they push each other aside, a few pixels each.
 *  [x, y, and the true x, y] for each place. */
function apart(places, V) {
  const all = places.map((p, i) => { const x = V.x0 + V.k * p.x, y = V.y0 + V.k * p.y; return [x + .01 * i, y, x, y]; });
  for (let turn = 0; turn < 60; turn++) all.forEach((a, i) => all.slice(0, i).forEach(b => {
    const x = a[0] - b[0], y = a[1] - b[1], d = Math.hypot(x, y), push = Math.max(0, 1.9 * big(V) - d) / 2 / d;
    a[0] += x * push; a[1] += y * push; b[0] -= x * push; b[1] -= y * push;
  }));
  return all;
}
