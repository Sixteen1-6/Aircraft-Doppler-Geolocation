// The first four acts of "Our hour so far" (left.js), on the map of the whole country.
import {C, plane, text} from '../lib/stage.js';
import {mix, random} from '../lib/physics.js';
import {json, drops} from '../lib/data.js';
import {GROUND, LAND, REGIONS, crowd, region, kept, still, lay, paper, disc, glowing, slow, part} from './night.js';
import {leaning} from './left-map.js';

const agree = async () => (await json('places.json')).counts.agree;           // the places where two planes agree
const DROPS = 10000;                                         // and those of them that we have one by one (rain.bin)
const PALE = '#ffd3e5', count = n => Math.round(n).toLocaleString('en-US');

/** A layer that is drawn again only when what stands on it has changed: key says so. */
const layer = draw => {
  const at = kept(V => ({picture: still(() => {})(V), key: null}));
  return (V, key) => {
    const l = at(V), g = l.picture.getContext('2d');
    if (l.key !== key) { g.clearRect(0, 0, V.w, V.h); draw(g, V); l.key = key; }
    return l.picture;
  };
};

/** What a sign on the map stands for, in the corner below it. sign(x, y) draws it, around that point. */
function key(g, {small, h}, words, on, sign) {
  if (on <= 0) return;
  const x = small ? 22 : 34, y = h - (small ? 22 : 30);
  g.globalAlpha = on;
  sign(x, y);
  text(g, words, x + (small ? 14 : 20), y + 5, {size: small ? 12.5 : 14, color: C.soft, halo: GROUND});
  g.globalAlpha = 1;
}

// ---- "Thousands of places fit by coincidence": they rain down onto the map in the order of their starts, from one evening to the next
const hour = s => { const h = (Math.floor(s / 3600) + 20) % 24; return h % 12 ? `${h % 12} ${h < 12 ? 'am' : 'pm'}` : h ? 'noon' : 'midnight'; };       // in New York

export async function rain() {
  const [all, there, ALL] = await Promise.all([drops(), crowd(), agree()]), FROM = .3, LONG = 5;
  const order = Array.from({length: DROPS}, (_, i) => i).sort((a, b) => all.start[a] - all.start[b]);
  const [x, y, start] = [all.x, all.y, all.start].map(v => Float32Array.from(order, i => v[i])), time = start.map((s, i) => FROM + LONG * mix(i / DROPS, s / 86400, .5));
  const where = Uint8Array.from(order, (_, i) => region(x[i], y[i])), sum = new Float32Array(REGIONS).fill(1), got = new Float32Array(REGIONS), some = new Float32Array(REGIONS);
  for (const r of where) sum[r]++;
  let down = 0;                                              // so many are down
  const landed = kept(V => { down = 0; return still(() => {})(V); });
  return {
    long: 6, count: () => count(ALL * down / DROPS),
    label: `Map of the United States at night. ${count(ALL)} places where two planes agree rain down onto it as lights.`,
    draw(g, V, t) {
      const {k, x0, y0, small, h} = V, fast = 2.3 * h, tail = small ? 13 : 22, wide = small ? 1 : 1.2, sheet = landed(V), l = sheet.getContext('2d');
      if (!down || t < time[down - 1]) { down = 0; got.fill(0); l.clearRect(0, 0, V.w, V.h); }
      l.fillStyle = PALE; l.globalAlpha = .7;
      for (; down < DROPS && time[down] <= t; down++) { got[where[down]]++; disc(l, x0 + k * x[down], y0 + k * y[down], small ? .42 : .55); }
      const end = slow(part(t, FROM + LONG, .4));            // the last few regions, where fewer than 44 places lie
      for (let i = 0; i < REGIONS; i++) some[i] = mix(got[i] / sum[i], 1, end);
      lay(g, V, V.sheet); lights(g, V, there(end === 1 ? 1 : some)); lay(g, V, sheet);
      g.save(); g.transform(1, 0, -.12, 1, 0, 0);             // they fall a little aslant
      g.fillStyle = C.you; g.globalAlpha = .6;
      for (let i = down; i < DROPS && (time[i] - t) * fast < h; i++) {
        const b = y0 + k * y[i], q = b - (time[i] - t) * fast;
        if (q > 0) g.fillRect(x0 + k * x[i] + .12 * b - .5, q - tail, wide, tail);
      }
      g.restore();
      g.strokeStyle = PALE; g.lineWidth = wide;
      for (let i = down - 1; i >= 0 && t - time[i] < .5; i--) if (i % 9 === 0) {
        const u = (t - time[i]) / .5;
        g.globalAlpha = .7 * (1 - u); g.beginPath(); g.arc(x0 + k * x[i], y0 + k * y[i], 1 + (small ? 7 : 11) * u, 0, 7); g.stroke();
      }
      key(g, V, `began at ${hour(start[Math.min(down, DROPS - 1)])}${small ? '' : ', New York time'}`, Math.min(part(t, .1, .3), 1 - part(t, FROM + LONG, .5)),
        (a, b) => { g.fillStyle = C.you; g.fillRect(a, b - 7, 1.4, 14); });
    },
  };
}
/** The picture of the crowd on the map: it covers 976 x 610 units. see: the camera, if the map leans. */
function lights(g, {k, x0, y0}, picture, see = null) { g.drawImage(picture, x0, see ? see.y(0) : y0, 976 * k, 610 * k * (see ? see.flat : 1)); }

