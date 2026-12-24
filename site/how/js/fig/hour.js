// The real hour, before and after the cleaning, with a wipe between the two, and a hunt for the planes in it.
import {stage, calm, C, text, line, dot, plane, axes, tip, colour} from '../lib/stage.js';
import {row, choice, button, says, tells, h} from '../lib/ui.js';
import {hear, at, clamp, mix, ease, clock} from '../lib/physics.js';
import {json, picture} from '../lib/data.js';
import {stamp} from '../stamps.js';

const MIC = [0, 0, 5], MARK = '#193f7a', WORDS = {flat: 'background taken off', clean: 'cleaned'};
const STEP = {
  flat: 'From every pitch we take away its own usual level, and from every moment its own hiss. The humming lines and the upright stripes fade.',
  clean: 'The background is taken off, and so is every note that holds still for longer than about ten seconds. What is left has to move, and a passing plane does.',
};
// Other things in this hour that draw a line: [from s, to s, from Hz, to Hz, name, what gives it away].
const OTHERS = [
  [0, 1130, 0, 79, 'a pump', 'That is a pump switching between two notes. It jumps, then it holds still. A plane slides.'],
  [2960, 3600, 0, 79, 'a pump', 'That is a pump switching between two notes. It jumps, then it holds still. A plane slides.'],
  [470, 625, 158, 210, 'an engine', 'This line goes down, holds, and climbs again: an engine changing its speed. A plane that flies past only falls.'],
  [950, 1075, 125, 210, 'an engine', 'This one falls a little, holds, and then drops in steps: an engine being turned down, probably a boat’s.'],
  [1075, 1300, 108, 160, 'an engine', 'These lines climb or hold still: an engine speeding up. The note of a passing plane only falls.'],
  [1560, 1730, 60, 200, 'an engine', 'It falls, but in little steps: an engine slowing down. A plane’s line is smooth.'],
  [2650, 2790, 60, 205, 'an engine', 'It falls, but in little steps: an engine slowing down. A plane’s line is smooth.'],
  [2075, 2250, 108, 200, 'a boat', 'Flat pieces with jumps in between: probably a boat changing its speed. The line of a plane runs right through it.'],
  [2925, 3050, 100, 190, 'a boat', 'Flat pieces with jumps in between: probably a boat changing its speed. The line of a plane begins right after it.'],
  [3090, 3230, 95, 190, 'an engine', 'This one climbs: an engine speeding up. The note of a passing plane only falls.'],
];
const HUMS = [101.2, 120.2, 136.8, 142];

