// How does the program find a line in the first place? With stencils: the curve that a passing plane draws, cut out once for its note
// and once for every multiple of it. The reader slides one over the real hour. Then the program's own finds come, forwards and,
// to see how far luck gets, backwards. The measure is that of flyby/templates.py, on the page's coarser picture of the hour.
import {stage, C, calm, text, line, dot, lut, colour} from '../lib/stage.js';
import {row, button, slider, tries, readout, says, tells, h} from '../lib/ui.js';
import {SOUND, pass, clamp, mix, ease, clock, median} from '../lib/physics.js';
import {hour, json} from '../lib/data.js';

const TEETH = 12, PIECES = 5, FEE = 2;                         // slots of a stencil, pieces of a slot, and what a slot must bring to count
const steps = (a, b, n) => Array.from({length: n}, (_, i) => a * (b / a) ** (i / (n - 1)));
const SPEEDS = steps(30, 150, 16), FALLS = steps(.15, 20, 34);
/** The box of stencils, [speed, closest distance]: every speed with every fall, if the plane passes at 150 m to 8 km. */
const BOX = SPEEDS.flatMap(v => FALLS.map(k => [v, v * v / k]).filter(([, d]) => d >= 150 && d <= 8000).reverse());
const START = BOX.find(([v, d]) => v > 105 && v * v / d < 3.6);           // the one that the reader gets first
const WHO = [, 'a Pilatus PC-12', 'a King Air 350', 'a Piper Twin Comanche', 'a Cessna Caravan', 'a Robinson R44 helicopter'];
const FIRST = 'Twelve slots, all of the same shape: one for the plane’s own note, the others for its multiples. '
  + 'Slide them over the falling line until light comes through.';

/** The stencil for planes that pass at speed v and closest distance d. For every moment s around the closest one: up, how many rows of 1 % its
 *  slots lie above the note; wide, how far they are cut open, as loud as the plane is then; and piece, which of the five it belongs to.
 *  spans: from when to when each piece goes. */
function cut(v, d) {
  const fall = v * v / d, step = fall >= 3.4 ? .5 : fall >= 1.7 ? 1 : 2, c = {v, d, s: [], up: [], wide: [], piece: [], usual: null};
  for (let s = -120; s <= 120; s += step) {
    const u = v * s / d;
    if (Math.abs(u) > 2 && Math.abs(s) > 8) continue;
    c.s.push(s); c.up.push(100 * Math.log(pass(s + d / SOUND, {v, d}).f)); c.wide.push(1 / (1 + u * u));
  }
  const squares = c.wide.reduce((a, w) => a + w * w, 0);
  c.wide.reduce((a, w) => { c.piece.push(Math.min(PIECES - 1, Math.floor(a / squares * PIECES))); return a + w * w; }, 0);
  c.spans = Array.from({length: PIECES}, (_, p) => [c.s[c.piece.indexOf(p)] - step / 2, c.s[c.piece.lastIndexOf(p)] + step / 2]);
  c.reach = c.s.at(-1);
  return c;
}
const strength = z => z.reduce((sum, v) => sum + Math.max(v * v / 2 - FEE, 0), 0);
const nearest = (list, x) => list.reduce((best, y, i) => Math.abs(Math.log(y / x)) < Math.abs(Math.log(list[best] / x)) ? i : best, 0);
const count = n => (+n.toPrecision(2)).toLocaleString('en-GB');
const ms = v => `${v.toFixed(0)}\u00a0m/s`, km = d => `${(d / 1000).toFixed(d < 1000 ? 2 : 1)}\u00a0km`;
const often = x => x < 1e-6 ? 'not once in a million such hours' : x < .67 ? `about once in ${count(1 / x)} such hours`
  : x < 1.5 ? 'about once in such an hour' : `about ${count(x)} times in such an hour`;

