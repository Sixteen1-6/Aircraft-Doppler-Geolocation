// The scene before the part "The answer": the 3,044 places that were left stand as its title. Scrolling puts them out, one
// here and one there, then in crowds, until two are left. These pulse in turn, and the light of each runs through the dark
// letters to the other one.
import {scene, calm} from '../lib/scene.js';
import {C} from '../lib/stage.js';
import {json} from '../lib/data.js';
import {clamp, mix, random} from '../lib/physics.js';
import {face, inked} from './scene-dots.js';
import {title, tally} from './scene-type.js';

const WORDS = ['The', 'answer'], MANY = [1157, 1887], START = [0, 1.94];     // how many points a word gets, by its ink, and where it starts, in letter sizes
const BEST = 25, LAST = [[.66, -.6], [4.86, -.16]];          // so many go one by one, and two of them never: these are their places
const OUT = .85, TURN = 1.7;                                 // seconds: a point flares up and goes out; one lamp waits for the other
const NIGHT = [47, 66, 110], PINK = [255, 106, 169], WHITE = [255, 236, 244];
const smooth = (a, b, x) => { const u = clamp((x - a) / (b - a), 0, 1); return u * u * (3 - 2 * u); };
const bump = v => v < 1 ? (1 - v * v) ** 2 : 0;              // 1 in the middle, 0 from v = 1 on

// How a point shines is one number: 0 is out, 1 is on, 2 is as bright as it gets. Its colour and its size follow from it.
const SHADES = Uint32Array.from({length: 129}, (_, i) => {
  const [r, g, b] = [0, 1, 2].map(c => Math.round(i < 64 ? mix(NIGHT[c], PINK[c], i / 64) : mix(PINK[c], WHITE[c], i / 64 - 1)));
  return b << 16 | g << 8 | r;
});
const thick = v => v < 1 ? mix(.66, 1, v) : v;
const FADE = Float32Array.from({length: 65}, (_, i) => { const s = i / 64 * OUT; return s < .1 ? 1 + 8 * s : 1.8 * ((OUT - s) / (OUT - .1)) ** 2.2; });