export default async function mount(root) {
  const [data, raw, flat, clean] = await Promise.all([json('planes.json'), ...['raw', 'flat', 'clean'].map(k => picture(`hour-${k}.webp`))]);
  const sheets = {raw, flat, clean}, looks = Object.fromEntries(Object.entries(sheets).map(([k, p]) => [k, colour(p.px, p.w, p.h)]));
  const F = raw.f, END = raw.t[1];
  const loud = Array.from({length: raw.w}, (_, i) => { let sum = 0; for (let j = 0; j < raw.h; j += 3) sum += raw.px[j * raw.w + i]; return sum / Math.ceil(raw.h / 3); });
  const usual = [...loud].sort((a, b) => a - b)[raw.w >> 1];

  // The four planes: the line each one's real flight draws at the real microphone.
  const fourth = data.others.find(o => o.kind === 'propeller' && Math.abs(o.t - 784) < 2);
  const planes = [
    ...data.planes.map((p, i) => ({name: `Plane ${i + 1}`, track: p.track, f0: p.f0, from: p.heard[0][0], to: p.heard.at(-1)[0], when: clock(Math.round(p.closest))})),
    {name: 'A fourth plane', track: fourth.track, f0: 93.9, from: 740, to: 862, when: 'about 13:03', over: true},
  ].map(p => {
    const curve = hear(p.track, MIC), pts = [];
    for (let t = p.from; t <= p.to; t += 3) pts.push([t, p.f0 * at(curve, t)]);
    return {...p, pts, found: false};
  });
  const SAY = [
    'Plane 1. One smooth fall, by more than an octave.', 'Plane 2. It comes right after the engine of a boat.',
    'Plane 3, faint and low. It was turning as it came by, which gives its line a small hump.',
    'A fourth plane. The search on this page didn’t use it. It has its own story, further down.',
  ];

  let side = 'clean', was = 'clean', fade = 1, u = .44, view = [1840, 2480], hint = null, tapped = null, glass = null, A = null;
  const box = h('div');
  root.append(box);
  const s = stage(box, {ratio: 2.2, narrow: .78, draw,
    label: 'The whole hour as pitch against time. On the left as it was recorded, full of hums, stripes and engines. On the right cleaned, with the falling lines of planes.'});

  function layout(w, hh) {
    const small = w < 560;
    return small ? {small, O: {x: 34, y: 62, w: w - 46, h: hh * .16}, P: {x: 34, y: 106 + hh * .16, w: w - 46, h: hh * .84 - 142}}
      : {small, P: {x: 48, y: 76, w: w - 76, h: hh - 120}};
  }
  const show = (g, name, P, t0, t1, x0, x1, alpha = 1) => {   // one of the three pictures, between two pixels
    if (x1 <= x0) return;
    const p = sheets[name], k = p.w / (p.t[1] - p.t[0]);
    g.save();
    g.beginPath(); g.rect(x0, P.y, x1 - x0, P.h); g.clip();
    g.globalAlpha *= alpha;
    g.imageSmoothingQuality = 'high';
    g.drawImage(looks[name], t0 * k, 0, (t1 - t0) * k, p.h, P.x, P.y, P.w, P.h);
    g.restore();
  };

  function draw(g, w, hh) {
    A = layout(w, hh);
    const {small, P, O} = A, V = small ? view : [0, END], cut = P.x + u * P.w, right = P.x + P.w, done = planes.filter(p => p.found).length;
    const each = w < 345 ? 20 : small ? 23 : 30;              // the game, and how far it is
    text(g, 'Find the four planes', small ? 14 : P.x, small ? 28 : 33, {size: w < 345 ? 17 : small ? 19 : 23, head: true});
    for (let i = 0; i < 4; i++) plane(g, right - 11 - (3 - i) * each, small ? 21 : 25, Math.PI / 2, {size: .8 * each, alpha: i < done ? 1 : .28});
    text(g, `${done} of 4`, right - 4 * each - 7, small ? 27 : 31, {align: 'right', color: C.soft, size: small ? 13 : 14});
    show(g, 'raw', P, ...V, P.x, cut);
    if (fade < 1) show(g, was, P, ...V, cut, P.x + P.w);
    show(g, side, P, ...V, cut, P.x + P.w, fade);
    const xs = small ? [0, 1, 2, 3, 4].map(i => (Math.ceil(V[0] / 180) + i) * 180).filter(t => t < V[1] - 20) : [0, 600, 1200, 1800, 2400, 3000, 3600];
    const B = axes(g, {...P, tr: V, fr: F, ys: [80, 120, 160, 200], xs, fx: clock, grid: false});
    A.X = B.X; A.Y = B.Y; A.T = B.T; A.F = B.F;
    text(g, 'Hz', P.x - 7, P.y + 3, {size: 12, color: C.soft, align: 'right'});

    const seen = planes.filter(p => p.found && p.pts.at(-1)[0] > V[0] && p.pts[0][0] < V[1]);
    g.save();
    g.beginPath(); g.rect(P.x, P.y, P.w, P.h); g.clip();
    g.globalCompositeOperation = 'lighter';                   // brightens the dark around the line and leaves the line white
    for (const p of seen) line(g, p.pts, {X: B.X, Y: B.Y, width: 16, color: MARK});
    g.globalCompositeOperation = 'source-over';
    if (hint) {
      const a = B.X(hint.pts[0][0] - 60), b = B.X(hint.pts.at(-1)[0] + 90), c = B.Y(hint.pts[0][1] + 16), d = B.Y(hint.pts.at(-1)[1] - 10);
      g.strokeStyle = C.ink; g.lineWidth = 1.5; g.setLineDash([6, 6]);
      g.beginPath(); g.roundRect(a, c, b - a, Math.min(d, P.y + P.h - 2) - c, 10); g.stroke();
      g.setLineDash([]);
    }
    g.restore();
    for (const p of seen) {                                   // the name beside the line, on the side with room
      const words = `${p.name}, ${p.when}`, on = q => p.pts[Math.floor((p.pts.length - 1) * q)];
      const left = !p.over && B.X(on(.62)[0]) + 18 + 7.6 * words.length > P.x + P.w, m = on(p.over ? 0 : left ? .15 : .62);
      text(g, words, B.X(m[0]) + (left ? -20 : p.over ? -8 : 18), B.Y(m[1]) + (p.over ? -17 : -8), {bold: true, align: left ? 'right' : 'left', halo: C.bg});
    }

    line(g, [[cut, P.y - 6], [cut, P.y + P.h]], {width: 2});  // the wipe
    const y = P.y + P.h / 2, grip = Math.min(cut, w - 19);
    dot(g, grip, y, 17, C.ink);
    g.fillStyle = C.bg;
    for (const k of [-1, 1]) { g.beginPath(); g.moveTo(grip + k * 12, y); g.lineTo(grip + k * 5, y - 6); g.lineTo(grip + k * 5, y + 6); g.fill(); }
    if (cut - P.x > 86) text(g, 'as recorded', cut - 10, P.y - 14, {align: 'right', color: C.soft});
    if (P.x + P.w - cut > (small ? 60 : 160)) text(g, WORDS[side], cut + 10, P.y - 14);

    if (O) {                                                  // on a phone: the whole hour above, a piece of it below
      show(g, side, O, 0, END, O.x, O.x + O.w);
      g.globalCompositeOperation = 'lighter';
      for (const p of planes) if (p.found) line(g, p.pts, {X: t => O.x + t / END * O.w, Y: f => O.y + (F[1] - f) / (F[1] - F[0]) * O.h, width: 6, color: MARK});
      g.globalCompositeOperation = 'source-over';
      const a = O.x + V[0] / END * O.w, b = O.x + V[1] / END * O.w;
      g.fillStyle = '#071e3f99'; g.fillRect(O.x, O.y, a - O.x, O.h); g.fillRect(b, O.y, O.x + O.w - b, O.h);
      g.strokeStyle = C.ink; g.lineWidth = 2; g.strokeRect(a, O.y - 1, b - a, O.h + 2);
      text(g, 'The whole hour: slide the box', O.x, O.y - 9, {size: 12, color: C.soft});
    }
    if (tapped && tapped.t > V[0] && tapped.t < V[1]) {
      const x = B.X(tapped.t), py = B.Y(tapped.f);
      dot(g, x, py, 9, null, C.ink);
      if (tapped.name) tip(g, tapped.name, x, py, {w: P.x + P.w});
    }
    if (glass && !small) lens(g, glass, B, P, cut, w, hh);
  }
  function lens(g, [x, y], B, P, cut, w, hh) {                // a magnifying glass over the picture
    const r = 84, k = 2.6, cx = clamp(x, r + 4, w - r - 4), cy = clamp(y, r + 4, hh - r - 4);
    if (x < P.x || x > P.x + P.w || y < P.y || y > P.y + P.h) return;
    g.save();
    g.beginPath(); g.arc(cx, cy, r, 0, 7); g.fillStyle = C.bg; g.fill(); g.clip();
    g.translate(cx, cy); g.scale(k, k); g.translate(-x, -y);
    show(g, 'raw', P, 0, END, P.x, cut);
    show(g, side, P, 0, END, cut, P.x + P.w);
    g.restore();
    g.beginPath(); g.arc(cx, cy, r, 0, 7); g.strokeStyle = C.ink; g.lineWidth = 2; g.stroke();
    text(g, `${clock(B.T(x))}, ${B.F(y).toFixed(0)} Hz`, cx, cy + r - 15, {align: 'center', halo: C.bg});
  }

  s.handle({
    at: () => A ? [A.P.x + u * A.P.w, A.P.y + A.P.h / 2] : [0, 0], label: 'The border between the recording and the cleaned picture', hint: true, cursor: 'ew-resize',
    value: () => `${Math.round(u * 100)} percent from the left`,
    move: x => { u = clamp((x - A.P.x) / A.P.w, 0, 1); },
    nudge: (dx, dy, big) => { u = clamp(u + (dx || -dy) * (big ? .1 : .02), 0, 1); },
  });
  let from = null, slid = false;                              // on a phone: slide the box, or the piece itself
  s.scrub((x, y, phase) => {
    if (!A?.small) return;
    if (phase === 'start') { from = {x, view: [...view], box: y < A.O.y + A.O.h + 14}; slid = false; }
    if (!from || phase === 'end') return;
    if (Math.abs(x - from.x) > 5) slid = true;
    const wide = view[1] - view[0];
    const t0 = from.box ? (x - A.O.x) / A.O.w * END - wide / 2 : from.view[0] - (x - from.x) / A.P.w * wide;
    if (from.box || slid) { view[0] = clamp(t0, 0, END - wide); view[1] = view[0] + wide; }
  });
  let found = null;                                           // where the last plane was found: the glass stays away from there, to let it be seen
  s.hover((x, y) => {
    if (x === null || found && Math.hypot(x - found[0], y - found[1]) > 40) found = null;
    glass = x === null || found ? null : [x, y];
  });
  s.tap((x, y) => {
    if (!A || slid || (A.O && y < A.P.y - 6)) return;
    if (x < A.P.x || x > A.P.x + A.P.w || y < A.P.y || y > A.P.y + A.P.h) return;
    if (look(A.T(x), A.F(y), x)) { found = [x, y]; glass = null; }
  });
  s.canvas.style.cursor = 'crosshair';

  // ---- the hunt: whether there is a plane at this time and pitch, and what to say about it
  function look(t, f, x) {
    let best = {d: A.small ? 26 : 22};
    planes.forEach((p, i) => { for (const [a, b] of p.pts) for (const k of [1, 2]) { const d = Math.hypot(A.X(a) - A.X(t), A.Y(k * b) - A.Y(f)); if (d < best.d) best = {d, i, k}; } });
    if (best.i !== undefined) {
      const p = planes[best.i], again = p.found;
      p.found = true;
      if (hint === p) hint = null;
      tapped = null;
      const left = planes.filter(q => !q.found).length, more = again ? '' : left ? ` ${['One', 'Two', 'Three'][left - 1]} to go.` : ' That was the last one.';
      if (!again && !left) stamp('four');
      say.set((best.k === 2 ? `${p.name}. You found its second line: the same plane also sounds at twice its note.` : SAY[best.i]) + more);
    } else {
      const other = OTHERS.find(o => t >= o[0] && t <= o[1] && f >= o[2] && f <= o[3]);
      const before = x < A.P.x + u * A.P.w, hum = before && HUMS.some(q => Math.abs(q - f) < 2.2);
      const stripe = before && loud[clamp(Math.floor(t / END * raw.w), 0, raw.w - 1)] > usual + 20;
      tapped = {t, f, name: other?.[4] || (hum ? 'a hum' : stripe ? 'a short noise' : 'hiss')};
      say.set(other?.[5] || (hum ? 'This line holds still for most of the hour: some machine that hums. The note of a passing plane falls.'
        : stripe ? 'An upright stripe is a short noise with every pitch in it at once: wind, a bump, a voice.'
          : `Only hiss here.${planes.every(p => p.found) ? '' : ' Look for a smooth line that falls, like a stretched S.'}`));
    }
    s.redraw();
    return best.i !== undefined;
  }
  const say = says(), step = h('figcaption', {}, STEP.clean);
  const which = choice({label: 'What the right side shows', value: 'clean', options: [['flat', 'Background taken off'], ['clean', 'Steady notes taken out too']], change: v => {
    was = side; side = v; step.textContent = STEP[v];
    const t0 = performance.now(), go = t => { fade = calm.matches ? 1 : clamp((t - t0) / 450, 0, 1); s.redraw(); if (fade < 1) requestAnimationFrame(go); };
    fade = 0;
    requestAnimationFrame(go);
  }});
  const slide = (to, piece) => {                              // moves the border, and on a phone the piece shown, so that a line can be seen
    const a = u, b = view[0], wide = view[1] - view[0], t0 = performance.now();
    const c = piece ? clamp((piece.pts[0][0] + piece.pts.at(-1)[0]) / 2 - wide / 2, 0, END - wide) : b;
    const go = t => {
      const v = calm.matches ? 1 : ease(clamp((t - t0) / 900, 0, 1));
      u = mix(a, to, v); view[0] = mix(b, c, v); view[1] = view[0] + wide;
      s.redraw();
      if (v < 1) requestAnimationFrame(go);
    };
    requestAnimationFrame(go);
  };
  const help = button('Give me a hint', () => {
    const p = [planes[0], planes[1], planes[3], planes[2]].find(q => !q.found);
    if (!p) return;
    hint = p; tapped = null;
    slide(A.small ? .08 : Math.min(u, p.pts[0][0] / END - .04), p);
    say.set('One of them is in the dashed box. Tap its line.');
  });
  const all = button('Show all four', () => {
    for (const p of planes) p.found = true;
    hint = tapped = null;
    slide(.08);
    say.set(`Here are all four. Each slides down and stays down. An engine that slows down falls in steps, or climbs again.${A.small ? ' Slide the box above to see them up close.' : ''}`);
  }, {main: true});
  root.append(tells(say), row(which, help, all), step);
  say.set('Drag the border to the left to clean more of the picture. Then tap or click where you see a smooth line that falls.');
}
