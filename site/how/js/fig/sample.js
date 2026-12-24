// What a small test can say about the true rate. At the bottom a world in which the rate is what you set. Tests are drawn from it again
// and again, and each drops a grain on the pile of its result. The lowest line remembers every rate you have tried: pink where our own
// result would be no surprise. All of the pink together is the exact 95 % interval of Clopper and Pearson, found by hand.
import {stage, C, calm, text, line, dot, pin} from '../lib/stage.js';
import {row, choice, button, tries, says, tells, h} from '../lib/ui.js';
import {random, clamp, mix, ease} from '../lib/physics.js';

const chance = (r, n, p) => {                                  // exactly r among n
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
const RARE = .025;                                             // a result this far off, or further, in fewer than 2.5 of 100 tests is a surprise
/** The rates at which r of n is no surprise: [lowest, highest]. */
export const interval = (r, n) => [r ? where(p => sum(r, n, n, p), RARE) : 0, r < n ? where(p => 1 - sum(0, r, n, p), 1 - RARE) : 1];

const TESTS = {                                                // r of n came out; the scale ends at end, and from is the first rate tried
  hours: {r: 3, n: 20, end: 1, from: .15, ticks: [0, .25, .5, .75, 1], hit: 'found', tries: [['Half of all hours', .5], ['5 of 100', .05]]},
  wrong: {r: 0, n: 57, end: .2, from: .02, ticks: [0, .05, .1, .15, .2], hit: 'wrong', tries: [['1 in 50', .02], ['1 in 10', .1]]},
};                                                             // 57: the 67 recordings are so many separate stretches of time
for (const t of Object.values(TESTS)) t.sure = interval(t.r, t.n);
const LAST = 20, HUNDRED = 100, CELLS = 600;                  // the last pile, tests in a run, pieces of the line that remembers
const slow = k => Math.max(.045, .95 * .8 ** k);              // seconds for test number k of a run: the first ones slowly
const pct = (p, d = p < .1 && Math.abs(p * 100 - Math.round(p * 100)) > .04 ? 1 : 0) => `${(p * 100).toFixed(d)}\u00a0%`;
/** 'shows WHAT about 60 times in 100' */
const shows = (what, x) => x < .005 ? `hardly ever shows ${what}` : `shows ${what} ${x < RARE ? `only ${(x * 100).toFixed(1)}` : `about ${Math.round(x * 100)}`} times in 100`;

export default function mount(root) {
  let now = TESTS.hours, p = now.from, piles = [], done = HUNDRED, clock = 0, test = null, seen = new Uint8Array(CELLS), glide = 0, rest = 0, L = null;
  const next = random(5), host = h('div');
  root.classList.add('hold');
  root.append(host);
  const s = stage(host, {ratio: 2.1, narrow: .74, draw, label: ''});

  // ---- the numbers
  const high = () => p > now.r / now.n + 1e-6, down = () => high() || !now.r;       // down: count our result and all below it
  const over = r => down() ? r <= now.r : r >= now.r;
  const tail = () => down() ? sum(0, now.r, now.n, p) : 1 - sum(0, now.r - 1, now.n, p);
  const fits = q => q >= now.sure[0] && q <= now.sure[1];
  const drawn = () => { const picks = Array.from({length: now.n}, next).sort((a, b) => a - b); return {picks, r: picks.filter(u => u < p).length}; };
  const land = () => {                                         // the test that was drawn drops its grain, and the next one begins
    const r = Math.min(LAST, test.r);
    piles[r] = (piles[r] || 0) + 1;
    if (++done < HUNDRED) test = drawn();
  };

  // ---- the picture, from the top down: piles, one test, the world, what was tried
  function draw(g, w, H, t, dt) {
    const small = w < 560, m = small ? 16 : 40, W = w - 2 * m, bw = W / (LAST + 1);
    const snug = small ? .94 : clamp(H / 460, .78, 1), world = H - 104 * snug;             // closer together in a low window
    L = {small, snug, w, m, W, bw, world, tried: H - 40 * snug, floor: world - 114 * snug, top: small ? 78 : 88,
      P: q => m + clamp(q / now.end, 0, 1) * W, X: r => m + bw * (r + .5)};
    if (done < HUNDRED && s.playing) {
      clock += dt;
      while (done < HUNDRED && clock >= slow(done)) { clock -= slow(done); land(); }
      if (done === HUNDRED) { clock = 0; s.pause(); }
    }
    const all = Array.from({length: LAST + 1}, (_, r) => chance(r, now.n, p));
    const unit = Math.min(13, (L.floor - L.top) / Math.max(Math.max(...all, .2) * 104, ...piles.filter(Boolean)));      // pixels for one test in a hundred
    drawPiles(g, all, unit);
    if (test) drawTest(g, unit);
    drawWorld(g);
    drawTried(g);
  }
  /** Bars for what to expect in a hundred tests, grains for those that came. */
  function drawPiles(g, all, unit) {
    const {small, snug, w, m, bw, floor, X} = L, out = !fits(p), bar = Math.min(34, bw * .8), wide = bw > 18;
    all.forEach((q, r) => {
      const x = X(r), y = q * 100 * unit, ours = r === now.r, style = {size: ours ? 15 : 12, bold: ours, color: ours ? C.ink : C.soft, align: 'center'};
      g.save();
      g.globalAlpha = over(r) ? out ? .55 : 1 : .4;
      g.fillStyle = over(r) ? C.you : C.youDim;
      g.beginPath(); g.roundRect(x - bar / 2, floor - y, bar, y, [Math.min(4, y), Math.min(4, y), 0, 0]); g.fill();
      g.restore();
      for (let k = 0; k < (piles[r] || 0); k++) dot(g, x, floor - (k + .5) * unit, Math.min(3.6, unit * .4), C.ink);
      const near = (wide ? [r] : [r - 1, r, r + 1]).map(i => piles[i] || 0);
      if (q >= .005 && (wide || ours)) text(g, String(Math.round(q * 100)), x, floor - Math.max(q * 100, ...near) * unit - 7, {...style, halo: C.bg});
      if (wide || ours || r % 5 === 0) text(g, String(r), x, floor + 17, style);
    });
    line(g, [[m, floor], [w - m, floor]], {color: C.line, width: 1});
    const x = tail() * 100, n = x < .05 ? '0' : x < 9.95 ? x.toFixed(1) : String(Math.round(x));
    text(g, now.r ? `${now.r} or ${high() ? 'fewer' : 'more'}` : 'none wrong', m, small ? 26 : 32, {size: small ? 13 : 15, color: C.soft});
    text(g, `${n} of 100 tests`, m, small ? 52 : 65, {size: small ? 24 : 32, head: true, color: out ? C.soft : C.you});
    text(g, `number ${now.hit} in a test`, w - m, floor + 40 * snug, {size: 12, color: C.soft, align: 'right'});
  }
  /** One test: where its hours lie in the world, and what came of each. Then its grain flies to the pile. */
  function drawTest(g, unit) {
    const {snug, m, W, floor, world, P, X} = L, v = done < HUNDRED ? clock / slow(done) : 1, fast = slow(done) < .2;
    const from = world - 9, to = floor + 60 * snug, step = W / now.n, size = Math.min(.72 * snug ** 1.2, step / 27);
    test.picks.forEach((u, i) => {
      const q = clamp(fast ? v * 3 : v * 2.6 - i / now.n * .7, 0, 1), x = P(u), z = m + step * (i + .5), hit = u < p, color = hit ? C.you : C.soft;
      if (!q) return;
      if (u <= now.end) line(g, [[x, from], [mix(x, z, q), mix(from, to + 9, q)]], {color, width: 1, alpha: .4});
      if (q < 1) return;
      if (step < 13) dot(g, z, to, hit ? 4 : 2, color);
      else if (hit) pin(g, z, to + 8, {size});
      else dot(g, z, to, 8 * size, null, C.soft);
      if (hit && !now.r && step >= 13) cross(g, z, to + 8 - 24 * size, 6 * size);
    });
    if (!fast && done < HUNDRED && v > .62) {
      const u = ease((v - .62) / .38), r = Math.min(LAST, test.r), a = m + step * test.r / 2;
      dot(g, mix(a, X(r), u), mix(to - 12, floor - ((piles[r] || 0) + .5) * unit, u) - Math.sin(Math.PI * u) * 20, 4, C.ink);
    }
    text(g, `test ${Math.min(HUNDRED, done + 1)}: ${test.r} of ${now.n} ${now.hit}`, m, floor + 40 * snug, {size: 12, color: C.soft});
  }
  function cross(g, x, y, r) {                                 // through the pin of a wrong place
    for (const a of [-1, 1]) line(g, [[x - r * a, y - r], [x + r * a, y + r]], {color: C.bg, width: r * .5});
  }
  function drawWorld(g) {
    const {small, snug, w, m, W, world, P} = L;
    g.fillStyle = C.lift; g.beginPath(); g.roundRect(m, world - 9, W, 18, 5); g.fill();
    g.fillStyle = C.you; g.beginPath(); g.roundRect(m, world - 9, P(p) - m, 18, [5, 0, 0, 5]); g.fill();
    if (test) for (const u of test.picks) if (u <= now.end) dot(g, P(u), world, 2.6, C.ink);
    dot(g, P(p), world, 12, C.you, C.ink);
    text(g, `true rate: ${pct(p)}`, clamp(P(p), m + 56, w - m - 56), world + 15 + 18 * snug, {size: small ? 13 : 14, bold: true, align: 'center', color: C.you});
  }
  function drawTried(g) {
    const {small, w, m, W, tried: y, P} = L, soft = {size: 12, color: C.soft}, ours = {size: small ? 13 : 15, bold: true, color: C.you, align: 'center'};
    line(g, [[m, y], [w - m, y]], {color: C.line, width: 2});
    for (let i = 0, a; i < CELLS; i = a) {
      a = i + 1;
      if (!seen[i]) continue;
      while (a < CELLS && seen[a] === seen[i]) a++;
      const good = seen[i] > 1, x0 = m + i / CELLS * W, x1 = m + a / CELLS * W, cap = good ? 3 : 0;
      line(g, [[x0 + cap, y], [x1 - cap, y]], {color: good ? C.you : C.soft, width: good ? 8 : 3});
      if (x1 - x0 > (good ? 40 : 90)) text(g, good ? 'fits' : 'doesn’t fit', (x0 + x1) / 2, y - 9, {size: 12, color: good ? C.you : C.soft, align: 'center', halo: C.bg});
    }
    const cell = q => Math.floor(q / now.end * CELLS), ends = now.sure.filter(q => q && seen[cell(q)] && seen[cell(q) + 1]);      // those that were crossed
    for (const q of now.ticks) {
      const x = P(q), align = q === 0 ? 'left' : q === now.end ? 'right' : 'center';
      if (ends.every(e => Math.abs(P(e) - x) > 44)) text(g, pct(q), x, y + 24, {...soft, align});
    }
    for (const q of ends) text(g, pct(q, 1), clamp(P(q), m + 18, w - m - 18), y + 24, ours);
  }

  // ---- what can be done with it
  const mark = (a, b) => {                                     // remembers the rates between a and b: 1 tried, 2 tried and it fits
    const [i, j] = [Math.min(a, b), Math.max(a, b)].map(q => clamp(Math.floor(q / now.end * CELLS), 0, CELLS - 1));
    for (let k = i; k <= j; k++) seen[k] = fits((k + .5) / CELLS * now.end) ? 2 : 1;
  };
  function run() {
    piles = []; done = 0; clock = 0; test = drawn();
    if (!calm.matches) return s.play();
    while (done < HUNDRED) land();
    s.redraw();
  }
  function fresh() {                                           // another world: the old tests don't count any more
    piles = []; test = null; done = HUNDRED; clock = 0;
    s.pause(); show(); s.redraw();
    clearTimeout(rest);
    rest = setTimeout(run, 700);
  }
  function set(q) { q = clamp(q, .001 * now.end, .999 * now.end); mark(p, q); p = q; fresh(); }
  function to(q, time = 900, then = () => {}) {                // slides there, so that the eye can follow the bars
    const from = p, t0 = performance.now(), me = ++glide;
    const step = t => {
      if (me !== glide) return;
      const u = calm.matches ? 1 : clamp((t - t0) / time, 0, 1);
      say.setAttribute('aria-live', u < 1 ? 'off' : 'polite');                                  // only the last words are read out
      set(mix(from, q, time > 2000 ? u : ease(u)));
      if (u < 1) requestAnimationFrame(step); else then();
    };
    requestAnimationFrame(step);
  }
  function sweep() { to(.001 * now.end, 500, () => to(.999 * now.end, 5000, () => to(now.from, 900))); }
  function other(k) {
    glide++; now = TESTS[k]; seen = new Uint8Array(CELLS); p = now.from; mark(p, p); fresh();
    ideas.forEach(([t, el]) => { el.hidden = t !== now; });
  }
  const byHand = q => { glide++; say.setAttribute('aria-live', 'polite'); set(q); };

  const say = says(), RESULTS = [['hours', '3 of 20 found'], ['wrong', 'None wrong']];
  const ideas = Object.values(TESTS).map(t => [t, tries([...t.tries.map(([words, q]) => [words, () => to(q)]), ['Every rate', sweep]])]);
  ideas[1][1].hidden = true;
  root.append(tells(say),
    row(choice({label: 'Our result', value: 'hours', options: RESULTS, change: other}), button('Draw 100 tests', run)),
    ...ideas.map(i => i[1]),
    h('figcaption', {}, 'Bars: what to expect in 100 tests. White grains: the tests that were drawn. The lowest line keeps every rate you have tried.'));

  function show() {
    const {r, n, sure: [a, b]} = now, share = `${p < .1 ? +(p * 100).toFixed(1) : Math.round(p * 100)} of 100`;
    const world = r ? `it finds ${share} ordinary hours in the long run` : `it names a wrong place for ${share} recordings`;
    const comes = r ? `a test of ${n} ${shows(`${r} or ${high() ? 'fewer' : 'more'}`, tail())}` : `a test like ours ${shows('none wrong', tail())}`;
    const end = fits(p) ? 'So our result is no surprise, and this could be the true rate.' : 'Our result would be a freak, so this rate is out.';
    say.set(`Suppose ${world}. Then ${comes}. ${end}`);
    const bars = `Bars for 0 to ${LAST} ${now.hit} in a test of ${n}, if the true rate were ${pct(p)}`;
    s.say(`${bars}. Our result was ${r}. It fits every rate from ${pct(a, r ? 1 : 0)} to ${pct(b, 1)}.`);
  }
  s.handle({
    at: () => L ? [L.P(p), L.world] : [0, 0], label: 'The true rate', hint: true, cursor: 'ew-resize', value: () => pct(p),
    move: x => byHand((x - L.m) / L.W * now.end), nudge: (dx, dy, big) => byHand(p + (dx - dy) * (big ? .1 : .01) * now.end),
  });
  mark(p, p);
  show();
  new IntersectionObserver((all, me) => { if (all.some(e => e.isIntersecting)) { me.disconnect(); run(); } }, {threshold: .4}).observe(host);
}
