// The scene before the part "The search": 4,299 points stand as its title. Scrolling sends each of them to its place on the
// map, one of the 4,299 where two planes of that day draw our two curves (data/spots.json).
import {scene, calm} from '../lib/scene.js';
import {C, watch} from '../lib/stage.js';
import {json} from '../lib/data.js';
import {mix, random} from '../lib/physics.js';
import {HAZE, country, night, haze, sizes, dots, disc, slow, part} from './night.js';
import {face, inked, matched} from './scene-dots.js';

const WORDS = 'The search';
const WAVE = .52, FLY = .42;                                  // the last point leaves so far down the way, and each one flies so long
const STRIPS = 48;                                            // in which the country comes out of the night
const smooth = v => v * v * v * (v * (6 * v - 15) + 10);

export default async function mount(root) {
  const late = new Promise(done => setTimeout(done, 1500));   // letters of another face are better than none
  const [us, {spots}] = await Promise.all([json('us.json'), json('spots.json'), Promise.race([document.fonts?.load(face(100)), late])]);
  const n = spots.length, all = spots.map((_, i) => i), land = country(us);
  const ink = await inked(WORDS, n), to = await matched(ink, Float32Array.from(spots.flatMap(p => [p[0], p[1]])));
  const r = random(3), luck = Float32Array.from({length: n}, () => r()), swirl = Float32Array.from({length: n}, () => .7 * Math.sqrt(r()));
  const start = Float32Array.from({length: n}, (_, i) => {    // they leave from left to right, in flocks
    const x = ink[2 * i], y = ink[2 * i + 1], flock = Math.sin(x * 3.1 + 1.2 * Math.sin(y * 3.7 + 1)) * Math.cos(y * 4.3 + x * .9);
    return WAVE * part(x / 4.9 * .62 + .08 * (1 + flock) + .24 * luck[i], .02, 1);
  });
  const hand = {x: 0, y: 0, on: 0, to: 0};                    // a pointer or a finger parts the points
  let L = null;

  const s = scene(root, {label: 'The search. 4,299 points stand as these words and fly to their places on a map of the United States.', rest: 1, draw(g, w, h, u, t, dt) {
    if (L?.w !== w || L.h !== h) L = layout(g, w, h);
    arrive(g, L.sheet, (u - .15) / .45, 1);
    arrive(g, L.light, (u - .4) / .3, HAZE);
    g.fillStyle = C.you;
    if (calm.matches) { dots(g, L.from, all, L.small); dots(g, L.goal, all, L.big); return; }
    hand.on += (hand.to - hand.on) * Math.min(1, dt * 7);
    hand.to *= Math.exp(-dt * 1.6);
    fly(g, u, t);
  }});
  s.hover((x, y) => { if (x === null) return; hand.x = x; hand.y = y; hand.to = 1; });
  watch(root, 1200, near => { if (!near) L = null; });        // far away it gives its pictures back

  function fly(g, u, t) {
    const {from, goal, small, big, lift, reach} = L, px = g.getTransform().a;
    g.save(); g.setTransform(1, 0, 0, 1, 0, 0);               // small discs are quick only in the screen's own pixels
    for (let i = 0; i < n; i++) {
      const q = smooth(part(u, start[i], FLY)), up = 4 * q * (1 - q), f = 40 * luck[i], ax = from[2 * i], ay = from[2 * i + 1], dx = goal[2 * i] - ax, dy = goal[2 * i + 1] - ay;
      let x = ax + dx * q + up * (.18 * dy + lift * swirl[i] * Math.sin(f) + 3 * Math.sin(1.1 * t + f));
      let y = ay + dy * q - up * (.18 * dx + lift + lift * swirl[i] * Math.cos(f) + 3 * Math.cos(1.3 * t + f));
      if (hand.on > .01) {
        const a = x - hand.x, b = y - hand.y, d = Math.hypot(a, b), push = d < reach ? hand.on * .55 * reach * (1 - d / reach) ** 2 / (d + 1) : 0;
        x += a * push; y += b * push;
      }
      g.globalAlpha = .86 + .14 * Math.sin(t * (.7 + luck[i]) + f);
      disc(g, px * x, px * y, px * mix(small, big, Math.min(1, 2 * q)) * (1 + .5 * up));
    }
    g.restore();
  }

  // The country comes out of the night from west to east as the points get there, and glows where many of them are.
  function arrive(g, picture, v, alpha) {
    if (v <= 0) return;
    const {w, h, top, high} = L, px = g.getTransform().a, n = v < 1.6 ? STRIPS : 1, at = i => Math.round(i / n * w * px) / px;
    for (let i = 0; i < n; i++) {
      const on = slow(part(v, .6 * i / STRIPS, 1));
      if (!on) break;
      g.save(); g.beginPath(); g.rect(at(i), top, at(i + 1) - at(i), high); g.clip();
      g.globalAlpha = alpha * on; g.drawImage(picture, 0, 0, w, h);
      g.restore();
    }
  }

  // The map takes the room above the sentence. In a still picture the title takes its share of that room, on a laptop at the left.
  function layout(g, w, h) {
    const phone = w < 560, still = calm.matches, aside = still && !phone;
    const foot = root.nextElementSibling, room = h - foot.offsetHeight, edge = parseFloat(getComputedStyle(foot).paddingLeft);
    const pad = phone ? 12 : 30, left = aside ? w * .42 : pad, top = still && phone ? 124 : pad / 2;
    const k = Math.min((w - left - pad) / 975, (room - top - pad / 2) / 610), {r, soft} = sizes(k);
    const x0 = (left + w - pad - 975 * k) / 2, y0 = (top + room - 610 * k) / 2;
    const a = s.title(g, WORDS, aside ? left - edge : w, h, aside ? .94 : .9);
    if (aside) a.x = edge;
    if (still) a.y = phone ? 96 : room / 2 + a.size * .35;
    const from = ink.map((v, i) => (i % 2 ? a.y : a.x) + v * a.size), goal = new Float32Array(2 * n);
    to.forEach((j, i) => { goal[2 * i] = x0 + k * spots[j][0]; goal[2 * i + 1] = y0 + k * spots[j][1]; });
    return {
      w, h, from, goal, top: Math.round(y0 - 40), high: Math.round(610 * k + 80), sheet: night(w, h, land, {k, x0, y0}), light: haze(goal, all, w, h, soft),
      small: Math.max(.85, .0061 * a.size), big: r, lift: phone ? 60 : 34, reach: phone ? 70 : 110,
    };
  }
}