// ---- the thousand places that were left, as beams of light on the map that leans back. Number 0 is ours and 1, in Virginia, the best of the
// others. Number 2, off Rhode Island, earned more than that one, but silent planes throw it back to rank SECOND
const SECOND = 78;
const known = async () => {
  const {places: ranked} = await json('places.json'), places = [...ranked.slice(0, 2), ranked[SECOND - 1], ...ranked.slice(2, SECOND - 1), ...ranked.slice(SECOND)];
  const all = f => places.map(f), y = all(p => p[1]), earned = all(p => p[2] - p[5]);
  return {n: places.length, x: all(p => p[0]), y, points: all(p => p[2]), earned, lean: leaning(places.map((p, i) => [y[i], earned[i]]))};
};

// A beam of light: brighter towards its top, and soft at its sides.
const BEAM = 96;
let pic = null;
function beam() {
  if (pic) return pic;
  pic = paper(8, BEAM);
  const g = pic.getContext('2d'), im = g.createImageData(8, BEAM);
  for (let i = 0; i < 8 * BEAM; i++) {
    const up = 1 - (i / 8 | 0) / BEAM, white = up ** 8, side = 1 - Math.abs(i % 8 - 3.5) / 4;
    im.data.set([255, mix(106, 214, white), mix(169, 232, white), 255 * side * (.06 + .94 * up ** 2)], 4 * i);
  }
  g.putImageData(im, 0, 0);
  return pic;
}
/** The beams of the places first to last, own[i] points high; of each only what is between low and high. The higher, the brighter. */
function beams(g, {k, x0, small}, {y, up}, all, own, {low = 0, high = 99, alpha = 1, wide = small ? 2 : 2.8, first = 1, last = all.n - 1} = {}) {
  const light = beam();
  for (let i = first; i <= last; i++) {
    const top = Math.min(high, own[i]);
    if (top <= low) continue;
    const a = BEAM * (1 - top / own[i]), b = BEAM * (1 - low / own[i]);
    g.globalAlpha = alpha * Math.min(1, (own[i] / 26) ** 3);
    g.drawImage(light, 0, a, 8, b - a, x0 + k * all.x[i] - wide / 2, y(all.y[i]) - up * top, wide, up * (top - low));
  }
  g.globalAlpha = 1;
}
/** Their tops, those that are higher than low. They are quick only in the screen's own pixels. */
function tips(g, {k, x0, small}, {y, up}, all, own, {low = -1, alpha = .9, first = 1, last = all.n - 1} = {}) {
  const px = g.getTransform().a, r = px * (small ? .8 : 1.1);
  g.save(); g.setTransform(1, 0, 0, 1, 0, 0);
  g.fillStyle = PALE; g.globalAlpha = alpha;
  for (let i = first; i <= last; i++) if (own[i] > low) disc(g, px * (x0 + k * all.x[i]), px * (y(all.y[i]) - up * own[i]), r);
  g.restore();
}
/** Our own beam, or what is above low of it, with a lamp on it. */
function ours(g, V, see, all, high, on = 1, low = 0) {
  if (high > .01) beams(g, V, see, all, [high], {wide: V.small ? 5 : 7, first: 0, last: 0, alpha: on, low});
  glowing(g, V.x0 + V.k * all.x[0], see.y(all.y[0]) - see.up * high, V.small ? 2.6 : 3.6, on);
}
const ROOM = 74;                                             // so much room beside its beam lets number 2 have words. Else the caption says them
/** A number above a beam, and what it belongs to. Ours stands in the middle above it, the others begin a little to its left. Number 2 stands
 *  close beside ours, near the edge. */
function mark(g, V, see, all, i, high, on = 1, words = '') {
  if (on <= 0) return;
  const {small, free} = V, x = V.x0 + V.k * all.x[i], y = see.y(all.y[i]) - see.up * high, size = small ? 13 : 15, beside = i === 2;
  const a = beside ? x - 2 : i ? Math.max(small ? 8 : 18, x - 30) : x, align = i ? 'left' : 'center', lines = beside && free - x < ROOM ? [] : words.split('\n').reverse();
  g.globalAlpha = on;
  text(g, high.toFixed(1), a, y - (small ? 10 : 14), {size: i ? size : size + 2, bold: true, align, halo: GROUND});
  lines.forEach((l, j) => text(g, l, a, y - (small ? 25 : 31) - 16 * j, {size: size - 1.5, color: C.soft, align, halo: GROUND}));
  g.globalAlpha = 1;
}

