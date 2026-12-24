// One plane, several lines: three strips cut out of the picture, at the note of plane 1, at twice and at three times that note. Where every
// octave is equally high the strips are equally tall, and can be laid on each other: the line stays and the noise averages out. With evenly
// spaced hertz they can't.
import {stage, calm, C, text, dot, arrow, lut} from '../lib/stage.js';
import {row, button, choice, readout, says, tells, h} from '../lib/ui.js';
import {at, clamp, mix, ease, clock} from '../lib/physics.js';
import {glide, listen} from '../lib/sound.js';
import {json, grey} from '../lib/data.js';
import {piano, heard, NIGHT} from './hour.js';

const OCTAVES = [90, 424], HERTZ = [44, 424], ROW = .005, FAST = 16;       // the two scales from bottom to top; how high a row of a strip is

export default async function mount(root) {
  const [{tones: cut, finds}, {lines}, {w: wide, px}] = await Promise.all([json('heard.json'), json('lines.json'), grey('tones.webp')]);
  const high = cut.h, half = (high - 1) / 2, reach = Math.exp(half * ROW), own = cut.hz, END = cut.from + wide / 2;
  const plane = heard(lines[0], 0, finds), course = {t: plane.pts.map(p => p[0]), g: plane.pts.map(p => p[1])}, BLUES = new Uint32Array(lut(NIGHT).buffer);
  const place = [...own], trip = {strips: 0, scale: 0};       // the pitch at which the middle of each strip lies; what is moving by itself
  let even = 0, A = null, sheet = null, rows = null, ride = null, stale = true;

  const box = h('div');
  root.append(box);
  root.classList.add('hold');
  const s = stage(box, {ratio: 1.22, narrow: .8, draw,
    label: 'Three strips cut out of the picture of the hour, at the note of plane 1, at twice and at three times that note. In each of them a line falls.'});

  // how high up a pitch stands, 0 to 1
  const share = f => mix(Math.log(f / OCTAVES[0]) / Math.log(OCTAVES[1] / OCTAVES[0]), (f - HERTZ[0]) / (HERTZ[1] - HERTZ[0]), even);
  function pitch(v) {                                         // and back: the pitch at a height
    let lo = 5, hi = 900;
    for (let i = 0; i < 24; i++) { const f = (lo + hi) / 2; if (share(f) < v) lo = f; else hi = f; }
    return (lo + hi) / 2;
  }
  /** The strips where they lie. Where some overlap, their mean: that is what adding them up and sharing by their number gives. */
  function blend(n) {
    if (rows?.n !== n || rows.even !== even) rows = {n, even, f: Float64Array.from({length: 3 * n}, (_, i) => pitch(2 - i / n))};     // the pitch of every row, and far beyond
    const cv = sheet?.height === n ? sheet : Object.assign(document.createElement('canvas'), {width: wide, height: n}), g = cv.getContext('2d');
    const im = g.createImageData(wide, n), out = new Uint32Array(im.data.buffer), sum = new Float32Array(wide);
    const slip = own.map((f, k) => Math.round((share(place[k]) - share(f)) * n));
    for (let y = 0; y < n; y++) {
      let count = 0;
      sum.fill(0);
      own.forEach((f, k) => {
        const p = rows.f[clamp(y + n + slip[k], 0, 3 * n - 1)], r = half - Math.log(p / f) / ROW, a = Math.floor(r), v = r - a;      // the row of the strip, from its top
        if (a < 0 || a + 1 >= high) return;
        count++;
        const i = (k * high + a) * wide;
        for (let x = 0; x < wide; x++) sum[x] += px[i + x] * (1 - v) + px[i + wide + x] * v;
      });
      if (count) for (let x = 0; x < wide; x++) out[y * wide + x] = BLUES[Math.round(sum[x] / count)];
    }
    g.putImageData(im, 0, 0);
    return cv;
  }

  function draw(g, w, hh) {
    const small = w < 560, P = small ? {x: 46, y: 16, w: w - 58, h: hh - 46} : {x: 72, y: 20, w: w - 92, h: hh - 56};
    const Y = f => P.y + P.h * (1 - share(f)), X = t => P.x + (t - cut.from) / (END - cut.from) * P.w;
    if (A?.P.h !== P.h) stale = true;
    A = {P, Y, F: y => pitch(1 - (y - P.y) / P.h)};
    if (stale) sheet = blend(Math.round(P.h));
    stale = false;
    g.imageSmoothingQuality = 'high';
    g.drawImage(sheet, P.x, P.y, P.w, P.h);
    const beside = P.x - (small ? 20 : 29);
    piano(g, P.x - (small ? 15 : 23), small ? 13 : 20, Y, [pitch(0), pitch(1)], ride?.f || 0);
    for (const f of even < .5 ? [100, 200, 400] : [100, 200, 300, 400]) text(g, String(f), beside, Y(f), {size: 12, color: C.soft, align: 'right', base: 'middle'});
    text(g, 'Hz', beside, Y(400) + 17, {size: 12, color: C.soft, align: 'right', base: 'middle'});
    for (const t of [2100, 2160, 2220]) text(g, clock(t), X(t), P.y + P.h + 8, {size: 12, color: C.soft, align: 'center', base: 'top'});
    own.forEach((f, k) => {
      const slip = Y(place[k]) - Y(f), a = Y(f * reach) + slip, b = Y(f / reach) + slip;
      g.strokeStyle = '#ffffff8c'; g.lineWidth = 1.5;
      g.beginPath(); g.roundRect(P.x + .5, a, P.w - 1, b - a, 4); g.stroke();
      text(g, `${k + 1} ×`, P.x + 10 + 36 * k, a + 19, {bold: true, halo: C.bg});
    });
    for (const k of [1, 2]) grip(g, k);
    if (ride?.f < own[0] * reach && ride.f > own[0] / reach) own.forEach((f, k) => {
      if (k === 0 || ride.all) dot(g, X(ride.t), Y(f * ride.f / own[0]) + Y(place[k]) - Y(f), 5, C.ink, C.bg);
    });
  }
  const gx = k => A.P.x + A.P.w - (k === 1 ? 100 : 30);
  function grip(g, k) {                                       // how far a strip has slid, and where to hold it
    const {Y} = A, y0 = Y(own[k]), y = Y(place[k]), x = gx(k);
    if (y - y0 > 34) {
      arrow(g, x, y0, x, y - 18, {width: 1.5});
      text(g, slid(k), x - 9, y0 + 10, {bold: true, size: 13, align: 'right', base: 'middle', halo: C.bg});
    }
    dot(g, x, y, 17, C.ink);
    g.fillStyle = C.bg;
    for (const q of [-1, 1]) { g.beginPath(); g.moveTo(x, y + q * 12); g.lineTo(x - 6, y + q * 5); g.lineTo(x + 6, y + q * 5); g.fill(); }
  }
  const keys = k => 12 * Math.log2(own[k] / place[k]);
  const slid = k => even > .5 ? `${Math.round(own[k] - place[k])} Hz` : `${Math.round(keys(k))} keys`;
  const on = k => place[k] === own[0];

  // ---- the noise: how much the lowest strip goes up and down, away from everything bright, by itself and with others on top
  const quiet = Array.from({length: high * wide}, (_, i) => i).filter(i => i % 3 === 0 && own.every((_, k) => px[k * high * wide + i] < 150));
  const flicker = strips => {
    let sum = 0, square = 0;
    for (const i of quiet) {
      let v = 0;
      for (const k of strips) v += px[k * high * wide + i] / strips.length;
      sum += v; square += v * v;
    }
    return Math.sqrt(square / quiet.length - (sum / quiet.length) ** 2);
  };
  const alone = flicker([0]), noise = {'': 1, 1: flicker([0, 1]) / alone, 2: flicker([0, 2]) / alone, 12: flicker([0, 1, 2]) / alone};

  // ---- what it says
  const say = says(), out = [readout('Second strip', 'hear'), readout('Third strip', 'hear'), readout('Noise', 'hear')];
  function tell() {
    const both = on(1) && on(2);
    [1, 2].forEach(k => out[k - 1].set(slid(k), place[k] === own[k] ? 'not moved' : even > .5 ? 'down' : `pitch ÷ ${(own[k] / place[k]).toFixed(1)}`));
    out[2].set(even > .5 ? '–' : noise[[1, 2].filter(on).join('')].toFixed(2), even > .5 ? '' : 'of one strip’s');
    say.set(even > .5 ? on(1) || on(2)
      ? 'With evenly spaced hertz the lines don’t match. The second strip is twice as tall as the first and the third three times, so their lines fall more steeply.'
      : 'With evenly spaced hertz, twice the note is twice as tall. Slide the strips as you like: the lines never lie on each other.'
      : both ? 'What all three share, the line, stays bright. What only one of them has fades to a third: a boat, a speck of noise.'
        : on(1) ? 'Twelve keys down is one octave: every pitch in the strip is halved. Both lines are one, from end to end. Now the third.'
          : on(2) ? 'Nineteen keys down: every pitch in the strip is divided by three. Both lines are one, from end to end. Now the second.'
            : 'Three strips of the picture, at the note of plane 1, at twice and at three times that note. Drag the two upper ones down onto the lowest.');
    lay.textContent = both ? 'Take them apart' : 'Lay them on each other';
  }
  const moved = () => { stale = true; tell(); s.redraw(); };
  function put(k, f) {
    const close = (g, n) => Math.abs(12 * Math.log2(f / g)) < n;                                   // it snaps into place
    trip.strips++;
    place[k] = close(own[0], .45) ? own[0] : close(own[k], .3) ? own[k] : clamp(f, own[0] * .94, own[k] * 1.04);
    moved();
  }
  const grips = [1, 2].map(k => s.handle({
    at: () => A ? [gx(k), A.Y(place[k])] : [0, 0], label: `The strip at ${k === 1 ? 'twice' : 'three times'} the note`, hint: k === 1, cursor: 'ns-resize',
    value: () => place[k] === own[k] ? 'at its own place' : on(k) ? 'on the lowest strip' : `${slid(k)} down`,
    move: (x, y) => put(k, A.F(y)),
    nudge: (dx, dy, big) => put(k, place[k] * 2 ** (-(dy || -dx) * (big ? 4 : 1) / 12)),
  }));
  function go(what, ms, f) {                                  // moves something by itself, until something else does
    const mine = ++trip[what], t0 = performance.now(), step = now => {
      if (mine !== trip[what]) return;
      const v = calm.matches ? 1 : clamp((now - t0) / ms, 0, 1);
      f(v); moved();
      if (v < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }
  const lay = button('', () => {
    grips[0].el.classList.remove('hint');
    const from = [...place], to = on(1) && on(2) ? own : [own[0], own[0], own[0]];
    go('strips', 1900, v => {
      for (const k of [1, 2]) { const u = ease(clamp(v * 1.7 - (k - 1) * .7, 0, 1)); place[k] = u === 1 ? to[k] : from[k] * (to[k] / from[k]) ** u; }
    });
  }, {main: true});
  const scale = choice({label: 'Evenly spaced are', value: 'octaves', options: [['octaves', 'the octaves'], ['hertz', 'the hertz']], change: v => {
    const from = even, to = v === 'hertz' ? 1 : 0;
    go('scale', 900, u => { even = mix(from, to, ease(u)); });
  }});
  const play = (timbre, all) => () => {                       // the real fall, sixteen times faster and an octave higher
    const pts = [], a = 2106, b = 2200, mine = {all}, t0 = performance.now() + 60;
    for (let t = a; t <= b; t += 2) pts.push([(t - a) / FAST, 2 * own[0] * at(course, t), 1]);
    glide(pts, {timbre, volume: .3, done: () => { if (ride === mine) { ride = null; s.redraw(); } }});
    if (calm.matches) return;
    ride = mine;
    const step = now => {
      if (ride !== mine) return;
      mine.t = clamp(a + (now - t0) / 1000 * FAST, a, b);
      mine.f = own[0] * at(course, mine.t);
      s.redraw();
      requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  };
  root.append(tells(say, ...out), row(lay, listen('Hear one line', play('pure', false)), listen('Hear all three', play([1, .75, .4], true))), row(scale),
    h('figcaption', {}, `Real strips of plane 1, from ${clock(cut.from)} to ${clock(END)}. The tone follows its real fall, sixteen times faster and an octave higher.`));
  tell();
}
