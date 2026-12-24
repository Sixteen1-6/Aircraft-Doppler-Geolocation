// The scene before the part "The sound": a plane flies over the title and sends out rings at equal times. In front of it
// they crowd, behind it they lie wide apart, and the letters do the same. What it leaves behind is the falling curve.
// The website's front page shows it too, with other words (data-words): the way in to this page.
import {scene, calm} from '../lib/scene.js';
import {C, plane} from '../lib/stage.js';
import {pass, limits, clamp, mix} from '../lib/physics.js';
import {title, light, rgba} from './scene-kit.js';

const M = .4;                                                // the plane's speed in speeds of sound: plane 1 of our hour flew 136 m/s
const PIECES = 160;                                          // the title is measured in so many pieces
const SHADE = [[0, 0], [.12, .02], [.5, .36], [1, .8]], GREY = .36;             // how blue the letters are behind a ring, up to the next one (0 to 1), and on average
const TAIL = Float32Array.from({length: 257}, (_, i) => .62 * Math.exp(-i / 256 * 4.4)), HAZE = .14;           // the same for the light in the air

export default function mount(root) {
  let V = null, now = 0, creep = 0, last = 0, clear = 1;      // now: the film's clock. It ticks once for every ring.
  const heard = {sent: 0, r: 0, dx: 0, dy: 0, rate: 0};

  const s = scene(root, {rest: .5, draw,
    label: 'A plane flies past. Its rings of sound crowd together in front of it and lie wide apart behind it, and it leaves a falling curve.'});

  function layout(w, h) {
    const small = w < 560, name = title(root.dataset.words || 'The sound', w, h), top = name.y - name.size * .78, gap = clamp(w * .115, 45, Math.max(110, w * .086)), step = M * gap;
    const span = clamp(w * .075, 46, 100), low = top - span * .5 - 11, high = Math.max(low - (small ? 128 : 134), top * .3), mic = w * .47, far = w * (small ? .22 : .17);
    const [hi, lo] = limits({v: M}, 1), reach = Math.hypot(w, h), off = Math.ceil(M * reach) + 80, cell = small ? 4 : 5, rows = Math.ceil(h / cell);
    // The plane's way is the curve itself: the note that a microphone under the middle of the picture hears while it passes.
    const way = Float32Array.from({length: off * 2 + Math.ceil(w * 1.5)}, (_, i) => mix(low, high, (pass((i - off - mic) / M, {v: M, d: far}, 1).f - lo) / (hi - lo)));
    V = {w, h, name, gap, step, span, reach, off, way, cell, shake: name.size * .027, thick: clamp(w * .0045, 3, 5), from: w * .055 / step, to: w * 1.3 / step,
      columns: Math.ceil(w / cell), rows, air: light(s.host, Math.ceil(w / cell), rows, cell), dim: Float32Array.from({length: rows}, (_, j) => dim((j + .5) * cell / h)),
      sum: new Float64Array(PIECES + 1), sent: new Float64Array(PIECES + 1), place: new Float64Array(PIECES + 1)};
  }
  const dim = b => clamp(b / .1, 0, 1) * (1 - .92 * clamp((b - .62) / .24, 0, 1));         // it fades into the page above, and behind the sentence
  const Y = x => { const a = clamp(x + V.off, 0, V.way.length - 2), i = a | 0; return V.way[i] + (V.way[i + 1] - V.way[i]) * (a - i); };
  const loud = r => Math.max(0, 1 - r / V.reach) / (1 + r / (V.reach * .2));

  function draw(g, w, h, u, t, dt) {
    if (!V || V.w !== w || V.h !== h) layout(w, h);
    // The page moves the film. While it rests the plane creeps on a little.
    creep = calm.matches ? 0 : (creep + (1 - creep) * (1 - Math.exp(-dt / 11))) * Math.exp(-Math.abs(u - last) * 9);
    last = u;
    const then = now;
    now = mix(V.from, V.to, u) + creep * 2.4;
    // Rings that fly by faster than the eye can follow blur, as in a long exposure, and come out clear when the page slows down.
    clear = dt ? Math.min(clear + (1 - clear) * dt * 7, 1 - clamp((Math.abs(now - then) - .18) / .24, 0, 1)) : 1;

    const x = V.step * now, y = Y(x), rings = [];
    for (let k = Math.floor(now), r; (r = (now - k) * V.gap) < V.reach; k--) rings.push([V.step * k, Y(V.step * k), r, loud(r)]);
    air();
    const ink = g.createLinearGradient(0, 0, 0, h);
    for (const b of [0, .1, .62, .74, .86, 1]) ink.addColorStop(b, `rgba(169, 208, 255, ${dim(b)})`);
    g.strokeStyle = ink;
    for (const [a, b, r, l] of rings) {
      const bright = l * clamp(r / V.span * 3 - 1, 0, 1) * clear * clear;
      g.globalAlpha = Math.min(1, bright * 1.25); g.lineWidth = 1.1 + .9 * bright;
      g.beginPath(); g.arc(a, b, r, 0, 7); g.stroke();
    }
    g.globalAlpha = 1;

    const face = letters();
    g.fillStyle = C.ink; g.fill(face);
    g.save();
    g.clip(face);
    for (let i = rings.length - 1; i >= 0; i--) shade(g, rings[i], rings[i - 1] || [x, y, 0], i ? 1 : rings[i][2] / V.gap);
    g.restore();

    g.beginPath();
    for (let a = -10; a < x; a += 4) g.lineTo(a, Y(a));
    g.lineTo(x, y);
    g.strokeStyle = C.hear; g.lineCap = g.lineJoin = 'round';
    for (const [wide, a] of [[5, .07], [3, .1], [1, 1]]) { g.globalAlpha = a; g.lineWidth = V.thick * wide; g.stroke(); }
    plane(g, x, y, Math.PI / 2 + Math.atan(Y(x + 1) - Y(x)), {size: V.span, edge: '#05152d'});
  }

  // The sound that is at x, y now: when it left the plane (counted in rings), how far it came and from where, and how fast
  // that distance was growing, in speeds of sound. Newton's method, from a first guess.
  function hear(x, y, sent, turns) {
    const {gap, step, way, off} = V;
    let dx, dy, r, rate;
    for (; turns; turns--) {
      const at = Math.max(0, step * sent + off), i = at | 0, b = way[i], fall = way[i + 1] - b;
      dx = x + off - at; dy = y - b - fall * (at - i);
      r = Math.sqrt(dx * dx + dy * dy) + 1e-6;
      rate = -(dx + dy * fall) / r * M;
      sent -= (sent + r / gap - now) / (1 + rate);
    }
    heard.sent = sent; heard.r = r; heard.dx = dx; heard.dy = dy; heard.rate = rate;
    return sent;
  }

  // The air: every ring has a bright front, and the light fades behind it until the next one comes.
  function air() {
    const {gap, cell, columns, rows, dim, air: {px, show}} = V, soft = cell * .9, before = new Float64Array(columns).fill(now - 1);
    for (let j = 0, o = 0; j < rows; j++) for (let i = 0; i < columns; i++, o++) {
      const guess = before[i], sent = before[i] = hear((i + .5) * cell, (j + .5) * cell, guess, !j ? 9 : now - guess > 1 ? 1 : 3);
      const part = sent - Math.floor(sent), here = gap * (1 + heard.rate);
      const inside = part * here, outside = here - inside;     // pixels to the ring that has passed, and to the next one
      let v = TAIL[part * 256 | 0];
      if (inside < soft) v *= .5 + .5 * inside / soft; else if (outside < soft) v += TAIL[0] * (.5 - .5 * outside / soft);
      px[o] = (mix(HAZE, v, clear) * loud(heard.r) + .42 * Math.exp(-heard.r / gap)) * dim[j] * 255 << 24 | 0xf59e5a;
    }
    show();
  }

  // The letters between two rings: white behind the first one, bluer and bluer until the next. full: how much of that time has gone.
  function shade(g, [a, b, r, l], [c, d, e], full) {
    if (l < .01 || !full) return;
    const grad = g.createRadialGradient(c, d, e, a, b, r);
    for (const [part, v] of SHADE) grad.addColorStop(Math.max(0, 1 - part / full), `rgba(96, 160, 245, ${(mix(GREY, v, clear) * Math.sqrt(l)).toFixed(3)})`);
    g.fillStyle = grad;
    g.beginPath(); g.arc(a, b, r, 0, 7);
    if (e) { g.moveTo(c + e, d); g.arc(c, d, e, 0, 7); }
    g.fill('evenodd');
  }

  // The letters as they stand now. Each part of the title is as wide as the waves that reach it are long, and every ring
  // that goes through pushes it a little, away from where the ring was sent.
  function letters() {
    const {name: {x, y, size, width, letters}, sum, sent, place, gap} = V, line = y - size * .7, shake = V.shake * clear, face = new Path2D();
    for (let i = 0, guess = now - 1, was = 0; i <= PIECES; i++) {
      guess = sent[i] = hear(x + width * i / PIECES, line, guess, i ? 3 : 9);
      const waves = 1 / (1 + heard.rate);
      if (i) sum[i] = sum[i - 1] + (waves + was) / 2;
      was = waves;
    }
    for (let i = 0, j = 1; i <= PIECES; i++) {
      const want = sum[PIECES] * i / PIECES;
      while (j < PIECES && sum[j] < want) j++;
      place[i] = j - 1 + (want - sum[j - 1]) / (sum[j] - sum[j - 1]);
    }
    for (const {rings} of letters) for (const r of rings) {
      for (let i = 0; i < r.length; i += 2) {
        const at = (r[i] - x) / width * PIECES, n = at | 0, to = place[n] + (place[n + 1] - place[n]) * (at - n), X = x + to / PIECES * width;
        const when = hear(X, r[i + 1], sent[Math.round(to)], 2), push = shake * Math.cos(2 * Math.PI * when) * Math.sqrt(loud(heard.r)) / Math.max(heard.r, gap * 1.3);
        if (i) face.lineTo(X + heard.dx * push, r[i + 1] + heard.dy * push); else face.moveTo(X + heard.dx * push, r[i + 1] + heard.dy * push);
      }
      face.closePath();
    }
    return face;
  }
}
