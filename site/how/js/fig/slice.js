// How a picture of sound is made: take a short piece, measure how much of each pitch is in it, paint that as one column,
// move on. The sound is invented (hiss, two hums, two knocks and a passing plane), the measuring is real.
import {stage, calm, C, text, line, axes, lut} from '../lib/stage.js';
import {row, slider, button, tries, says, tells, h} from '../lib/ui.js';
import {pass, random, clamp, mix, ease} from '../lib/physics.js';
import {addTone, spectrogram} from '../lib/dsp.js';
import {listen, play, stop} from '../lib/sound.js';

const FS = 800, SECS = 30, PAD = 2.1, LO = 60, HI = 220, NT = 300, NF = 320;      // samples a second, the strip, the picture
const PLANE = {v: 112, d: 950, f0: 132, tc: 14.5}, HUMS = [82, 84], KNOCKS = [4.65, 5.15];
const QUIET = 3, LOUD = 15;                                   // dB above the hiss: navy and white

/** The invented sound, with a little more at both ends so that every window is full. The hiss has strength 1. */
function invent() {
  const r = random(11), x = Float32Array.from({length: Math.round((SECS + 2 * PAD) * FS)}, () => r.normal());
  for (const f of HUMS) addTone(x, FS, () => [f, .36], [1], -PAD);
  addTone(x, FS, t => { const p = pass(t, PLANE); return [p.f, .55 * (PLANE.d / p.r) ** .7]; }, [1], -PAD);
  for (const at of KNOCKS) x[Math.round((at + PAD) * FS)] += 55;      // a knock is over at once, and holds every pitch
  return x;
}

/** The same samples, k times as many: smooth in between (for the loudspeaker, which wants more than 800 a second). */
function finer(x, k, reach = 8) {
  const y = new Float32Array(x.length * k), weights = Array.from({length: k}, (_, p) => Array.from({length: 2 * reach}, (_, j) => {
    const d = p / k - (j - reach + 1);
    return (d ? Math.sin(Math.PI * d) / (Math.PI * d) : 1) * Math.cos(Math.PI * d / (2 * reach)) ** 2;
  }));
  for (let i = 0; i < y.length; i++) {
    const w = weights[i % k], a = Math.floor(i / k) - reach + 1;
    for (let j = 0; j < w.length; j++) y[i] += (x[a + j] || 0) * w[j];
  }
  return y;
}

