// From sound to picture to line: the same steps as the program (afg/audio.py), small enough for a web page.
// A picture ("spectrogram") is {nt, nf, t0, dt, f0, df, v}: v[i * nf + j] belongs to time t0 + i dt and pitch f0 + j df.
import {median} from './physics.js';

/** Fast Fourier transform, in place. The length must be a power of two. */
export function fft(re, im) {
  const n = re.length;
  for (let i = 1, j = 0; i < n; i++) {
    let bit = n >> 1;
    for (; j & bit; bit >>= 1) j ^= bit;
    j ^= bit;
    if (i < j) { [re[i], re[j]] = [re[j], re[i]]; [im[i], im[j]] = [im[j], im[i]]; }
  }
  for (let len = 2; len <= n; len <<= 1) {
    const a = -2 * Math.PI / len, cr = Math.cos(a), ci = Math.sin(a), half = len >> 1;
    for (let i = 0; i < n; i += len) {
      let wr = 1, wi = 0;
      for (let k = i; k < i + half; k++) {
        const xr = re[k + half] * wr - im[k + half] * wi, xi = re[k + half] * wi + im[k + half] * wr;
        re[k + half] = re[k] - xr; im[k + half] = im[k] - xi; re[k] += xr; im[k] += xi;
        const t = wr * cr - wi * ci; wi = wr * ci + wi * cr; wr = t;
      }
    }
  }
}

/** Sound to picture, in dB. x: samples, fs: samples a second, win and hop in seconds, lo and hi in hertz. Each column is
 *  the strength of every pitch in one short window (Hann shape). pad: how many times finer the pitches are read. */
export function spectrogram(x, fs, {win = 1, hop = .2, lo = 50, hi = 250, pad = 2} = {}) {
  const m = Math.round(win * fs), n = 2 ** Math.ceil(Math.log2(m * pad) - 1e-9), step = Math.round(hop * fs), df = fs / n;
  const j0 = Math.floor(lo / df), nf = Math.ceil(hi / df) - j0 + 1, nt = Math.max(0, Math.floor((x.length - m) / step) + 1);
  const shape = Float64Array.from({length: m}, (_, i) => .5 - .5 * Math.cos(2 * Math.PI * i / m)), v = new Float32Array(nt * nf);
  const re = new Float64Array(n), im = new Float64Array(n);
  for (let i = 0; i < nt; i++) {
    re.fill(0); im.fill(0);
    for (let k = 0; k < m; k++) re[k] = x[i * step + k] * shape[k];
    fft(re, im);
    for (let j = 0; j < nf; j++) v[i * nf + j] = 10 * Math.log10(re[j0 + j] ** 2 + im[j0 + j] ** 2 + 1e-12);
  }
  return {nt, nf, t0: win / 2, dt: step / fs, f0: j0 * df, df, v};
}

/** Takes off the background: every pitch minus its own usual level (the median over block seconds), then every moment
 *  minus its own hiss (the median over the pitches). */
export function whiten(S, block = 120) {
  const {nt, nf} = S, v = Float32Array.from(S.v), n = Math.max(1, Math.min(nt, Math.round(block / S.dt)));
  for (let a = 0; a < nt; a += n) {
    const b = nt - a < 1.5 * n ? nt : a + n;
    for (let j = 0; j < nf; j++) {
      const col = new Float32Array(b - a);
      for (let i = a; i < b; i++) col[i - a] = v[i * nf + j];
      const m = col.sort()[col.length >> 1];
      for (let i = a; i < b; i++) v[i * nf + j] -= m;
    }
    if (b === nt) break;
  }
  for (let i = 0; i < nt; i++) {
    const m = Float32Array.from(v.subarray(i * nf, (i + 1) * nf)).sort()[nf >> 1];
    for (let j = 0; j < nf; j++) v[i * nf + j] -= m;
  }
  return {...S, v};
}

/** Takes out notes that hold still: at each pitch, minus the usual level of the 20 s around (where that is above 0). */
export function unsteady(S, seconds = 20) {
  const {nt, nf} = S, v = new Float32Array(nt * nf), half = Math.round(seconds / S.dt / 2);
  for (let j = 0; j < nf; j++) for (let i = 0; i < nt; i++) {
    const a = Math.max(0, i - half), b = Math.min(nt, i + half + 1), s = new Float32Array(Math.ceil((b - a) / 4));
    for (let k = 0; k < s.length; k++) s[k] = S.v[(a + k * 4) * nf + j];
    v[i * nf + j] = S.v[i * nf + j] - Math.max(0, s.sort()[s.length >> 1]);
  }
  return {...S, v};
}

/** The best line through a picture that may only fall, or hold, and not jump: dynamic programming, the way a car's
 *  satnav finds a route. For each column and pitch it keeps the best total so far and where it came from.
 *  from, to: columns; drop: the most it may fall in one column (rows); rise: the same upwards; cost: what a row of
 *  change costs, dB; gain(level): what a level is worth. Returns {path: row for each column, total}. */
export function ridge(S, {from = 0, to = S.nt, drop = 8, rise = 1, cost = .3, lo = 0, hi = S.nf, gain = v => Math.min(15, Math.max(0, v))} = {}) {
  const n = to - from, m = hi - lo, back = new Int16Array(n * m);
  let best = new Float32Array(m), next = new Float32Array(m);
  for (let j = 0; j < m; j++) best[j] = gain(S.v[from * S.nf + lo + j]);
  for (let i = 1; i < n; i++) {
    for (let j = 0; j < m; j++) {
      let top = -Infinity, at = j;
      for (let k = Math.max(0, j - rise); k <= Math.min(m - 1, j + drop); k++) {
        const s = best[k] - cost * Math.abs(k - j);
        if (s > top) { top = s; at = k; }
      }
      next[j] = top + gain(S.v[(from + i) * S.nf + lo + j]);
      back[i * m + j] = at;
    }
    [best, next] = [next, best];
  }
  let j = best.indexOf(Math.max(...best));
  const total = best[j], path = new Int16Array(n);
  for (let i = n - 1; i >= 0; i--) { path[i] = lo + j; j = back[i * m + j]; }
  return {path, total};
}

/** Grey levels (0 to 255, loud is white, high pitch on top) for stage.js' colour(): lo and hi in dB. */
export function levels(S, lo = 1.5, hi = 14, gamma = .8) {
  const {nt, nf} = S, out = new Uint8Array(nt * nf);
  for (let i = 0; i < nt; i++) for (let j = 0; j < nf; j++) {
    const u = Math.min(1, Math.max(0, (S.v[i * nf + j] - lo) / (hi - lo)));
    out[(nf - 1 - j) * nt + i] = 255 * u ** gamma;
  }
  return out;
}

/** The sound of a line that glides: phase added up sample by sample. curve(t) gives [hertz, loudness]; parts: how loud
 *  each multiple of the note is. Adds onto x. */
export function addTone(x, fs, curve, parts = [1, .5, .3], t0 = 0) {
  let phase = 0;
  for (let i = 0; i < x.length; i++) {
    const [f, a] = curve(t0 + i / fs);
    phase += 2 * Math.PI * f / fs;
    if (a > 0) for (let k = 0; k < parts.length; k++) x[i] += a * parts[k] * Math.sin((k + 1) * phase);
  }
  return x;
}
export {median};
