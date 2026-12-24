// The whole idea as one long drawing: a single line that is a sound, then a curve, then a flight, then a count of votes
// over the day, and climbs to a dot in the end. In a row on wide screens, one small picture beside each sentence on phones.
import {stage, calm, C, line, plane, pin, text} from '../lib/stage.js';
import {h} from '../lib/ui.js';
import {pass, limits, random, mix, clamp, ease} from '../lib/physics.js';

const ROUND = 11;                                            // seconds for the light to run along the whole line
const FLY = {v: 105, d: 1500, f0: 1, tc: -4};
const r = random(12);
const specks = Array.from({length: 130}, () => [r(), .06 + .9 * r(), .12 + .3 * r()]);
const others = [[-.1, .28, 1.1, .1], [.05, 1.05, .62, -.08], [-.05, .52, 1.1, .92], [1.05, .42, -.05, .06], [.3, -.05, 1.0, .72], [.98, 1.02, .28, -.02]];
const bend = u => u * u * (3 - 2 * u);

// The line in five parts. Each gives [x, y] from 0 to 1 across its own picture for u from 0 to 1; a part ends where the
// next one begins.
const [hi, lo] = limits(FLY), shape = u => (pass(mix(-46, 46, u), FLY).f - lo) / (hi - lo);
const hum = alone => {                                       // the wave: its note falls just as it does in the next picture
  let sound = 0;
  return Array.from({length: 241}, (_, i) => {
    const u = i / 240, rise = alone ? 0 : bend(clamp((u - .62) / .38, 0, 1)), calmer = alone ? clamp((u - .7) / .3, 0, 1) : clamp((u - .55) / .4, 0, 1);
    sound += mix(.34, .17, bend(u)) * 1.02;
    return [mix(.36, alone ? .94 : 1, u), mix(.6, .2, rise) + Math.sin(sound) * .12 * Math.min(1, u * 9) * (1 - bend(calmer))];
  });
};
const wave = hum(false), alone = hum(true);                   // alone: in a picture of its own, with no next one to run into
const first = shape(0), end = shape(1);
const curve = Array.from({length: 81}, (_, i) => [i / 80, mix(.82, .2, (shape(i / 80) - end) / (first - end))]);
const flight = Array.from({length: 61}, (_, i) => { const u = i / 60; return [u, .82 - .6 * bend(u) - .05 * Math.sin(u * Math.PI)]; });
// The votes of a day at one place, one small plane each: [where on the day, how high in its pile, which way it points, when it comes].
// Two agree by chance. Five agree on 4:17 in the afternoon.
const FLOOR = .84, STEP = .1, HOUR = h => .1 + .87 * h / 24, PILE = HOUR(16.29);
const votes = [HOUR(4.2), HOUR(7.4), HOUR(9.6), HOUR(9.6), HOUR(12.7), HOUR(19.4), HOUR(22.6), ...Array(5).fill(PILE)]
  .map((x, i, all) => [x, all.slice(0, i).filter(y => y === x).length, r() * 6.3, x === PILE ? .35 + .11 * (i - 7) : .08 + .5 * r()]);
const over = (x, wide) => Math.min(...[...new Set(votes.map(v => v[0]))].map(at => {            // the line runs over them, close to each pile
  const high = STEP * (votes.filter(v => v[0] === at).length + .35);
  return FLOOR - high * Math.exp(-(((x - at) / wide) ** 4));
}));
const tally = Array.from({length: 241}, (_, i) => { const x = i / 240; return [x, Math.min(mix(.22, FLOOR, bend(clamp(x / .2, 0, 1))), over(x, .034))]; });
// The places of the whole country, as high as their points: luck makes many low ones. The line climbs the one that stands out.
const LUCK = .5, TOP = .24, peaks = (from, to, n) => Array.from({length: n}, (_, i) => [mix(from, to, (i + .5) / n), mix(LUCK + .06, FLOOR - .07, r() ** .6)]);
const range = list => list.flatMap(([x, y]) => [[x - .013, FLOOR], [x, y], [x + .013, FLOOR]]);
const last = [[0, FLOOR], ...range(peaks(.03, .47, 8)), [.488, FLOOR], [.5, TOP]];
const others5 = [[.5, TOP], [.512, FLOOR], ...range(peaks(.53, .97, 8)), [1, FLOOR]];
const PARTS = [[wave, C.hear], [curve, C.hear], [flight, C.know], [tally, C.you], [last, C.you]];

