// The scene before the part "The answer": the places that are left stand as its title, one lamp for each. Scrolling lifts every
// lamp as high as the points of its place. One after the other they stop, and one goes on far above the rest, like a lighthouse.
import {scene} from '../lib/scene.js';
import {C, text, watch} from '../lib/stage.js';
import {json} from '../lib/data.js';
import {clamp, mix, random} from '../lib/physics.js';
import {face, inked} from './scene-dots.js';
import {title} from './scene-type.js';
import {glowing, paper, part, slow} from './night.js';

const WORDS = ['The', 'answer'], FIRST = .38, FULL = 2 * Math.PI;      // so much of the ink of the title belongs to its first word
const TOP = 41, TILT = .42, TURN = .12;                                // points; how the camera looks down at the end, and how far it has gone round
const HALO = 4.4, SHADES = 12, ROUND = 10;                             // the light around a lamp, in radii of it; pictures of lamps; seconds for one turn of the light
const pink = alpha => `rgba(255, 106, 169, ${alpha})`, hump = (v, wide) => Math.exp(-((v / wide) ** 2)), round = v => v - FULL * Math.round(v / FULL);

export default async function mount(root) {
  const late = new Promise(done => setTimeout(done, 1500));             // letters of another face are better than none
  const [{places}] = await Promise.all([json('places.json'), Promise.race([document.fonts?.load(face(100)), late])]);
  const points = places.map(p => p[2]).sort((a, b) => b - a), n = points.length, many = Math.round(FIRST * n), seats = await seat(points, many);
  const r = random(6), luck = Float32Array.from(points, () => r()), bulbs = Array.from({length: SHADES}, (_, i) => bulb(i / (SHADES - 1))), beam = cone();
  const hand = {x: 0, y: 0, on: 0, to: 0};
  // Lamp i has the points of place i, and 0 is ours. X, Z: where it stands on the ground, right of and behind the middle of the title.
  // bear: which way it lies from ours. at: where it is seen, three numbers for each lamp. bright: from 0 to 1.
  const X = new Float32Array(n), Z = new Float32Array(n), bear = new Float32Array(n), at = new Float32Array(3 * n), bright = new Float32Array(n), foot = new Float32Array(3);
  let L = null;

  const [first, second] = points.map(p => p.toFixed(1)), label = 'The answer. A thousand lamps stand as these words. They rise on beams of light, each as high as the points of a place. '
    + `One of them, with ${first} points, comes out far above all the others. The next one has ${second}.`;
  const s = scene(root, {label, rest: 1, draw(g, w, h, u, t, dt) {
    if (L?.w !== w || L.h !== h) L = layout(g, w, h);
    hand.on += (hand.to - hand.on) * Math.min(1, dt * 4);
    hand.to *= Math.exp(-dt * .5);
    const lean = slow(part(u, .04, .5)), level = TOP * part(u, .12, .68), alone = slow(part(level, 21, 14)), on = slow(part(u, .8, .12));
    const eye = camera(lean, t), {mid, turn, k} = eye, beams = new Path2D(), angle = 3.7 - FULL * t / ROUND, shine = w * ((t / 7 % 1) * 1.8 - .9), low = mix(.6, .3, alone);
    for (let i = 0; i < n; i++) {
      const near = hand.on > .01 ? hand.on * hump(Math.hypot(at[3 * i] - hand.x, at[3 * i + 1] - hand.y), L.reach) : 0;       // a pointer or a finger lifts the lamps around it
      eye(X[i], Z[i], L.up * Math.min(level, points[i]) + 60 * near, at, 3 * i);
      if ((i < 60 || i % L.every === 0) && level + near > .2) { eye(X[i], Z[i], 0, foot); beams.moveTo(foot[0], foot[1]); beams.lineTo(at[3 * i], at[3 * i + 1]); }
      let v = (level > points[i] ? low + (.8 - low) * Math.exp((points[i] - level) / 1.6) : .8) + .1 * Math.sin(t * (.7 + luck[i]) + 40 * luck[i]) + near;
      if (lean < 1) v += (1 - lean) * .4 * hump(X[i] - shine, .09 * w);
      if (on) { const past = ((bear[i] - angle) % FULL + FULL) % FULL; v += .7 * on * (Math.exp(-1.5 * past) + hump(FULL - past, .12)); }      // the light goes by
      bright[i] = clamp(v, 0, 1);
    }
    ground(g, eye, lean);
    const light = g.createLinearGradient(0, mid + 20, 0, mid - L.up * k * Math.max(4, Math.min(level, 24)));
    light.addColorStop(0, pink(0)); light.addColorStop(.35, pink(.12)); light.addColorStop(1, 'rgba(255, 120, 178, .52)');
    g.strokeStyle = light; g.lineWidth = .9 * L.r; g.stroke(beams);
    if (on) ray(g, eye, angle, on);
    for (const i of L.order) {
      const R = HALO * L.r * at[3 * i + 2] * mix(.88, 1.12, bright[i]);
      g.drawImage(bulbs[bright[i] * (SHADES - .01) | 0], at[3 * i] - R, at[3 * i + 1] - R, 2 * R, 2 * R);
    }
    if (alone) ours(g, eye, alone, on, 1 + .1 * Math.sin(2 * t) + on * hump(round(angle + FULL / 4 - turn), .4));       // it dazzles when it looks at us
  }});
  s.hover((x, y) => { if (x === null) { hand.to = 0; return; } hand.x = x; hand.y = y; hand.to = 1; });
  watch(root, 1200, near => { if (!near) L = null; });                 // far away it gives its pictures back

  /** Where things are seen: eye(x, z, up, to, j) writes a place in the picture and how large it is there into to, from j on. The camera
   *  looks straight down on the title at first and from the side at the end. There it goes a little to and fro, and with the pointer. */
  function camera(lean, t) {
    const {w, h, far} = L, right = hand.on * (2 * hand.x / w - 1), down = hand.on * (2 * hand.y / h - 1), tilt = mix(FULL / 4, TILT - .08 * down, lean);
    const turn = lean * (TURN + .025 * Math.sin(.3 * t) + .14 * right), S = Math.sin(tilt), K = Math.cos(tilt), a = Math.cos(turn), b = Math.sin(turn);
    const mid = mix(L.flat, L.low, lean), cx = w * (.5 + (w < h ? .02 : -.012) * lean), back = far * (1 + L.back * lean);
    const eye = (x, z, up, to, j = 0) => {
      const p = x * a + z * b, q = z * a - x * b, k = far / (back + q * K - up * S);
      to[j] = cx + p * k; to[j + 1] = mid - (q * S + up * K) * k; to[j + 2] = k;
      return to;
    };
    return Object.assign(eye, {turn, S, a, b, cx, mid, k: far / back});
  }
  // The light on the ground, as it was when the lamps stood there.
  function ground(g, {S, a, b, cx, mid, k}, lean) {
    g.save();
    g.transform(k * a, k * S * b, -k * b, k * S * a, cx, mid);
    g.globalAlpha = mix(.55, 1, lean); g.drawImage(L.pool, -L.w / 2, -L.flat, L.w, L.h);
    g.restore();
  }
  // The one that goes on alone.
  function ours(g, eye, alone, on, strong) {
    const [x0, y0] = eye(X[0], Z[0], 0, foot), [x, y, k] = at, x1 = at[3], light = g.createLinearGradient(0, y0, 0, y), size = L.w < 560 ? 15 : 19;
    light.addColorStop(0, pink(.1)); light.addColorStop(1, 'rgba(255, 220, 234, 1)');
    g.strokeStyle = light; g.lineCap = 'round';
    for (const [wide, alpha] of [[10, .07], [5, .12], [1.4, 1]]) {
      g.globalAlpha = alpha * alone; g.lineWidth = wide * L.r * k;
      g.beginPath(); g.moveTo(x0, y0); g.lineTo(x, y); g.stroke();
    }
    glowing(g, x, y, Math.max(5, 2.7 * L.r) * k * alone * strong);
    if (!on) return;
    g.globalAlpha = on;
    text(g, `${first} points`, x + Math.max(16, 9 * L.r), y + 6, {size, head: true});
    let top = at[4];                                         // the next one: its number stands above it and above its neighbours
    for (let i = 2; i < 80; i++) if (Math.abs(at[3 * i] - x1 - 14) < 28) top = Math.min(top, at[3 * i + 1]);
    text(g, second, x1 - 3, top - 3 * L.r - 3, {size: size - 2, head: true, color: C.soft});
    g.globalAlpha = 1;
  }
  // The light that it sends round. It falls a little.
  function ray(g, eye, angle, on) {
    const long = .62 * L.far, [x, y, k] = eye(X[0] + long * Math.cos(angle), Z[0] + long * Math.sin(angle), L.up * 26, foot), p = x - at[0], q = y - at[1], wide = .19 * long * k;
    g.save();
    g.translate(at[0], at[1]); g.rotate(Math.atan2(q, p));
    g.globalAlpha = on; g.drawImage(beam, 0, -wide, Math.hypot(p, q), 2 * wide);
    g.restore();
  }

  function layout(g, w, h) {
    const {size, words} = title(g, WORDS, w, h), room = h - root.nextElementSibling.offsetHeight, flat = (words[0].y - .7 * size + words[1].y) / 2;
    seats.forEach(([x, y, m], i) => {
      X[i] = words[m].x + size * x - w / 2; Z[i] = flat - words[m].y - size * y;
      bear[i] = Math.atan2(Z[i] - Z[0], X[i] - X[0]);
    });
    // the light on the ground: soft shadows of the words, which stand outside themselves
    const pool = paper(w / 3, h / 3), p = pool.getContext('2d');
    p.scale(1 / 3, 1 / 3); p.font = face(size); p.shadowOffsetX = 2 * pool.width;
    for (const [wide, alpha] of [[.09, .42], [.4, .3]]) {
      p.shadowBlur = wide * size / 3; p.shadowColor = `rgba(240, 78, 150, ${alpha})`;
      for (const {word, x, y} of words) p.fillText(word, x - 2 * w, y);
    }
    // so many pixels to a point that our lamp ends just below the top
    const S = Math.sin(TILT), K = Math.cos(TILT), low = room - 18 - (words[1].y - flat) * S, far = 1.3 * Math.max(w, h), back = w < h ? .13 : .04;
    const q = Z[0] - TURN * X[0], way = low - Math.min(78, .13 * h), up = (way * (far + far * back + q * K) - far * q * S) / (far * K + way * S) / TOP;
    const order = seats.map((_, i) => i).sort((i, j) => Z[j] - Z[i]), every = w < 560 ? 2 : 1;                 // on a phone the beams stand close, and half of them are enough
    return {w, h, flat, low, pool, far, back, up, order, every, r: Math.max(1.45, .0118 * size), reach: Math.max(60, .4 * size)};
  }
}

