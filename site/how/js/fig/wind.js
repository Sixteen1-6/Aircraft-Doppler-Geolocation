// Measuring one pitch: wind the wave around a circle so many times a second and look where its middle ends up.
import {stage, calm, C, text, line, dot, axes, arrow} from '../lib/stage.js';
import {row, choice, tries, h, pausing} from '../lib/ui.js';
import {clamp, mix, ease} from '../lib/physics.js';

const NOTES = [[84, .4, .6], [113, .58, 1]], F = [60, 150], M = 1500, FAR = 4;     // [hertz, strength, where it starts]; the middle is drawn FAR times out

export default function mount(root) {
  let f = calm.matches ? 113 : 62, seen = calm.matches ? [...F] : [62, 62], secs = .12, sweep = !calm.matches, wave, ring, curve, top = 1;

  const angle = i => 2 * Math.PI * f * (i / M) * secs;
  function sound() {                                          // the piece of sound, faded in and out by the window
    wave = Float32Array.from({length: M + 1}, (_, i) => {
      const t = i / M * secs, w = .5 - .5 * Math.cos(2 * Math.PI * i / M);
      return w * NOTES.reduce((sum, [n, a, p]) => sum + a * Math.sin(2 * Math.PI * n * t + p), 0);
    });
    curve = Array.from({length: 361}, (_, i) => { const q = mix(...F, i / 360); return [q, strength(q)]; });
    top = Math.max(...curve.map(p => p[1]));
  }
  function middle(q) {                                        // how far the wave pulls the middle out, in radii of the circle
    let x = 0, y = 0;
    for (let i = 0; i < M; i++) { const a = 2 * Math.PI * q * (i / M) * secs; x += wave[i] * Math.cos(a); y += wave[i] * Math.sin(a); }
    return [x / M, y / M];
  }
  const strength = q => Math.hypot(...middle(q));

  const box = h('div');
  root.append(box);
  let B = null;
  const s = stage(box, {ratio: 2.1, narrow: .74, auto: true, draw,
    label: 'Top left a short piece of sound, right the same piece wound around a circle, below how far its middle is from the centre for every winding speed.'});

  function draw(g, w, hh, t, dt) {
    const small = w < 560;
    if (sweep && dt) { f = Math.min(F[1], f + dt * (Math.min(...NOTES.map(n => Math.abs(n[0] - f))) < 5 ? 3.5 : 8)); seen[1] = Math.max(seen[1], f); if (f >= F[1]) settle(); else tell(); }
    const W = small ? {x: 14, y: 34, w: w - 28, h: hh * .13} : {x: 48, y: 40, w: w * .52 - 48, h: hh * .24};
    const P = small ? {x: 14, y: hh * .74, w: w - 28, h: hh * .26 - 36} : {x: 48, y: hh * .24 + 96, w: w * .52 - 48, h: hh * .76 - 96 - 50};
    const R = hh * (small ? .122 : .228), cx = small ? w - 14 - 1.98 * R : w * .775, cy = hh * (small ? .44 : .53);

    g.fillStyle = C.deep; g.fillRect(W.x, W.y, W.w, W.h);     // the piece of sound
    const step = Math.max(1, Math.floor(M / (W.w * 1.5))), pts = [], X = i => W.x + i / M * W.w, Y = i => W.y + W.h / 2 - wave[i] * W.h * .47;
    for (let i = 0; i <= M; i += step) pts.push([X(i), Y(i)]);
    line(g, [[W.x, W.y + W.h / 2], [W.x + W.w, W.y + W.h / 2]], {color: C.line, width: 1});
    line(g, pts, {color: C.hear, width: 1.8});
    text(g, small ? `${secs} s of an invented sound: two notes` : `${secs} seconds of an invented sound: two notes at once`, W.x, W.y - 11, {color: C.soft});

    dot(g, cx, cy, R, null, C.line);                          // the same, wound up
    const loop = i => { const a = angle(i), r = R * (1 + wave[i]); return [cx + r * Math.cos(a), cy + r * Math.sin(a)]; };
    ring = [];
    for (let i = 0; i <= M; i += secs > .2 ? 1 : 2) ring.push(loop(i));
    line(g, ring, {color: C.hear, width: 1.4, alpha: secs > .2 ? .55 : .8});
    const [mx, my] = middle(f), here = Math.floor((t * 150) % M);
    if (s.playing) { dot(g, X(here), Y(here), 5, C.ink, C.bg); dot(g, ...loop(here), 5, C.ink, C.bg); }
    dot(g, cx, cy, 3, C.ink);
    if (Math.hypot(mx, my) * R * FAR > 7) arrow(g, cx, cy, cx + mx * R * FAR, cy + my * R * FAR, {width: 3, head: 11});
    const turns = `${f.toFixed(0)} times`;
    if (small) ['wound up', turns, 'a second'].forEach((words, i) => text(g, words, W.x, cy - 14 + 19 * i, {color: i === 1 ? C.ink : C.soft, bold: i === 1}));
    else text(g, `wound up ${turns} a second`, cx, 29, {align: 'center', color: C.soft});

    const xs = small ? [60, 80, 100, 120, 140] : [60, 70, 80, 90, 100, 110, 120, 130, 140, 150];
    B = axes(g, {...P, tr: F, fr: [0, top * 1.12], xs, ys: [], grid: false, xName: small ? '' : 'times a second'});
    line(g, curve.filter(p => p[0] >= seen[0] - .2 && p[0] <= seen[1] + .2), {X: B.X, Y: B.Y, color: C.hear, width: 2.5});
    line(g, [[B.X(f), P.y], [B.X(f), P.y + P.h]], {color: C.line, width: 1});
    const far = 'How far the middle is from the centre', much = 'how much of this note is in there', beside = P.w > 470;
    text(g, small ? far : beside ? `${far}: ${much}` : `${far}:`, P.x, P.y - (small || beside ? 12 : 29), {color: C.soft});
    if (!small && !beside) text(g, much, P.x, P.y - 12, {color: C.soft});
    dot(g, B.X(f), B.Y(strength(f)), 8, C.ink, C.bg);
  }
  s.handle({
    at: () => B ? [B.X(f), B.Y(strength(f))] : [0, 0], label: 'Winding speed', hint: true, cursor: 'ew-resize', value: () => `${f.toFixed(0)} times a second`,
    move: x => to(B.T(x)),
    nudge: (dx, dy, big) => to(f + (dx || -dy) * (big ? 5 : .5)),
  });
  s.scrub((x, y, phase) => { if (B && phase !== 'end' && y > s.h * (s.w < 560 ? .72 : .34) && x < (s.w < 560 ? s.w : s.w * .55)) to(B.T(x)); });

  const say = h('figcaption', {'aria-live': 'polite'});
  const tell = () => {
    const near = NOTES.find(([n]) => Math.abs(n - f) < .3 / secs);
    const now = (near ? `The bumps pile up on one side and pull the middle with them: ${near[0]} hertz is in this sound.`
      : strength(f) > .3 * top ? 'The bumps lean to one side: there is a note close to this one.'
        : 'The bumps spread evenly around the circle, so the middle stays put: hardly anything of this note is in there.')
      + (secs < .1 ? ' But the piece is so short that the two notes melt into one hill.' : secs > .2 ? ' The piece is twice as long now, and the two hills are half as wide.' : '');
    if (say.textContent !== now) say.textContent = now;
  };
  function to(v) { sweep = false; f = clamp(v, ...F); seen = [Math.min(seen[0], f), Math.max(seen[1], f)]; tell(); s.redraw(); }
  function glide(goal) {
    sweep = false;
    const from = f, t0 = performance.now(), go = t => { const u = calm.matches ? 1 : ease(clamp((t - t0) / 1200, 0, 1)); to(mix(from, goal, u)); if (u < 1) requestAnimationFrame(go); };
    requestAnimationFrame(go);
  }
  const settle = () => { sweep = false; glide(113); };
  const piece = choice({label: 'Length of the piece', value: '0.12', options: [['0.06', '0.06 s'], ['0.12', '0.12 s'], ['0.24', '0.24 s']],
    change: v => { secs = +v; sound(); tell(); s.redraw(); }});
  root.append(row(piece, pausing(s),
    tries([['Wind it 84 times', () => glide(84)], ['100 times', () => glide(100)], ['113 times', () => glide(113)]])), say,
    h('figcaption', {}, 'The arrow shows which way the middle has moved. It is drawn four times as long as it is.'));
  sound();
  tell();
}
