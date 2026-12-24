// The scene before the part "The search": a wall of clocks, whose hands write the title. Every spot of the country has a clock, and every
// plane that passed there sets a hand to when our recording would have begun. Scrolling turns the hands, and where they meet, a light goes on.
import {scene} from '../lib/scene.js';
import {C, watch} from '../lib/stage.js';
import {json, drops} from '../lib/data.js';
import {clamp, mix, random} from '../lib/physics.js';
import {country, crowd, night, paper, part, slow} from './night.js';

const TURN = 2 * Math.PI, FREE = 9;                          // FREE: no hand of the title here
// Letters on 3 x 5 clocks: the ways of the pen, from clock to clock, each with its column and its row
const LETTERS = {
  T: ['00 10 20', '10 11 12 13 14'], h: ['00 01 02 03 04', '02 12 22 23 24'], e: ['03 13 23 22 12 02 03 04 14 24'], s: ['22 12 02 03 13 23 24 14 04'],
  a: ['02 12 22 23 24 14 04 03 13 23'], r: ['04 03 02 12 22'], c: ['22 12 02 03 04 14 24'],
};
// Parts of the way: a wave runs across the wall, and the hands of each clock whirl. MEET after its start they meet. At LIGHT the lights come.
const WAVE = .32, WHIRL = .28, MEET = .2, SETTLE = .16, LIGHT = .7;
const smooth = v => v * v * v * (v * (6 * v - 15) + 10);

export default async function mount(root) {
  const [us, some, there] = await Promise.all([json('us.json'), drops(), crowd()]), land = country(us);
  const hand = {x: 0, y: 0, on: 0, to: 0};                    // clocks near a pointer or a finger point at it: their hands meet too
  let L = null;

  const label = 'The search. The hands of hundreds of clocks write these words. Then they turn, and where the hands of a clock meet, a light goes on: '
    + 'a map of the United States full of lights.';
  const s = scene(root, {label, rest: 0, draw(g, w, h, u, t, dt) {
    if (L?.w !== w || L.h !== h) L = layout(w, h);
    const {P, X, Y, begin, inside, dim, later} = L, day = slow(part(u, LIGHT, .28)), map = slow(part(u, .42, .28)), r = P / 2 * (1 - .8 * day);
    while (later.length) { later.pop()(); if (!map) break; }        // what is needed later is made in quiet frames
    hand.on += (hand.to - hand.on) * Math.min(1, dt * 6);
    hand.to *= Math.exp(-dt * .9);
    const lay = (picture, alpha) => { if (alpha > 0) { g.globalAlpha = alpha; g.drawImage(picture, 0, 0, w, h); } };
    if (map < 1) lay(L.wall, 1 - map);
    if (map) { lay(L.sheet, map); lay(L.faces, .8 * map * (1 - day)); }
    if (day) { g.globalAlpha = 1; g.drawImage(there(day ** 1.6), L.mx, L.my, 976 * L.k, 610 * L.k); }
    const blue = strokes(4), white = strokes(5), pink = strokes(5), pick = (all, v) => all[Math.min(all.length - 1, v * all.length | 0)];
    for (let i = 0; i < X.length; i++) {
      const see = dim[i] * (inside[i] ? 1 - day : 1 - slow(part(u, begin[i] + MEET, SETTLE)));
      if (see < .04) continue;
      const {a, b, c, title} = hands(i, u, t), apart = b - a - TURN * Math.round((b - a) / TURN), agree = title > .3 ? 0 : Math.exp(-((apart / .34) ** 2)), x = X[i], y = Y[i];
      const p = agree > .15 ? pick(pink, agree * see) : title > .08 ? pick(white, title) : pick(blue, see);
      for (const v of c === a ? [a, b] : [a, b, c]) { p.moveTo(x, y); p.lineTo(x + r * Math.sin(v), y - r * Math.cos(v)); }
    }
    g.lineCap = 'round';
    ink(g, blue, () => '#7fb0f0', v => .5 * v, () => Math.max(1.2, .07 * P));
    ink(g, pink, () => C.you, v => v, v => Math.max(1.5, mix(.07, .15, v) * P));
    ink(g, white, v => v > .5 ? '#fff' : '#b9d4fb', v => .45 + .55 * v, v => mix(.07, .24, v) * P);
    g.globalAlpha = 1;
  }});
  s.hover((x, y) => { if (x === null) { hand.to = 0; return; } hand.x = x; hand.y = y; hand.to = 1; });
  watch(root, 1200, near => { if (!near) L = null; });        // far away it gives its pictures back

  /** Where the hands of clock i point: a, b, and a third one, c, where the title needs it. title: how much the clock still belongs to it. */
  function hands(i, u, t) {
    const {X, Y, far, pen, lit, time, begin, late, own, reach} = L, x = X[i] / far, whirl = smooth(part(u, begin[i], WHIRL));
    const flow = .8 + .8 * Math.sin(x + .3 * t) + .9 * Math.sin(1.4 * Y[i] / far - .23 * t + .6 * x);      // hands at rest move like grass in the wind
    let a = flow, b = flow + Math.PI + (own[i] ? visit((t / own[i] + late[i]) % 1) : 0), c = flow, title = 0;
    if (pen[3 * i] < FREE) { [a, b, c] = pen.subarray(3 * i); title = 1 - slow(part(whirl, .12, .45)); }
    if (whirl) { a += (flow + TURN - a) * whirl; b += (flow - Math.PI - b) * whirl; c += (flow + TURN - c) * whirl; }
    const to = (v, f) => { a = near(a, v, f); b = near(b, v, f); c = near(c, v, f); };
    const met = lit[i] ? smooth(part(u, begin[i] + MEET + .06 * late[i], SETTLE)) : 0;
    if (met) to(time[i], met);
    if (hand.on > .02) {
      const p = hand.x - X[i], q = hand.y - Y[i], f = hand.on * slow(clamp(1.25 - Math.hypot(p, q) / reach, 0, 1));
      if (f > .01) to(Math.atan2(p, -q), f);
    }
    return {a, b, c, title};
  }

  // The clocks stand so that the title fills the width: in one line, or in a tall window in two.
  function layout(w, h) {
    const tall = w < .8 * h, wide = tall ? 20 : Math.max(31, Math.ceil(w / h * 13)), P = w / wide, rows = Math.ceil(h / P), n = wide * rows, r = random(4);
    const all = Array.from({length: n}, (_, i) => i), X = Float32Array.from(all, i => (i % wide + .5) * P), Y = Float32Array.from(all, i => ((i / wide | 0) + .5) * P);
    const room = h - root.nextElementSibling.offsetHeight, pad = tall ? 12 : 44, k = Math.min((w - 2 * pad) / 975, (room - pad) / 610);
    const mx = (w - 975 * k) / 2, my = (room - 610 * k) / 2;
    const lit = new Uint8Array(n), time = new Float32Array(n), test = paper(1, 1).getContext('2d');
    for (let j = 0; j < 5000; j++) {              // a clock of the map shows one of the starts on which two planes agree there, on a dial of 24 hours
      const col = Math.floor((mx + k * some.x[j]) / P), row = Math.floor((my + k * some.y[j]) / P), i = row * wide + col;
      if (col >= 0 && col < wide && row >= 0 && row < rows) { lit[i] = 1; time[i] = some.start[j] / 86400 * TURN; }
    }
    const inside = Uint8Array.from(all, i => lit[i] || test.isPointInPath(land.shape, (X[i] - mx) / k, (Y[i] - my) / k) ? 1 : 0);
    const dim = Float32Array.from(all, i => 1 - .88 * slow(part(Y[i], room - P, 1.6 * P)));      // darker where the sentence stands
    const px = Math.min(2, devicePixelRatio || 1), dials = (fill, rim, on) => {
      const cv = paper(w * px, h * px), g = cv.getContext('2d');
      g.scale(px, px); g.fillStyle = fill; g.strokeStyle = '#8fbdf5';
      for (let row = 0; row < rows; row++) {
        g.beginPath();
        for (let i = row * wide; i < (row + 1) * wide; i++) if (on(i)) { g.moveTo(X[i] + .46 * P, Y[i]); g.arc(X[i], Y[i], .46 * P, 0, TURN); }
        g.globalAlpha = dim[row * wide]; g.fill(); g.globalAlpha *= rim; g.stroke();
      }
      return cv;
    };
    const top = Math.max(1, Math.round((room / P - (tall ? 11 : 5)) / 2)), pen = write(tall ? ['The', 'search'] : ['The search'], wide, top, n);
    // The dials of the whole wall; and later the map, and the dials that stay as long as the map is made of clocks
    const V = {
      w, h, P, X, Y, k, mx, my, lit, time, inside, dim, pen, far: Math.max(170, w / 5), reach: Math.max(2.4 * P, tall ? 60 : 110),
      wall: dials('#081d3e', .2, () => true), later: [() => { V.sheet = night(w, h, land, {k, x0: mx, y0: my}); }, () => { V.faces = dials('#0d2a57', .3, i => inside[i]); }],
      begin: Float32Array.from(all, i => .05 + WAVE * clamp(.82 * X[i] / w + .18 * Y[i] / h, 0, 1)), late: Float32Array.from(all, () => r()),
      own: Float32Array.from(all, () => r() < .4 ? 10 + 12 * r() : 0),                       // seconds after which the hands of some clocks meet by themselves
    };
    return V;
  }
}

