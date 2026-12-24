// Where a plane was between two radio messages: on the straight line from one position to the next, or on the smooth curve that
// the program lays through both (flyby/flights.py, _sample), with the speed and the direction that the plane sent. The flight is invented.
import {stage, C, text, line, dot, arrow, plane} from '../lib/stage.js';
import {row, slider, pausing, h} from '../lib/ui.js';
import {clamp, mix} from '../lib/physics.js';

const SPEED = 100, TURN = 3 * Math.PI / 180, END = 80, STEP = .1;       // m/s, a usual turn in radians a second, s, s
const heading = t => Math.PI / 2 - TURN * (clamp(t - 20, 0, 20) - clamp(t - 40, 0, 20));       // straight on, left, right, straight on
const path = [[0, 0]];
for (let t = STEP / 2; t < END; t += STEP) { const [x, y] = path.at(-1); path.push([x + SPEED * STEP * Math.sin(heading(t)), y + SPEED * STEP * Math.cos(heading(t))]); }
const truly = t => { const i = clamp(t / STEP, 0, path.length - 1.001), k = Math.floor(i); return [0, 1].map(j => mix(path[k][j], path[k + 1][j], i - k)); };
const speed = t => [SPEED * Math.sin(heading(t)), SPEED * Math.cos(heading(t))];
const [WIDE, HIGH] = path.at(-1), far = ([a, b], [c, d]) => Math.hypot(a - c, b - d);