// ---- "A good fit earns points": nearly all lights go out. The map leans back, and the thousand that stay grow as high as their points
export async function rise() {
  const [all, there, ALL] = await Promise.all([known(), crowd(), agree()]), {n, earned} = all, left = t => (1 - slow(part(t, .5, 2.4))) ** 2.5, own = new Array(n);
  return {
    long: 6.4, count: t => count(mix(n, ALL, left(t))),
    label: 'Map of the United States. Nearly all lights go out. A thousand are left, and each grows as high as the points it earned. Ours is the highest, with 41.1 points.',
    draw(g, V, t) {
      const see = all.lean(V)(slow(part(t, 2.5, 1.1))), some = left(t), u = part(t, 3.2, 2.5), high = 1.001 * earned[0] * u * (1.6 - .6 * u);
      const on = part(t, .6, 1.4), dim = 1 - .35 * part(t, 5.2, .8);
      see.draw(g, V.sheet);
      if (some) lights(g, V, there(some), see);
      for (let i = 0; i < n; i++) own[i] = Math.min(high, earned[i]);
      if (high) { beams(g, V, see, all, own, {alpha: dim}); beams(g, V, see, all, own, {first: 2, last: 2}); }
      tips(g, V, see, all, own, {alpha: .9 * on * dim});
      ours(g, V, see, all, own[0], on);
      mark(g, V, see, all, 0, own[0], part(t, 3.8, .5));
      mark(g, V, see, all, 2, own[2], part(t, 5.2, .6), 'off Rhode\nIsland');
    },
  };
}

// ---- "Silent planes cost points": planes that nobody heard cut the beams down. The number beside it is how far ours is ahead
const HARD = 2.3, TIMES = [3.5, 4.3, 5.1];                    // a place that loses more points gets a plane that we see; when the three come that nobody heard off Rhode Island
export async function cuts() {
  const [all, {accounts}] = await Promise.all([known(), json('places.json')]), {n, x, y, earned, points} = all, r = random(5), own = new Array(n);
  const costs = accounts.find(a => a.rank === SECOND).silent.map(p => p[6]).slice(0, 3), time = earned.map(() => mix(.7, 3, r()));
  const planes = [];                                         // i: the place; t: when it passes; from, to: how high its beam is before and after; way: where it flies
  for (let i = 3; i < n; i++) if (earned[i] - points[i] > HARD && !planes.some(p => Math.abs(p.t - time[i]) < .5 && Math.hypot(x[i] - x[p.i], 3 * (y[i] - y[p.i])) < 90)) {
    planes.push({i, t: time[i], from: earned[i], to: points[i], way: mix(.9, 2.2, r()) * (r() < .5 ? 1 : -1)});
  }
  costs.forEach((cost, j) => {
    const from = j ? planes.at(-1).to : earned[2];
    planes.push({i: 2, t: TIMES[j], from, to: j < 2 ? from + cost : points[2], way: [1.2, -1.4, 1.9][j], cost});
  });
  const high = (i, t) => i === 2 ? planes.findLast(p => p.i === 2 && p.t <= t)?.to ?? earned[2] : t < time[i] ? earned[i] : points[i];
  const next = t => { let most = 0; for (let i = 1; i < n; i++) most = Math.max(most, high(i, t)); return most; };
  const others = (g, V) => { const see = all.lean(V)(1); beams(g, V, see, all, own, {first: 3}); tips(g, V, see, all, own, {first: 3}); }, resting = layer(others);
  return {
    long: 7, count: t => (high(0, t) - next(t)).toFixed(1), words: () => 'points ahead of the next',
    label: 'The thousand places as beams of light. Planes that nobody heard cut many of them down, the one off Rhode Island from 29.3 points to 21.1. '
      + 'Ours is then 15.8 points ahead of the next.',
    draw(g, V, t) {
      const see = all.lean(V)(1), {k, x0, small, free} = V, X = i => x0 + k * x[i], Y = (i, p) => see.y(y[i]) - see.up * p;
      const dim = 1 - .35 * (1 - part(t, .1, .5)) - .35 * part(t, 5.6, .8);
      let cut = 0;
      for (let i = 0; i < n; i++) { own[i] = high(i, t); if (i > 2 && t >= time[i]) cut++; }
      see.draw(g, V.sheet);
      if (cut % (n - 3)) others(g, V); else lay(g, V, resting(V, cut), dim);
      beams(g, V, see, all, own, {last: 2}); tips(g, V, see, all, own, {last: 2});
      ours(g, V, see, all, own[0]);
      for (const p of planes) {
        const late = t - p.t, u = late / .75, d = late / .6 * (small ? 70 : 130), a = X(p.i) + d * Math.sin(p.way);
        if (u > 0 && u < 1) {                                // what it cuts off falls, and goes out
          g.globalAlpha = 1 - u; g.fillStyle = PALE;
          g.fillRect(X(p.i) - (small ? .8 : 1.1), Y(p.i, p.from) + 240 * u * u, small ? 1.6 : 2.2, see.up * (p.from - p.to));
          g.globalAlpha = 1;
        }
        if (Math.abs(late) < .6) {
          g.save(); g.translate(a, Y(p.i, p.to) - d * Math.cos(p.way) * see.flat); g.scale(1, .42);
          plane(g, 0, 0, p.way, {size: small ? 20 : 30, edge: null, alpha: Math.min(1, 3 - 5 * Math.abs(late), free < V.w ? Math.max(0, (free - a) / 50) : 1)});
          g.restore();
        }
        if (p.cost && free - X(2) > ROOM && late > 0 && late < .8) {           // beside its number, and gone before the next one comes
          g.globalAlpha = Math.min(1, 4 - 5 * late);
          text(g, p.cost.toFixed(1).replace('-', '−'), X(p.i) + 38, Y(p.i, p.from) + 8 + 14 * late, {size: 15, bold: true, color: PALE, halo: GROUND});
          g.globalAlpha = 1;
        }
      }
      ahead(g, V, X(0), Y(0, own[0]), Y(0, next(t)), t);
      mark(g, V, see, all, 0, own[0]);
      mark(g, V, see, all, 2, own[2], 1, 'off Rhode\nIsland');
      mark(g, V, see, all, 1, own[1], part(t, 6, .6), 'in Virginia');
      key(g, V, 'a plane nobody heard', Math.min(part(t, .3, .5), 1 - part(t, 5.8, .5)), (a, b) => plane(g, a, b, 1.57, {size: small ? 16 : 20, edge: null}));
    },
  };
}
/** How far our beam is ahead of the next one: a bracket beside its upper end. */
function ahead(g, {small}, x, top, low, t) {
  const a = x + (small ? 6 : 10);
  g.globalAlpha = part(t, .2, .5); g.strokeStyle = C.you; g.lineWidth = small ? 1.6 : 2;
  g.beginPath(); g.moveTo(a, top); g.lineTo(a + 4, top); g.lineTo(a + 4, low); g.lineTo(a, low); g.stroke();
  g.globalAlpha = 1;
}

