// The whole idea as one long drawing: a single line that is a sound, then a curve, then a flight, then a line on the
// map, and ends in a dot. In a row on wide screens, one small picture beside each sentence on phones.
import {stage, calm, C, line, dot, plane, pin} from '../lib/stage.js';
import {h} from '../lib/ui.js';
import {pass, limits, random, mix, clamp, ease} from '../lib/physics.js';

const ROUND = 11;                                            // seconds for the light to run along the whole line
const FLY = {v: 105, d: 1500, f0: 1, tc: -4};
const r = random(12);
const specks = Array.from({length: 130}, () => [r(), .06 + .9 * r(), .12 + .3 * r()]);
const spots = Array.from({length: 19}, () => [.12 + .82 * r(), .1 + .8 * r(), r()]).filter(([x, y]) => Math.hypot(x - .5, (y - .5) * .8) > .17);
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
const strip = Array.from({length: 41}, (_, i) => [i / 40, mix(.22, .8, i / 40)]);
const last = Array.from({length: 31}, (_, i) => { const u = i / 30; return [u * .5, mix(.8, .56, bend(u))]; });
const PARTS = [[wave, C.hear], [curve, C.hear], [flight, C.know], [strip, C.you], [last, C.you]];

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
  const s = stage(box, {draw, auto: true, label: 'Five small pictures: a plane and its waves, a falling curve, flight paths, two crossing lines, and one dot left on the map.'});
  measure();
  new ResizeObserver(() => { measure(); s.redraw(); }).observe(list);

  function draw(g, W, H, t) {
    if (t >= ROUND) s.pause();                               // once is enough
    const now = calm.matches ? 4.6 : Math.min(t / ROUND, 1) * 5.9;            // which picture the light is in, and how far
    cells.forEach(([x, y, w, k], i) => {
      const X = a => x + a * w, Y = b => y + b * k, u = clamp(now - i, 0, 1);
      g.save();
      if (!wide) { g.beginPath(); if (i) g.rect(x, y + 5, w, k - 10); else g.rect(0, y - 40, x + w, k + 35); g.clip(); }
      [plays, picture, sky, places, answer][i](g, X, Y, w, k, u, t);
      const color = PARTS[i][1], pts = i || wide ? PARTS[i][0] : alone;
      line(g, pts, {X, Y, color, width: wide ? 2.6 : 2.2, alpha: .9});
      if (u > 0 && u < 1 && !calm.matches) {                  // the light
        const n = Math.floor(u * (pts.length - 1)), tail = Math.max(0, n - Math.round(pts.length * .22));
        line(g, pts.slice(tail, n + 1), {X, Y, color: C.ink, width: wide ? 4 : 3.4});
      }
      if (i === 4) pin(g, X(.5), Y(.56), {size: (wide ? 1.15 : .9) * (1 + .12 * Math.sin(Math.PI * clamp(now - 4.7, 0, 1)))});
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
  // Two lines of places.
  function places(g, X, Y, w, k, u) {
    line(g, [[.1, .95], [.92, .08]], {X, Y, color: C.you, width: wide ? 2.6 : 2.2, alpha: .9});
    const cross = [.507, .514], on = calm.matches ? 1 : ease(clamp((u - .45) * 4, 0, 1));
    dot(g, X(cross[0]), Y(cross[1]), 5, C.ink);
    if (on > 0 && u < 1) { g.globalAlpha = 1 - on * .7; dot(g, X(cross[0]), Y(cross[1]), 6 + on * 15, null, C.ink); g.globalAlpha = 1; }
  }
  // Many spots that fit by chance. One stays.
  function answer(g, X, Y, w, k, u) {
    spots.forEach(([a, b, when]) => {
      const gone = calm.matches ? 1 : ease(clamp((u * 1.5 - .15 - when * .8) * 4, 0, 1)), x = X(a), y = Y(b), z = wide ? 4.5 : 3.6;
      g.globalAlpha = mix(.95, .5, gone);
      dot(g, x, y, z * (1 + .5 * Math.sin(Math.PI * gone)), gone < .5 ? C.you : null, gone < .5 ? null : C.youDim);
    });
    g.globalAlpha = 1;
  }
}
