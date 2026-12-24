// An invented recording (two small planes, birds, hiss), its picture, and a line below which everything is taken out.
import {stage, C, FONT, text, line, lut} from '../lib/stage.js';
import {row, slider, tries, readout, says, tells, h} from '../lib/ui.js';
import {pass, random, clamp, mix, ease} from '../lib/physics.js';
import {fft, spectrogram} from '../lib/dsp.js';
import {play, listen} from '../lib/sound.js';

const FS = 8000, SECS = 30, N = FS * SECS, LO = 48, HI = 3800, ROWS = 300, WIN = .32, HOP = .06;
const RANGE = [36, 850], MOST = 1300;                          // the pitches the program looks at, and how far up the cut goes, Hz
const PLANES = [{v: 72, d: 430, f0: 88, tc: 8.5, parts: 11}, {v: 86, d: 700, f0: 121, tc: 19, parts: 9}];
const PARTS = [1, .85, .7, .6, .52, .45, .4, .36, .32, .29, .26];   // how loud each multiple of the note is
const rowOf = f => (1 - Math.log(f / LO) / Math.log(HI / LO)) * ROWS;                 // equal steps in pitch, like piano keys
const pitchOf = y => LO * (HI / LO) ** (1 - y / ROWS);

/** What a plane is heard to do at time t: its own note's pitch, how loud, and the phase it left the plane with. */
const heard = (p, t) => { const {f, r, sent} = pass(t, p); return {f, loud: p.d / r, turns: p.f0 * (sent - p.tc)}; };

const birds = () => {                                          // [start, length, from Hz, to Hz, loudness]
  const next = random(21), notes = [];
  for (const [t0, times] of [[1.2, 4], [6.4, 3], [12.3, 5], [18.6, 3], [24.2, 4]]) for (let k = 0; k < times; k++) {
    const t = t0 + k * .46, hi = 3150 + next.between(-60, 60);
    notes.push([t, .16, hi, hi - 90, .8], [t + .2, .2, 2350, 2280, 1]);
  }
  for (const t0 of [4.1, 15.9, 22.4, 28]) for (let k = 0; k < 9; k++) notes.push([t0 + k * .085, .06, 2900, 2050, .5]);
  return notes;
};

/** Words on a dark plate, for places where lines pass behind them. */
function plate(g, words, x, y, align = 'left') {
  g.font = `12px ${FONT}`;
  const w = g.measureText(words).width;
  g.globalAlpha = .84; g.fillStyle = C.bg;
  g.beginPath(); g.roundRect((align === 'right' ? x - w : x) - 4, y - 8, w + 8, 16, 4); g.fill();
  g.globalAlpha = 1;
  text(g, words, x, y, {size: 12, align, base: 'middle'});
}