export default function mount(root) {
  const list = root.querySelector('.tale'), items = [...list.children], box = h('div');
  root.append(box);
  let cells = [], wide = true;
  const measure = () => {                                     // where each small picture goes
    const o = box.getBoundingClientRect();
    wide = items[1].offsetTop === items[0].offsetTop;        // side by side, or stacked: the style sheet decides
    cells = items.map(li => {
      const q = li.getBoundingClientRect();
      return [q.left - o.left, q.top - o.top, wide ? q.width : 128, wide ? parseFloat(getComputedStyle(li).paddingTop) - 14 : q.height];
    });
    if (wide) {                                               // no gaps: each picture ends where the next begins
      for (let i = 0; i < 4; i++) cells[i][2] = cells[i + 1][0] - cells[i][0];
    }
  };
  const s = stage(box, {draw, auto: true, label: 'Five small pictures: a plane and its waves, a falling line, flight paths, the hours of a day with a pile of five planes in the afternoon, and one peak that stands out of the water.'});
  measure();
  new ResizeObserver(() => { measure(); s.redraw(); }).observe(list);

  function draw(g, W, H, t) {
    if (t >= ROUND) s.pause();                               // once is enough
    const now = calm.matches ? 4.6 : Math.min(t / ROUND, 1) * 5.9;            // which picture the light is in, and how far
    cells.forEach(([x, y, w, k], i) => {
      const X = a => x + a * w, Y = b => y + b * k, u = clamp(now - i, 0, 1);
      g.save();
      if (!wide) { g.beginPath(); if (i) g.rect(x, y + 5, w, k - 10); else g.rect(0, y - 40, x + w, k + 35); g.clip(); }
      [plays, picture, sky, agree, answer][i](g, X, Y, w, k, u, t);
      const color = PARTS[i][1], pts = i || wide ? PARTS[i][0] : alone;
      line(g, pts, {X, Y, color, width: wide ? 2.6 : 2.2, alpha: .9});
      if (u > 0 && u < 1 && !calm.matches) {                  // the light
        const n = Math.floor(u * (pts.length - 1)), tail = Math.max(0, n - Math.round(pts.length * .22));
        line(g, pts.slice(tail, n + 1), {X, Y, color: C.ink, width: wide ? 4 : 3.4});
      }
      if (i === 4) pin(g, X(.5), Y(TOP), {size: (wide ? 1.05 : .8) * (1 + .12 * Math.sin(Math.PI * clamp(now - 4.7, 0, 1)))});
      g.restore();
    });
  }

  // A plane, its waves, and the microphone they reach.
  function plays(g, X, Y, w, k, u, t) {
    const x = .13 + .05 * Math.sin(t * .5), size = Math.min(w, k), far = .3 * k + (wide ? 34 : 14);      // no further than the words above
    g.strokeStyle = C.hear; g.lineWidth = 1.4;
    for (let j = 0; j < 5; j++) {
      const q = ((calm.matches ? .5 : t * .55) + j) % 5 / 5;
      g.globalAlpha = .75 * (1 - q) * Math.min(1, q * 6);
      g.beginPath(); g.arc(X(x), Y(.3), 8 + q * (far - 8), 0, 7); g.stroke();
    }
    g.globalAlpha = 1;
    plane(g, X(x), Y(.3), 1.75, {size: size * .2});
    pin(g, X(.33), Y(.72), {size: size / 190});
  }
  // The picture of the sound: specks of noise, a frame, and the line in it.
  function picture(g, X, Y, w, k) {
    g.fillStyle = C.hear;
    for (const [a, b, c] of specks) { g.globalAlpha = c * Math.min(1, a * 8, (1 - a) * 8); g.fillRect(X(a), Y(b), w * .016, 1.6); }
    g.globalAlpha = 1;
  }
  // Everything in the sky, and the flight that matters.
  function sky(g, X, Y, w, k, u, t) {
    const size = Math.min(w, k);
    others.forEach(([a, b, c, d], i) => {
      const q = ((calm.matches ? 0 : t * .045) + i * .37) % 1, fade = z => Math.min(1, Math.max(0, z) * 7, Math.max(0, 1 - z) * 7);
      const steps = Array.from({length: 13}, (_, n) => [mix(a, c, n / 12), mix(b, d, n / 12)]);
      for (let n = 1; n < 13; n++) line(g, [steps[n - 1], steps[n]], {X, Y, width: 1, alpha: .32 * fade(steps[n][0]) * fade(steps[n][1])});
      const p = [mix(a, c, q), mix(b, d, q)], al = fade(p[0]) * fade(p[1]);
      if (al > 0) plane(g, X(p[0]), Y(p[1]), Math.atan2((c - a) * w, -(d - b) * k), {size: size * .1, alpha: .6 * al, edge: null});
    });
    const n = Math.round(mix(12, 48, calm.matches ? .6 : (t * .09) % 1)), [a, b] = flight[n], [c, d] = flight[n + 1];
    plane(g, X(a), Y(b), Math.atan2((c - a) * w, -(d - b) * k), {size: size * .19});
  }
  // The hours of the day, and the votes for them.
  function agree(g, X, Y, w, k, u) {
    for (let h = 0; h <= 24; h++) line(g, [[X(HOUR(h)), Y(FLOOR) + 5], [X(HOUR(h)), Y(FLOOR) + (h % 6 ? 8 : 12)]], {width: 1, alpha: h % 6 ? .35 : .7});
    for (const [h, words] of wide ? [[6, '6 am'], [12, 'noon'], [18, '6 pm']] : [[12, 'noon']]) text(g, words, X(HOUR(h)), Y(FLOOR) + 26, {size: 12, color: C.soft, align: 'center'});
    for (const [x, n, way, when] of votes) {
      const fall = calm.matches ? 1 : ease(clamp((u - when) * 5, 0, 1)), seen = u >= 1 || calm.matches ? 1 : Math.min(1, fall * 3);
      plane(g, X(x), Y(mix(.02, FLOOR - STEP * (n + .52), fall)), way, {size: Math.min(k * STEP * .86, w * .09), alpha: seen * (x === PILE ? 1 : .6), edge: null});
    }
    const all = calm.matches ? 1 : clamp((u - .92) * 12, 0, 1);
    if (all) { g.globalAlpha = all; text(g, '4:17', X(PILE), Y(FLOOR - STEP * 5.9), {size: wide ? 15 : 13, bold: true, color: C.you, align: 'center'}); g.globalAlpha = 1; }
  }
  // The water rises as high as luck gets. One place still stands above it.
  function answer(g, X, Y, w, k, u) {
    const rise = calm.matches ? 1 : ease(clamp((u - .25) * 1.6, 0, 1)), top = Y(mix(FLOOR, LUCK, rise));
    line(g, others5, {X, Y, color: C.you, width: wide ? 1.8 : 1.5, alpha: .75});
    if (!rise) return;
    const shore = color => { const f = g.createLinearGradient(X(0), 0, X(1), 0); [`${color}00`, color, color, `${color}00`].forEach((c, i) => f.addColorStop([0, .09, .93, 1][i], c)); return f; };
    g.globalAlpha = .42;
    g.fillStyle = shore('#2f6fc0'); g.fillRect(X(0), top, w, Y(FLOOR) + 3 - top);
    g.globalAlpha = 1;
    g.fillStyle = shore(C.hear); g.fillRect(X(0), top - .7, w, 1.4);
    text(g, 'luck', X(.93), top - 7, {size: 13, color: C.hear, align: 'right'});
  }
}