export default function mount(root) {
  const x = invent(), table = lut();
  let win = 1, pos = calm.matches ? 17 : 2.5, sweep = !calm.matches, rate = 2.4, speaker = null, now = measure(pos), busy = false;

  /** How strong every pitch is in the window around a moment, in dB above the hiss. */
  function measure(at) {
    const m = Math.round(win * FS), n = m <= 1024 ? 2048 : 4096, a = Math.round((at + PAD) * FS - m / 2);
    const S = spectrogram(x.subarray(a, a + m), FS, {win: m / FS, hop: win, lo: LO - 2, hi: HI + 2, pad: .999 * n / m});
    const hiss = 10 * Math.log10(.375 * m), wide = Math.max(1, Math.round((HI - LO) / NF / S.df));
    return Float32Array.from({length: NF}, (_, j) => {
      const k = (LO + (j + .5) * (HI - LO) / NF - S.f0) / S.df, i = Math.floor(k);
      if (wide === 1) return mix(S.v[i], S.v[i + 1], k - i) - hiss;
      return Math.max(...S.v.subarray(Math.round(k - wide / 2), Math.round(k + wide / 2) + 1)) - hiss;
    });
  }
  const shade = dB => Math.round(255 * clamp((dB - QUIET) / (LOUD - QUIET), 0, 1));

  // ---- the picture, one column at a time. seen: 0 not yet, 1 painted, 2 to be painted again with the new window
  const seen = new Uint8Array(NT), sheet = document.createElement('canvas'), brush = document.createElement('canvas');
  sheet.width = NT; brush.width = 1;
  sheet.height = brush.height = NF;
  const pen = sheet.getContext('2d'), tip = brush.getContext('2d'), one = pen.createImageData(1, NF);
  const column = levels => {
    for (let j = 0; j < NF; j++) { const c = 4 * shade(levels[j]); one.data.set(table.subarray(c, c + 4), 4 * (NF - 1 - j)); }
    return one;
  };
  const index = at => clamp(Math.floor(at / SECS * NT), 0, NT - 1);
  const mend = () => {                                        // what is missing, nearest to the window first, a little in every frame
    const t0 = performance.now(), here = index(pos);
    let more = false;
    for (let k = 0; k < NT; k++) for (const i of k ? [here + k, here - k] : [here]) if (seen[i] === 2) {
      if (performance.now() - t0 > 9) { more = true; break; }
      pen.putImageData(column(measure((i + .5) * SECS / NT)), i, 0);
      seen[i] = 1;
    }
    busy = more;
    if (more) requestAnimationFrame(mend);
    s.redraw();
  };
  const repaint = () => { if (!busy) { busy = true; requestAnimationFrame(mend); } };
  const go = to => {                                          // moves the window and paints what it passes over
    const a = index(pos), b = index(to);
    for (let i = Math.min(a, b); i <= Math.max(a, b); i++) if (!seen[i]) seen[i] = 2;
    pos = clamp(to, 0, SECS);
    now = measure(pos);
    tip.putImageData(column(now), 0, 0);
    repaint();
  };

  // ---- drawing
  const box = h('div');
  root.classList.add('hold');
  root.append(box);
  let A = null, wave = null;
  const s = stage(box, {ratio: 1.86, narrow: .82, auto: true, draw,
    label: 'Top: the sound as one long wiggly line, with a window on it. Below: the picture painted from it, pitch against time. Right: how much of each pitch is in the window.'});

  function layout(w, hh) {
    const small = w < 560, left = small ? 32 : 46, gap = small ? 8 : 24, side = small ? w * .29 : w * .25, edge = small ? 8 : 18, y = small ? 30 : 36;
    const across = w - left - gap - side - edge, tall = hh * (small ? .17 : .2), top = y + tall + (small ? 30 : 40), low = hh - top - 34;
    return {small, wave: {x: left, y, w: across, h: tall}, picture: {x: left, y: top, w: across, h: low},
      zoom: {x: left + across + gap, y, w: side, h: tall}, bars: {x: left + across + gap, y: top, w: side, h: low}};
  }
  function trace(b) {                                         // the whole sound as one shape: highest and lowest value of every pixel
    const p = new Path2D(), n = Math.floor(b.w), mid = b.y + b.h / 2, k = b.h / 2 / 7;
    for (let i = 0; i < n; i++) {
      let lo = 0, hi = 0;
      for (let j = Math.floor((PAD + i / n * SECS) * FS), e = j + SECS * FS / n; j < e; j++) { lo = Math.min(lo, x[j]); hi = Math.max(hi, x[j]); }
      p.moveTo(b.x + i + .5, mid - clamp(hi * k, 0, b.h / 2)); p.lineTo(b.x + i + .5, mid - clamp(lo * k, -b.h / 2, 0) + .6);
    }
    return p;
  }

  function draw(g, w, hh, t, dt) {
    if (sweep && dt) {
      go(pos + dt * rate);
      if (pos >= SECS) finish();
    }
    if (!A || A.for !== `${w}x${hh}`) { A = {...layout(w, hh), for: `${w}x${hh}`}; wave = trace(A.wave); }
    const {small, wave: W, picture: P, zoom: Z, bars: B} = A, X = at => P.x + at / SECS * P.w, half = Math.max(1.5, win / SECS * P.w / 2), px = X(pos);
    const x0 = Math.max(P.x, px - half), x1 = Math.min(P.x + P.w, px + half);

    g.fillStyle = C.deep;
    for (const b of [W, P, Z]) g.fillRect(b.x, b.y, b.w, b.h);
    g.strokeStyle = C.hearDim; g.lineWidth = 1; g.stroke(wave);
    g.save();                                                 // the part under the window lights up
    g.beginPath(); g.rect(x0, W.y, x1 - x0, W.h); g.clip();
    g.fillStyle = C.lift; g.fillRect(x0, W.y, x1 - x0, W.h);
    g.strokeStyle = C.ink; g.stroke(wave);
    g.restore();

    g.imageSmoothingEnabled = true;
    g.drawImage(sheet, P.x, P.y, P.w, P.h);
    const below = x0 < P.x + (small ? 100 : 256) ? P.y : W.y + W.h;           // not through the title between the two
    g.fillStyle = '#ffffff1c'; g.fillRect(x0, below, x1 - x0, P.y + P.h - below);
    g.strokeStyle = C.ink; g.lineWidth = 1.5;
    g.strokeRect(x0, W.y, x1 - x0, W.h);
    line(g, [[px, below], [px, P.y + P.h]], {width: 1.2, alpha: .85});
    const {Y} = axes(g, {...P, tr: [0, SECS], fr: [LO, HI], fx: v => `${v} s`, grid: false,
      xs: small ? [0, 10, 20, 30] : [0, 5, 10, 15, 20, 25, 30], ys: small ? [80, 120, 160, 200] : [60, 80, 100, 120, 140, 160, 180, 200, 220]});

    const m = Math.round(win * FS), a = Math.round((pos + PAD) * FS - m / 2), pts = [];      // the window, up close
    for (let i = 0, step = Math.max(1, m / (Z.w * 2)); i < m; i += step) pts.push([Z.x + i / m * Z.w, Z.y + Z.h / 2 - clamp(x[a + Math.floor(i)] / 7, -1, 1) * Z.h / 2]);
    line(g, pts, {color: C.hear, width: 1});
    g.strokeStyle = C.ink; g.lineWidth = 1.5; g.strokeRect(Z.x, Z.y, Z.w, Z.h);

    const strip = small ? 7 : 12, bx = B.x + strip + (small ? 4 : 7), bw = B.x + B.w - bx, tall = dB => bw * clamp(dB / 21, 0, 1);
    g.drawImage(brush, B.x, B.y, strip, B.h);                 // the same column as colours and as bars
    g.beginPath(); g.moveTo(bx, B.y + B.h);
    for (let j = 0; j < NF; j++) g.lineTo(bx + tall(now[j]), B.y + B.h * (1 - (j + .5) / NF));
    g.lineTo(bx, B.y); g.closePath();
    g.fillStyle = C.hear; g.fill();
    line(g, [[bx, B.y], [bx, B.y + B.h]], {color: C.line, width: 1});
    for (const [name, f, off] of [['the plane', pass(pos, PLANE).f, small ? -11 : -15], ['the hum', (HUMS[0] + HUMS[1]) / 2, small ? 18 : 22]]) {
      if (loud(f) > 7.5) text(g, small ? name.slice(4) : `${name}, ${f.toFixed(0)} Hz`, B.x + B.w, Y(f) + off, {size: 12, align: 'right', halo: C.bg});
    }

    const label = (words, bx0, y) => text(g, words, bx0, y, {size: small ? 12 : 13, color: C.soft});
    label(small ? 'The sound' : 'The sound: 30 seconds, one long wiggly line', W.x, W.y - 10);
    label(small ? 'Up close' : Z.w < 230 ? `Up close: ${words(win)}` : `Inside the window, up close: ${words(win)}`, Z.x, Z.y - 10);
    label(small ? 'The picture, Hz' : 'The picture: pitch in hertz, against time', P.x, P.y - 10);
    label(small ? 'How much' : 'How much of each pitch', B.x, B.y - 10);
    const note = (str, at, f, dy, align = 'left') => { if (seen[index(at)] === 1) text(g, str, X(at), Y(f) + dy, {size: 12, halo: C.bg, align}); };
    note(small ? 'plane' : 'the plane', 9.5, pass(9.5, PLANE).f, -14);
    note(small ? 'hum' : 'a hum', 24, HUMS[1], -13);
    note(small ? 'knock' : 'a knock', 6, 214, 12);
  }

  // ---- in words: what happens while it paints, what the length of the window does, and what the window holds
  const PAINTING = 'The window moves along the sound. How much of each pitch is in it becomes one column of the picture, bright where there is a lot.';
  const say = says(PAINTING);
  const ofLength = () => win > 1.7 ? 'A long window tells pitches apart very finely: the hum turns out to be two hums. But the knock becomes a broad stripe, and the steep part of the fall washes out.'
    : win < .45 ? 'A short window tells exactly when something happens: the knock turns out to be two knocks. But the line of the plane is smeared over many pitches.'
      : 'About a second is a good middle: the line of the plane is thin, and you can still see when things happen.';
  const loud = f => Math.max(...now.subarray(Math.max(0, Math.floor((f - 3 - LO) / (HI - LO) * NF)), Math.floor((f + 3 - LO) / (HI - LO) * NF)));
  const inside = () => {
    if (KNOCKS.some(k => Math.abs(k - pos) < win / 2)) return 'In the window now: a knock. It holds every pitch at once, so the whole column lights up.';
    const f = pass(pos, PLANE).f, plane = loud(f) > 7.5 ? `the plane at ${f.toFixed(0)}\u00a0Hz` : 'the plane, smeared over many pitches';
    return `In the window now: ${plane}, the hum at ${(HUMS[0] + HUMS[1]) / 2}\u00a0Hz, and hiss, which has a little of every pitch.`;
  };

  // ---- the window by hand
  const take = to => { halt(); go(to); say.set(inside()); };
  s.handle({
    at: () => A ? [clamp(A.wave.x + pos / SECS * A.wave.w, 0, s.w), A.wave.y + A.wave.h / 2] : [0, 0], label: 'The window on the sound', hint: true, cursor: 'ew-resize',
    value: () => `${pos.toFixed(1)} seconds`,
    move: px => take((px - A.wave.x) / A.wave.w * SECS),
    nudge: (dx, dy, big) => take(pos + (dx || -dy) * (big ? 2 : .2)),
  });
  s.scrub((px, py, phase) => { if (phase !== 'end' && px < A.wave.x + A.wave.w + 12) take((px - A.wave.x) / A.wave.w * SECS); });

  // ---- controls
  const words = v => v < .995 ? `${v.toFixed(2)} s` : `${v.toFixed(1)} s`;
  const start = button('Paint it again', () => {
    if (sweep) { stop(); halt(); say.set(ofLength()); return; }
    stop();
    begin(2.4);
  }, {main: true});
  function begin(speed) {
    seen.fill(0); pen.clearRect(0, 0, NT, NF);
    pos = 0; rate = speed; sweep = true;
    start.textContent = 'Stop'; say.set(PAINTING);
    s.play(); s.redraw();
  }
  function halt() { sweep = false; start.textContent = 'Paint it again'; s.pause(); }
  function finish() {                                         // back to the middle of the fall, where there is something to see
    halt(); say.set(ofLength());
    const from = pos, t0 = performance.now(), step = t => {
      if (sweep) return;
      const u = ease(clamp((t - t0) / 1100, 0, 1));
      pos = mix(from, 15.5, u); now = measure(pos); tip.putImageData(column(now), 0, 0); s.redraw();
      if (u < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }
  const length = slider({label: 'Length of the window', min: Math.log2(.1), max: 2, step: .01, value: 0, write: v => words(2 ** v), change: v => set(2 ** v), kind: 'know'});
  function set(v) {
    win = v; length.value = Math.log2(v);
    for (let i = 0; i < NT; i++) if (seen[i] === 1) seen[i] = 2;
    now = measure(pos); tip.putImageData(column(now), 0, 0);
    repaint();
    say.set(ofLength());
  }
  const aloud = () => {                                       // finer samples, played twice as fast, while the window runs along
    speaker ||= finer(x.slice(Math.round(PAD * FS), Math.round((PAD + SECS) * FS)).map(v => clamp(v, -6, 6)), 5);
    begin(2);
    play(speaker, 8000, {volume: .16});
  };
  const whole = () => { if (!sweep) { for (let i = 0; i < NT; i++) if (!seen[i]) seen[i] = 2; } };      // the tries need the whole picture
  root.append(
    tells(say), row(start, listen('Hear it', aloud), length),
    tries([['A very short window', () => { whole(); set(.1); }], ['A very long one', () => { whole(); set(4); }], ['One second', () => { whole(); set(1); }]]),
    h('figcaption', {}, 'An invented sound: hiss, a hum, a knock and a passing plane. “Hear it” plays it twice as fast, so everything is an octave higher.'));
  if (calm.matches) { seen.fill(2); repaint(); } else { start.textContent = 'Stop'; seen.fill(2, 0, index(pos) + 1); repaint(); }
  set(1);
  if (sweep) say.set(PAINTING);
}
