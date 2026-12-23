// How to find the near pairs among a great many without trying them all: sort into boxes, look only next door. Invented data.
import {stage, calm, C, text, line, dot} from '../lib/stage.js';
import {row, button, choice, h} from '../lib/ui.js';
import {clamp, random} from '../lib/physics.js';

const NX = 24, NY = 11, ONES = 150, TWOS = 420, PACE = 11;    // boxes across and down (each as wide as the reach), moments, looks a second
const near = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]) < 1;
const thousands = n => n.toLocaleString('en-US');

/** Invented moments, thicker around a few airfields, sorted box by box from left to right and back. */
function moments(count, seed) {
  const dice = random(seed), towns = [[4, 3], [9.5, 7.5], [15, 3.2], [20.5, 7]], out = [];
  while (out.length < count) {
    const [x, y] = dice() < .55 ? dice.pick(towns).map(c => c + dice.normal() * 1.3) : [dice() * NX, dice() * NY];
    if (x > 0 && y > 0 && x < NX && y < NY) out.push([x, y]);
  }
  const place = ([x, y]) => Math.floor(y) * NX + (Math.floor(y) % 2 ? NX - x : x);
  return out.sort((a, b) => place(a) - place(b));
}

export default async function mount(root) {
  const ones = moments(ONES, 5), twos = moments(TWOS, 8), cell = (x, y) => Math.floor(y) * NX + Math.floor(x), inBox = Array.from({length: NX * NY}, () => []);
  for (const b of twos) inBox[cell(...b)].push(b);
  const around = ([x, y]) => {                                // what is in the box of a place and in the eight around it
    const out = [];
    for (let v = Math.max(0, Math.floor(y) - 1); v < Math.min(NY, Math.floor(y) + 2); v++) {
      for (let u = Math.max(0, Math.floor(x) - 1); u < Math.min(NX, Math.floor(x) + 2); u++) out.push(...inBox[v * NX + u]);
    }
    return out;
  };
  let way = 'boxes', i = 40, part = 0, L = null;
  const box = h('div');
  root.append(box);
  const s = stage(box, {ratio: 1.86, narrow: .83, auto: true, draw, label: 'A map divided into boxes. For each moment only its own box and the eight around it are searched.'});

  // how many pairs were looked at after each moment, both ways
  const looks = [0];
  ones.forEach((a, j) => looks.push(looks[j] + around(a).length));

  function draw(g, w, hh, t, dt) {
    const small = w < 560, k = small ? (w - 24) / 13 : (w - 52) / NX, x0 = small ? 12 : 26, y0 = small ? 126 : 96;
    if (!grip.held) part += dt * PACE;
    if (part >= 1) { i = (i + Math.floor(part)) % ONES; part %= 1; }
    const me = ones[i], left = small ? clamp(Math.floor(me[0]) - 6, 0, NX - 13) : 0, shift = small ? (view += (left - view) * (dt ? .08 : 1)) : 0;
    const X = x => x0 + (x - shift) * k, Y = y => y0 + y * k;
    L = {X, Y, k, shift, x0, y0};
    const [bx, by] = me.map(Math.floor), open = way === 'boxes';

    g.save();
    g.beginPath(); g.rect(x0 - 1, y0 - 1, (small ? 13 : NX) * k + 2, NY * k + 2); g.clip();
    g.fillStyle = '#123463'; g.fillRect(x0, y0, w, NY * k);
    if (open) {
      const [u0, v0, u1, v1] = [Math.max(0, bx - 1), Math.max(0, by - 1), Math.min(NX, bx + 2), Math.min(NY, by + 2)];
      g.fillStyle = '#27599c'; g.fillRect(X(u0), Y(v0), (u1 - u0) * k, (v1 - v0) * k);
      g.strokeStyle = C.line; g.lineWidth = 1;
      g.beginPath();
      for (let u = 0; u <= NX; u++) { g.moveTo(X(u), y0); g.lineTo(X(u), Y(NY)); }
      for (let v = 0; v <= NY; v++) { g.moveTo(X(0), Y(v)); g.lineTo(X(NX), Y(v)); }
      g.stroke();
    }
    const tried = open ? new Set(around(me)) : null;
    for (const b of twos) {
      const on = !open || tried.has(b);
      if (on) line(g, [[X(me[0]), Y(me[1])], [X(b[0]), Y(b[1])]], {color: near(me, b) ? C.you : C.know, width: near(me, b) ? 2.5 : 1, alpha: near(me, b) ? 1 : open ? .5 : .13});
      dot(g, X(b[0]), Y(b[1]), small ? 2.4 : 2.8, near(me, b) ? C.you : C.know);
    }
    g.globalAlpha = .55;
    for (const a of ones) dot(g, X(a[0]), Y(a[1]), small ? 3.4 : 4, null, C.know);
    g.globalAlpha = 1;
    g.setLineDash([3, 4]); dot(g, X(me[0]), Y(me[1]), k, null, C.you); g.setLineDash([]);
    dot(g, X(me[0]), Y(me[1]), small ? 5 : 6.5, C.bg, C.know);
    g.restore();

    const done = open ? looks[i + 1] : (i + 1) * TWOS, all = (i + 1) * TWOS, wide = small ? w - 24 : w * .46, bar = (y, share, words, bright) => {
      g.fillStyle = C.faint; g.fillRect(x0, y, wide, 7);
      g.fillStyle = bright ? C.know : C.soft; g.fillRect(x0, y, Math.max(2, wide * share), 7);
      text(g, words, small ? x0 : x0 + wide + 18, small ? y - 7 : y + 9, {size: small ? 13 : 15, bold: bright, color: bright ? C.ink : C.soft});
    };
    const full = ONES * TWOS;
    bar(small ? 34 : 28, done / full, `${thousands(done)} pairs looked at`, true);
    bar(small ? 78 : 56, all / full, `${thousands(all)} pairs without boxes`, false);
  }
  let view = 0;

  const grip = s.handle({at: () => L ? [L.X(ones[i][0]), L.Y(ones[i][1])] : [0, 0], label: 'Moment that is being compared', hint: true, value: () => `number ${i + 1} of ${ONES}`,
    move: (x, y) => {
      let best = Infinity;
      ones.forEach((a, j) => { const d = Math.hypot(L.X(a[0]) - x, L.Y(a[1]) - y); if (d < best) { best = d; i = j; } });
    },
    nudge: (dx, dy) => { i = clamp(i + dx + dy, 0, ONES - 1); }});
  const play = button(calm.matches ? 'Play' : 'Pause', () => { if (s.playing) s.pause(); else s.play(); play.textContent = s.playing ? 'Pause' : 'Play'; });
  const how = choice({label: 'How to look', hidden: true, value: way, options: [['boxes', 'Only in the boxes next door'], ['all', 'Try every pair']],
    change: v => { way = v; s.redraw(); }});
  root.append(row(play, how), h('figcaption', {}, 'Invented moments on an invented map. Rings: moments that fit curve 1. Points: moments that fit curve 2. '
    + 'The boxes are as wide as the reach (the dashed circle), so a partner can only be in the same box or in one of the eight around it.'));
}
