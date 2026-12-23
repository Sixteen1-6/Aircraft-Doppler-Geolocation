// Why coincidences are so many: invented planes at random places, and how many pairs of them match by luck.
import {stage, C, text, line, dot, axes} from '../lib/stage.js';
import {row, button, slider, live, pull, h} from '../lib/ui.js';
import {clamp, random} from '../lib/physics.js';

const MOST = 200, TOP = 250;                                  // planes at most, and matches at the top of the chart
const pairs = n => n * (n - 1) / 2, thousands = n => n.toLocaleString('en-US');
/** The chance that two random points of a square with side 1 are closer than r. */
const chance = r => Math.PI * r ** 2 - 8 / 3 * r ** 3 + r ** 4 / 2;
const same = n => { let none = 1; for (let i = 1; i < n; i++) none *= 1 - i / 365; return 1 - none; };       // a shared birthday among n

export default async function mount(root) {
  let n = 60, r = .05, seed = 1, points = [], found = [], earlier = [], L = null;
  const box = h('div');
  root.append(box);
  const s = stage(box, {ratio: 2.1, narrow: .66, draw,
    label: 'Left, invented planes at random places, with a line between every two that match. Right, how many matches there are for every number of planes.'});

  const near = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]) < r;
  /** How many matches the first 0, 1, 2 … planes make. */
  const stairs = () => {
    const up = [0];
    points.forEach((a, i) => up.push(up[i] + points.slice(0, i).filter(b => near(a, b)).length));
    return up;
  };
  function shuffle() {
    const dice = random(seed++);
    if (points.length) earlier = [found, ...earlier].slice(0, 14);
    points = Array.from({length: MOST}, () => [dice(), dice()]);
    found = stairs();
  }

  function draw(g, w, hh) {
    const small = w < 560, side = small ? w - 32 : hh - 52, a = {x: small ? 16 : 26, y: small ? 16 : 26, s: side};
    const plot = small ? {x: 44, y: a.y + side + 62, w: w - 62, h: hh - side - 122} : {x: a.x + side + 84, y: 78, w: w - side - 148, h: hh - 142};
    const X = u => a.x + u * side, Y = v => a.y + v * side, now = points.slice(0, n), size = small ? 2.4 : 3.4, lit = new Set();
    g.fillStyle = '#123463'; g.fillRect(a.x, a.y, side, side);
    g.save();
    g.beginPath(); g.rect(a.x, a.y, side, side); g.clip();
    now.forEach((a, i) => {
      for (let j = 0; j < i; j++) if (near(a, now[j])) { lit.add(i).add(j); line(g, [a, now[j]], {X, Y, color: C.you, width: 2.5}); }
    });
    now.forEach(([x, y], i) => dot(g, X(x), Y(y), r * side / 2, lit.has(i) ? '#ff6aa92e' : '#ffffff14'));       // two discs touch when their planes match
    now.forEach(([x, y], i) => dot(g, X(x), Y(y), size, lit.has(i) ? C.you : C.know));
    g.restore();

    const B = axes(g, {...plot, tr: [0, MOST], fr: [0, TOP], xs: [0, 50, 100, 150, 200], ys: small ? [0, 100, 200] : [0, 50, 100, 150, 200, 250], xName: small ? '' : 'planes'});
    text(g, small ? 'Matches by luck, by number of planes' : 'Matches by luck', plot.x, plot.y - 16, {size: 13, color: C.soft});
    for (const old of earlier) line(g, old.map((m, i) => [i, m]), {X: B.X, Y: B.Y, color: C.you, width: 1, alpha: .28});
    line(g, found.map((m, i) => [i, m]), {X: B.X, Y: B.Y, color: C.you, width: 2.5});
    line(g, found.map((m, i) => [i, pairs(i) * chance(r)]), {X: B.X, Y: B.Y, width: 2, dash: [1, 6]});
    line(g, [[B.X(n), plot.y + plot.h], [B.X(n), B.Y(found[n])]], {color: C.line, width: 1.5});
    dot(g, B.X(n), B.Y(found[n]), 8, C.you, C.bg);
    L = {plot, B};
  }

  const set = v => { n = clamp(Math.round(v), 2, MOST); many.value = n; tell(); s.redraw(); };
  s.handle({at: () => L ? [L.B.X(n), L.B.Y(found[n])] : [0, 0], label: 'Number of planes', hint: true, value: () => `${n} planes`,
    move: x => set(L.B.T(x)), nudge: (dx, dy, big) => set(n + (dx - dy) * (big ? 20 : 2))});
  const many = slider({label: 'Number of planes', min: 2, max: MOST, step: 1, value: n, kind: 'know', change: set});
  const wide = slider({label: 'A match is closer than', min: 1, max: 6, step: .5, value: r * 100, write: v => `${v} % of the side`,
    change: v => { r = v / 100; earlier = []; found = stairs(); tell(); s.redraw(); }});
  const say = h('p', {class: 'small', 'aria-live': 'polite', style: 'margin-top:14px'});
  const tell = () => {
    const luck = pairs(n) * chance(r);
    say.textContent = `${n} planes make ${thousands(pairs(n))} pairs. One pair in ${thousands(Math.round(1 / chance(r)))} matches by luck, `
      + `so expect ${luck < 10 ? luck.toFixed(1) : Math.round(luck)} matches. In the picture there are ${found[n]}.`;
  };
  shuffle(); tell();
  root.append(row(many, wide, button('New random planes', () => { shuffle(); tell(); s.redraw(); }, {main: true})), say,
    h('figcaption', {}, 'Invented planes. Two of them match when their discs touch. Dotted: what the formula expects. '
      + 'Pink: what this set of random planes gives, and faint, the sets before it.'));

  const pupils = root.closest('.chap')?.querySelector('[data-pull="pupils"]');
  if (pupils) {
    const class_ = v => live(root, {classpairs: thousands(pairs(v)), classchance: `${Math.min(99.9, same(v) * 100).toFixed(v > 40 ? 1 : 0)} %`});
    pull(pupils, {min: 2, max: 60, value: 23, label: 'Pupils in the class', change: class_});
    class_(23);
  }
}
