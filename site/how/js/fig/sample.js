// What a test of n recordings can say about the true rate. Bars: how 100 such tests would come out if the rate under
// the pink point were the true one (binomial, computed). White dots: 100 invented tests. The band: the exact 95 % interval.
import {stage, C, calm, text, line, dot} from '../lib/stage.js';
import {row, choice, button, tries, readout, says, tells, h} from '../lib/ui.js';
import {random, clamp, mix, ease} from '../lib/physics.js';

const chance = (r, n, p) => {                                  // exactly r right ones among n
  let ways = 1;
  for (let i = 0; i < r; i++) ways *= (n - i) / (i + 1);
  return ways * p ** r * (1 - p) ** (n - r);
};
const sum = (a, b, n, p) => { let s = 0; for (let r = a; r <= b; r++) s += chance(r, n, p); return s; };
const where = (f, goal) => {                                   // the rate at which a rising f reaches goal
  let a = 0, b = 1;
  for (let i = 0; i < 50; i++) { const m = (a + b) / 2; if (f(m) < goal) a = m; else b = m; }
  return (a + b) / 2;
};
// Clopper and Pearson's interval: below it so many right ones are too rare, above it so few are.
const interval = (r, n) => [r ? where(p => sum(r, n, n, p), .025) : 0, r < n ? where(p => 1 - sum(0, r, n, p), .975) : 1];
const TESTS = {start: {r: 2, n: 14}, date: {r: 1, n: 10}};           // start: without the six recordings the program was tuned on
for (const t of Object.values(TESTS)) t.sure = interval(t.r, t.n);

const pct = p => `${(p * 100).toFixed(p < .01 ? 1 : 0)}\u00a0%`;
const often = x => x * 100 < .5 ? 'almost none' : x * 100 > 99.5 ? 'almost all' : `${Math.round(x * 100)} of 100`;