/** Three hands for each clock that has a part in the title, to the clocks before and after it on the way of the pen. */
function write(lines, wide, top, n) {
  const pen = new Float32Array(3 * n).fill(FREE);
  const add = (i, v) => { const same = [0, 1, 2].find(m => pen[3 * i + m] === FREE || pen[3 * i + m] === Math.fround(v)); pen[3 * i + same] = v; };
  lines.forEach((words, l) => {
    let col = lines.length > 1 ? 1 : Math.floor((wide - 3 * words.length + 2) / 2);
    for (const letter of words) {
      for (const way of LETTERS[letter] || []) {
        const at = way.split(' ').map(q => [col + +q[0], top + 6 * l + +q[1]]);
        at.forEach(([x, y], j) => { for (const q of [at[j - 1], at[j + 1]]) if (q) add(y * wide + x, Math.atan2(q[0] - x, y - q[1])); });
      }
      col += LETTERS[letter] ? 3 : 2;
    }
  });
  for (let i = 0; i < 3 * n; i += 3) if (pen[i] < FREE) for (const m of [1, 2]) if (pen[i + m] === FREE) pen[i + m] = pen[i];
  return pen;
}

const strokes = n => Array.from({length: n}, () => new Path2D());
/** Draws strokes from faint to strong: what colour, how clear and how wide, for v from 0 to 1. */
function ink(g, all, colour, alpha, wide) {
  all.forEach((p, i) => { const v = (i + 1) / all.length; g.strokeStyle = colour(v); g.globalAlpha = alpha(v); g.lineWidth = wide(v); g.stroke(p); });
}
/** How far the second hand is on a visit to the first one: it goes there, stays for a while and goes on. */
const visit = v => Math.PI * (smooth(clamp(6 * v - 1, 0, 1)) + smooth(clamp(6 * v - 3.5, 0, 1)));
/** Turns an angle towards another one, the shorter way round. */
const near = (a, b, u) => a + (b - a - TURN * Math.round((b - a) / TURN)) * u;