export default async function mount(root) {
  let gap = 20, T = 33, L = null;
  const box = h('div');
  root.append(box);
  const s = stage(box, {ratio: 2.7, narrow: 1.35, auto: true, draw,
    label: 'The curved way of a plane, a few received positions on it, and two ways to fill the gaps: straight lines and a smooth curve.'});

  /** The gap that holds time t: its two times, the two positions with their speeds, how far through it we are, and the place on
   *  the straight line and on the smooth curve. */
  function between(t) {
    const a = Math.min(Math.floor(t / gap) * gap, END - 1e-6), b = Math.min(a + gap, END), u = (t - a) / (b - a), P = truly(a), Q = truly(b);
    return {a, b, u, P, Q, straight: [0, 1].map(j => mix(P[j], Q[j], u)), smooth: smooth(a, b, u)};
  }
  /** The curve with the right place and the right speed at both ends, a fraction u of the way from time a to time b. */
  function smooth(a, b, u) {
    const [P, Q, V, W] = [truly(a), truly(b), speed(a), speed(b)], w = u * u * (3 - 2 * u);
    return [0, 1].map(j => mix(P[j], Q[j], w) + (b - a) * (u * (1 - u) ** 2 * V[j] - u * u * (1 - u) * W[j]));
  }
  const bent = (a, b) => Array.from({length: 41}, (_, i) => smooth(a, b, i / 40));

  function draw(g, w, hh, t, dt) {
    const small = w < 560, side = small ? 28 : 60, top = small ? 112 : 104, k = Math.min((w - 2 * side) / WIDE, (hh - top - 40) / HIGH);
    const x0 = (w - WIDE * k) / 2, y0 = top + (hh - top - 40 + HIGH * k) / 2, X = e => x0 + e * k, Y = n => y0 - n * k;
    L = {X, Y};
    if (!knob.held) T = (T + dt * 7) % END;
    const m = between(T), real = truly(T), course = Math.atan2(m.Q[0] - m.P[0], m.Q[1] - m.P[1]);
    line(g, path, {X, Y, color: C.know, width: small ? 7 : 11, alpha: .16});
    for (let a = 0; a < END - 1e-6; a += gap) {
      const b = Math.min(a + gap, END), here = a === m.a;
      line(g, [truly(a), truly(b)], {X, Y, color: C.soft, width: here ? 2 : 1.5, dash: [2, 6], alpha: here ? 1 : .6});
      line(g, bent(a, b), {X, Y, width: here ? 2.5 : 1.5, alpha: here ? 1 : .55});
    }
    for (let a = 0; ; a = Math.min(a + gap, END)) {                                                      // a position, and the speed it came with
      const [e, n] = truly(a), [ve, vn] = speed(a), long = small ? 22 : 46;
      arrow(g, X(e), Y(n), X(e) + ve / SPEED * long, Y(n) - vn / SPEED * long, {width: 1.5, head: 6});
      dot(g, X(e), Y(n), small ? 4 : 5, C.know, C.bg);
      if (a === END) break;
    }
    const name = {color: C.ink, halo: C.bg, bold: true, size: small ? 12 : 14}, off = small ? 6 : 10;
    // the way climbs to the right, so below right and above left are free
    text(g, 'position 1', Math.min(X(m.P[0]) + off, w - (small ? 68 : 82)), Y(m.P[1]) + 2 * off + 10, name);
    text(g, 'position 2', X(m.Q[0]) - off, Y(m.Q[1]) - off - 6, {...name, align: 'right'});
    line(g, [real, m.straight], {X, Y, color: C.soft, width: 1.5});
    if (far(real, m.smooth) * k > 3) plane(g, X(real[0]), Y(real[1]), heading(T), {size: small ? 20 : 28, alpha: .35});
    plane(g, X(m.straight[0]), Y(m.straight[1]), course, {size: small ? 18 : 26, color: C.soft, alpha: .75});
    plane(g, X(m.smooth[0]), Y(m.smooth[1]), way(m), {size: small ? 20 : 30});

    text(g, `${Math.round(m.u * 100)} % of the way from position 1 to position 2`, small ? 16 : 26, small ? 28 : 38, {size: small ? 13 : 18, bold: true});
    [['Smooth curve', m.smooth, way(m), C.ink], ['Straight line', m.straight, course, C.soft]].forEach(([which, at, points, color], i) => {
      text(g, `${which}: ${wrong(far(at, real), points - heading(T))}`, small ? 16 : 26, (small ? 49 : 64) + (small ? 19 : 22) * i, {size: small ? 13 : 16, color});
    });
  }
  /** Where the smooth curve heads: the speed goes over evenly from the one that was sent to the next. */
  const way = m => { const [V, W] = [speed(m.a), speed(m.b)]; return Math.atan2(mix(V[0], W[0], m.u), mix(V[1], W[1], m.u)); };
  const wrong = (metres, turned) => {
    const n = Math.round(Math.abs(turned) * 180 / Math.PI);
    return metres < .5 && !n ? 'exactly right' : `${Math.round(metres)} m off${n ? `, ${n}° wrong` : ''}`;
  };

  const knob = s.handle({at: () => { const [e, n] = between(T).smooth; return L ? [L.X(e), L.Y(n)] : [0, 0]; }, label: 'Time', hint: true,
    value: () => {
      const m = between(T), real = truly(T);
      return `${T.toFixed(0)} seconds, smooth curve ${Math.round(far(m.smooth, real))} metres off, straight line ${Math.round(far(m.straight, real))}`;
    },
    move: (x, y) => {                                         // the moment whose place is nearest to the finger
      let best = Infinity;
      for (let t = 0; t < END; t += .2) { const [e, n] = between(t).smooth, d = (L.X(e) - x) ** 2 + (L.Y(n) - y) ** 2; if (d < best) { best = d; T = t; } }
    },
    nudge: (dx, dy, big) => { T = clamp(T + (dx - dy) * (big ? 5 : 1), 0, END - .01); }});
  const wait = slider({label: 'Time between two positions', min: 4, max: 40, step: 4, value: gap, kind: 'know', write: v => `${v} seconds`, change: v => { gap = v; s.redraw(); }});
  root.append(row(pausing(s), wait), h('figcaption', {}, 'An invented flight at 100 metres a second, with two usual turns. Wide and faint: the way it truly flew. '
    + 'Points with an arrow: the positions that were received, each with its speed. Dashed: straight lines between them. Bright: the smooth curve that the program uses.'));
}
