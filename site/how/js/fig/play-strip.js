// Chapter "play", below the map: the picture of the sound with the curves in it, and the scale that shows what luck can do.
import {C, text, line, dot} from '../lib/stage.js';
import {clamp, pass} from '../lib/physics.js';
import {LONG, soft, turn, predicted, reach, roomy} from './play-view.js';

const TITLES = {
  idle: 'What the microphone hears will be drawn here', record: 'What the microphone hears', clean: 'Steady notes taken out, hiss turned down',
  doubt: 'Points by pure luck, and for this place',
};

/** b: the box of the picture inside the stage of w x h pixels. */
export function drawStrip(g, run, b, w, h, small) {
  const {phase, u, picture} = run, [f0, f1] = picture ? picture.f : [45, 250], lines = predicted(run);
  const X = t => b.x + t / LONG * b.w, Y = f => b.y + (f1 - f) / (f1 - f0) * b.h, label = {size: 12, color: C.soft};
  g.fillStyle = C.bg; g.fillRect(0, b.y - 32, w, h - b.y + 32);
  const title = TITLES[phase] || (lines ? 'Pink: what these planes would sound like there' : 'Falling curves, found by the page');
  text(g, title, b.x, b.y - 11, {...label, size: small ? 12 : 13});
  if (phase === 'doubt' && run.best !== undefined) { drawLuck(g, b, run, u); return; }
  g.fillStyle = C.deep; g.fillRect(b.x, b.y, b.w, b.h);
  if (run.raw && phase !== 'idle') sound(g, run, b);
  if (run.curves?.length && !['idle', 'record', 'clean'].includes(phase)) curves(g, run, b, X, Y, lines, small);
  for (const f of [100, 200]) text(g, String(f), b.x - 6, Y(f), {...label, align: 'right', base: 'middle'});
  if (!small) text(g, 'Hz', b.x - 6, b.y + 6, {...label, align: 'right', base: 'middle'});
  for (const m of small ? [0, 10, 20] : [0, 5, 10, 15, 20]) {
    text(g, `${m} min`, X(m * 60), b.y + b.h + 7, {...label, align: m === 0 ? 'left' : m === 20 ? 'right' : 'center', base: 'top'});
  }
}

/** The picture itself: it slides in while recording, then the steady notes fade. A line runs along while it is played. */
function sound(g, {phase, u, front, raw, clean, playing}, b) {
  const recording = phase === 'record', seen = recording ? front : 1, cleaned = recording ? 0 : phase === 'clean' ? soft(u) : 1;
  g.imageSmoothingEnabled = true;
  if (cleaned < 1) g.drawImage(raw, 0, 0, Math.max(1, raw.width * seen), raw.height, b.x, b.y, b.w * seen, b.h);
  if (cleaned) { g.globalAlpha = cleaned; g.drawImage(clean, b.x, b.y, b.w, b.h); g.globalAlpha = 1; }
  const at = recording ? front : playing ? playing() : 0;
  if (at) line(g, [[b.x + b.w * at, b.y], [b.x + b.w * at, b.y + b.h]], {color: C.ink, width: 2});
}

// Where the number of a curve may go: beside point i of its 51, so many pixels right and down
const BESIDE = [[25, 12, -10], [25, -11, 12], [0, -11, 0], [50, 11, 0], [12, 6, -14], [38, -6, 14]];

/** The curves in blue, dim while nothing speaks for them, with their predictions in pink, and a number beside each. */
function curves(g, {phase, u, curves: found, found: search}, b, X, Y, lines, small) {
  const tracing = phase === 'trace', upTo = tracing ? u * (found.length + .4) : Infinity, left = tracing ? [] : search.left;
  const counted = left.slice(0, phase === 'cross' ? 1 + turn(u, left.length)[0] : undefined).map(l => l.curve);
  const drawn = found.map(c => Array.from({length: 51}, (_, i) => c.heard + reach(c) * (i / 25 - 1)).map(t => [X(t), Y(pass(t, c).f)]));
  g.save();
  g.beginPath(); g.rect(b.x, b.y, b.w, b.h); g.clip();
  drawn.forEach((all, j) => {
    const pts = all.slice(0, 1 + 50 * clamp(upTo - j, 0, 1));
    if (pts.length < 2) return;
    line(g, pts, {color: C.bg, width: 6, alpha: .8});
    line(g, pts, {color: tracing || counted.includes(j) ? C.hear : C.hearDim, width: 3});
    if (lines?.[j]) line(g, lines[j].map(([t, f]) => [X(t), Y(f)]), {color: C.you, width: 2.5});
  });
  g.restore();
  const taken = drawn.flatMap(p => p.filter((_, i) => i % 2 === 0));
  const inside = ([x, y]) => x > b.x + 8 && x < b.x + b.w - 8 && y > b.y + 9 && y < b.y + b.h - 8;
  drawn.forEach((p, j) => {
    const beside = BESIDE.map(([i, dx, dy]) => [p[i][0] + dx, p[i][1] + dy]).filter(inside), [x, y] = roomy(beside.length ? beside : [p[25]], taken, 13);
    if (upTo > j + .5) text(g, String(j + 1), x, y, {bold: true, size: small ? 13 : 15, align: 'center', base: 'middle', halo: C.bg});
  });
}

/** The best scores of the searches that can only find luck, and the score of this place, on one scale in the box b. */
export function drawLuck(g, b, {lucky, best}, u) {
  const most = Math.max(...lucky), mean = lucky.reduce((a, x) => a + x, 0) / lucky.length, y = b.y + b.h - 24, wide = clamp(b.h / 13, 8, 14);
  const lo = Math.min(best, ...lucky) - 4, hi = Math.max(best, most) + 1;
  const X = x => b.x + 14 + (x - lo) / (hi - lo) * (b.w - 28), at = (x, half) => clamp(x, b.x + half, b.x + b.w - half);
  const pile = x => Math.round(X(x) / wide), piles = new Map();
  for (const x of lucky) piles.set(pile(x), (piles.get(pile(x)) || 0) + 1);
  const high = Math.min(wide, (y - b.y - 26) / Math.max(...piles.values())), r = high * .4, seen = new Map();
  line(g, [[b.x, y], [b.x + b.w, y]], {color: C.line, width: 1.5});
  lucky.forEach((x, i) => {                                  // each search drops one dot on its pile, flatter where the pile gets high
    const on = clamp(u * 1.6 - i / lucky.length * .8, 0, 1), k = pile(x), n = seen.get(k) || 0;
    seen.set(k, n + 1);
    g.globalAlpha = on;
    g.fillStyle = C.soft;
    g.beginPath(); g.roundRect(k * wide - wide * .4, y - high * (n + .6) - 26 * (1 - on) - r, wide * .8, 2 * r, r); g.fill();
    g.globalAlpha = 1;
  });
  if (u > .5) text(g, `luck, ${most.toFixed(0)} at most`, at(X(mean), 58), y + 7, {size: 13, color: C.soft, align: 'center', base: 'top'});
  if (u > .7) {
    line(g, [[X(best), y - 8], [X(best), b.y + 20]], {color: C.you, width: 1.5});
    dot(g, X(best), y - 8, 7, C.you, C.ink);
    text(g, `this place, ${best.toFixed(0)}`, at(X(best), 52), b.y + 13, {size: 13, bold: true, color: C.you, align: 'center'});
  }
}
