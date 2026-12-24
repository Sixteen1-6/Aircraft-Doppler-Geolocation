// The real hour, before and after the cleaning, with a border between the two, and a hunt for the fifteen falling lines in it. A wide window
// shows the whole hour, and a magnifying glass follows the pointer. A narrow one shows a piece of it, large, as a film to slide, and below it
// the whole hour as a strip.
import {stage, calm, C, text, line, dot, tip, lut, colour} from '../lib/stage.js';
import {row, button, tries, says, tells, h} from '../lib/ui.js';
import {at, clamp, mix, ease, clock, median} from '../lib/physics.js';
import {glide, listen} from '../lib/sound.js';
import {json, hour} from '../lib/data.js';
import {stamp} from '../stamps.js';

export const NIGHT = [[0, 10, 40, 80], [.2, 12, 46, 91], [.4, 30, 82, 148], [.65, 110, 172, 243], [.85, 200, 226, 255], [1, 255, 255, 255]];
const GLOW = ['#0f3970', '#16498a'], STRONG = ['#134482', '#1d5aa8'], DULL = ['#24395c', '#31496f'];         // the light around a line: its edge, its middle
const PIECE = 320, FAST = 16;                                 // how many seconds a phone shows at once, and how much faster a line is played
const CLICK = matchMedia('(pointer: coarse)').matches ? 'tap' : 'click';
const SOLVED = 'The program takes it for a line of its own. But it leads straight into plane 1: the same plane, heard a little earlier.';
// The lines in the order of lines.json. Where each can be seen, in seconds from its middle, and what there is to say about it.
const LINES = [
  [-72, 100, 'One smooth fall, by more than an octave. The same plane also sounds at twice and three times that pitch, and those lines fall with it.'],
  [-48, 80, 'A long and gentle fall. It was slow, and far away.'],
  [-34, 26, 'High and thin, like a whistle.'],
  [-20, 30, 'High and thin, like a whistle.'],
  [-41, 50, 'The steps right before it are probably a boat that slows down.'],
  [-15, 16, 'Short and faint, right behind plane 2.'],
  [-37, 60, 'It was turning as it came by, and that gives its line a small hump.'],
  [-13, 22, 'Six lines at once. They fall, but then they hold still, more like an engine.'],
  [-46, 52, 'It goes down in little steps, like stairs, as an engine does when it is turned down.'],
  [-20, 34, 'High and thin, like a whistle.'],
  [-100, 76, 'The faintest of the five, in a tangle of other engines.'],
  [-80, 36, 'It goes down in little steps, like stairs, as an engine does when it is turned down.'],
  [-35, 1, SOLVED],
  [-11, 8, 'High, thin and steep, and in the recording hidden under the roar of a jet.'],
  [-22, 11, 'Short and faint, right behind plane 1.'],
];
const START = 12, ROARED = 13, EASY = [0, 1, 4, 2, 11, 8, 3, 9, 7, 6, 13, 10, 14, 5, 12];   // the start of plane 1; the one under a jet; the order for hints
// Other things in this hour: [from s, to s, from Hz, to Hz, name, what gives it away].
const OTHERS = [
  [0, 1130, 40, 79, 'a pump', 'That is a pump that switches between two notes. It jumps, then it holds still. A plane slides.'],
  [2940, 3600, 40, 79, 'a pump', 'That is a pump that switches between two notes. It jumps, then it holds still. A plane slides.'],
  [2596, 2652, 310, 850, 'music', 'That is music. Every one of these notes sits exactly on a piano key and dies away like a bell. Perhaps a phone.'],
  [3068, 3102, 300, 850, 'a horn', 'Three notes at once that start together and stop together: probably a horn.'],
  [3276, 3296, 300, 850, 'a horn', 'Three notes at once that start together and stop together: probably a horn.'],
  [2070, 2255, 100, 260, 'a boat', 'It stays level and then jumps: probably a boat that changes its speed. The line of plane 1 runs right through it.'],
  [2930, 3030, 95, 250, 'a boat', 'It stays level and goes down in steps: probably a boat that slows down. The line of plane 2 begins right behind it.'],
];
const HUMS = [101.2, 122, 136.8, 245, 360], LABELS = [[706, 730, 'a jet'], [330, 79, 'a pump'], [1240, 143, 'a hum'], [2012, 143, 'a hum'], [3140, 79, 'a pump']];