export default function mount(root) {
  let now = TESTS.start, p = 1 / 7, one = [], made = [], left = 0, goal = 0, B = null, seed = 11;
  const box = h('div');
  root.classList.add('hold');
  root.append(box);
  const s = stage(box, {ratio: 2.2, narrow: .9, draw, label: ''});

  function draw(g, w, h, t, dt) {
    const small = w < 560, stack = w < 900, m = small ? 26 : stack ? 40 : 64, W = w - 2 * m, foot = h - (small ? 142 : 148), top = stack ? 74 : 72, bw = W / (now.n + 1);
    if (left && (goal += dt * 34) >= 1) while (goal >= 1 && left) { one = invent(); made.push(one.filter(Boolean).length); left--; goal--; }
    if (!left && s.playing) s.pause();

    // the last invented test: one box for each recording
    const size = Math.min(stack ? 22 : 26, (W - 4 * now.n) / now.n), rowY = stack ? 34 : 24, about = {size: small ? 13 : 15, color: C.soft, base: stack ? 'alphabetic' : 'middle'};
    text(g, one.length ? `Invented test ${made.length}: ${made.at(-1)} of ${now.n} right` : `One test: ${now.n} recordings`, m, stack ? 24 : rowY + size / 2, about);
    const x0 = stack ? m : w - m - now.n * (size + 4) + 4;
    for (let i = 0; i < now.n; i++) {
      g.beginPath(); g.roundRect(x0 + i * (size + 4), rowY, size, size, 4);
      if (one[i]) { g.fillStyle = C.ink; g.fill(); } else { g.strokeStyle = C.line; g.lineWidth = 1.5; g.stroke(); }
    }

    // the bars, in tests out of 100
    const all = Array.from({length: now.n + 1}, (_, r) => chance(r, now.n, p)), tallest = Math.max(...all, .16);
    const tally = all.map((_, r) => made.filter(x => x === r).length), unit = Math.min(h < 420 ? 7 : 14, (foot - top - 26) / Math.max(tallest * 118, ...tally));
    const X = r => m + bw * (r + .5), bar = Math.min(34, bw * .78);
    all.forEach((q, r) => {
      const y = q * 100 * unit, is = r === now.r;
      g.fillStyle = is ? C.you : C.youDim;
      g.beginPath(); g.roundRect(X(r) - bar / 2, foot - y, bar, y, [4, 4, 0, 0]); g.fill();
      for (let k = 0; k < tally[r]; k++) dot(g, X(r), foot - (k + .5) * unit, Math.min(4, unit * .42), C.ink);
      if (bw > 19 || r % 5 === 0 || is) text(g, String(r), X(r), foot + 17, {size: is ? 15 : 13, bold: is, align: 'center', color: is ? C.ink : C.soft});
    });
    all.forEach((q, r) => {                                   // the number on top of each bar, above its dots and, where bars are thin, its neighbours'
      const is = r === now.r, near = bw < 18 ? [r - 1, r, r + 1] : [r];
      if (q < .005 || (bw <= 19 && !is)) return;
      const up = Math.max(q * 100, ...near.map(i => tally[i] || 0)) * unit;
      text(g, String(Math.round(q * 100)), X(r), foot - up - 7, {size: is ? 15 : 12, bold: is, color: is ? C.ink : C.soft, align: 'center', halo: C.bg});
    });
    line(g, [[m, foot], [w - m, foot]], {color: C.line, width: 1});
    text(g, 'right ones in the test', w - m, foot + (small ? 35 : 36), {size: 12, color: C.soft, align: 'right'});
    const note = `our result: ${now.r}`, nx = X(now.r);
    line(g, [[nx, foot + 23], [nx, foot + 28]], {width: 2});
    text(g, note, nx, foot + 42, {size: 13, bold: true, align: now.r < 2 && small ? 'left' : 'center'});

    // the rate: anything from never to always. The words under the line make way for the handle.
    const y = h - 40, P = q => m + q * W, [a, b] = now.sure;
    line(g, [[P(0), y], [P(1), y]], {color: C.line, width: 2});
    line(g, [[P(a), y], [P(b), y]], {color: C.you, width: 9, alpha: .5});
    for (const q of [0, .25, .5, .75, 1]) {
      const side = q === 0 ? 1 : q === 1 ? -1 : 0;
      g.globalAlpha = clamp((Math.abs(P(q) + side * 18 - P(p)) - 40) / 12, 0, 1);
      text(g, side ? side > 0 ? 'never' : 'always' : pct(q), P(q), y + 27, {size: 12, color: C.soft, align: side ? side > 0 ? 'left' : 'right' : 'center'});
    }
    g.globalAlpha = 1;
    dot(g, P(p), y, 11, C.you, C.ink);
    text(g, `true rate: ${pct(p)}`, clamp(P(p), m + 62, w - m - 62), y - 30, {size: 14, bold: true, align: 'center', color: C.you, halo: C.bg});
    B = {P, y, m, W};
  }
  const next = random(seed), invent = () => Array.from({length: now.n}, () => next() < p);

  const which = choice({label: 'Our result', value: 'start', options: [['start', '2 of 14'], ['date', '1 of 10']], change: k => { now = TESTS[k]; clear(); }});
  const say = says(), exact = readout('', 'you'), fewer = readout(''), more = readout('');
  root.append(tells(say, exact, fewer, more), row(which, button('One invented test', () => run(1)), button('100 invented tests', () => run(100))),
    tries([['Right half the time', () => to(.5)], ['Right one time in 100', () => to(.01)], ['Right one time in seven', () => to(1 / 7)]]));

  function run(k) {
    if (k > 1 || made.length > 99) made = [];
    left = k; goal = 0;
    if (calm.matches || k === 1) { while (left) { one = invent(); made.push(one.filter(Boolean).length); left--; } s.redraw(); } else s.play();
  }
  function clear() { made = []; one = []; left = 0; show(); s.redraw(); }
  function set(q) { p = clamp(q, .002, .998); clear(); }
  function to(q) {                                             // slide there, so the eye can follow the bars
    const from = p, t0 = performance.now();
    const step = t => {
      const u = calm.matches ? 1 : clamp((t - t0) / 700, 0, 1);
      say.setAttribute('aria-live', u < 1 ? 'off' : 'polite');  // only the last words are read out
      set(mix(from, q, ease(u)));
      if (u < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }
  function show() {
    const {r, n, sure: [a, b]} = now, low = sum(0, r, n, p), high = sum(r, n, n, p);
    for (const [out, name, x] of [[exact, `Exactly ${r} right`, chance(r, n, p)], [fewer, `${r} or fewer`, low], [more, `${r} or more`, high]]) {
      out.firstChild.textContent = name;
      out.set(often(x), 'tests');
    }
    say.set(p < a ? `If the program were right only ${pct(p)} of the time, ${r} of ${n} would be a surprise: so many right ones hardly ever happen.`
      : p > b ? `If the program were right ${pct(p)} of the time, ${r} of ${n} would be a surprise: so few right ones hardly ever happen.`
        : `Our result, ${r} of ${n}, fits a true rate of ${pct(p)}. It fits every other rate on the pink band too, from ${pct(a)} to ${pct(b)}.`);
    s.say(`Bars for 0 to ${n} right recordings, if the true rate were ${pct(p)}. Our result was ${r}.`);
  }
  s.handle({at: () => B ? [B.P(p), B.y] : [0, 0], label: 'The true rate', hint: true, cursor: 'ew-resize', value: () => pct(p),
    move: x => set((x - B.m) / B.W), nudge: (dx, dy, big) => set(p + (dx - dy) * (big ? .1 : .01))});
  show();
}