export default function mount(root) {
  const x = new Float32Array(N), hiss = random(4), song = birds(), grid = [];
  let cut = 150, picture = null, faded = null, lines = [], B = null, tween = 0, turned = null;
  const box = h('div');
  root.classList.add('hold');
  root.append(box);
  const s = stage(box, {ratio: 2.05, narrow: .9, draw, label: ''});

  // ---- the sound, then its picture, a slice at a time so that the page stays quick
  let rumble = 0;
  const jobs = [];
  for (let a = 0; a < N; a += 4000) jobs.push(() => {
    for (let i = a; i < Math.min(N, a + 4000); i++) {
      const t = i / FS, w = hiss.normal();
      rumble = .97 * rumble + .03 * w;
      let v = .018 * w + .1 * rumble;
      for (const p of PLANES) { const q = heard(p, t); for (let k = 0; k < p.parts; k++) v += .02 * q.loud * PARTS[k] * Math.sin(2 * Math.PI * (k + 1) * q.turns + k); }
      x[i] = v;
    }
    for (const [t0, len, f0, f1, loud] of song) for (let i = Math.max(a, Math.ceil(t0 * FS)); i < Math.min(N, a + 4000, (t0 + len) * FS); i++) {
      const u = (i / FS - t0) / len;
      x[i] += .05 * loud * Math.sin(Math.PI * u) ** 2 * Math.sin(2 * Math.PI * len * (f0 * u + (f1 - f0) * u * u / 2));
    }
  });
  const m = Math.round(WIN * FS), step = Math.round(HOP * FS), cols = Math.floor((N - m) / step) + 1;
  for (let c = 0; c < cols; c += 8) jobs.push(() => {
    const n = Math.min(8, cols - c), S = spectrogram(x.subarray(c * step, c * step + m + (n - 1) * step), FS, {win: WIN, hop: HOP, lo: 40, hi: HI + 30, pad: 1});
    for (let i = 0; i < n; i++) {
      const col = new Float32Array(ROWS);
      for (let y = 0; y < ROWS; y++) {                         // the strongest pitch inside each row
        const a = (pitchOf(y + 1) - S.f0) / S.df, b = (pitchOf(y) - S.f0) / S.df;
        let top = -Infinity;
        for (let j = Math.floor(a); j <= Math.max(Math.floor(a) + 1, b); j++) if (j >= 0 && j < S.nf) top = Math.max(top, S.v[i * S.nf + j]);
        col[y] = top;
      }
      grid.push(col);
    }
  });
  jobs.push(flatten, () => { picture = paint(lut()); }, () => { faded = paint(lut([[0, 7, 30, 63], [1, 36, 74, 122]])); }, measure);
  const work = () => { const t0 = performance.now(); while (jobs.length && performance.now() - t0 < 11) jobs.shift()(); if (jobs.length) requestAnimationFrame(work); };
  requestAnimationFrame(work);

  function flatten() {                                         // dB above each pitch's usual level
    for (let y = 0; y < ROWS; y++) {
      const usual = Float32Array.from(grid, c => c[y]).sort()[Math.floor(cols * .4)];
      for (const c of grid) c[y] -= usual;
    }
  }
  function paint(table) {
    const cv = document.createElement('canvas');
    cv.width = cols; cv.height = ROWS;
    const g = cv.getContext('2d'), im = g.createImageData(cols, ROWS);
    grid.forEach((c, i) => c.forEach((v, y) => {
      const k = Math.round(clamp((v - 3) / 21, 0, 1) ** .8 * 255) * 4;
      for (let q = 0; q < 4; q++) im.data[(y * cols + i) * 4 + q] = table[k + q];
    }));
    g.putImageData(im, 0, 0);
    return cv;
  }
  function measure() {                                         // every line a plane draws: where it runs, how far it stands out
    lines = PLANES.flatMap((p, plane) => PARTS.slice(0, p.parts).map((_, k) => {
      const pts = grid.map((c, i) => { const t = WIN / 2 + i * HOP; return [t, (k + 1) * heard(p, t).f]; }).filter(([t]) => Math.abs(t - p.tc - p.d / 343) < 7);
      const bright = ([t, f]) => { const c = grid[Math.round((t - WIN / 2) / HOP)], y = Math.floor(rowOf(f)); return Math.max(...[y - 1, y, y + 1].map(j => c[j] ?? 0)); };
      return {plane, k: k + 1, pts, level: pts.reduce((sum, at) => sum + bright(at), 0) / pts.length};
    }));
    whole.disabled = rest.disabled = false;
    show();
  }
  /** A line is still of use when a third of it is left between the cut (or 36 Hz) and 850 Hz, and it stands out. */
  const usable = (l, top = RANGE[1]) => l.level > 6 && l.pts.filter(([, f]) => f > Math.max(cut, RANGE[0]) && f < top).length > l.pts.length / 3;

  function draw(g, w, h) {
    const small = w < 560, L = {x: small ? 44 : 56, y: 24, w: w - (small ? 56 : 76), h: h - 60}, right = L.x + L.w;
    const X = t => L.x + t / SECS * L.w, Y = f => L.y + clamp(rowOf(f) / ROWS, 0, 1) * L.h, yc = Y(Math.max(cut, LO));
    B = {L, Y, F: y => pitchOf((y - L.y) / L.h * ROWS)};
    if (picture) {
      const X0 = X(WIN / 2 - HOP / 2), W = cols * HOP / SECS * L.w;
      g.drawImage(faded, X0, L.y, W, L.h);
      g.save();
      g.beginPath(); g.rect(L.x, L.y, L.w, yc - L.y); g.clip();
      g.drawImage(picture, X0, L.y, W, L.h);
      g.restore();
    } else text(g, 'Making the recording…', w / 2, h / 2, {align: 'center', color: C.soft});
    for (const f of [50, 100, 200, 400, 850, 1500, 3000]) {
      text(g, `${f}`, L.x - 7, Y(f), {size: 12, color: f === RANGE[1] ? C.ink : C.soft, bold: f === RANGE[1], align: 'right', base: 'middle'});
    }
    for (const t of [0, 10, 20, 30]) text(g, `${t} s`, X(t), L.y + L.h + 8, {size: 12, color: C.soft, base: 'top', align: t ? t === 30 ? 'right' : 'center' : 'left'});
    text(g, 'Hz', L.x - 7, L.y - 7, {size: 12, color: C.soft, align: 'right', base: 'middle'});
    const top = Y(RANGE[1]);
    line(g, [[L.x, top], [right, top]], {width: 1.2, dash: [6, 6], alpha: .75});
    if (!small || cut <= RANGE[1]) plate(g, small ? 'the program looks below' : 'the program looks only below this line', right - (small ? 98 : 132), top - 12, 'right');
    if (picture) {
      text(g, 'birds', X(small ? 7.4 : 8.3), Y(2700), {color: C.hear, halo: C.bg});
      const named = [Infinity, Infinity];                      // where the last name of each plane stands
      for (const l of lines) if (usable(l)) {                  // what can still be followed. The lowest line of each plane carries its name
        const t = l.plane ? SECS - 1 : 1, y = Y(l.k * heard(PLANES[l.plane], t).f), times = l.k > 1 ? `×${l.k}` : '';
        if (y > yc - 9 || named[l.plane] - y < 13) continue;
        const short = named[l.plane] < Infinity || (small && Math.abs(y + 12 - top) < 17);        // no room for a name beside the words up there
        plate(g, short ? times : `plane ${l.plane + 1} ${times}`.trim(), l.plane ? right - 5 : L.x + (small ? 2 : 5), y, l.plane ? 'right' : 'left');
        named[l.plane] = y;
      }
    }
    line(g, [[L.x, yc], [right, yc]], {width: 2.5});
    text(g, cut >= LO ? `cut at ${Math.round(cut)} Hz` : 'nothing cut', L.x + 10, clamp(yc + 18, 0, L.y + L.h - 8), {bold: true, halo: C.bg});
    const gx = right - (small ? 74 : 100);                     // the grip on the line, clear of the names
    g.fillStyle = C.ink; g.beginPath(); g.roundRect(gx - 15, yc - 11, 30, 22, 11); g.fill();
    for (const d of [-1, 1]) line(g, [[gx - 4, yc + 3 * d], [gx, yc + 7 * d], [gx + 4, yc + 3 * d]], {color: C.bg, width: 1.8});
    B.grip = [gx, yc];
  }

  // ---- the same cut on the sound itself: all its pitches at once, those below the line set to nothing, and back
  function sound() {
    const n = 2 ** Math.ceil(Math.log2(N)), re = new Float64Array(n), im = new Float64Array(n);
    if (cut <= 0) return x;
    if (!turned) { const a = new Float64Array(n), b = new Float64Array(n); a.set(x); fft(a, b); turned = [a, b]; }
    for (let k = 0; k <= n / 2; k++) {
      const keep = clamp((k * FS / n - cut) / 12 + .5, 0, 1);  // 12 Hz wide, so that it doesn't ring
      for (const j of k && k < n / 2 ? [k, n - k] : [k]) { re[j] = keep * turned[0][j]; im[j] = -keep * turned[1][j]; }
    }
    fft(re, im);
    return Float32Array.from({length: N}, (_, i) => re[i] / n);
  }

  const knife = slider({label: 'Remove everything below', min: 0, max: MOST, step: 10, value: cut, write: v => v ? `${v} Hz` : 'nothing', change: v => set(v)});
  const whole = listen('Hear it whole', () => play(x, FS, {volume: 2.2})), rest = listen('Hear what is left', () => play(sound(), FS, {volume: 2.2}));
  const say = says(), left = [1, 2].map(n => readout(`Plane ${n}`, 'hear'));
  whole.disabled = rest.disabled = true;                      // until the recording is made
  root.append(tells(say, ...left), row(knife, whole, rest),
    tries([['Cut only the lowest hum', () => to(150)], ['Cut below 850 Hz', () => to(850)], ['Put everything back', () => to(0)]]),
    h('figcaption', {}, 'The recording is invented, and made on this page. ×2 marks the line at twice a plane’s own note, ×3 the one at three times, and so on.'));

  function set(v) { cut = clamp(v, 0, MOST); show(); }
  function to(goal) {
    cancelAnimationFrame(tween);
    const from = cut, t0 = performance.now();
    const go = t => { const u = clamp((t - t0) / 900, 0, 1); set(u < 1 ? mix(from, goal, ease(u)) : goal); if (u < 1) tween = requestAnimationFrame(go); };
    tween = requestAnimationFrame(go);
  }
  function show() {
    knife.value = Math.round(cut / 10) * 10;
    s.redraw();
    if (!lines.length) return;
    const counts = [0, 1].map(p => lines.filter(l => l.plane === p && usable(l)).length), higher = lines.some(l => usable(l, HI));
    const words = counts.every(n => n) ? 'Both planes can still be traced. Any one of these lines shows the whole curve.'
      : counts.some(n => n) ? 'Only one plane is left. With one plane there is a whole line of possible places, and nothing to choose between them.'
        : higher ? 'This program has nothing left to trace. Another one might use the higher multiples, so pull on to take them out too.'
          : 'No line of a plane is left. The birds are all still there.';
    say.set(words);
    left.forEach((r, p) => r.set(counts[p] ? `${counts[p]} line${counts[p] > 1 ? 's' : ''}` : 'no line', 'left to trace'));
    s.say('Picture of an invented recording: birds above 2000 Hz and two planes, each with its note and its multiples from about 80 to 1300 Hz. '
      + `Everything below ${Math.round(cut)} Hz is taken out. ${words}`);
  }
  s.handle({at: () => B ? B.grip : [0, 0], label: 'Remove everything below', hint: true, cursor: 'ns-resize', value: () => `${Math.round(cut)} Hz`,
    move: (px, py) => set(py > B.L.y + B.L.h - 2 ? 0 : B.F(py)), nudge: (dx, dy, big) => set(cut + (dx - dy) * (big ? 100 : 10))});
  show();
}