/** A piano keyboard standing on its end, from x to x + w: on this scale every key is equally high. on: the pitch of a pressed key. */
export function piano(g, x, w, Y, [low, high], on = 0) {
  const dark = k => [1, 3, 6, 8, 10].includes((k + 120) % 12), of = f => 69 + 12 * Math.log2(f / 440), edge = k => Y(440 * 2 ** ((k - 69) / 12));
  const from = Math.ceil(of(low)), to = Math.floor(of(high)), hit = on ? Math.round(of(on)) : null, top = Y(high), foot = Y(low);
  const key = (a, b, wide, color) => { const y = Math.max(top, edge(b)), z = Math.min(foot, edge(a)); g.fillStyle = color; g.fillRect(x, y + .5, wide, z - y - 1); };
  for (let k = from; k <= to; k++) if (!dark(k)) key(k - (dark(k - 1) ? 1 : .5), k + (dark(k + 1) ? 1 : .5), w, k === hit ? C.hear : '#a9bddb');
  for (let k = from; k <= to; k++) if (dark(k)) key(k - .5, k + .5, w * .62, k === hit ? C.hear : '#0a2348');
}

/** A small copy of a picture that keeps its thin lines: every point is the brightest of a block of a by b. */
function shrink(p, a, b) {
  const w = Math.floor(p.w / a), hh = Math.floor(p.h / b), px = new Uint8Array(w * hh);
  for (let y = 0; y < hh * b; y++) for (let x = 0; x < w * a; x++) {
    const k = Math.floor(y / b) * w + Math.floor(x / a), v = p.px[y * p.w + x];
    if (v > px[k]) px[k] = v;
  }
  return colour(px, w, hh, lut([[0, 10, 40, 80], [.42, 12, 46, 91], [.62, 34, 90, 160], [.85, 150, 198, 250], [1, 255, 255, 255]]));
}

/** How loud the high pitches are together, column by column: a roar sounds at all of them. */
function loud(p) {
  return Array.from({length: p.w}, (_, i) => { let sum = 0; for (let y = 0; y < 90; y += 2) sum += p.px[y * p.w + i]; return sum / 45; });
}

/** One of the fifteen: its moments and pitches (as a share of each of its tones), and how it sounds. */
export function heard(l, j, finds) {
  const [from, to, words] = LINES[j], p = l.plane ? l.passed[0] : null, pts = [];
  const way = p && {t: p[8].map(q => q[0]), g: p[8].map(q => q[1] + p[7])};
  const about = s => { let sum = 0; for (let k = -4; k <= 4; k++) sum += l.level[clamp(Math.round(s) + 100 + k, 0, 200)]; return sum / 9; };
  for (let s = from; s <= to; s += 2) pts.push([l.middle + s, Math.exp(((p ? at(way, s) : about(s)) - 90) * .005)]);
  const tones = l.tones.filter(([, strong]) => l.tones.length > 2 || strong > 5.5), low = finds.find(f => f[6] === j + 1)[3], timbre = [];      // line 10 has a stray one
  for (const [f, strong] of tones) timbre[Math.round(f / low) - 1] = strong / Math.max(...tones.map(q => q[1]));
  return {j, plane: l.plane, name: l.plane ? `Plane ${l.plane}` : '?', words, near: l.near, pts,
    tones: tones.map(q => q[0]), low, timbre: Array.from(timbre, a => a || 0), found: 0, lit: 0, fly: 1};
}

/** The brightest smooth path through the picture that runs past a column and a row: {sum: how bright, path: [[column, row], …]}. */
function follow(p, x, y, rx, ry) {
  const x0 = Math.max(0, x - 18), n = Math.min(p.w, x + 19) - x0, y0 = Math.max(0, y - 60), m = Math.min(p.h, y + 61) - y0;
  const v = (i, j) => p.px[(y0 + j) * p.w + x0 + i] - 135;                // noise stays below zero, so a path doesn't gain by running on into it
  const sweep = dir => {
    const best = new Float32Array(n * m), from = new Int16Array(n * m).fill(-1);
    for (let c = 0; c < n; c++) for (let i = dir > 0 ? c : n - 1 - c, j = 0; j < m; j++) {
      let top = 0;
      if (c) for (let q = Math.max(0, j - 4); q <= Math.min(m - 1, j + 4); q++) {
        const sum = best[(i - dir) * m + q] - 6 * Math.abs(q - j);
        if (sum > top) { top = sum; from[i * m + j] = q; }
      }
      best[i * m + j] = top + v(i, j);
    }
    return {best, from};
  };
  const before = sweep(1), after = sweep(-1);
  let top = {sum: -Infinity};
  for (let i = 0; i < n; i++) for (let j = 0; j < m; j++) {
    const far = ((x0 + i - x) / rx) ** 2 + ((y0 + j - y) / ry) ** 2, sum = before.best[i * m + j] + after.best[i * m + j] - v(i, j) - 60 * far;
    if (far <= 1 && sum > top.sum) top = {sum, i, j};
  }
  const path = [];
  for (let i = top.i, j = top.j; j >= 0; j = before.from[i-- * m + j]) path.unshift([x0 + i, y0 + j]);
  for (let i = top.i + 1, j = after.from[top.i * m + top.j]; j >= 0; j = after.from[i++ * m + j]) path.push([x0 + i, y0 + j]);
  return {sum: top.sum, path};
}

