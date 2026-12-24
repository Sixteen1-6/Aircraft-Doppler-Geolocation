// The crossing as two equations. Each plane gives one straight line of places at a right angle to its path. Turn plane 2:
// the more its path runs like the other one, the farther away the two lines cross. The numbers in the text follow.
import {stage, C, FONT, text, line, arrow, dot, plane, ticks} from '../lib/stage.js';
import {row, button, readout, live, h} from '../lib/ui.js';
import {json} from '../lib/data.js';
import {lockAt, meet, square, touch, corner} from './side.js';
import {shared} from './lock.js';

const TITLE = 44, FOOT = 24, SIDE = 34;                       // room for the title, and for the numbers below and on the left, px
const num = (x, n = 2) => (Math.abs(x) < .5 * 10 ** -n ? 0 : x).toFixed(n).replace('-', '−');
const sign = (x, first) => x < 0 ? '−' : first ? '' : '+';
/** How far two boxes [left, top, right, bottom] are apart; 0 if they touch. */
const apart = (a, b) => Math.hypot(Math.max(0, a[0] - b[2], b[0] - a[2]), Math.max(0, a[1] - b[3], b[1] - a[3]));

export default async function mount(root) {
  const {planes} = await json('planes.json');
  let m = shared.now || lockAt(planes[0].track, planes[1].track, 1), b = m.b, now = m;      // b: plane 2, as it is turned here
  const box = h('div');
  root.append(box);
  const label = 'Two planes with their directions, and through each a straight line at a right angle. The two lines cross at one place.';
  const s = stage(box, {ratio: 1.25, narrow: 1.12, draw, label});
  let X = x => x, Y = y => y, arm = 84;                        // arm: length of the arrows, px
  const spot = {};                                             // where each label stood last: it moves only if it has to

  function draw(g, w, h) {
    const mid = scales(w, h), cross = Math.abs(now.det) > .004, x = X(now.x), y = Y(now.y), inside = cross && x > 6 && x < w - 6 && y > TITLE && y < h - 6;
    const both = [m.a, b].map((q, i) => ({q, i, x: X(q.p[0]), y: Y(q.p[1]), e: q.u[0], n: -q.u[1]}));            // in pixels, so n points down
    const ink = [], dots = [], words = [];                     // what words should keep clear of, as boxes: points along the lines and the dotted lines, other words
    const trace = (list, x0, y0, x1, y1) => {
      const steps = Math.ceil(Math.hypot(x1 - x0, y1 - y0) / 6) || 1;
      for (let i = 0; i <= steps; i++) { const p = x0 + (x1 - x0) * i / steps, q = y0 + (y1 - y0) * i / steps; if (p > -9 && p < w + 9 && q > -9 && q < h + 9) list.push([p, q, p, q]); }
    };
    for (const {x, y, e, n} of both) { trace(ink, x - n * 2000, y + e * 2000, x + n * 2000, y - e * 2000); trace(ink, x - e * 16, y - n * 16, x + e * arm, y + n * arm); }
    if (inside) { trace(dots, x, y, x, h - FOOT); trace(dots, SIDE, y, x, y); }
    for (const [axis, at] of grid(w, h)) line(g, axis ? [[0, at], [w, at]] : [[at, 0], [at, h]], {color: C.faint, width: 1});

    if (inside) for (const to of [[x, h - FOOT], [SIDE, y]]) line(g, [[x, y], to], {color: C.you, width: 1.2, dash: [2, 5], alpha: .8});
    for (const {q, x, y, e, n} of both) {
      line(g, [[x - n * 2000, y + e * 2000], [x + n * 2000, y - e * 2000]], {color: C.you, width: 2.5});
      const side = (now.x - q.p[0]) * -q.u[1] + (now.y - q.p[1]) * q.u[0] < 0 ? -1 : 1;
      square(g, {X, Y}, q, q.p[0] - side * q.u[1] * 1000, q.p[1] + side * q.u[0] * 1000, {color: C.you, size: 12});
      arrow(g, x, y, x + e * arm, y + n * arm, {width: 2.5, head: 10});
      plane(g, x, y, Math.atan2(...q.u), {size: 32});
    }
    const put = labels(g, w, h, ink, dots, words);
    if (inside) {
      dot(g, x, y, 7, C.you, C.bg);
      const beside = [[16, -16], [20, 0], [16, 16], [-16, -16], [-20, 0], [-16, 16], [30, 16], [30, -16], [-30, 16], [-30, -16]];
      put('x', `x = (${num(now.x / 1000, 1)}, ${num(now.y / 1000, 1)})`, () => beside.map(([a, b]) => [x + a, y + b, Math.sign(a)]), {size: 13, bold: true, color: C.you});
    }
    for (const {i, x, y, e, n} of both) {
      const far = i ? 28 : 18, beside = [[far, 0], [24, 24], [24, -24], [0, 24], [0, -24]];         // beyond the point of the arrow, or beside it
      put(`u${i}`, `u${'₁₂'[i]}`, () => beside.map(([a, b]) => [x + e * (arm + a) - n * b, y + n * (arm + a) + e * b, 0]), {size: 15, bold: true, color: C.ink});
    }
    for (const {i, x, y, e, n} of both) {
      const corners = [9, 18].flatMap(gap => [[-1, 1], [-1, -1], [1, 1], [1, -1]].map(side => [...side, gap]));
      const beside = long => corners.map(([a, b, gap]) => corner([e, n], a, b, long, 13, gap)).map(([a, b]) => [x + a, y + b, 0]);
      put(`name${i}`, m.names?.[i] || `Plane ${i + 1}`, beside, {size: 13, color: C.ink});
    }
    numbers(g, w, h, (x, y, long) => ![...ink, ...dots, ...words].some(q => touch(q, [x - 5, y - 10, x + long + 10, y + 10])));
    g.save(); g.globalAlpha = .82; g.fillStyle = C.bg; g.fillRect(0, 0, w, TITLE); g.restore();
    const away = Math.hypot(now.x - mid[0], now.y - mid[1]) / 1000;
    text(g, cross ? inside ? `They cross at ${angle().toFixed(0)}°` : `They cross ${away.toFixed(0)} km from here` : 'They never cross', 12, 30, {size: 21, head: true});
  }

  /** Sets X and Y so that both planes with their arrows fit, and the real crossing if it isn't too far. While plane 2 is
   *  turned the picture stays as it is. Returns the middle, in metres. */
  function scales(w, h) {
    arm = Math.min(84, w * .2);
    const points = [m.a, m.b].map(({p, u: [e, n]}) => ({p, room: [-e, e, -n, n].map(v => 26 + arm * Math.max(0, v))}));      // px wanted left, right, below and above
    if (Math.hypot(m.x, m.y) < 25000) points.push({p: [m.x, m.y], room: [26, 150, 26, 30]});     // with its numbers on the right
    const size = [w - SIDE, h - TITLE - FOOT];
    let k = Math.min(w / 15000, h / 12000);
    for (const a of points) for (const b of points) [0, 1].forEach(i => {
      if (b.p[i] > a.p[i]) k = Math.min(k, Math.max(60, size[i] - a.room[2 * i] - b.room[2 * i + 1]) / (b.p[i] - a.p[i]));
    });
    const from = [0, 1].map(i => {                             // what is left over goes to both sides
      const lo = Math.min(...points.map(({p, room}) => p[i] * k - room[2 * i])), hi = Math.max(...points.map(({p, room}) => p[i] * k + room[2 * i + 1]));
      return (lo + hi - size[i]) / 2;
    });
    X = x => SIDE + x * k - from[0]; Y = y => h - FOOT - (y * k - from[1]);
    return size.map((s, i) => (from[i] + s / 2) / k);
  }

  /** The lines for every few km, as [0 for east or 1 for north, place in the picture, km]; the last and the highest first. */
  function grid(w, h) {
    const k = X(1000) - X(0), left = -X(0) / k, low = (Y(0) - h) / k;
    return [...ticks(left, left + w / k, Math.min(7, w / 62)).reverse().map(e => [0, X(e * 1000), e]), ...ticks(low, low + h / k, 6).reverse().map(n => [1, Y(n * 1000), n])];
  }

  /** The numbers for these lines, below and on the left, where they are free to stand. */
  function numbers(g, w, h, free) {
    const style = {size: 12, color: C.soft, base: 'middle'}, last = free(w - 60, h - 13, 50) ? w - 74 : w;
    const units = [' km east', ' km north'];                   // each is written once: in the corner, or beside the first number with room for it
    if (last < w) { text(g, 'km east', w - 10, h - 13, {...style, align: 'right'}); units[0] = ''; }
    for (const [axis, at, km] of grid(w, h)) {
      const long = text(g, num(km, 0), -99, 0, style), x = axis ? 10 : at - long / 2, y = axis ? at : h - 13;
      const roomy = units[axis] && x + long + 58 < w && free(x, y, long + 52);
      if (axis ? y < TITLE + 12 || y > h - FOOT - 6 : x < SIDE || at > last || units[0] && !roomy) continue;
      if (free(x, y, long)) text(g, num(km, 0) + (roomy ? units[axis] : ''), x, y, style);
      if (roomy) units[axis] = '';
    }
  }

  /** Gives a function that writes words at the best of some spots [x, y, side they are on]: inside the picture and clear of
   *  lines and other words. Early spots are preferred, and the one the words had before if it is clear. */
  function labels(g, w, h, ink, dots, taken) {
    return (key, words, beside, {size, bold = false, color}) => {
      g.font = `${bold ? 700 : 400} ${size}px ${FONT}`;
      const long = g.measureText(words).width, high = size * .55, spots = beside(long);
      const box = ([x, y, side]) => { const a = x + (side - 1) / 2 * long; return [a, y - high, a + long, y + high]; };
      const worth = (at, i) => {
        const b = box(at), out = b[0] < SIDE || b[2] > w - 6 || b[1] < TITLE + 4 || b[3] > h - FOOT;
        const free = Math.min(8, ...ink.map(q => apart(b, q)), ...dots.map(q => 4 + apart(b, q)), ...taken.map(q => apart(b, q) || -50));
        return free - .3 * i + (spot[key] === i && free > 4 ? 2 : 0) - (out ? 99 : 0);
      };
      const all = spots.map(worth), best = all.indexOf(Math.max(...all)), [x, y, side] = spots[best];
      spot[key] = best;
      taken.push(box(spots[best]));
      text(g, words, x, y, {size, bold, color, align: ['right', 'center', 'left'][side + 1], base: 'middle', halo: C.bg});
    };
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
    at: () => [X(b.p[0]) + b.u[0] * arm, Y(b.p[1]) - b.u[1] * arm], label: 'Direction of plane 2', hint: true, size: 44,
    value: () => `The paths cross at ${angle().toFixed(0)} degrees`,
    move: (x, y) => { const e = x - X(b.p[0]), n = Y(b.p[1]) - y, r = Math.hypot(e, n); if (r > 8) turn([e / r, n / r]); },
    nudge: (dx, dy, big) => { const a = (dx || -dy) * (big ? 10 : 1) * Math.PI / 180, [e, n] = b.u; turn([e * Math.cos(a) + n * Math.sin(a), n * Math.cos(a) - e * Math.sin(a)]); },
  });
  shared.tell.add(q => { m = q; turn(q.b.u); });
  show();
}