export default async function mount(root) {
  const late = new Promise(done => setTimeout(done, 1500));   // letters of another face are better than none
  const [{spots}] = await Promise.all([json('spots.json'), Promise.race([document.fonts?.load(face(100)), late])]);
  const ink = [...await inked(WORDS[0], MANY[0]), ...await inked(WORDS[1], MANY[1])], n = ink.length / 2, word = i => i < MANY[0] ? 0 : 1;
  const r = random(5), luck = Float32Array.from({length: n}, () => r()), {best, end} = fate(), order = Float32Array.from(end).sort();
  const X = new Float32Array(n), Y = new Float32Array(n), since = new Float32Array(n);         // places in real pixels; seconds since a point went out
  const hand = {x: 0, y: 0, on: 0, to: 0};                    // a pointer or a finger parts the points and wakes them
  let L = null;

  /** When each point goes out, as a part of the way. A bar rises through the real scores of the 3,044 places, and points
   *  that stand together go at about the same time. The best go last, one by one, well apart from each other. */
  function fate() {
    const all = Array.from({length: n}, (_, i) => i), x = all.map(i => ink[2 * i] + START[word(i)]), y = all.map(i => ink[2 * i + 1]);
    const least = f => all.reduce((k, i) => f(i) < f(k) ? i : k, 0), far = (i, a, b) => Math.hypot(x[i] - a, y[i] - b);
    const best = [], room = new Float32Array(n).fill(9);
    const add = i => { best.push(i); for (const j of all) room[j] = Math.min(room[j], far(j, x[i], y[i]) * (.6 + .4 * luck[j])); };
    for (const [a, b] of LAST) add(least(i => far(i, a, b)));
    while (best.length < BEST) add(least(i => -room[i]));
    const key = all.map(i => luck[i] + .3 * Math.sin(x[i] * 2.9 + 1.3 * Math.sin(y[i] * 4.1 + 1)) * Math.cos(y[i] * 5.3 + x[i] * 1.7));
    const crowd = all.filter(i => !best.includes(i)).sort((i, j) => key[i] - key[j]), end = new Float32Array(n);
    const score = spots.filter(p => p[2]).map((p, i) => p[3] ?? 3 + 15 * luck[i]).sort((a, b) => a - b), low = score[0], high = score[crowd.length - 1];
    crowd.forEach((i, k) => { end[i] = mix(.03, .67, (score[k] - low) / (high - low)); });
    best.forEach((i, k) => { end[i] = k < 2 ? 9 : mix(.85, .69, (k - 2) / (BEST - 3)); });
    return {best, end};
  }

  const label = 'The answer. 3,044 points stand as these words. They go out until two are left, which pulse in turn.';
  const s = scene(root, {label, rest: 1, draw(g, w, h, u, t, dt) {
    if (L?.w !== w || L.h !== h) L = layout(g, w, h);
    const {px, size, reach, dots} = L, two = smooth(.84, .95, u), few = smooth(.5, .7, u), band = .3 * size;
    hand.on += (hand.to - hand.on) * Math.min(1, dt * 7);
    hand.to *= Math.exp(-dt * 1.6);
    const lamps = [0, 1].map(k => {
      const age = calm.matches ? .25 : (t / TURN + k) % 2, beat = age < .12 ? bump(1 - age / .12) : Math.exp(-3.2 * (age - .12));       // at 1 its light is at the other lamp
      return {x: X[best[k]], y: Y[best[k]], on: two, beat, reach: .14 * size, wide: 1.05 * size, level: .35 + .5 * beat, front: age * L.apart, wave: .8 * bump(age / 1.6)};
    });
    const lights = [...lamps, {x: hand.x * px, y: hand.y * px, on: hand.on, reach, wide: 1.6 * reach, level: 1, front: 0, wave: 0}].filter(a => a.on > .01);
    dots.clear();
    for (let i = 0; i < n; i++) {
      since[i] = dt ? clamp(since[i] + (u > end[i] ? dt : -2 * dt), 0, OUT) : u > end[i] ? OUT : 0;
      let x = X[i], y = Y[i], v = calm.matches ? .45 : 0;
      for (const a of lights) {
        const p = x - a.x, o = y - a.y, d = Math.hypot(p, o);
        v += a.on * (a.level * bump(d / a.wide) + a.wave * bump(Math.abs(d - a.front) / band));
        if (d < a.reach) { const f = a.on * .55 * a.reach * (1 - d / a.reach) ** 2 / (d + 1); x += p * f; y += o * f; }
      }
      v = Math.min(2, Math.max(FADE[since[i] / OUT * 64 | 0], Math.min(.92, v)) * (.86 + .14 * Math.sin(t * (.7 + luck[i]) + 40 * luck[i])));
      dots.add(x, y, L.r * thick(v), SHADES[v * 64 | 0]);
    }
    dots.show(g);
    g.save();
    g.scale(1 / px, 1 / px);
    if (few) for (let k = BEST - 1; k >= 0; k--) star(g, best[k], few, k < 2 ? two : 0, lamps[k]?.beat * two || 0);
    if (two) for (const a of lamps) ring(g, a, two, .36 * px * Math.min(h, 1.4 * w));
    g.restore();
    tally(g, w, h, (n - order.findIndex(v => v >= u)).toLocaleString('en-US'), 'places left', {color: C.you});
  }});
  s.hover((x, y) => { if (x === null) return; hand.x = x; hand.y = y; hand.to = 1; });

  // One of the best: it grows as the others go out. The last two grow into lamps (two: 0 to 1), which beat.
  function star(g, i, few, two, beat) {
    const on = FADE[since[i] / OUT * 64 | 0], r = mix(L.r * mix(1, 1.9, few) * on, .036 * L.size, two) * (1 + .28 * beat), wide = r * mix(9, 11, two) * (1 + .25 * beat);
    if (on < .02) return;
    g.globalCompositeOperation = 'lighter'; g.globalAlpha = few * Math.min(1, on) * (.5 + .5 * beat);
    g.drawImage(L.glow, X[i] - wide, Y[i] - wide, 2 * wide, 2 * wide);
    g.globalCompositeOperation = 'source-over'; g.globalAlpha = 1;
    const c = SHADES[Math.min(128, 64 * Math.max(1, on) + 40 * beat) | 0];
    g.fillStyle = `rgb(${c & 255}, ${c >> 8 & 255}, ${c >> 16})`;
    g.beginPath(); g.arc(X[i], Y[i], r, 0, 7); g.fill();
  }
  // The light that leaves a lamp, as a thin ring. It is gone before it comes to the lines above and below the title.
  function ring(g, a, two, far) {
    if (a.front >= far) return;
    g.globalAlpha = .55 * two * (1 - a.front / far) ** 1.5; g.strokeStyle = C.you; g.lineWidth = L.px;
    g.beginPath(); g.arc(a.x, a.y, a.front, 0, 7); g.stroke();
    g.globalAlpha = 1;
  }

  // From here on everything is in real pixels.
  function layout(g, w, h) {
    const px = Math.min(2, devicePixelRatio || 1), {size: letter, words} = title(g, WORDS, w, h), size = px * letter, r = Math.max(1.05 * px, .0085 * size);
    for (let i = 0; i < n; i++) { const {x, y} = words[word(i)]; X[i] = px * x + size * ink[2 * i]; Y[i] = px * y + size * ink[2 * i + 1]; }
    const top = Math.max(0, Math.floor(px * words[0].y - 1.1 * size)), low = Math.min(Math.round(h * px), Math.ceil(px * words[1].y + .35 * size));
    const apart = Math.hypot(X[best[0]] - X[best[1]], Y[best[0]] - Y[best[1]]), dots = field(Math.round(w * px), top, low - top, 1.9 * r);
    return {w, h, px, size, r, dots, apart, glow: glow(), reach: px * (w < 560 ? 70 : 110)};
  }
}