export default async function mount(root) {
  const [{lines: list}, {finds}, {others}] = await Promise.all(['lines.json', 'heard.json', 'planes.json'].map(json));
  const [raw, clean] = await Promise.all(['log-raw.webp', 'log.webp'].map(hour)), END = clean.end, FR = [clean.F(clean.h), clean.F(0)];
  const looks = {raw: colour(raw.px, raw.w, raw.h), clean: colour(clean.px, clean.w, clean.h, lut(NIGHT))}, tiny = shrink(clean, 3, 4);
  const lines = list.map((l, j) => heard(l, j, finds)), byTime = [...lines].sort((a, b) => a.near - b.near);
  const jets = others.filter(o => o.kind === 'jet' && o.d < 3000), roar = loud(raw), usual = median(roar);

  let u = .44, left = 2156 - .42 * PIECE, A = null, hint = null, chosen = null, thing = null, glass = null, key = 0, ride = null, own = 0, wiped = false;
  const box = h('div');
  root.append(box);
  root.classList.add('hold');
  const s = stage(box, {ratio: box.clientWidth < 900 ? 1.7 : 2.2, narrow: .76, draw, label: ''});

  // ---- the picture
  function layout(w, hh) {
    const small = w < 560;
    if (!small) return {small, P: {x: 74, y: 78, w: w - 98, h: hh - 112}, V: [0, END], tray: {x: w - 24, y: 14, each: Math.min(36, (w - 370) / 15), h: 38}};
    const O = {x: 12, y: hh - 54, w: w - 24, h: 44};
    return {small, O, P: {x: 46, y: 96, w: w - 58, h: O.y - 96 - 42}, V: [left, left + PIECE], tray: {x: w - 10, y: 39, each: (w - 20) / 15, h: 31}};
  }
  const sized = new Map();                                    // the whole hour at the size of the stage, so that it needn't be made smaller at every frame
  function whole(name, w, hh) {
    const k = Math.min(2, devicePixelRatio || 1), cw = Math.round(w * k), ch = Math.round(hh * k), old = sized.get(name);
    if (old?.width === cw && old.height === ch) return old;
    const cv = old || document.createElement('canvas'), g = cv.getContext('2d');
    cv.width = cw; cv.height = ch;
    g.imageSmoothingQuality = 'high';
    g.drawImage(looks[name], 0, 0, cw, ch);
    sized.set(name, cv);
    return cv;
  }
  function show(g, name, {P, V, small}, x0, x1, fine) {       // one of the two pictures, between two pixels
    if (x1 <= x0) return;
    g.save();
    g.beginPath(); g.rect(x0, P.y, x1 - x0, P.h); g.clip();
    g.imageSmoothingQuality = 'high';
    if (small || fine) g.drawImage(looks[name], V[0] / END * clean.w, 0, (V[1] - V[0]) / END * clean.w, clean.h, P.x, P.y, P.w, P.h);
    else g.drawImage(whole(name, P.w, P.h), P.x, P.y, P.w, P.h);
    g.restore();
  }
  function lights(g, B, width) {                              // what has been found, and what was tapped: the dark around a line is lit, and the line stays white
    g.save();
    g.beginPath(); g.rect(B.P.x, B.P.y, B.P.w, B.P.h); g.clip();
    g.globalCompositeOperation = 'lighten';
    for (const k of [0, 1]) {
      const wide = width * (k ? .55 : 1);
      for (const l of lines) if (l.found) for (const f of l.tones) {
        line(g, l.pts.slice(0, Math.ceil(l.lit * l.pts.length)), {X: B.X, Y: a => B.Y(a * f), width: wide, color: (l === chosen ? STRONG : GLOW)[k]});
      }
      if (thing?.pts) line(g, thing.pts, {X: B.X, Y: B.Y, width: wide, color: DULL[k]});
    }
    g.restore();
  }
  function scene(g, cut, width, fine) {
    show(g, 'raw', A, A.P.x, cut, fine);
    show(g, 'clean', A, cut, A.P.x + A.P.w, fine);
    lights(g, A, width);
  }
  const inside = t => t > A.V[0] && t < A.V[1], middle = l => (l.pts[0][0] + l.pts.at(-1)[0]) / 2;

  function draw(g, w, hh) {
    A = layout(w, hh);
    const {small, P, V} = A, cut = P.x + u * P.w, right = P.x + P.w, high = Math.log(FR[1] / FR[0]);
    Object.assign(A, {X: t => P.x + (t - V[0]) / (V[1] - V[0]) * P.w, T: x => V[0] + (x - P.x) / P.w * (V[1] - V[0]),
      Y: f => P.y + P.h - Math.log(f / FR[0]) / high * P.h, F: y => FR[0] * Math.exp((P.y + P.h - y) / P.h * high)});
    strip.el.hidden = !small;
    text(g, 'Find the falling lines', small ? 12 : 24, small ? 27 : 40, {size: small ? 19 : 23, head: true});
    const n = lines.filter(l => l.found).length;
    if (small) text(g, `${n} of 15`, w - 12, 27, {size: 15, bold: true, align: 'right'});
    else text(g, `${n} of 15`, A.tray.x - 15 * A.tray.each - 14, 39, {size: 15, bold: true, align: 'right', color: n ? C.ink : C.soft});
    scene(g, cut, small ? 14 : 15);
    sides(g, cut, right);
    names(g, cut);
    border(g, cut, w);
    if (small) below(g);
    shelf(g, small);
    if (glass && !small) lens(g, w, hh, cut);
  }
  function sides(g, cut, right) {                             // the scales: a keyboard for the pitch, the minutes below
    const {P, V, small} = A;
    piano(g, P.x - (small ? 15 : 23), small ? 13 : 20, A.Y, FR, key);
    for (const f of [50, 100, 200, 400, 800]) text(g, String(f), P.x - (small ? 20 : 29), A.Y(f), {size: 12, color: C.soft, align: 'right', base: 'middle'});
    text(g, 'Hz', P.x - (small ? 20 : 29), P.y + 26, {size: 12, color: C.soft, align: 'right', base: 'middle'});
    const [every, edge] = small ? [60, 14] : [600, 0];
    for (let t = Math.ceil((V[0] + edge) / every) * every; t <= V[1] - edge; t += every) {
      text(g, clock(t), A.X(t), P.y + P.h + 7, {size: 12, color: C.soft, align: 'center', base: 'top'});
    }
    g.save();                                                 // these names belong to the recording: the border wipes them away together with the thing
    g.beginPath(); g.rect(P.x, P.y, Math.min(cut, right) - P.x, P.h); g.clip();
    if (cut - P.x > 60) for (const [t, f, words] of LABELS) if (inside(t)) text(g, words, A.X(t), A.Y(f), {size: 13, halo: C.bg});
    g.restore();
  }
  function names(g, cut) {
    const {P, small} = A;
    for (const l of lines) if (l.found && l.lit > .9 && l.pts.at(-1)[0] > A.V[0] && l.pts[0][0] < A.V[1]) {
      const [t, f] = l.pts[0], words = l.plane ? `${l.name}, ${clock(l.near)}` : l === chosen ? clock(l.near) : '?', half = words.length * 4.1 + 4;
      const left = cut < P.x + P.w * .2 ? cut : P.x, x = clamp(A.X(t), left + half, P.x + P.w - half), y = Math.max(P.y + 16, A.Y(f * Math.max(...l.tones)) - 12);
      text(g, words, x, y, {bold: true, size: small ? 12 : 13, align: 'center', halo: C.bg});
    }
    if (hint) {
      const pts = hint.pts, f = hint.tones.length > 3 ? hint.tones[1] : hint.tones[0], x0 = A.X(pts[0][0]) - 16, x1 = A.X(pts.at(-1)[0]) + 16;
      const y0 = Math.max(P.y + 3, A.Y(f * Math.max(...pts.map(p => p[1]))) - 14), y1 = Math.min(P.y + P.h - 3, A.Y(f * Math.min(...pts.map(p => p[1]))) + 14);
      g.strokeStyle = C.ink; g.lineWidth = 1.5; g.setLineDash([6, 6]);
      g.beginPath(); g.roundRect(x0, y0, x1 - x0, y1 - y0, 10); g.stroke();
      g.setLineDash([]);
    }
    if (ride) for (const f of ride.tones) if (inside(ride.t)) dot(g, A.X(ride.t), A.Y(f), 5, C.ink, C.bg);
    if (thing && inside(thing.t)) {
      const x = A.X(thing.t), y = A.Y(thing.f);
      if (!thing.pts) dot(g, x, y, 9, null, C.ink);
      tip(g, thing.name, x, y, {w: P.x + P.w});
    }
    if (cut - P.x > 86) text(g, 'as recorded', cut - 10, P.y - 9, {align: 'right', color: C.soft});
    if (P.x + P.w - cut > 60) text(g, 'cleaned', cut + 10, P.y - 9);
  }
  function border(g, cut, w) {
    const {P} = A, y = P.y + P.h * .3, grip = clamp(cut, 20, w - 20);
    line(g, [[cut, P.y - 4], [cut, P.y + P.h]], {width: 2});
    dot(g, grip, y, 17, C.ink);
    g.fillStyle = C.bg;
    for (const k of [-1, 1]) { g.beginPath(); g.moveTo(grip + k * 12, y); g.lineTo(grip + k * 5, y - 6); g.lineTo(grip + k * 5, y + 6); g.fill(); }
  }
  function below(g) {                                         // on a phone: the whole hour as a strip, and rays from the box on it to the piece above
    const {O, P, V} = A, a = O.x + V[0] / END * O.w, b = O.x + V[1] / END * O.w, foot = P.y + P.h;
    g.drawImage(tiny, O.x, O.y, O.w, O.h);
    g.save();
    g.beginPath(); g.rect(O.x, O.y, O.w, O.h); g.clip();
    g.globalCompositeOperation = 'lighten';
    for (const l of lines) if (l.found) for (const f of l.tones) {
      line(g, l.pts, {X: t => O.x + t / END * O.w, Y: v => O.y + (A.Y(v * f) - P.y) / P.h * O.h, width: 4, color: STRONG[1]});
    }
    g.restore();
    g.fillStyle = '#0a285066'; g.fillRect(O.x, O.y, a - O.x, O.h); g.fillRect(b, O.y, O.x + O.w - b, O.h);
    g.fillStyle = '#ffffff10';
    g.beginPath(); g.moveTo(P.x, foot); g.lineTo(P.x + P.w, foot); g.lineTo(b, O.y); g.lineTo(a, O.y); g.fill();
    g.strokeStyle = C.ink; g.lineWidth = 2; g.strokeRect(a, O.y - 1, b - a, O.h + 2);
    const hidden = lines.filter(l => !l.found), here = hidden.filter(l => inside(l.near)).length, words = hidden.length ? `${here || 'nothing'} hidden here` : 'the whole hour';
    text(g, words, clamp((a + b) / 2, O.x + 64, O.x + O.w - 64), O.y - 7, {size: 12, bold: !!here, color: here ? C.ink : C.soft, align: 'center', halo: C.bg});
  }
  function shelf(g, small) {                                  // a place for each line, in the order of time: what has been found lies there in its own hand
    const {x, y, each, h: high} = A.tray;
    byTime.forEach((l, i) => {
      const x0 = x - (15 - i) * each, mid = x0 + each / 2, up = high - 14, long = l.pts.at(-1)[0] - l.pts[0][0], wide = (each - 8) * Math.sqrt(long / 176);
      g.fillStyle = l === chosen && l.fly >= 1 ? '#ffffff38' : '#ffffff12';
      g.beginPath(); g.roundRect(x0 + 1.5, y - 4, each - 3, high + 7, 4); g.fill();
      if (!l.found) return;
      const f = Math.min(...l.tones), e = ease(l.fly), to = ([t, a]) => [mid + ((t - l.pts[0][0]) / long - .5) * wide, y + up / 2 - Math.log(a) / .95 * up];
      line(g, l.pts.map(p => { const [a, b] = to(p); return [mix(A.X(p[0]), a, e), mix(A.Y(p[1] * f), b, e)]; }), {width: mix(3, 1.8, e), color: C.hear});
      if (l.fly >= 1) text(g, l.plane ? String(l.plane) : '?', mid, y + high, {size: 12, bold: !!l.plane, align: 'center', color: l.plane ? C.ink : C.soft});
    });
  }
  function lens(g, w, hh, cut) {                              // a magnifying glass over the picture
    const [x, y, touched] = glass, {P} = A, r = Math.min(112, hh * .21), kx = 4.6, ky = 2.3;       // it stretches the time more, as the piece on a phone does
    if (x < P.x || x > P.x + P.w || y < P.y || y > P.y + P.h) return;
    const cx = clamp(x, r + 4, w - r - 4), cy = clamp(touched ? y - r - 30 : y, r + 4, hh - r - 4);
    g.save();
    g.beginPath(); g.arc(cx, cy, r, 0, 7); g.fillStyle = C.bg; g.fill(); g.clip();
    g.translate(cx, cy); g.scale(kx, ky); g.translate(-x, -y);
    scene(g, cut, 6, true);
    g.restore();
    dot(g, cx, cy, r, null, C.ink);
    if (Math.hypot(cx - x, cy - y) > 4) dot(g, cx, cy, 5, null, '#ffffff8c');                      // near an edge the pointer isn't in the middle of the glass
    text(g, `${clock(A.T(x))}, ${A.F(y).toFixed(0)} Hz`, cx, cy + r - 15, {align: 'center', halo: C.bg});
    if (thing && Math.abs(A.X(thing.t) - x) < r / kx && Math.abs(A.Y(thing.f) - y) < r / ky) text(g, thing.name, cx, cy - r + 28, {bold: true, align: 'center', halo: C.bg});
  }

  // ---- moving things
  const run = (ms, f, then) => {
    const t0 = performance.now(), go = now => {
      const v = calm.matches ? 1 : clamp((now - t0) / ms, 0, 1);
      if (f(v) === false) return;
      s.redraw();
      if (v < 1) requestAnimationFrame(go); else then?.();
    };
    requestAnimationFrame(go);
  };
  let trip = 0;
  function travel(edge, middle, then) {                       // the border, and on a phone the piece shown
    const a = u, b = left, c = clamp(middle - PIECE / 2, 0, END - PIECE), mine = ++trip;
    if (edge < u) wiper.el.classList.remove('hint');
    run(900, v => { if (mine !== trip) return false; u = mix(a, edge, ease(v)); left = mix(b, c, ease(v)); }, then);
  }
  const wiper = s.handle({
    at: () => A ? [clamp(A.P.x + u * A.P.w, 20, s.w - 20), A.P.y + A.P.h * .3] : [0, 0],
    label: 'The border between the recording and the cleaned picture', hint: true, cursor: 'ew-resize',
    value: () => `${Math.round(u * 100)} percent from the left`,
    move: x => { trip++; u = clamp((x - A.P.x) / A.P.w, 0, 1); wipe(); },
    nudge: (dx, dy, big) => { u = clamp(u + (dx || -dy) * (big ? .1 : .02), 0, 1); wipe(); },
  });
  const slide = t => { trip++; left = clamp(t, 0, END - PIECE); };
  const strip = s.handle({
    at: () => A?.O ? [A.O.x + (left + PIECE / 2) / END * A.O.w, A.O.y + A.O.h / 2] : [-99, -99], label: 'The piece of the hour that is shown', cursor: 'ew-resize',
    value: () => `from ${clock(left)} to ${clock(left + PIECE)}`,
    move: x => slide((x - A.O.x) / A.O.w * END - PIECE / 2),
    nudge: (dx, dy, big) => slide(left + (dx || -dy) * (big ? PIECE : 30)),
  });
  let from = null, slid = false;                              // a finger slides the film, and it runs on a little; or it puts the box somewhere else
  s.scrub((x, y, phase) => {
    if (!A?.small) return;
    const now = performance.now();
    if (phase === 'start') { from = {x, left, box: y > A.O.y - 22, last: [now, x], v: 0}; slid = false; trip++; }
    if (!from) return;
    if (from.box) { if (phase !== 'end') { slide((x - A.O.x) / A.O.w * END - PIECE / 2); slid = true; } return; }
    if (Math.abs(x - from.x) > 5) slid = true;
    if (phase === 'move' && slid) {
      const dt = now - from.last[0];
      if (dt > 8) { from.v = mix(from.v, (x - from.last[1]) / dt, .6); from.last = [now, x]; }
      slide(from.left - (x - from.x) / A.P.w * PIECE);
    } else if (phase === 'end' && slid && now - from.last[0] < 60 && !calm.matches) {
      const v = from.v / A.P.w * PIECE, a = left, mine = ++trip;
      run(900, q => { if (mine !== trip) return false; left = clamp(a - v * 320 * (1 - (1 - q) ** 3), 0, END - PIECE); });
    }
  });
  s.canvas.style.cursor = 'crosshair';
  let away = null;                                            // where the last line was found: the glass stays away from there, to let it be seen
  s.hover((x, y) => {
    if (x === null || (away && Math.hypot(x - away[0], y - away[1]) > 40)) away = null;
    glass = x === null || away ? null : [x, y, touched];
    key = x !== null && A && !A.small && x > A.P.x - 24 && x < A.P.x + A.P.w && y > A.P.y && y < A.P.y + A.P.h ? A.F(y) : 0;
  });
  let touched = false;
  s.canvas.addEventListener('pointerdown', e => { touched = e.pointerType === 'touch'; }, true);

  // ---- the hunt
  let said = '';
  const say = says(), who = h('a', {href: '#suspects'}, 'Who flew past just then?');
  const tell = (words, ask = false) => {
    if (words === said) return;
    said = words;
    say.replaceChildren(words, ...ask ? [' ', who] : []);
  };
  function wipe() {
    if (wiped || u > .12) return;
    wiped = true;
    const how = A.small ? `Slide the film, and ${CLICK}` : CLICK[0].toUpperCase() + CLICK.slice(1);
    tell(`The hums and the upright stripes are gone, and most of the pump. What is left is what moves. ${how} where a smooth line falls.`);
  }
  function choose(l, first = false) {
    chosen = l; thing = null;
    const known = l.plane || l.j === START, name = l.plane ? `Plane ${l.plane}, at ` : '', last = first && lines.every(q => q.found);
    tell(`${name}${clock(l.near)}. ${l.words}${known ? '' : ' No small plane explains it.'}${last ? ' That was the last one.' : ''}`, !known);
    controls();
  }
  function find(l, byHand) {
    const first = !l.found;
    l.found = 1;
    if (hint === l) hint = null;
    choose(l, first);
    if (!first) return;
    if (byHand && ++own === 5) stamp('lines', 900);
    l.lit = 0; l.fly = 0;
    run(800, v => { l.lit = ease(v); }, () => run(700, v => { l.fly = v; }));
  }
  function nearest(x, y) {                                    // the line under the pointer, or near a finger; one that isn't found yet comes first
    const reach = touched ? 24 : 12;
    let best = {d: Infinity};
    for (const l of lines) for (const f of l.tones) for (const [t, a] of l.pts) {
      const far = Math.hypot(A.X(t) - x, A.Y(a * f) - y), d = far + (l.found ? 8 : 0);
      if (far < reach && d < best.d) best = {d, l};
    }
    return best.l?.j === START && !lines[0].found ? lines[0] : best.l;
  }
  function other(t, f, x) {                                   // no falling line here: what else is it?
    const before = x < A.P.x + u * A.P.w, column = clamp(Math.floor(raw.X(t)), 0, raw.w - 1), px = A.small ? 14 : 12;
    const p = follow(clean, column, clamp(Math.round(clean.Y(f)), 0, clean.h - 1), px / (A.X(2) - A.X(0)), px / (A.Y(1) - A.Y(1.01)));
    const known = OTHERS.find(o => t >= o[0] && t <= o[1] && f >= o[2] && f <= o[3]), jet = jets.find(o => Math.abs(o.t - t) < 26);
    const pts = p.sum > 130 + clean.Y(f) * .6 && p.path.length > 3 ? p.path.map(([a, b]) => [clean.T(a + .5), clean.F(b + .5)]) : null;
    if (before && HUMS.some(q => Math.abs(q / f - 1) < .02)) {
      return {name: 'a hum', words: 'This one holds still for most of the hour: some machine that hums. The note of a passing plane falls.'};
    }
    if (known && (pts || known[4] === 'music' || known[4] === 'a horn')) return {name: known[4], words: known[5], pts};
    if (before && roar[column] > usual + 22) {
      if (!jet) return {name: 'a short noise', words: 'A noise with every pitch in it at once: the wind, a bump or a voice.'};
      const more = Math.abs(jet.t - lines[ROARED].near) < 9 && !lines[ROARED].found ? ' Clean it, and look again.' : '';
      return {name: 'a jet', words: `A roar: every pitch at once. A jet passed ${(jet.d / 1000).toFixed(1)} kilometres away just then, by a check made for this page.${more}`};
    }
    if (!pts) return {name: 'only hiss', words: `Only hiss here.${lines.every(l => l.found) ? '' : ' Look for a smooth line that falls, like a stretched S.'}`};
    const rows = Math.log(pts.at(-1)[1] / pts[0][1]) * 100;
    if (Math.abs(rows) < 3) return {name: 'holds still', pts, words: 'This one holds still: a machine that runs evenly. The note of a passing plane falls.'};
    if (rows > 0) return {name: 'climbs', pts, words: 'This one climbs: probably an engine speeding up. The note of a plane that flies past goes down.'};
    return {name: 'falls a little', pts, words: 'It falls, but it is too short, too faint or too crooked to count as a passing plane.'};
  }
  function touch(x, y, hunting = true) {
    const t = A.T(x), f = A.F(y), near = hunting && nearest(x, y), under = near && !near.found && near.j === ROARED && x < A.P.x + u * A.P.w, l = !under && near;
    if (l) { find(l, true); return true; }
    const o = other(t, f, x), p = o.pts?.reduce((a, b) => Math.abs(b[0] - t) < Math.abs(a[0] - t) ? b : a);
    thing = {...o, t: p ? p[0] : t, f: p ? p[1] : f};
    chosen = null;
    tell(o.words);
    controls();
    return false;
  }
  s.tap((x, y) => {
    if (!A || slid) return;
    const {P, tray} = A, kept = y > tray.y - 6 && y < tray.y + tray.h + 6 && byTime[15 - Math.ceil((tray.x - x) / tray.each)];
    if (kept?.found) { choose(kept); if (A.small) travel(u, middle(kept)); return; }
    if (y < P.y || y > P.y + P.h || x > P.x + P.w || x < P.x - 24) return;
    if (x < P.x) { key = A.F(y); glide([[0, key, 1], [.9, key, .05]], {timbre: 'engine'}); return; }
    if (touch(x, y)) { away = [x, y]; glass = null; }
  });

  // ---- the controls
  const hear = listen('Hear it', () => {                      // the course of what is chosen as a tone, and dots that ride along on its lines
    const {pts, tones, low, timbre} = chosen || {pts: thing.pts, tones: [1], low: 1, timbre: ['music', 'a horn'].includes(thing.name) ? 'pure' : 'engine'};
    const [a] = pts[0], b = pts.at(-1)[0], mid = chosen?.near ?? (a + b) / 2, mine = {t: a, tones: []}, t0 = performance.now() + 60;
    const curve = pts.map(([t, f]) => [(t - a) / FAST, 2 * low * f, .35 + .65 * Math.exp(-(((t - mid) / 45) ** 2))]);
    glide(curve, {timbre, volume: .3, done: () => { if (ride === mine) { ride = null; s.redraw(); } }});
    if (calm.matches) return;
    ride = mine;
    const course = {t: pts.map(p => p[0]), g: pts.map(p => p[1])}, go = now => {
      if (ride !== mine) return;
      mine.t = clamp(a + (now - t0) / 1000 * FAST, a, b);
      mine.tones = tones.map(f => f * at(course, mine.t));
      s.redraw();
      requestAnimationFrame(go);
    };
    requestAnimationFrame(go);
  });
  const help = button('Give me a hint', () => {
    if (hint) { find(hint, false); return; }
    const open = EASY.map(j => lines[j]).filter(l => !l.found), l = (A.small && open.find(q => inside(q.near))) || open[0];
    hint = l; thing = null; chosen = null; glass = null;
    travel(A.small ? .06 : Math.min(u, Math.max(0, l.pts[0][0] / END - .05)), middle(l));
    tell(l.j === START ? 'This one lies inside a line that you have found already. Try its beginning.'
      : `There is one in the dashed box, at ${clock(l.near)}. Can you see its line?`);
    controls();
  });
  const all = button('Show all fifteen', () => {
    const over = lines.every(l => l.found);
    hint = thing = chosen = glass = null;
    for (const l of lines) { l.found = over ? 0 : 1; l.fly = l.lit = 1; }
    if (over) own = 0; else travel(A.small ? .06 : 0, left + PIECE / 2);
    tell(over ? 'All hidden again.' : 'Here are all fifteen. The five with a number are planes that come back later on this page. Pick one to read what is known about it.');
    controls();
  }, {main: true});
  function controls() {
    const done = byTime.filter(l => l.found), over = done.length === 15;
    const list = done.length ? `${done.length} found: ${done.map(l => clock(l.near)).join(', ')}` : 'None found yet';
    s.say(`The whole hour as pitch against time, with fifteen falling lines hidden in it. ${list}.`);
    hear.disabled = !(chosen || thing?.pts?.length > 3);
    help.disabled = over;
    help.textContent = hint ? 'Show me this one' : 'Give me a hint';
    all.textContent = over ? 'Hide them again' : 'Show all fifteen';
    s.redraw();
  }
  const visit = (t, f) => () => {                             // goes to one of the other things and taps it
    hint = null;
    travel(A.small ? .06 : Math.min(u, t / END - .06), t, () => { touch(A.X(t), A.Y(f), false); if (!A.small) glass = [A.X(t), A.Y(f), false]; s.redraw(); });
  };
  root.append(tells(say), row(hear, help, all),
    tries([['An engine speeding up', visit(3180, 175)], ['The pump', visit(3482, 73.9)], ['Somebody’s music', visit(2640, 391.5)]]),
    h('figcaption', {}, 'The cleaning takes away what sounds for more than half of a minute and a half, and what sounds at all neighbouring pitches at once.',
      ' “Hear it” plays the course of a line as a tone, sixteen times faster and an octave higher.'));
  tell(`Drag the border to the left and clean the picture. Then look for smooth lines that fall, like a stretched S, and ${CLICK} them.`);
  controls();
}
