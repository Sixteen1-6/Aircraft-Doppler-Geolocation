// Where a plane was between two radio messages: on the straight line from one position to the next. The flight is invented.
import {stage, C, text, line, dot, plane, calm} from '../lib/stage.js';
import {row, button, slider, h} from '../lib/ui.js';
import {clamp, mix} from '../lib/physics.js';

const SPEED = 100, TURN = 3 * Math.PI / 180, END = 80, STEP = .1;       // m/s, a usual turn in radians a second, s, s
const heading = t => Math.PI / 2 - TURN * (clamp(t - 20, 0, 20) - clamp(t - 40, 0, 20));       // straight on, left, right, straight on
const path = [[0, 0]];
for (let t = STEP / 2; t < END; t += STEP) { const [x, y] = path.at(-1); path.push([x + SPEED * STEP * Math.sin(heading(t)), y + SPEED * STEP * Math.cos(heading(t))]); }
const truly = t => { const i = clamp(t / STEP, 0, path.length - 1.001), k = Math.floor(i); return [0, 1].map(j => mix(path[k][j], path[k + 1][j], i - k)); };
const [WIDE, HIGH] = path.at(-1);

export default async function mount(root) {
  let gap = 20, T = 33, L = null;
  const box = h('div');
  root.append(box);
  const s = stage(box, {ratio: 2.7, narrow: 1.6, auto: true, draw, label: 'The curved way of a plane, a few received positions on it, and straight lines between them.'});

  /** The gap that holds time t: its two times, the two positions, how far through it we are, and the place on the straight line. */
  function between(t) {
    const a = Math.min(Math.floor(t / gap) * gap, END - 1e-6), b = Math.min(a + gap, END), u = (t - a) / (b - a), P = truly(a), Q = truly(b);
    return {a, b, u, P, Q, at: [mix(P[0], Q[0], u), mix(P[1], Q[1], u)]};
  }

  function draw(g, w, hh, t, dt) {
    const small = w < 560, side = small ? 20 : 54, top = small ? 106 : 80, k = Math.min((w - 2 * side) / WIDE, (hh - top - 40) / HIGH);
    const x0 = (w - WIDE * k) / 2, y0 = top + (hh - top - 40 + HIGH * k) / 2, X = e => x0 + e * k, Y = n => y0 - n * k;
    L = {X, Y};
    if (!knob.held) T = (T + dt * 7) % END;
    const m = between(T), real = truly(T), off = Math.hypot(real[0] - m.at[0], real[1] - m.at[1]);
    const course = Math.atan2(m.Q[0] - m.P[0], m.Q[1] - m.P[1]), turned = Math.round(Math.abs(heading(T) - course) * 180 / Math.PI);

    line(g, path, {X, Y, color: C.know, width: small ? 7 : 11, alpha: .16});
    for (let a = 0; a < END - 1e-6; a += gap) line(g, [truly(a), truly(Math.min(a + gap, END))], {X, Y, width: 1.5, dash: [2, 6], alpha: .8});
    line(g, [m.P, m.Q], {X, Y, width: 2.5});
    for (let a = 0; a <= END + 1e-6; a += gap) dot(g, X(truly(a)[0]), Y(truly(a)[1]), small ? 4 : 5, C.know, C.bg);
    dot(g, X(END === m.b ? WIDE : m.Q[0]), Y(m.Q[1]), small ? 4 : 5, C.know, C.bg);
    const [px, py, qx, qy] = [X(m.P[0]), Y(m.P[1]), X(m.Q[0]), Y(m.Q[1])];
    const name = {color: C.ink, halo: C.bg, bold: true, size: small ? 12 : 14}, far = small ? 6 : 10;
    text(g, 'position 1', Math.min(px + far, w - (small ? 68 : 82)), py + 2 * far + 10, name);                 // the way climbs to the right, so below right and above left are free
    text(g, 'position 2', qx - far, qy - far - 6, {...name, align: 'right'});
    if (off * k > 3) line(g, [real, m.at], {X, Y, color: C.soft, width: 1.5});
    plane(g, X(real[0]), Y(real[1]), heading(T), {size: small ? 20 : 30, alpha: .35});
    plane(g, X(m.at[0]), Y(m.at[1]), course, {size: small ? 20 : 30});

    text(g, `${Math.round(m.u * 100)} % of the way from position 1 to position 2`, small ? 16 : 26, small ? 28 : 38, {size: small ? 13 : 18, bold: true});
    const wrong = off < .5 && !turned ? ['exactly right'] : [`${Math.round(off)} metres from where it truly was`, `its heading ${turned} degree${turned === 1 ? '' : 's'} off`];
    (small ? wrong : [wrong.join(', ')]).forEach((words, i) => text(g, words, small ? 16 : 26, (small ? 48 : 64) + 19 * i, {size: small ? 13 : 16, color: C.soft}));
  }

  const knob = s.handle({at: () => { const [e, n] = between(T).at; return L ? [L.X(e), L.Y(n)] : [0, 0]; }, label: 'Time', hint: true, value: () => { const [a, b] = between(T).at, [c, d] = truly(T); return `${T.toFixed(0)} seconds, ${Math.round(Math.hypot(a - c, b - d))} metres from where it truly was`; },
    move: (x, y) => {                                         // the moment whose place is nearest to the finger
      let best = Infinity;
      for (let t = 0; t < END; t += .2) { const [e, n] = between(t).at, d = (L.X(e) - x) ** 2 + (L.Y(n) - y) ** 2; if (d < best) { best = d; T = t; } }
    },
    nudge: (dx, dy, big) => { T = clamp(T + (dx - dy) * (big ? 5 : 1), 0, END - .01); }});
  const play = button(calm.matches ? 'Play' : 'Pause', () => { if (s.playing) s.pause(); else s.play(); play.textContent = s.playing ? 'Pause' : 'Play'; });
  const wait = slider({label: 'Time between two positions', min: 4, max: 40, step: 4, value: gap, kind: 'know', write: v => `${v} seconds`, change: v => { gap = v; s.redraw(); }});
  root.append(row(play, wait), h('figcaption', {}, 'An invented flight at 100 metres a second, with two usual turns. Wide and faint: the way it truly flew. '
    + 'Points: the positions that were received. Bright: the straight line used for the time in between.'));
}