/** Where the lamps stand in the title: [x, y, word], measured in the size of the letters from the start of the word. The first one, ours,
 *  stands on the middle of the w. The others are shared out so that neighbours rise about as high: then the words can still be read. */
async function seat(points, many) {
  const ink = [await inked(WORDS[0], many), await inked(WORDS[1], points.length - many)], g = paper(1, 1).getContext('2d'), r = random(5);
  g.font = face(100);
  const wide = c => g.measureText(c).width / 100, peak = wide('ans') + wide('w') / 2;
  const all = points.map((_, i) => {
    const m = i < many ? 0 : 1, j = i - m * many, x = ink[m][2 * j], y = ink[m][2 * j + 1], off = m ? Math.hypot(x - peak, y + .5) : 9;
    const a = x + 1.94 * m;                                   // the second word begins so far to the right of the first
    return {x, y, m, off, hill: Math.sin(2.1 * a + .9) + .6 * Math.sin(3.7 * a + 3 * y) - .2 * a + .5 * r() - 1.5 * hump(off, .4)};
  });
  const first = all.reduce((a, b) => b.off < a.off ? b : a);
  first.hill = 9;
  return all.sort((a, b) => b.hill - a.hill).map(({x, y, m}) => [x, y, m]);
}

/** A lamp as a picture: v from 0, dim, to 1, white in the middle with much light around it. */
function bulb(v) {
  const cv = paper(72, 72), g = cv.getContext('2d'), light = g.createRadialGradient(36, 36, 0, 36, 36, 36);
  const c = (a, b, d) => Math.round(v < .5 ? mix(a, b, 2 * v) : mix(b, d, 2 * v - 1));
  for (let i = 0; i <= 8; i++) light.addColorStop(i / 8, pink(mix(.12, .8, v) * (1 - i / 8) ** 2.4));
  g.fillStyle = light; g.fillRect(0, 0, 72, 72);
  g.fillStyle = `rgb(${c(150, 255, 255)}, ${c(62, 106, 240)}, ${c(106, 169, 246)})`;
  g.beginPath(); g.arc(36, 36, 36 / HALO, 0, 7); g.fill();
  return cv;
}
/** The light of a lighthouse from left to right: cones, one in the other. */
function cone() {
  const cv = paper(512, 256), g = cv.getContext('2d'), light = g.createLinearGradient(0, 0, 512, 0);
  light.addColorStop(0, 'rgba(255, 200, 222, .5)'); light.addColorStop(.25, 'rgba(255, 150, 196, .2)'); light.addColorStop(.7, pink(.05)); light.addColorStop(1, pink(0));
  g.fillStyle = light; g.globalAlpha = .1;
  for (let j = 1; j <= 18; j++) { g.beginPath(); g.moveTo(0, 128); g.lineTo(512, 128 + 7.1 * j); g.lineTo(512, 128 - 7.1 * j); g.fill(); }
  return cv;
}
