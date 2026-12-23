// The crossing as two equations. Each plane gives one straight line of places at a right angle to its path. Turn plane 2:
// the more its path runs like the other one, the farther away the two lines cross. The numbers in the text follow.
import {stage, C, text, line, arrow, dot, plane, ticks} from '../lib/stage.js';
import {row, button, readout, live, h} from '../lib/ui.js';
import {json} from '../lib/data.js';
import {lockAt, meet, square} from './side.js';
import {shared} from './lock.js';

const ARM = 84;                                               // length of the arrows, px
const num = (x, n = 2) => (Math.abs(x) < .5 * 10 ** -n ? 0 : x).toFixed(n).replace('-', '−');
const sign = (x, first) => x < 0 ? '−' : first ? '' : '+';

export default async function mount(root) {
  const {planes} = await json('planes.json');
  let m = shared.now || lockAt(planes[0].track, planes[1].track, 1), b = m.b, now = m;      // b: plane 2, as it is turned here
  const box = h('div');
  root.append(box);
  const label = 'Two planes with their directions, and through each a straight line at a right angle. The two lines cross at one place.';
  const s = stage(box, {ratio: 1.25, narrow: 1.12, draw, label});
  let X = x => x, Y = y => y;

  function draw(g, w, h) {
    // the picture holds both planes and the real crossing, up to a point; it stays where it is while plane 2 is turned
    const real = Math.hypot(m.x, m.y) < 25000 ? [[m.x, m.y]] : [], all = [m.a.p, m.b.p, ...real], xs = all.map(q => q[0]), ys = all.map(q => q[1]);
    const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
    const k = Math.min(w / Math.max(15000, 1.35 * (x1 - x0)), h / Math.max(12000, 1.45 * (y1 - y0))), left = (x0 + x1) / 2 - w / 2 / k, low = (y0 + y1) / 2 - (h / 2 - 12) / k;
    X = x => (x - left) * k; Y = y => h - (y - low) * k;
    for (const e of ticks(left / 1000, (left + w / k) / 1000, 7)) {
      line(g, [[X(e * 1000), 0], [X(e * 1000), h]], {color: C.faint, width: 1});
      if (X(e * 1000) > 40 && X(e * 1000) < w - 74) text(g, num(e, 0), X(e * 1000), h - 10, {size: 12, color: C.soft, align: 'center', halo: C.bg});
    }
    for (const n of ticks(low / 1000, (low + h / k) / 1000, 6)) {
      line(g, [[0, Y(n * 1000)], [w, Y(n * 1000)]], {color: C.faint, width: 1});
      if (Y(n * 1000) > 74 && Y(n * 1000) < h - 26) text(g, num(n, 0), 10, Y(n * 1000), {size: 12, color: C.soft, base: 'middle', halo: C.bg});
    }
    text(g, 'km east', w - 10, h - 10, {size: 12, color: C.soft, align: 'right', halo: C.bg});
    text(g, 'km north', 10, 62, {size: 12, color: C.soft, halo: C.bg});

    const cross = Math.abs(now.det) > .004, x = X(now.x), y = Y(now.y), inside = cross && x > 6 && x < w - 6 && y > 6 && y < h - 6;
    if (inside) for (const to of [[x, h - 24], [32, y]]) line(g, [[x, y], to], {color: C.you, width: 1.2, dash: [2, 5], alpha: .8});
    [m.a, b].forEach((q, i) => {
      const [px, py] = q.p, [e, n] = q.u, tip = [X(px) + e * ARM, Y(py) - n * ARM];
      line(g, [-1, 1].map(d => [X(px - d * n * 90000), Y(py + d * e * 90000)]), {color: C.you, width: 2.5});
      const side = (now.x - px) * -n + (now.y - py) * e < 0 ? -1 : 1;
      square(g, {X, Y}, q, px - side * n * 1000, py + side * e * 1000, {color: C.you, size: 12});
      arrow(g, X(px), Y(py), ...tip, {width: 2.5, head: 10});
      plane(g, X(px), Y(py), Math.atan2(e, n), {size: 32});
      text(g, `u${'₁₂'[i]}`, tip[0] + e * (i ? 30 : 17), tip[1] - n * (i ? 30 : 17), {size: 15, bold: true, align: 'center', base: 'middle', halo: C.bg});
      text(g, m.names?.[i] || `Plane ${i + 1}`, X(px) - e * 30 + (e < 0 ? 4 : -4), Y(py) + n * 30, {size: 13, align: e < 0 ? 'left' : 'right', base: 'middle', halo: C.bg});
    });
    if (inside) {
      const [e, n] = m.a.u, [e2, n2] = b.u, d = Math.sign(e * e2 + n * n2) || 1, r = Math.hypot(e + d * e2, n + d * n2), way = (x > w - 140 ? -1 : 1) * Math.sign(e + d * e2 || 1);
      const ox = way * (e + d * e2) / r, oy = -way * (n + d * n2) / r;                             // into the wide corner between the two lines
      dot(g, x, y, 7, C.you, C.bg);
      const words = `x = (${num(now.x / 1000, 1)}, ${num(now.y / 1000, 1)})`;
      text(g, words, x + ox * 18, y + oy * 18, {bold: true, color: C.you, align: ox > 0 ? 'left' : 'right', base: 'middle', halo: C.bg});
    }
    g.save(); g.globalAlpha = .82; g.fillStyle = C.bg; g.fillRect(0, 0, w, 44); g.restore();
    const away = Math.hypot(now.x - (x0 + x1) / 2, now.y - (y0 + y1) / 2) / 1000;
    text(g, cross ? inside ? `They cross at ${angle().toFixed(0)}°` : `They cross ${away.toFixed(0)} km from here` : 'They never cross', 12, 30, {size: 21, head: true});
  }
  const angle = () => Math.asin(Math.min(1, Math.abs(now.det))) * 180 / Math.PI;

  const off = readout('If plane 2 is taken one second too late, the crossing moves by', 'you');
  const parallel = () => turn(m.a.u.map(c => c * Math.sign(m.a.u[0] * m.b.u[0] + m.a.u[1] * m.b.u[1])));       // the same way, or the opposite one
  root.append(h('div', {class: 'readouts'}, off), row(button('Make the paths parallel', parallel), button('Back to the real paths', () => turn(m.b.u))));

  function turn(u) {
    b = {...m.b, u};
    now = meet(m.a, b);
    show();
    s.redraw();
  }
  function show() {
    const [a1, b1] = m.a.u, [a2, b2] = b.u, D = now.det, p = now.p / 1000, q = now.q / 1000, cross = Math.abs(D) > .004, wide = b.v / Math.abs(D);
    const by = wide < 995 ? `${Math.round(wide / 10) * 10} m` : `${(wide / 1000).toFixed(wide < 9950 ? 1 : 0)} km`;
    off.set(cross ? by : 'no crossing left', `${b.v.toFixed(0)} m of flight, divided by ${num(Math.abs(D))}`);
    live(root, {
      a1s: sign(a1, true), a1: num(Math.abs(a1)), b1s: sign(b1), b1: num(Math.abs(b1)), p1: num(p),
      a2s: sign(a2, true), a2: num(Math.abs(a2)), b2s: sign(b2), b2: num(Math.abs(b2)), p2: num(q),
      u1n: num(b1), u2n: num(b2), u1e: num(a1), u2e: num(a2), D: num(D), Dx: num(p * b2 - q * b1), Dy: num(a1 * q - a2 * p),
      east: cross ? num((p * b2 - q * b1) / D, 1) : '?', north: cross ? num((a1 * q - a2 * p) / D, 1) : '?', theta: `${angle().toFixed(0)}°`, sin: num(Math.abs(D)),
    });
  }
  s.handle({
    at: () => [X(b.p[0]) + b.u[0] * ARM, Y(b.p[1]) - b.u[1] * ARM], label: 'Direction of plane 2', hint: true, size: 44,
    value: () => `The paths cross at ${angle().toFixed(0)} degrees`,
    move: (x, y) => { const e = x - X(b.p[0]), n = Y(b.p[1]) - y, r = Math.hypot(e, n); if (r > 8) turn([e / r, n / r]); },
    nudge: (dx, dy, big) => { const a = (dx || -dy) * (big ? 10 : 1) * Math.PI / 180, [e, n] = b.u; turn([e * Math.cos(a) + n * Math.sin(a), n * Math.cos(a) - e * Math.sin(a)]); },
  });
  shared.tell.add(q => { m = q; turn(q.b.u); });
  show();
}
