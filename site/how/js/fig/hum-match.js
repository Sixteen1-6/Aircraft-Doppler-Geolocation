// The pitch of the three power grids through one day, the hum in the recording, and how well a strip of the one fits on
// the line of the other. It is the sum of the hum clock (sound-cues/soundcues/humclock.py). Only one thing is left out:
// here the recorder's own clock is taken to be right.
import {json} from '../lib/data.js';
import {median} from '../lib/physics.js';

export const DAY = 86400, HOUR = 3600, NEED = 1.5, AWAY = 60;     // s; how far ahead the best start must be; what counts as another start, s
const NONE = -128;                                           // a moment the log misses

/** Grey levels of a picture in data/, row by row from the top. */
async function grey(name, {w, h}) {
  const r = await fetch(new URL(`../../data/${name}`, import.meta.url));
  if (!r.ok) throw new Error(`${name}: ${r.status}`);
  const bmp = await createImageBitmap(await r.blob()), cv = document.createElement('canvas');
  cv.width = w; cv.height = h;
  const g = cv.getContext('2d', {willReadFrequently: true});
  g.drawImage(bmp, 0, 0);
  bmp.close();
  const d = g.getImageData(0, 0, w, h).data;
  return Uint8Array.from({length: w * h}, (_, i) => d[i * 4]);
}

/** Evidence for a hum, w moments by h pitches (high ones first), ready to be scored: every pitch minus its own usual
 *  level in this hour, so that a hum that never moves counts for nothing, and how much each pitch varies. */
export function prepare(px, w, h, reach, fine = 1) {
  const v = new Float32Array(w * h), wobble = new Float32Array(h);
  for (let y = 0; y < h; y++) {
    let sum = 0, squares = 0;
    for (let k = 0; k < w; k++) { sum += px[y * w + k]; squares += px[y * w + k] ** 2; }
    for (let k = 0; k < w; k++) v[y * w + k] = px[y * w + k] - sum / w;
    wobble[y] = squares / w - (sum / w) ** 2;
  }
  return {px, w, h, reach, fine, v, wobble};
}

/** The same strip, turned around: its end first. */
export function turned({px, w, h, reach, fine}) {
  return prepare(px.map((_, i) => px[i - i % w + w - 1 - i % w]), w, h, reach, fine);
}

/** Everything for the pictures: lines {east, west, texas} of the grids, strip (the hum in the recording), known (its real
 *  start), areas for the map. */
export const load = async () => {
  const d = await json('hum.json');
  if (!d.ready) {
    const lines = {};
    for (const [k, g] of Object.entries(d.grids)) lines[k] = Int8Array.from(atob(g.line), c => c.charCodeAt(0));
    d.ready = grey('hum.webp', d.whole).then(px => ({...d, lines, strip: prepare(px, d.whole.w, d.whole.h, d.whole.reach)}));
  }
  return d.ready;
};
/** The same with the hum's multiples one by one: parts [{m: which multiple of 60 Hz, px, w, h, reach, fine}, …]. */
export const loadParts = async () => {
  const d = await load(), {w, h, reach, fine, multiples} = d.parts, px = await grey('hum-parts.webp', {w, h}), one = h / multiples.length;
  return {...d, parts: multiples.map((m, i) => ({m, w, h: one, reach, fine, px: px.slice(i * one * w, (i + 1) * one * w)}))};
};

/** How far the grid was from 60 Hz (thousandths of a hertz) at s seconds after midnight; NaN where nobody knows. */
export function pitch(line, s) {
  const x = s / 8, i = Math.floor(x), a = line[i], b = line[Math.min(i + 1, line.length - 1)];
  return a === NONE || b === NONE || a === undefined ? NaN : (a + (b - a) * (x - i)) / 2;
}

/** The evidence along the grid's line when the strip begins at start: [what each moment brings, the usual size of the sum]. */
export function along(strip, line, start) {
  const {w, h, reach, fine, v, wobble} = strip, out = new Float32Array(w);
  let usual = 0;
  for (let k = 0; k < w; k++) {
    const y = Math.round((reach - pitch(line, start + 16 + 8 * k)) / fine);
    if (y >= 0 && y < h) { out[k] = v[y * w + k]; usual += wobble[y]; }
  }
  return [out, Math.sqrt(usual)];
}
const one = (strip, line, start) => { const [e, usual] = along(strip, line, start); return e.reduce((a, b) => a + b, 0) / usual; };

/** Tries every start of the day, 8 seconds apart. A fit of 1 is the usual size of chance on this day. Returns {fit: for
 *  each start, best: {s, fit}, luck: the best start more than a minute away, lead, at(s): the fit of any start}. */
export function search(strip, line) {
  const {w, h, reach, fine, v, wobble} = strip, n = (DAY - HOUR) / 8 + 1, raw = new Float32Array(n);
  const rows = Int16Array.from(line, m => m === NONE ? -1 : Math.min(h - 1, Math.max(0, Math.round((reach - m / 2) / fine))));
  for (let i = 0; i < n; i++) {
    let sum = 0, usual = 0;
    for (let k = 0; k < w; k++) { const y = rows[i + 2 + k]; if (y >= 0) { sum += v[y * w + k]; usual += wobble[y]; } }
    raw[i] = sum / Math.sqrt(usual);
  }
  const top = raw.indexOf(raw.reduce((a, b) => Math.max(a, b))), others = raw.filter((_, i) => Math.abs(i - top) * 8 >= AWAY);
  const mid = median(others), size = 1.4826 * median(others.map(x => Math.abs(x - mid)));
  const at = s => (one(strip, line, s) - mid) / size, fit = raw.map(x => (x - mid) / size);
  let best = {s: top * 8, fit: fit[top]}, luck = {s: 0, fit: -9};
  for (let s = top * 8 - 8; s <= top * 8 + 8; s++) if (at(s) > best.fit + 1e-6) best = {s, fit: at(s)};       // then every second near it
  fit.forEach((x, i) => { if (Math.abs(i - top) * 8 >= AWAY && x > luck.fit) luck = {s: i * 8, fit: x}; });
  return {fit, best, luck, lead: best.fit - luck.fit, at, mid, size};
}
