// How the best of all lines is found without trying them all: a table of best totals filled from left to right, then
// walked back along the arrows. Each column is a moment, each row a pitch, the numbers are made up and can be changed.
import {stage, C, calm, text, arrow, dot, lut} from '../lib/stage.js';
import {row, button, slider, tries, says, tells, h, live} from '../lib/ui.js';
import {random, ease} from '../lib/physics.js';

const ROWS = 6, INK = '#0a2850', BLUES = lut();
const START = [                                              // a falling line with a faint spot, a hum in the third row, three loud strays
  [7, 6, 2, 4, 1, 9, 0, 2, 3],
  [2, 3, 7, 2, 3, 1, 3, 3, 0],
  [4, 4, 4, 5, 5, 4, 4, 5, 4],
  [1, 0, 3, 1, 3, 7, 2, 1, 2],
  [3, 9, 1, 0, 2, 2, 9, 6, 1],
  [0, 2, 0, 8, 1, 3, 1, 2, 8],
];
const short = x => String(Math.round(x * 10) / 10);

export default function mount(root) {
  const N = root.clientWidth < 480 ? 7 : 9, rand = random(11);          // on a phone 7 moments, so the cells stay big enough for a finger
  let L, cost = 1.5, B, from, path, done = 1, grow = 1, walk = 0, running = false, hot = null;

  /** B[i][j]: the best total any line can have on its way to moment i, row j. from[i][j]: the row it came from. */
  function fill() {
    B = [[...L[0]]]; from = [L[0].map(() => 0)];
    for (let i = 1; i < N; i++) {
      B.push([]); from.push([]);
      for (let j = 0; j < ROWS; j++) {
        const into = k => B[i - 1][k] - cost * Math.abs(j - k);
        let best = j;                                         // equally good: rather stay on the row
        for (let k = 0; k < ROWS; k++) if (into(k) > into(best) + 1e-9) best = k;
        B[i].push(L[i][j] + into(best)); from[i].push(best);
      }
    }
    path = [B[N - 1].indexOf(Math.max(...B[N - 1]))];
    for (let i = N - 1; i > 0; i--) path.unshift(from[i][path[0]]);
  }

  const box = h('div'), cells = h('div', {class: 'cells', role: 'group', 'aria-label': 'The table. Arrow keys move between cells, Enter makes a cell brighter.'});
  root.append(box);
  const s = stage(box, {ratio: 1.32, narrow: .92, draw, label: 'A table of brightness numbers. Arrows show which cell before gives each cell its best total.'});
  box.append(cells);
  const all = [];
  for (let j = 0; j < ROWS; j++) for (let i = 0; i < N; i++) {
    const b = h('button', {type: 'button', tabindex: i || j ? -1 : 0, onclick: () => { L[i][j] = (L[i][j] + 1) % 10; hot = [i, j]; redo(); }});
    const point = () => { hot = [i, j]; say(); s.redraw(); }, leave = () => { hot = null; say(); s.redraw(); };
    b.addEventListener('pointerenter', e => { if (e.pointerType === 'mouse') point(); });
    b.addEventListener('pointerleave', e => { if (e.pointerType === 'mouse') leave(); });
    b.addEventListener('focus', () => { if (b.matches(':focus-visible')) point(); });
    b.addEventListener('blur', leave);
    b.addEventListener('keydown', e => {
      const to = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1]}[e.key];
      if (!to) return;
      e.preventDefault();
      const next = all[(j + to[1]) * N + i + to[0]];
      if (i + to[0] < 0 || i + to[0] >= N || !next) return;
      b.tabIndex = -1; next.tabIndex = 0; next.focus();
    });
    all.push(b);
    cells.append(b);
  }
  cells.style.gridTemplateColumns = `repeat(${N}, minmax(0, 1fr))`;

  function draw(g, w, hh, t, dt) {
    move(dt);
    const small = w < 560, P = {x: 14, y: 58, w: w - 28, h: hh - 70}, cw = P.w / N, ch = P.h / ROWS, bw = cw * (small ? .78 : .68), bh = ch * .74;
    const X = i => P.x + (i + .5) * cw, Y = j => P.y + (j + .5) * ch, on = (i, j) => walk > N - 1 - i && path[i] === j;
    const look = (i, j) => hot && hot[0] === i && hot[1] === j, source = (i, j) => hot && hot[0] === i + 1 && i + 1 < done && from[i + 1][hot[1]] === j;
    const ring = (i, j, gap, width) => {
      g.strokeStyle = C.ink; g.lineWidth = width;
      g.beginPath(); g.roundRect(X(i) - bw / 2 - gap, Y(j) - bh / 2 - gap, bw + 2 * gap, bh + 2 * gap, 6 + gap); g.stroke();
    };
    const top = small ? ['Rows: pitch. Columns: moments.', 'Small: brightness. Large: best total so far.']
      : ['Every row is a pitch, high at the top. Every column is a moment.', 'Small number: how bright the cell is. Large number: the best total so far.'];
    top.forEach((words, n) => text(g, words, P.x + (cw - bw) / 2, 24 + 20 * n, {color: C.soft}));
    for (let i = 1; i < done; i++) for (let j = 0; j < ROWS; j++) {       // where each best total came from
      const mine = on(i, j) && walk > N - i, big = mine || look(i, j);
      g.save();
      g.globalAlpha = (big ? 1 : walk ? .16 : hot ? .28 : .62) * (i === done - 1 ? ease(grow) : 1);
      arrow(g, X(i) - bw / 2 - 1, Y(j), X(i - 1) + bw / 2 + 2, Y(from[i][j]), {width: mine ? 3.5 : big ? 3 : 1.5, head: big ? 9 : 6});
      g.restore();
    }
    for (let i = 0; i < N; i++) for (let j = 0; j < ROWS; j++) {
      const v = L[i][j], known = i < done, fresh = i === done - 1 && done > 1 ? ease(grow) : 1, c = Math.round(34 + (v / 9) ** 1.25 * 221) * 4;
      const lit = !walk || on(i, j) || look(i, j) || source(i, j);
      g.save();
      g.globalAlpha = lit ? 1 : .36;
      g.fillStyle = `rgb(${BLUES[c]}, ${BLUES[c + 1]}, ${BLUES[c + 2]})`;
      g.beginPath(); g.roundRect(X(i) - bw / 2, Y(j) - bh / 2, bw, bh, 6); g.fill();
      if (look(i, j)) ring(i, j, 4, 2);
      const color = lit && v >= 5 ? INK : C.ink, dx = -bw / 2 + 7, dy = -bh / 2 + 14, u = known ? fresh : 0;
      text(g, String(v), X(i) + dx * u, Y(j) + (dy - 5) * u, {size: known ? 12 + 5 * (1 - u) : small ? 16 : 17, color, align: u > .5 ? 'left' : 'center', base: 'middle'});
      if (known) {
        g.globalAlpha *= fresh;
        text(g, short(B[i][j]), X(i) + bw / 2 - (small ? 3 : 5), Y(j) + bh * .17, {size: small ? 13 : 17, bold: true, color, align: 'right', base: 'middle'});
      }
      g.restore();
    }
    if (done === N && !walk) ring(N - 1, path[N - 1], 5, 3);
    if (walk >= N) for (let i = 0; i < N; i++) dot(g, X(i), Y(path[i]) + bh / 2 + 5, 2.5, C.ink);
  }

  function move(dt) {
    if (grow < 1) { grow = Math.min(1, grow + dt / .45); return; }
    if (walk && walk < N) { walk = Math.min(N, walk + dt * 9); if (walk >= N) { running = false; s.pause(); say(); } return; }
    if (running && !walk) { if (done < N) { done++; grow = 0; say(); } else { walk = .01; say(); } return; }
    if (s.playing) s.pause();
  }
  const next = button('Next moment', () => {
    running = false; hot = null;
    if (done < N) { done++; grow = calm.matches ? 1 : 0; }
    else if (!walk) walk = calm.matches ? N : .01;
    else { done = 1; walk = 0; grow = 1; }
    say();
    if (!calm.matches) s.play();
    s.redraw();
  }, {main: true});
  const run = button('Run it', () => {
    hot = null;
    if (done === N) { done = 1; walk = 0; }
    if (calm.matches) { done = N; walk = N; say(); s.redraw(); return; }
    running = true;
    s.play();
  });
  const finish = c => { cost = c; done = walk = N; grow = 1; running = false; hot = null; redo(); };
  const price = slider({label: 'What a change of one row costs', min: 0, max: 5, step: .5, value: cost, write: v => v ? short(v) : 'nothing', change: finish, kind: 'know'});
  const fresh = button('New numbers', () => { shuffle(); done = 1; walk = 0; grow = 1; running = false; hot = null; redo(); });
  const tale = says();
  root.append(tells(tale), row(next, run, fresh), row(price), tries([
    ['Let changes cost nothing', () => finish(price.value = 0)],
    ['Make them very dear', () => finish(price.value = 5)],
    ['Blot out one point of the line', () => { set(START); L[3][2] = 0; finish(price.value = 1.5); }],
  ]), h('figcaption', {}, 'The numbers are made up. Point at or tap a cell to see how its total came about. Each press makes it brighter by one.'));

  function set(rows) { L = Array.from({length: N}, (_, i) => rows.map(r => r[i])); }
  function shuffle() {                                        // noise, three strays, and a line that falls through it
    const rows = Array.from({length: ROWS}, () => Array.from({length: 9}, () => Math.floor(rand() * 4.6)));
    for (let i = 0; i < 3; i++) rows[Math.floor(rand() * ROWS)][1 + Math.floor(rand() * 7)] = 8 + Math.floor(rand() * 2);
    let j = rand() < .6 ? 0 : 1;
    const gap = 2 + Math.floor(rand() * 4);
    for (let i = 0; i < 9; i++) { rows[j][i] = i === gap ? 2 : 6 + Math.floor(rand() * 3); if (j < ROWS - 1 && rand() < (i > 1 && i < 7 ? .68 : .25)) j++; }
    set(rows);
  }
  function redo() { fill(); say(); s.redraw(); }

  /** One cell's sum, in words. */
  function why(i, j) {
    if (i >= done) return `This cell shines with ${L[i][j]}. Press it to make it brighter.`;
    if (!i) return `The first column has nothing before it, so its best total is its own brightness, ${L[0][j]}.`;
    const k = from[i][j], d = Math.abs(j - k), pay = d * cost;
    const way = d ? `${d === 1 ? 'one row' : `${d} rows`} ${k < j ? 'higher' : 'lower'}` : 'the same row';
    return `Moment ${i + 1}, row ${j + 1}: brightness ${L[i][j]}. The best way here comes from ${way}, with ${short(B[i - 1][k])}`
      + `${pay ? ` minus ${short(pay)} for the change` : ''}. Best total: ${short(B[i][j])}.`;
  }
  function say() {
    const total = Math.max(...B[N - 1]), passed = L.filter((c, i) => Math.max(...c) > c[path[i]]).length;
    next.textContent = done < N ? 'Next moment' : walk ? 'From the start' : 'Walk back';
    const end = !cost ? 'With nothing to pay it takes the brightest cell of every moment, wherever it is, and jumps about.'
      : path.every(j => j === path[0]) ? 'Changes are so dear that it never leaves its row, whatever shines beside it.'
      : passed ? `At ${passed} of the ${N} moments another cell is brighter, but the way there would cost more than it brings.`
      : 'It holds together from the first moment to the last.';
    tale.set(hot ? why(...hot)
      : walk ? `The best line of all has a total of ${short(total)}. ${end}`
      : done === N ? `The table is full. The highest total in the last column, ${short(total)}, belongs to the best line. Its arrows lead back to where it came from.`
      : done > 1 ? `Every cell of moment ${done} has asked the six cells before it which one gives it the best total. ${why(done - 1, B[done - 1].indexOf(Math.max(...B[done - 1])))}`
      : 'The numbers say how bright the picture is in each cell. Press “Next moment” to fill the table with best totals, from left to right.');
    all.forEach((b, n) => {
      const i = n % N, j = Math.floor(n / N), total = i < done ? `, best total ${short(B[i][j])}` : '', winner = walk >= N && path[i] === j ? ', on the best line' : '';
      b.setAttribute('aria-label', `Moment ${i + 1}, row ${j + 1}: brightness ${L[i][j]}${total}${winner}`);
    });
  }
  live(root, {lines: (ROWS ** N).toLocaleString('en-US'), sums: (N - 1) * ROWS * ROWS, across: N});
  set(START);
  redo();
}