// ---- "Could it be luck?": the ground rises to where luck got, and swallows the lights. One is left, and the map lies flat again
export async function dark() {
  const all = await known(), {n, points} = all, order = [...points].sort((a, b) => a - b), STOP = points[1] + .3;
  const ground = t => { const u = part(t, .5, 3.2); return u < .25 ? mix(0, 16, slow(u / .25)) : mix(16, STOP, (u - .25) / .75); };
  const left = t => { const z = ground(t), i = order.findIndex(p => p > z); return n - i; };
  const whole = still((g, V) => beams(g, V, all.lean(V)(1), all, points, {first: 0}));
  return {
    long: 7.4, count: t => String(left(t)), words: t => left(t) > 1 ? 'places left' : 'place left',
    label: 'The thousand places as beams of light. The ground rises to 25 points, where the best of the wrong ones ends, and swallows them. Only ours is left.',
    draw(g, V, t) {
      const e = 1 - slow(part(t, 5.4, 1.3)), see = all.lean(V)(e), z = ground(t), gone = part(t, 4.9, .5), said = Math.min(part(t, 3.6, .5), 1 - part(t, 4.9, .5));
      if (gone < 1) {                                        // what lies under the new ground
        g.globalAlpha = (1 - .75 * part(t, .5, .8)) * (1 - gone); see.draw(g, V.sheet); g.globalAlpha = 1;
        lay(g, V, whole(V), .5 * (1 - gone));
      }
      g.save(); g.translate(0, -see.up * z); see.draw(g, V.sheet); g.restore();
      beams(g, V, see, all, points, {low: z, alpha: 1 - .35 * (1 - part(t, .1, .5))});
      tips(g, V, see, all, points, {low: z});
      ours(g, V, see, all, points[0], 1, z);
      mark(g, V, see, all, 0, points[0], 1 - part(t, 5, .4));
      if (said > 0) {
        g.globalAlpha = said;
        text(g, `as high as luck got: ${points[1].toFixed(1)}`, V.x0 + V.k * 430, see.y(330) - see.up * z, {size: V.small ? 13 : 17, color: C.soft, align: 'center', halo: LAND});
        g.globalAlpha = 1;
      }
    },
  };
}
