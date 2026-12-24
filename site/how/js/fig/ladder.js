// The same flight as a diagram: time to the right, distance from the microphone upwards. Every wave is a slanted line,
// all equally steep. One second of sound is picked out, to see how long it takes to leave and how long to arrive. The
// letters are those of the four steps beside it: point at one there, and it stands out here.
import {stage, C, FONT, text, line, dot, plane, pin, axes} from '../lib/stage.js';
import {h, row, slider, tries, readout, live} from '../lib/ui.js';
import {clamp, mix, ease, SOUND} from '../lib/physics.js';

const F0 = 113, TR = [-17, 24], MATHS = `"Fira Math", ${FONT}`;
const signed = (x, n = 0) => { const words = Math.abs(x).toFixed(n); return x < 0 && +words ? `−${words}` : words; };

export default function mount(root) {
  const now = {v: 120, d: 1000, k: -9};                      // speed, closest distance, and the second that is picked out
  const dist = t => Math.hypot(now.d, now.v * t), lands = t => t + dist(t) / SOUND;
  let B = null, tween = 0, lit = null;

  root.classList.add('hold');
  const box = h('div');
  root.append(box);
  const s = stage(box, {ratio: 1.24, narrow: .86, draw});

  function letter(g, key, str, x, y, {color, align = 'left'}) {
    g.font = `italic ${lit === key ? 23 : 17}px ${MATHS}`;
    g.textAlign = align; g.textBaseline = 'alphabetic'; g.lineJoin = 'round';
    g.lineWidth = 5; g.strokeStyle = C.bg; g.strokeText(str, x, y);
    g.fillStyle = color; g.fillText(str, x, y);
  }
  function bracket(g, a, b, y, up, words, color, L, key) {   // the width of a gap, with its size in words; gives their right end
    const e = up ? 7 : -7, half = words.length * 3.9, x = clamp((a + b) / 2, L.x + half, L.x + L.w - half);
    line(g, [[a, y + e], [a, y], [b, y], [b, y + e]], {color, width: lit === key ? 4.5 : 2});
    text(g, words, x, y + (up ? -14 : 25), {color, bold: true, align: 'center'});
    return x + half;
  }
  function draw(g, w, hh) {
    const small = w < 560, L = {x: small ? 40 : 50, y: 68, w: w - (small ? 54 : 68), h: hh - 68 - 58};
    const a = now.k, b = now.k + 1, top = Math.max(3000, 1.07 * dist(a), 1.07 * dist(b));
    B = axes(g, {...L, tr: TR, fr: [0, top], xs: [], ys: [0, 1000, 2000, 3000], fy: a => a / 1000, grid: true});
    const {X, Y} = B, xa = X(a), ya = Y(dist(a)), foot = Y(0), end = X(lands(a));
    text(g, 'Distance from the microphone, km', L.x - 28, 20, {size: 12, color: C.soft});

    g.save();
    g.beginPath(); g.rect(L.x, L.y, L.w, L.h + 1); g.clip();
    for (let t = TR[0] - 10; t <= TR[1]; t++) line(g, [[X(t), Y(dist(t))], [X(lands(t)), foot]], {color: C.hear, width: 1.2, alpha: .5});      // a wave a second (113 real ones)
    // the way of the first wave as a triangle: down by the distance, right by the time the sound needs
    g.fillStyle = C.bg; g.globalAlpha = .82;
    g.beginPath(); g.moveTo(xa, ya); g.lineTo(xa, foot); g.lineTo(end, foot); g.fill();
    g.fillStyle = C.hear; g.globalAlpha = .3;
    g.beginPath();
    for (const [t, r] of [[a, dist(a)], [b, dist(b)], [lands(b), 0], [lands(a), 0]]) g.lineTo(X(t), Y(r));
    g.fill();
    g.globalAlpha = 1;
    line(g, [[xa, foot], [end, foot]], {color: C.soft, width: 2});
    line(g, [[xa, ya], [xa, foot]], {color: C.you, width: lit === 'R' ? 4.5 : 2});
    for (const t of [a, b]) line(g, [[X(t), Y(dist(t))], [X(lands(t)), foot]], {color: C.hear, width: lit === 'c' ? 4.5 : 2.5});
    const path = [];
    for (let i = 0; i <= 120; i++) { const t = mix(...TR, i / 120); path.push([X(t), Y(dist(t))]); }
    line(g, path, {color: C.know, width: 3});
    line(g, [[X(0), foot], [X(0), Y(now.d)]], {color: C.you, width: 2, dash: [5, 5]});
    for (let t = TR[0]; t <= TR[1]; t++) dot(g, X(t), Y(dist(t)), t === a || t === b ? 4.5 : 2.5, C.know);
    if (lit === 'rate') line(g, [[xa, ya], [X(b), ya], [X(b), Y(dist(b))]], {color: C.you, width: 4.5});            // how much further in one second
    g.restore();

    for (let t = TR[0]; t <= TR[1]; t++) line(g, [[X(t), L.y - 6], [X(t), L.y]], {color: C.know, width: 1.5, alpha: .8});
    for (let t = TR[0] - 10; t <= TR[1]; t++) if (lands(t) > TR[0] && lands(t) < TR[1]) line(g, [[X(lands(t)), foot], [X(lands(t)), foot + 7]], {color: C.hear, width: 1.5});
    for (const t of [a, b]) line(g, [[X(t), L.y], [X(t), Y(dist(t))]], {color: C.know, width: 1, dash: [2, 5], alpha: .8});
    bracket(g, xa, X(b), L.y - 11, true, `${F0} waves leave in 1.00 s`, C.know, L, 'T0');
    const free = bracket(g, end, X(lands(b)), foot + 13, false, `and arrive in ${(lands(b) - lands(a)).toFixed(2)} s`, C.hear, L, 'T');
    letter(g, 'tau', 'τ', xa - 6, L.y - 8, {color: C.know, align: 'right'});
    letter(g, 't', 't', end - 6, foot + 20, {color: C.hear, align: 'right'});
    if (foot - ya > 44) letter(g, 'R', 'R', a < -2 ? xa - 8 : xa + 7, (ya + foot) / 2 + 6, {color: C.you, align: a < -2 ? 'right' : 'left'});      // clear of "closest"
    if (end - xa > 44 && foot - ya > 44) letter(g, 'c', 'R/c', xa + 7, foot - 8, {color: C.soft});

    plane(g, xa - 1, ya - 1, Math.PI / 2 - Math.atan2(Y(dist(a - .5)) - Y(dist(a + .5)), X(1) - X(0)), {size: 30});
    pin(g, L.x, foot, {size: .9});
    const at = now.v > 60 ? 15 : 20, left = Math.abs(now.k + .5 - at) < 4;         // its name stands on the other side when the plane is there
    text(g, 'the plane', left ? X(-at) + 12 : X(at) - 12, Math.max(L.y + 16, Y(Math.min(top, dist(at))) - 8), {bold: true, align: left ? 'left' : 'right', halo: C.bg});
    dot(g, X(0), Y(now.d), 7, C.you, C.ink);
    // under the dot, on the side where the picked second isn't. With no room there: above it, where the curve is wide enough.
    const under = foot - Y(now.d) > 40, each = X(1) - X(0), side = now.k > -2 && now.k * each < 110 ? 'right' : 'left', wide = dist(52 / each);
    text(g, `closest: ${(now.d / 1000).toFixed(1)} km`, under ? X(0) + (side === 'left' ? 13 : -13) : X(0), under ? Y(now.d) + 24 : Math.min(Y(now.d) - 14, Y(wide) - 8),
      {color: C.you, bold: true, align: under ? side : 'center', halo: C.bg});
    if (free < X(TR[1]) - 38) text(g, 'time', X(TR[1]), foot + 38, {size: 12, color: C.soft, align: 'right'});
  }

  s.handle({
    label: 'Which second of sound', hint: true, cursor: 'ew-resize', at: () => B ? [B.X(now.k), B.Y(dist(now.k))] : [0, 0],
    value: () => now.k ? `${Math.abs(now.k)} seconds ${now.k < 0 ? 'before' : 'after'} the closest point` : 'at the closest point',
    move: a => set({k: Math.round(B.T(a))}), nudge: dx => set({k: now.k + dx}),
  });
  s.handle({
    label: 'Closest distance', cursor: 'ns-resize', at: () => B ? [B.X(0), B.Y(now.d)] : [0, 0],
    value: () => `${(now.d / 1000).toFixed(1)} kilometres`,
    move: (a, b) => set({d: B.F(b)}), nudge: (dx, dy, big) => set({d: now.d - dy * (big ? 400 : 50)}),
  });
  const point = key => { if (key !== lit) { lit = key; s.redraw(); } };
  for (const on of ['pointerover', 'click']) root.parentElement.addEventListener(on, e => point(e.target.closest?.('[data-s]')?.dataset.s || null));

  const near = slider({label: 'Closest distance', min: 100, max: 2500, step: 50, value: now.d, kind: 'you', write: a => `${(a / 1000).toFixed(1)} km`, change: a => set({d: a})});
  const speed = slider({label: 'Speed', min: 0, max: 160, step: 5, value: now.v, kind: 'know', write: a => `${a} m/s`, change: a => set({v: a})});
  const less = readout('The way changes by', 'you'), gap = readout('So they arrive in', 'hear'), makes = readout('You hear', 'hear');
  root.append(h('div', {class: 'readouts'}, less, gap, makes), tries([
    ['While it is coming', () => to(-9)], ['As it turns away', () => to(0)], ['Once it has passed', () => to(9)],
  ]), row(near, speed));

  function to(k) {
    cancelAnimationFrame(tween);
    const from = now.k, t0 = performance.now(), step = t => {
      const u = ease(clamp((t - t0) / 700, 0, 1));
      set({k: Math.round(mix(from, k, u))}, true);
      if (u < 1) tween = requestAnimationFrame(step);
    };
    tween = requestAnimationFrame(step);
  }
  function set(change, moving) {
    if (!moving) cancelAnimationFrame(tween);
    Object.assign(now, change);
    now.k = clamp(now.k, -15, 15); now.d = clamp(now.d, 100, 2500);
    near.value = now.d; speed.value = now.v;
    const R = dist(now.k), more = dist(now.k + 1) - R, T = 1 + more / SOUND, f = F0 / T;
    const sum = `1 ${more < 0 ? '−' : '+'} ${Math.abs(more).toFixed(0)}/${SOUND} = ${T.toFixed(2)}`;
    less.set(`${more > .5 ? '+' : ''}${signed(more)} m`, more < -.5 ? 'the last wave has less far to go' : more > .5 ? 'the last wave has further to go' : 'the same way for all');
    gap.set(`${T.toFixed(2)} s`, 'instead of 1.00 s');
    makes.set(`${f.toFixed(0)} Hz`, `${F0} waves in ${T.toFixed(2)} s`);
    live(root, {
      ladwhen: `${signed(now.k)} + ${R.toFixed(0)}/${SOUND} = ${signed(lands(now.k), 1)} s`, ladgap: `${sum} s`,
      ladrate: `${signed(more)} m/s`, ladtimes: sum, ladnote: `${F0} / ${T.toFixed(3)} = ${f.toFixed(0)} Hz`,
    });
    s.say(`Distance over time. ${F0} waves leave the plane within one second and arrive within ${T.toFixed(2)} seconds, so the microphone hears ${f.toFixed(0)} hertz.`);
    s.redraw();
  }
  set({});
}
