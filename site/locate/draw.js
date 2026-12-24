// Draws a recording as a picture of pitch against time, away from the page, which stays usable meanwhile. It takes the
// small recording that sound.js makes and gives grey levels: what is louder than its usual surroundings is bright, as in
// the first step of the search. Pitches are spaced as on a piano, so that every harmonic of a plane falls alike.
import {spectrogram, whiten} from '../how/js/lib/dsp.js';

const RATE = 2000, LOW = 36, HIGH = 850, ROWS = 230, LOOKS = 3;       // Hz; windows that share a column
const FAINT = .8, STRONG = 6.5;                                       // standard deviations: black, and white

export function drawn(samples, columns = 1400) {
  const x = Float32Array.from(samples, v => v / 32768), seconds = x.length / RATE;
  const cols = Math.min(columns, Math.max(50, Math.floor(seconds * 2))), hop = Math.max(.25, (seconds - 1.1) / cols / LOOKS);
  const S = whiten(spectrogram(x, RATE, {win: 1, hop, lo: LOW - 2, hi: HIGH + 2, pad: 1}));
  const w = Math.floor(S.nt / LOOKS), z = new Float32Array(w * ROWS);
  for (let r = 0; r < ROWS; r++) {
    const mid = LOW * (HIGH / LOW) ** (r / (ROWS - 1)), half = Math.max(S.df * .75, mid * Math.log(HIGH / LOW) / ROWS / 2);
    const a = Math.max(0, Math.round((mid - half - S.f0) / S.df)), b = Math.min(S.nf - 1, Math.round((mid + half - S.f0) / S.df));
    let sum = 0;
    for (let c = 0; c < w; c++) {
      let s = 0;
      for (let i = c * LOOKS; i < (c + 1) * LOOKS; i++) for (let j = a; j <= b; j++) s += Math.max(-6, S.v[i * S.nf + j]);
      z[(ROWS - 1 - r) * w + c] = s /= LOOKS * (b - a + 1);
      sum += s;
    }
    const row = z.subarray((ROWS - 1 - r) * w, (ROWS - r) * w), mean = sum / w;
    const off = Float32Array.from(row, v => Math.abs(v - mean)).sort()[w >> 1] * 1.48 || 1;      // the usual spread
    for (let c = 0; c < w; c++) row[c] = (row[c] - mean) / off;
  }
  const levels = Uint8Array.from(z, v => 255 * Math.min(1, Math.max(0, (v - FAINT) / (STRONG - FAINT))) ** .8);
  return {levels, w, h: ROWS, low: LOW, high: HIGH, seconds};
}

if (typeof document === 'undefined') globalThis.onmessage = e => { const p = drawn(e.data); postMessage(p, [p.levels.buffer]); };