export default async function mount(root) {
  const [P, {finds: found, before, after}, {lines}, {planes}] = await Promise.all([hour('log.webp'), json('heard.json'), json('lines.json'), json('planes.json')]);
  const N = P.w, H = P.h;
  const rowOf = f => H - P.Y(f), hertz = r => P.F(H - r);                      // pitch as rows of 1 % above the picture's lowest
  const finds = found.map(([t, v, fall, note, strong, back, k, need, luck]) => ({t, v, d: v * v / fall, r: rowOf(note), strong, back, need, luck, line: lines[k - 1],
    plane: lines[k - 1]?.plane, grown: 0}));                // grown: how much of its bar stands
  const sides = [finds.filter(f => !f.back), finds.filter(f => f.back)], list = () => sides[+(dir < 0)];

  // ---- the hour: levels (0 to 255) by moment and row, and two canvases of it, one for the magnified part and one for the strip
  const NOTHING = 40, px = new Uint8Array(N * H), fresh = new Uint8Array(N * H), at = (x, r) => px[x * H + r];
  const wide = h('canvas', {width: N, height: H}), slim = h('canvas', {width: N / 2, height: H / 2});
  const CLEAR = lut([[0, 10, 40, 80], [.2, 12, 46, 91], [.4, 30, 82, 148], [.65, 110, 172, 243], [.85, 200, 226, 255], [1, 255, 255, 255]]);
  const STRONG = lut([[0, 10, 40, 80], [.34, 12, 46, 91], [.55, 36, 94, 166], [.8, 150, 198, 250], [1, 255, 255, 255]]);
  const brightest = (x, r) => Math.max(at(2 * x, 2 * r), at(2 * x + 1, 2 * r), at(2 * x, 2 * r + 1), at(2 * x + 1, 2 * r + 1));
  function paint(cv, x0, x1, level, table) {
    const w = x1 - x0, v = new Uint8Array(w * cv.height);
    for (let y = 0, i = 0; y < cv.height; y++) for (let x = x0; x < x1; x++) v[i++] = level(x, cv.height - 1 - y);
    cv.getContext('2d').drawImage(colour(v, w, cv.height, table), x0, 0);
  }
  let version = 0;                                             // goes up whenever something is painted over
  function repaint(from, to) {                                // these columns have changed
    version++;
    const a = Math.max(0, from) & ~1, b = Math.min(N, to + 1) & ~1;
    if (b > a) { paint(wide, a, b, at, CLEAR); paint(slim, a / 2, b / 2, brightest, STRONG); }
  }
  for (let x = 0; x < N; x++) for (let r = 0; r < H; r++) fresh[x * H + r] = P.px[(H - 1 - r) * N + x];
  px.set(fresh);
  repaint(0, N);
  const copies = [wide, slim].map(cv => { const c = h('canvas', {width: cv.width, height: cv.height}); c.getContext('2d').drawImage(cv, 0, 0); return c; });
  function whole() {                                           // everything is there again
    version++;
    px.set(fresh);
    [wide, slim].forEach((cv, i) => cv.getContext('2d').drawImage(copies[i], 0, 0));
  }

  // ---- the measure
  let dir = 1, face = 1, deep = 0, large = 0;                  // 1: the hour runs forwards, -1: backwards. face goes from one to the other while it turns
  const five = new Float64Array(PIECES), box = new Map();
  const stencil = (v, d) => { const k = `${v} ${d} ${dir}`; if (!box.has(k)) box.set(k, cut(v, d)); return box.get(k); };
  /** What falls through the slot at row r when the stencil lies at moment t: its five pieces. */
  function through(c, t, r) {
    five.fill(0);
    for (let i = 0; i < c.s.length; i++) {
      const x = Math.floor((t + dir * c.s[i]) / 2), y = r + c.up[i] - .5, k = Math.floor(y);
      if (x < 0 || x >= N || k < 0 || k + 1 >= H) continue;
      const a = px[x * H + k], b = px[x * H + k + 1];
      five[c.piece[i]] += c.wide[i] * (a + (y - k) * (b - a) - NOTHING);
    }
    return five;
  }
  const all = p => p[0] + p[1] + p[2] + p[3] + p[4];
  /** What a slot of this stencil collects anywhere in the hour: for every eighth row the middle size at sixty moments. */
  function usual(c) {
    const at60 = r => Array.from({length: 60}, (_, k) => Math.abs(all(through(c, 60 * k + 30, r))));
    const rough = Array.from({length: Math.ceil(H / 8)}, (_, i) => 1.48 * median(at60(8 * i + 4)));
    return rough.map((v, i) => (rough[Math.max(0, i - 1)] + 2 * v + rough[Math.min(rough.length - 1, i + 1)]) / 4 + 1e-9);
  }
  /** Every slot's light in steps of what is usual. A slot gets no more than five times its middle piece: what only crosses it doesn't count. */
  function teeth(c, t, r) {
    const z = [];
    c.usual ||= usual(c);
    for (let n = 1; n <= TEETH; n++) {
      const y = r + 100 * Math.log(n), k = clamp((y - 4) / 8, 0, c.usual.length - 1.001), i = Math.floor(k);
      if (y >= H) break;
      const p = through(c, t, y), sum = all(p);
      z.push(Math.max(0, Math.min(sum, PIECES * p.sort()[2])) / mix(c.usual[i], c.usual[i + 1], k - i));
    }
    return z;
  }
  /** The best of the spots around t and r, reach seconds and rows away: {sum, z, t, r}. */
  function brightestNear(c, t, r, reach, high, step, lift, slack = 0) {
    let best = {sum: -1};
    for (let a = -reach; a <= reach; a += step) for (let b = -high; b <= high; b += lift) {
      const x = t + a, y = clamp(r + b, LOW, HIGH), z = teeth(c, x, y), sum = strength(z);
      if (sum - slack * Math.hypot(a, b) > best.sum) best = {sum, z, t: x, r: y};
    }
    return best;
  }

  // ---- what is where: the stencil card, and the middle of the magnified part, mid
  const LOW = rowOf(36), HIGH = rowOf(330), NOTE = rowOf(112.6);
  let card, mid, now = {z: [], sum: 0}, S, V;                  // now: the light that comes through. S, V: where the strip and the magnified part are
  let act = null, quick = false, turning = false;              // act: a movement that is running. quick: every stencil in turn
  let chosen = null, sits = false, held = false, hint = '';    // chosen: a find to talk about. sits: the stencil lies on it. hint: what to say about a try
  const place = (t, r, v, d) => { card = {t, r, c: stencil(v, d)}; sits = false; };
  const beside = f => Math.abs(f.t - card.t) < 20;
  function home() { place(2030, NOTE + 14, ...START); mid = 2125; chosen = null; hint = FIRST; }

  const host = h('div');
  root.append(host);
  root.classList.add('hold');
  const s = stage(host, {ratio: 1.66, narrow: .7, draw, label: ''});
  home();

  // ---- the picture
  function plan(w, hh) {
    const small = w < 560, x = small ? 10 : 16, W = w - 2 * x, bars = small ? 48 : clamp(hh * .105, 46, 74), high = small ? 84 : clamp(hh * .17, 74, 118);
    const room = bars * (1 + .5 * large);                      // above the strip; up, down: how high the bars may get, and top: how strong a find has to be for that
    S = {x, y: 30 + room, w: W, h: high, up: room - 16 * large, down: bars * .5 * deep, cx: x + W / 2, k: W / 3600, top: mix(360, 130, large)};
    const y = S.y + high + S.down + 30, k = small ? 1.15 : 2;
    V = {x, y, w: W, h: hh - y - 24, cx: S.cx, k, half: W / 2 / k, small};
  }
  const Sx = t => S.cx + (t - 1800) * S.k * face, X = t => V.cx + (t - mid) * V.k * face, Y = r => V.y + V.h * (1 - r / H);
  const within = t => clamp(t, V.half, 3600 - V.half), edgeOn = () => Math.abs(face) < .75;            // while it turns, the numbers would pile up

  const kept = [{cv: h('canvas')}, {cv: h('canvas')}];
  /** Some columns of a picture of the hour, drawn around x = 0 as large as w × high. That takes long, so the result is kept while nothing
   *  about it changes, and as long as it changes from one moment to the next a rougher one will do. */
  function enlarged(g, q, source, from, n, w, high) {
    const key = [from, n, w, high, version].join(), moves = s.playing && q.last !== key;
    q.last = key;
    if (q.key !== key && moves) {
      g.imageSmoothingQuality = 'low';
      g.drawImage(source, from, 0, n, source.height, -w / 2, 0, w, high);
      return;
    }
    if (q.key !== key) {
      const k = g.canvas.width / s.w, to = q.cv.getContext('2d');
      q.key = key; q.cv.width = Math.round(w * k); q.cv.height = Math.round(high * k);
      to.imageSmoothingQuality = 'high';
      to.drawImage(source, from, 0, n, source.height, 0, 0, q.cv.width, q.cv.height);
    }
    g.drawImage(q.cv, -w / 2, 0, w, high);
  }

  let headline = ['', '', C.you];
  function draw(g, w, hh, t, dt) {
    plan(w, hh);
    if (act && (act.at += dt / act.secs) < 1) act.f(act.at); else if (act) finish();
    follow(dt);
    mid = within(mid);
    if (!quick) now = brightestNear(card.c, card.t, card.r, 2, 2, 2, 1);                // the light within a hair's breadth of where the stencil is
    if (sits) now.sum = chosen.strong;
    show();
    strip(g);
    magnified(g);
    text(g, headline[V.small ? 1 : 0], V.x + V.w, 20, {align: 'right', bold: true, size: V.small ? 14 : 16, color: headline[2]});
    if (!V.small) text(g, dir > 0 ? 'The whole hour' : 'The whole hour, backwards', V.x, 20, {color: C.soft});
  }
  /** While the stencil is pulled to the side of the picture, the hour runs on under it. rim: from which distance on, never where it was taken up. */
  let rim = 0;
  function follow(dt) {
    const off = X(card.t) - V.cx;
    rim = Math.max(.24 * V.w, held ? Math.min(rim, Math.abs(off) + 6) : Math.abs(off) + 6);
    const over = Math.abs(off) - rim;
    if (!held || over <= 0) return;
    const by = within(mid + Math.sign(off) * dir * Math.min(over * 7, 700) / V.k * dt) - mid;
    mid += by; card.t += by;
  }

  const sky = [null, null], mine = new Float32Array(600);     // for every moment: what the best stencil collects there, and the most that the reader got
  const tall = (v, room) => Math.min(room, v / S.top * S.up);
  let sorted = false;                                          // the weak finds are out
  function strip(g) {
    g.save();
    g.translate(S.cx, S.y); g.scale(face, 1);
    g.globalAlpha = 1 - .5 * large;                            // in the end the lines that are drawn into it come first
    enlarged(g, kept[0], slim, 0, N / 2, S.w, S.h);
    g.restore();
    sky.forEach((q, back) => q && skyline(g, q, back));
    if (sorted) for (const f of sides[0]) if (f.line) followed(g, f.line);
    if (step === 0 && !busy) byHandSoFar(g);
    for (const f of finds) if (f.grown && !(sorted && f.back)) bar(g, f);
    const side = face < 0 ? -1 : 1, a = Sx(mid - V.half * side), b = Sx(mid + V.half * side), foot = S.y + S.h;                       // the magnified part
    g.fillStyle = '#ffffff0b';
    g.beginPath(); g.moveTo(a, foot); g.lineTo(b, foot); g.lineTo(V.x + V.w, V.y); g.lineTo(V.x, V.y); g.fill();
    for (const [p, q] of [[a, V.x], [b, V.x + V.w]]) line(g, [[p, foot], [q, V.y]], {color: '#ffffff2b', width: 1});
    g.strokeStyle = C.ink; g.lineWidth = 2; g.strokeRect(a, S.y, b - a, S.h);
    if (!edgeOn()) for (let t = 0; t <= 3600; t += V.small ? 1200 : 600)
      text(g, clock(t), clamp(Sx(t), S.x + 14, S.x + S.w - 16), foot + S.down + 14, {size: 12, color: C.soft, align: 'center', halo: C.bg});
    if (!quick) needle(g, Sx(card.t), now.sum);
    if (step === 0 && !busy) text(g, 'How much light comes through', S.x, S.y - 10, {size: 12, color: C.soft, halo: C.bg});
  }
  /** What the reader's stencil has collected so far, moment by moment. The computer draws the same for the whole hour. */
  function byHandSoFar(g) {
    const wide = S.w / mine.length, k = Math.min(mine.length - 1, Math.floor(card.t / 6));
    mine[k] = Math.max(mine[k], now.sum);
    g.fillStyle = C.youDim;
    mine.forEach((v, i) => { if (v > 5) g.fillRect(S.x + i * wide, S.y - tall(v, S.up), wide + .3, tall(v, S.up)); });
  }
  /** Where the stencil lies in the hour, and how much light it collects there. */
  function needle(g, x, v) {
    const y = dir > 0 ? S.y - tall(v, S.up) : S.y + S.h + tall(v, S.down), end = x > S.x + S.w - 40;
    line(g, [[x, dir > 0 ? S.y + S.h : S.y], [x, y]], {color: C.you, width: 2.5});
    dot(g, x, y, 4, C.you);
    if (v <= 25 || sits) return;
    text(g, v.toFixed(0), x + (end ? -9 : 9), Math.max(y + 5, S.y - S.up + 8), {color: C.you, bold: true, size: 14, halo: C.bg, align: end ? 'right' : 'left'});
  }
  function skyline(g, {v, seen}, back) {
    const n = v.length, y0 = back ? S.y + S.h : S.y, up = back ? 1 : -1;
    let x = Sx(back ? 3600 : 0);
    g.beginPath(); g.moveTo(x, y0);
    for (let j = 0; j < seen * n; j++) { const i = back ? n - 1 - j : j; x = Sx((i + .5) * 3600 / n); g.lineTo(x, y0 + up * tall(v[i], back ? S.down : S.up)); }
    g.lineTo(x, y0);
    g.fillStyle = '#3f73b599'; g.fill();
  }
  /** A find's bar. One that luck made is hollow. The white mark is how strong it has to be. */
  function bar(g, f) {
    const x = Sx(f.t), w = V.small ? 3 : 5, y0 = f.back ? S.y + S.h : S.y, high = tall(f.strong * f.grown, f.back ? S.down : S.up), y = f.back ? y0 : y0 - high;
    if (f.back || sorted && !f.line) { g.strokeStyle = C.hear; g.lineWidth = 1.5; g.strokeRect(x - w / 2, y, w, high); }
    else { g.fillStyle = C.hear; g.fillRect(x - w / 2, y, w, high); }
    if (f.strong * f.grown > S.top) for (const q of [7, 11]) line(g, [[x - w, y + q + 2], [x + w, y + q - 2]], {color: C.bg, width: 1.5});   // it goes on
    if (!sorted || f.back) return;
    line(g, [[x - w - 1, y0 - tall(f.need, S.up)], [x + w + 1, y0 - tall(f.need, S.up)]]);
    if (f.plane) text(g, V.small ? String(f.plane) : `plane ${f.plane}`, x, y - 5, {bold: true, size: 12, align: 'center', halo: C.bg});
  }
  /** A line as the program followed it from a find, once for each of its multiples, faint where it was hardly heard. Every fourth second will do here. */
  function followed(g, {middle, level, strength: on, tones}) {
    const points = level.flatMap((v, i) => i % 4 || !on[i] ? [] : [[i, v]]);
    for (const [hz] of tones) for (const clear of [false, true]) {
      const pts = points.map(([i, v]) => [(on[i] > 12) === clear ? Sx(middle - 100 + i) : NaN, S.y + S.h * (1 - (rowOf(hz) + (v - 90) / 2) / H)]);
      line(g, pts, {color: C.deep, width: 3.5, alpha: clear ? .7 : .3}); line(g, pts, {color: C.hear, width: 1.5, alpha: clear ? 1 : .4});
    }
  }

  function magnified(g) {
    const {x, y, w, h: tall} = V, edge = [mid - V.half, mid + V.half];
    g.save();
    g.beginPath(); g.rect(x, y, w, tall); g.clip();
    g.save();
    g.translate(V.cx, y); g.scale(face, 1);
    enlarged(g, kept[1], wide, edge[0] / 2, V.half, w, tall);
    g.restore();
    slots(g);
    grip(g);
    for (const f of [50, 100, 200, 400, 800])
      text(g, f === 800 ? '800 Hz' : String(f), x + 6, Math.max(Y(rowOf(f)), y + 9), {size: 12, color: C.soft, base: 'middle', halo: C.bg});
    g.restore();
    if (!edgeOn()) for (let t = Math.ceil(edge[0] / 60) * 60; t < edge[1]; t += 60)
      if (Math.abs(X(t) - V.cx) < w / 2 - 18) text(g, clock(t), X(t), y + tall + 16, {size: 12, color: C.soft, align: 'center'});
  }
  const TINT = Array.from({length: 256}, (_, v) => `rgb(${CLEAR.slice(4 * v, 4 * v + 3).join()})`);
  const GLOW = Array.from({length: 256}, (_, v) => `rgba(125, 184, 255, ${((v / 255) ** 1.5).toFixed(3)})`);          // C.hear
  /** A slot as it is drawn. For each of its five pieces, every three pixels: the moment, how many rows above the note, half its width, and its weight. */
  function pieces(c) {
    const step = c.s[1] - c.s[0], steep = V.h / H / V.k / step, gap = 1.3 / V.k, [least, more] = V.small ? [.9, 1.7] : [1.1, 2];
    return c.spans.map(([a, b]) => {
      const n = Math.max(1, Math.round((b - a) * V.k / 3));
      return Array.from({length: n + 1}, (_, j) => {
        const t = mix(a + gap, b - gap, j / n), q = clamp((t - c.s[0]) / step, 0, c.s.length - 1.001), i = Math.floor(q), rise = c.up[i + 1] - c.up[i];
        const w = mix(c.wide[i], c.wide[i + 1], q - i);
        return [t, c.up[i] + rise * (q - i), (least + more * w) * Math.min(2, Math.hypot(1, rise * steep)), w];
      });
    });
  }
  /** The outline of a slot, or of a part of it, around the place x0, y0 of its note. Its glow is wider. */
  function band(g, part, x0, y0, glow = 0) {
    const at = ([t, up, half, w], side) => [x0 + t * V.k, y0 - up * V.h / H + side * (half + glow * w)];
    g.moveTo(...at(part[0], -1));
    for (const q of part) g.lineTo(...at(q, -1));
    for (let i = part.length; i--;) g.lineTo(...at(part[i], 1));
    g.closePath();
  }
  /** The card with its slots. A slot shows the picture under it, spread over its whole width: that is the light it lets through. */
  function slots(g) {
    const c = card.c, x0 = X(card.t), k = V.k, left = x0 - c.reach * k - 9, across = 2 * (c.reach * k + 9), parts = pieces(c), flat = parts.flat();
    const last = Math.min(TEETH, Math.floor(Math.exp((H - card.r + 40) / 100))), top = Math.max(V.y - 20, Y(card.r + 100 * Math.log(last) + c.up[0]) - 16);
    g.beginPath(); g.roundRect(left, top, across, Y(card.r + c.up.at(-1)) + 16 - top, 8);
    g.fillStyle = '#051633a6'; g.fill();
    g.strokeStyle = C.hear; g.globalAlpha = mix(.45, 1, quick ? 0 : clamp(now.sum / 300, 0, 1)); g.lineWidth = 1.5; g.stroke(); g.globalAlpha = 1;
    const a = flat[0][0], long = flat.at(-1)[0] - a, spread = (levels, tints) => {                   // colours along the slot
      const q = g.createLinearGradient(x0 + a * k, 0, x0 + (a + long) * k, 0);
      flat.forEach(([t], i) => q.addColorStop((t - a) / long, tints[levels[i]]));
      return q;
    };
    for (let n = 1; n <= last; n++) {
      const r = card.r + 100 * Math.log(n), y0 = Y(r), lit = quick || turning ? 0 : clamp(((now.z[n - 1] || 0) - 2.5) / 7, 0, 1);
      const levels = turning ? [] : flat.map(([t, up]) => under(card.t + dir * t, r + up));
      if (lit) {
        g.fillStyle = spread(levels.map((v, i) => (v + (levels[i - 1] ?? v) + (levels[i + 1] ?? v) + (levels[i - 2] ?? v) + (levels[i + 2] ?? v)) / 5 | 0), GLOW);
        for (const [glow, alpha] of [[13, .16], [8, .24], [4, .4]]) { g.globalAlpha = alpha * lit; g.beginPath(); band(g, flat, x0, y0, glow); g.fill(); }
        g.globalAlpha = 1;
      }
      g.fillStyle = turning ? TINT[60] : spread(levels, TINT);
      g.beginPath();
      for (const part of parts) band(g, part, x0, y0);
      g.fill();
    }
  }
  /** How bright the picture is at a moment and a row, or right beside it. */
  function under(t, r) {
    const q = clamp(Math.floor(t / 2), 0, N - 1) * H + clamp(Math.round(r - .5), 1, H - 2);
    return Math.max(px[q - 1], px[q], px[q + 1]);
  }
  function grip(g) {
    const [x, y] = hand();
    if (busy) return;
    dot(g, x, y, 14, C.you);
    g.save(); g.translate(x, y); g.fillStyle = C.ink;
    for (let i = 0; i < 4; i++) { g.rotate(Math.PI / 2); g.beginPath(); g.moveTo(0, -9.5); g.lineTo(-3.6, -5); g.lineTo(3.6, -5); g.fill(); }
    g.restore();
  }

  // ---- movements
  let hurry = false;
  /** Runs f from 0 to 1 in so many seconds, or at once for people in a hurry or who asked for less motion. */
  const over = (secs, f = () => {}) => new Promise(ok => {
    if (hurry || calm.matches) { act = null; f(1); if (!held) s.pause(); s.redraw(); ok(); return; }
    act = {at: 0, secs, f, done: () => { if (!held && !busy) s.pause(); ok(); }};
    s.play();
  });
  function finish() { const {f, done} = act; act = null; f(1); done(); }
  /** The stencil glides to another place and changes its shape on the way. Until it is there, its light is compared with what its old shape usually gets. */
  function glide(to, secs) {
    const {t, r, c} = card, from = mid, q = {t, r, v: c.v, d: c.d, mid, ...to};
    return over(secs, u => {
      if (u >= 1) place(q.t, q.r, q.v, q.d); else {
        u = ease(u);
        card = {t: mix(t, q.t, u), r: mix(r, q.r, u), c: q.v === c.v && q.d === c.d ? c : cut(c.v * (q.v / c.v) ** u, c.d * (q.d / c.d) ** u)};
        card.c.usual = c.usual;
      }
      mid = mix(from, q.mid, u);
    }).then(() => holder.read());
  }
  /** The stencil onto one of the finds. */
  function go(f, secs = .3) {
    chosen = f; sits = false;
    return glide({t: f.t, r: f.r, v: f.v, d: f.d, mid: f.t}, secs).then(() => { if (chosen === f) { sits = true; s.redraw(); } });
  }

  // ---- the hand
  let hold = [0, 0], from = null, fitting = 0;
  /** Where the stencil is held: at its lower left, where no slot is. */
  function hand() {
    if (!V) return [0, 0];
    const x = X(card.t);
    if (!held) {
      const off = clamp(-Math.min(.7 * card.c.reach * V.k, .27 * V.w - 28), V.x + 54 - x, V.x + V.w - 28 - x);
      const i = card.c.s.findIndex(v => v * V.k >= Math.min(off, 0));
      hold = [off, Math.min(Y(card.r + card.c.up[i]) + 34, V.y + V.h - 18) - Y(card.r)];
    }
    return [x + hold[0], Y(card.r) + hold[1]];
  }
  function free() {                                            // from here on the reader moves it
    fitting++; chosen = null; sits = false; hint = '';
    if (act && !busy) { act = null; if (!held) s.pause(); }
  }
  function shift(dx, dy) {
    free();
    place(clamp(card.t + dir * dx / V.k, 0, 3600), clamp(card.r - dy / V.h * H, LOW, HIGH), card.c.v, card.c.d);
  }
  function take(on) {
    if (busy) return;
    held = on;
    if (on) s.play(); else settle(card.t, card.r, .18);
  }
  /** The stencil goes to a place, or rather into the brightest spot near by. */
  function settle(t, r, secs) {
    const best = brightestNear(card.c, t, r, 14 / V.k, 12 * H / V.h, 2, 1.5, .3);
    glide(best.sum > 40 ? {t: best.t, r: best.r} : {t, r}, secs);
  }
  const holder = s.handle({
    size: 56, hint: true, label: 'The stencil. Left and right: another moment. Up and down: another note.', at: hand,
    value: () => `${clock(card.t)}, ${hertz(card.r).toFixed(0)} hertz, strength ${now.sum.toFixed(0)}`,
    move: (x, y) => { if (busy) return; const [a, b] = hand(); shift(x - a, y - b); },
    nudge: (dx, dy, big) => {
      if (busy) return;
      shift(dx * (big ? 24 : 4), dy * (big ? 8 : 1) * V.h / H);
      mid = clamp(mid, card.t - .3 * V.half, card.t + .3 * V.half);
    },
  });
  holder.el.addEventListener('pointerdown', () => take(true));
  for (const end of ['pointerup', 'pointercancel']) holder.el.addEventListener(end, () => take(false));
  s.scrub((x, y, phase) => {                                   // a finger that scrolls the page moves nothing here
    if (busy) return;
    if (phase === 'start') from = {x, y, hour: y < V.y - 8, far: false};
    if (!from) return;
    const slides = phase === 'move' && (from.far ||= Math.abs(x - from.x) > 6), taps = phase === 'end' && !from.far && Math.hypot(x - from.x, y - from.y) < 6;
    if (from.hour) { if (slides || taps) overHour(clamp(1800 + (x - S.cx) / S.k * dir, 0, 3600)); }
    else if (taps) come(mid + (x - V.cx) / V.k * dir, (1 - (y - V.y) / V.h) * H);
    else if (slides) {
      if (!held) take(true);
      shift(x - from.x, y - from.y); from.x = x; from.y = y;
    }
    if (phase === 'end') { if (held) take(false); from = null; }
  });
  s.canvas.style.cursor = '';
  /** On the strip: the stencil to another part of the hour, or, once there are finds, onto the one near by. */
  function overHour(t) {
    if (step) { look(list().reduce((a, f) => Math.abs(f.t - t) < Math.abs(a.t - t) ? f : a)); return; }
    free();
    place(t, card.r, card.c.v, card.c.d); mid = t;
  }
  /** A tap on the magnified part: the stencil comes, with the slot that has the shortest way to that row. */
  function come(t, r) {
    const notes = Array.from({length: TEETH}, (_, i) => r - 100 * Math.log(i + 1)).filter(q => q >= LOW && q <= HIGH);
    if (!notes.length) return;
    free();
    settle(t, notes.reduce((a, q) => Math.abs(q - card.r) < Math.abs(a - card.r) ? q : a), .35);
  }

  // ---- the search
  let step = 0, busy = false, told = true;                     // step 0: by hand, 1: searched forwards, 2: backwards too, 3: sorted. told: the words are about that
  /** The cells of a found line, from left to right: its multiples, and every other row that stands out along the same path. */
  function trail(f) {
    const way = [], along = new Float64Array(H), hit = new Uint8Array(H), l = f.line;               // way: [moment, rows above its middle, weight]
    if (l) {
      const on = l.strength.map((v, i) => v > 0 ? i : -1).filter(i => i >= 0), a = on[0], b = on.at(-1);
      for (let i = a - 6, k = 0; i <= b + 6; i += .25) {
        while (k < on.length - 2 && on[k + 1] <= i) k++;
        const level = mix(l.level[on[k]], l.level[on[k + 1]], clamp((i - on[k]) / (on[k + 1] - on[k]), 0, 1));
        way.push([l.middle - 100 + i, (level - 90) / 2, Math.min(3, Math.sqrt(l.strength[Math.round(clamp(i, a, b))]))]);
      }
    } else { const c = stencil(f.v, f.d); c.s.forEach((v, i) => way.push([f.t + dir * v, c.up[i], c.wide[i]])); }
    for (const [t, up, w] of way) for (let r = 0, x = Math.floor(t / 2); r < H; r++) {
      const k = Math.round(r + up);
      if (x >= 0 && x < N && k >= 0 && k < H) along[r] += w * (at(x, k) - NOTHING);
    }
    const spread = 1.48 * median(Array.from(along, Math.abs)), tones = l ? l.tones.map(q => q[0]) : Array.from({length: TEETH}, (_, n) => (n + 1) * hertz(f.r));
    along.forEach((v, r) => { if (v > 3 * spread) hit.fill(1, Math.max(0, r - 1), r + 2); });
    for (const hz of tones) if (hz < 850) {                   // as wide as the window blurs it
      const half = 100 * (.005 + 2 / (hz < 90 ? 2 : hz < 180 ? 1.5 : hz < 360 ? 1 : .6) / hz);
      hit.fill(1, Math.max(0, Math.round(rowOf(hz) - half)), Math.round(rowOf(hz) + half) + 1);
    }
    const rows = [...hit.keys()].filter(r => hit[r]);
    return way.sort((a, b) => dir * (a[0] - b[0])).map(([t, up]) => [Math.floor(t / 2), up, rows]).filter(([x]) => x >= 0 && x < N);
  }
  function wipe(cells, a, b) {                                 // paints over that part of it, 0 to 1
    const part = cells.slice(Math.floor(a * cells.length), Math.ceil(b * cells.length)), xs = part.map(p => p[0]);
    for (const [x, up, rows] of part) for (const r of rows) { const k = Math.round(r + up); if (k >= 0 && k < H) px[x * H + k] = NOTHING; }
    if (part.length) repaint(Math.min(...xs), Math.max(...xs) + 1);
  }
  /** The stencil goes to a find, its line is painted over, and its bar grows. */
  async function remove(f, pace) {
    const {v} = sky[f.back], old = v.slice(), flat = Float32Array.from(after[f.back]);
    const lower = u => {                                       // the bar grows out of the heap around it
      f.grown = u;
      for (let i = 0; i < v.length; i++) v[i] = mix(old[i], Math.min(old[i], flat[i]), u * clamp(2 - Math.abs((i + .5) * 3600 / v.length - f.t) / 55, 0, 1));
    };
    if (hurry || calm.matches) { lower(1); return; }
    await go(f, .5 * pace);
    await over(.6 * pace);
    const cells = trail(f);
    let gone = 0;
    await over(.6 * pace, u => { wipe(cells, gone, u); gone = u; lower(ease(u)); });
  }
  async function search() {
    const back = +(dir < 0), q = sky[back] = {v: Float32Array.from(before[back]), seen: 0}, n = list().length;
    chosen = null; quick = true;
    await over(2, u => {
      const i = Math.min(BOX.length - 1, Math.floor(u * BOX.length)), words = `Stencil ${i + 1} of ${BOX.length}`;
      q.seen = u; mid = within(3600 * (back ? 1 - u : u));
      place(mid, 80 + 60 * Math.sin(u * 30), ...BOX[i]);
      headline = [words, words, C.hear];
    });
    quick = false;
    for (const [i, f] of list().entries()) {
      headline = [`Find ${i + 1} of ${n}: strength ${f.strong.toFixed(0)}`, `Find ${i + 1}: strength ${f.strong.toFixed(0)}`, C.hear];
      await remove(f, back ? .9 : Math.max(.16, .7 ** i));
    }
    await over(.8);
    whole();
    await go(list()[0]);
  }
  /** The picture is turned round like a card, so that its end comes first; or back again. */
  async function turn(to) {
    const a = face > 0 ? 0 : Math.PI, b = to > 0 ? 0 : Math.PI;
    turning = true;
    await over(1.2, u => { u = ease(u); face = Math.cos(mix(a, b, u)); deep = to < 0 ? u : 1 - u; large = to < 0 ? 0 : u; });
    turning = false; face = dir = to;
    chosen = null;
    place(card.t, card.r, card.c.v, card.c.d);
  }
  const PARTS = [
    search,
    async () => {
      headline = ['Plane 1, forwards', 'Plane 1, forwards', C.ink];
      await go(sides[0][0]); await over(.8);
      headline = ['The hour is turned round', 'Turned round', C.ink];
      await turn(-1);
      headline = ['Backwards, every plane climbs', 'Every plane climbs', C.ink];
      await over(1.8);
      await search();
    },
    async () => { headline = ['15 are kept', '15 are kept', C.hear]; sky.fill(null); sorted = true; await turn(1); await go(sides[0][0]); },
    async () => { reset(); },
  ];
  let running = null;
  async function run() {
    free(); busy = true; told = true;
    holder.el.classList.remove('hint');
    say();
    await PARTS[step]();
    step = (step + 1) % 4; busy = hurry = false;
    say(); s.redraw();
  }
  const skip = () => { hurry = true; if (act) finish(); };
  const main = button('', () => { if (busy) skip(); else running = run(); }, {main: true});
  function reset() {
    sorted = false; sky.fill(null); mine.fill(0); dir = face = 1; deep = large = 0;
    for (const f of finds) f.grown = 0;
    whole(); home();
  }

  // ---- things to try, all by hand
  const byHand = f => async () => {
    if (busy) { skip(); await running; }
    if (step) { reset(); step = 0; }
    free(); f(); say(); s.redraw();
  };
  /** The stencil fits itself: it tries the shapes next to its own, each at the best spot near by, and takes the one that lets the most light through. */
  async function fit() {
    const me = fitting, frame = () => new Promise(requestAnimationFrame);
    for (let sum = 0; ;) {
      const {t, r, c} = card, k = c.v * c.v / c.d;
      let best = {sum: sum * 1.002};
      for (const [v, d] of BOX.filter(([v, d]) => Math.abs(Math.log(v / c.v)) < .12 && Math.abs(Math.log(v * v / d / k)) < .2)) {
        const about = brightestNear(stencil(v, d), t, r, 6, 4, 3, 1), spot = brightestNear(stencil(v, d), about.t, about.r, 1.5, .5, 1.5, .5);
        if (spot.sum > best.sum) best = {...spot, v, d};
        await frame();
        if (me !== fitting) return;
      }
      if (!best.v) { hint = fitted(sum); s.redraw(); return; }
      sum = best.sum;
      await glide({t: best.t, r: best.r, v: best.v, d: best.d}, .3);
    }
  }
  /** What there is to say when no shape next to this one is better. */
  function fitted(sum) {
    const find = sides[0].find(beside), real = planes[(find?.plane ?? 0) - 1];
    if (find && sum < .55 * find.strong) return 'Stuck. Every shape next to this one lets less light through, and a better one lies further off. '
      + `That is why the program tries all ${BOX.length} first.`;
    return `The best shape here: ${ms(card.c.v)}, ${km(card.c.d)}. ${real ? `Plane ${find.plane} really flew at ${ms(real.speed)} and passed ${km(real.d)} away. `
      + 'A stencil is rough. It only has to find the spot.' : 'Every shape next to it lets less light through.'}`;
  }
  const TRIES = [
    ['A slow plane, close by', () => {
      place(2156, NOTE, SPEEDS[3], SPEEDS[3] ** 2 / FALLS[23]); mid = 2156;
      hint = 'The same place, but the shape of a slow plane that passes 400 metres away. Its slots are short, and most of the line lies under the paper. '
        + 'The shape has to fit too.';
    }],
    ['Let it fit itself', () => {
      if (now.sum < 60) { place(2150, NOTE, ...START); mid = 2150; }                                     // where there is nothing, nothing can be fitted
      hint = 'It tries the shapes next to its own and takes the one that lets the most light through, again and again. '
        + 'So the program sharpens each of its finds.';
      fit();
    }],
    ['The faintest plane', () => {
      const f = finds.find(f => f.plane === 5);
      place(f.t, f.r, f.v, f.d); mid = f.t;
      hint = 'Plane 5, the helicopter, the faintest of the five. The eye passes over it. '
        + 'But the slots gather its specks of light, and together they are far more than noise.';
    }],
  ];

  // ---- controls and words
  const speed = slider({
    label: 'The plane’s speed', min: 0, max: 15, step: 1, value: 15, kind: 'know', write: () => ms(card.c.v), change: i => shape(i, near.value),
  });
  const near = slider({
    label: 'Its closest distance', min: 0, max: 26, step: 1, value: 25, kind: 'you',
    write: () => km(card.c.d), change: i => shape(speed.value, i),
  });
  const which = slider({
    label: 'Look at a find', min: 1, max: 20, step: 1, value: 1, kind: 'hear',
    write: i => `${i} of ${list().length}, strength ${list()[i - 1].strong.toFixed(0)}`, change: i => look(list()[i - 1]),
  });
  const REACH = 8000 / 150, toNear = d => Math.round(Math.log(d / 150) / Math.log(REACH) * 26);
  function shape(i, j) {
    const v = SPEEDS[i], far = BOX.filter(q => q[0] === v).map(q => q[1]);
    free();
    place(card.t, card.r, v, far[nearest(far, 150 * REACH ** (j / 26))]);
    s.redraw();
  }
  function look(f) { if (chosen !== f) go(f); told = false; s.redraw(); }
  const tale = says(), strong = readout('Strength', 'you'), counts = ['Forwards', 'Backwards', 'Kept'].map(words => readout(words, 'hear'));
  root.append(tells(tale, strong, ...counts), row(main, speed, near, which), tries(TRIES.map(([words, f]) => [words, byHand(f)])),
    h('figcaption', {}, 'Strength says how far the light in the slots is above what the same slots collect elsewhere in this hour, added up over all of them. '
      + 'A slot is cut into five pieces and gets no more than five times the light of its middle piece, so a hum or a knock that only crosses it hardly counts. '
      + 'In your hand the stencil works on a coarser picture than the program’s, so its numbers differ somewhat.'));

  /** What there is to say about a find. */
  function about(f) {
    if (f.back) return 'Forwards this note climbs, like that of an engine that speeds up. No plane that flies past can do that, so this find is an accident.';
    const third = f === finds[0] ? ' Only every third slot is bright, because the lowest one lies too low. That does no harm.' : '';
    const who = f.plane ? `This is plane ${f.plane}, ${WHO[f.plane]}.${third}`
      : f.line ? 'Something falls here like a passing plane. But when the flights are looked up, no small plane will fit it.'
      : 'A weak one. Very little comes through.';
    return sorted ? `${who} Luck makes one as strong ${often(f.luck)}, so it is ${f.line ? 'kept' : 'dropped'}.` : who;
  }
  /** While the stencil is in the reader's hand: the headline, long and short, its colour, and what there is to say. */
  function feel() {
    const plane = sides[0].find(f => f.plane && beside(f)), sum = now.sum;
    const head = sum >= 60 ? plane ? `That is plane ${plane.plane}` : 'Something falls here'
      : V && Math.abs(mid - 2156) < V.half ? 'Drag the stencil onto the falling line' : 'Slide the stencil over the hour';
    const words = sum < 12 ? 'Only noise shows through the slots. That can happen anywhere in the hour.'
      : sum < 60 ? 'A little light. Something bright lies under a slot, but not along the whole of it.'
      : !plane ? 'That is far more than noise brings. Something falls here just as the slots do.'
      : `That is plane ${plane.plane}, ${WHO[plane.plane]}. Its lines lie under the slots. Try other speeds and distances: does more light come through?`;
    return [head, head.replace('the stencil', 'it'), C.you, hint || words];
  }
  const WORK = ['Every stencil is laid on every moment and every note. Where the most light comes through is the first find. '
    + 'Its line is painted over, so that the next one can be seen.',
  'The same search once more, only the hour runs from its end to its beginning. No plane falls any more. Whatever still does is an accident.'];
  const DONE = [null,
    ['20 finds', '20 finds', C.hear, '20 finds, each as high as its light. But the note of an engine that slows down falls too, and sometimes noise does. '
      + 'How many are accidents? The hour can tell.'],
    ['20 finds forwards, 4 backwards', '20 forwards, 4 backwards', C.ink, 'Backwards, every passing plane climbs. Still the search found four lines that fall. '
      + 'They can’t be planes. So about four of the 20 may be accidents as well.'],
    ['15 are kept', '15 are kept', C.hear, 'The white mark shows how strong a find has to be: so strong that luck makes fewer than three like it in such an hour. '
      + '15 are kept. A few of them may still be accidents.']];
  /** The same four things for every state of the picture. */
  function story() {
    if (busy) return [...headline, WORK[step] ?? tale.textContent];
    if (step === 0) return feel();
    const [long, short, color, words] = DONE[step];
    return [long, short, color, !told && chosen ? about(chosen) : words];
  }
  /** What changes all the time: the headline, the words, the numbers and the sliders. */
  function show() {
    const [long, short, color, words] = story(), {v, d} = card.c;
    headline = [long, short, color];
    tale.set(words);
    if (!step) {
      strong.set(quick ? '–' : now.sum.toFixed(0));
      if (show.shape !== v + d) { show.shape = v + d; speed.value = nearest(SPEEDS, v); near.value = toNear(d); }
    } else if (chosen && show.find !== chosen) { show.find = chosen; which.input.max = list().length; which.value = list().indexOf(chosen) + 1; }
  }
  /** What changes from step to step. */
  function say() {
    main.textContent = busy ? 'Skip to the end' : ['Let the computer search', 'Play the hour backwards', 'Sort them out', 'Start again'][step];
    strong.hidden = step > 0; counts.forEach((c, i) => { c.hidden = i >= step; c.set(String([20, 4, 15][i])); });
    speed.hidden = near.hidden = step > 0; which.hidden = step === 0;
    for (const el of [speed, near, which]) el.input.disabled = busy;
    holder.el.style.visibility = busy ? 'hidden' : '';
    show();
    s.say(`The hour as a strip${dir < 0 ? ', running backwards' : ''}, and enlarged below it the minutes around ${clock(mid)}, with a stencil over them. `
      + `${headline[0]}.`);
  }
  say();
  s.redraw();
}