// The light around a lamp. It is added to what is there: on the night that gives our pink.
function glow() {
  const cv = document.createElement('canvas'), g = cv.getContext('2d'), light = g.createRadialGradient(128, 128, 0, 128, 128, 128);
  cv.width = cv.height = 256;
  for (let i = 0; i <= 8; i++) light.addColorStop(i / 8, `rgba(250, 85, 125, ${.75 * (1 - i / 8) ** 2.6})`);
  g.fillStyle = light; g.fillRect(0, 0, 256, 256);
  return cv;
}

/** Thousands of round points at once, plotted pixel by pixel into a strip of the canvas: w pixels wide, h high, from row
 *  top on. big is the largest radius. */
function field(w, top, h, big) {
  const image = new ImageData(w, h), px = new Uint32Array(image.data.buffer), SIZES = 24;
  const shapes = Array.from({length: SIZES * 16}, (_, i) => {   // ready in 24 sizes, for 4 x 4 places within a pixel
    const r = big * (1 + (i >> 4)) / SIZES, R = Math.floor(r + .5), N = R + Math.floor(r + 1.25) + 1;
    return {R, N, a: Uint8Array.from({length: N * N}, (_, k) => 255 * clamp(r + .5 - Math.hypot(k % N - R - (i & 3) / 4, (k / N | 0) - R - (i >> 2 & 3) / 4), 0, 1))};
  });
  return {
    clear() { px.fill(0); },
    add(x, y, r, colour) {
      const X = Math.round(4 * x - 2), Y = Math.round(4 * (y - top) - 2), {R, N, a} = shapes[Math.min(SIZES - 1, r / big * SIZES | 0) << 4 | (Y & 3) << 2 | X & 3];
      const left = (X >> 2) - R, up = (Y >> 2) - R;
      if (left < 0 || up < 0 || left + N > w || up + N > h) return;
      for (let k = 0, o = up * w + left; k < a.length; o += w - N) {
        for (const e = k + N; k < e; k++, o++) if (a[k] > px[o] >>> 24) px[o] = a[k] << 24 | colour;
      }
    },
    show(g) { g.putImageData(image, 0, top); },
  };
}
