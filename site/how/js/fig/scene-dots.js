// Titles made of points, for "The search": where the points stand in the letters, and which goes where when they fly.
import {HEAD} from '../lib/stage.js';

export const face = size => `600 ${size}px ${HEAD}`;
const pause = () => new Promise(done => setTimeout(done));    // the page stays quick while this works

/** n points spread evenly over the ink of some words: pairs x, y from the left end of the baseline, measured in the size
 *  of the letters. Uses the face that is there: wait for document.fonts.load(face(100)) first. About 60 ms, in slices. */
export async function inked(words, n) {
  const SIZE = 240, PAD = 8, cv = document.createElement('canvas'), g = cv.getContext('2d', {willReadFrequently: true}), ink = [];
  g.font = face(SIZE);
  const W = cv.width = Math.ceil(g.measureText(words).width) + 2 * PAD, H = cv.height = Math.ceil(SIZE * 1.4);
  g.font = face(SIZE);
  g.fillText(words, PAD, SIZE);
  const px = g.getImageData(0, 0, W, H).data, full = (x, y) => px[4 * (y * W + x) + 3] > 127;
  for (let y = 0; y < H; y++) for (let x = y % 2; x < W; x += 2) if (full(x, y)) ink.push(x, y);
  await pause();
  // a honeycomb over the letters, as wide as it can be with n of its points on ink
  const comb = d => {
    const at = [];
    for (let j = 0, y = 0; (y = Math.round(j * d * .866)) < H; j++) for (let i = 0, x = 0; (x = Math.round((i + j % 2 / 2) * d)) < W; i++) if (full(x, y)) at.push(x, y);
    return at;
  };
  let lo = 1, hi = 40;
  for (let i = 0; i < 20; i++) { const d = (lo + hi) / 2; if (comb(d).length >= 2 * n) lo = d; else hi = d; }
  const all = comb(lo), at = new Float32Array(2 * n);
  for (let i = 0; i < n; i++) { const j = Math.floor(i * all.length / 2 / n); at[2 * i] = all[2 * j]; at[2 * i + 1] = all[2 * j + 1]; }
  await pause();
  // each point moves to the middle of the ink that is nearest to it, a few times: that evens them out along the edges
  const cell = lo * 1.3, cols = Math.ceil(W / cell) + 2, rows = Math.ceil(H / cell) + 2, sum = new Float32Array(3 * n);
  const first = new Int32Array(cols * rows), next = new Int32Array(n), box = v => Math.floor(v / cell) + 1;
  for (let turn = 0; turn < 10; turn++) {
    first.fill(-1); sum.fill(0);
    for (let k = 0; k < n; k++) { const c = box(at[2 * k + 1]) * cols + box(at[2 * k]); next[k] = first[c]; first[c] = k; }
    for (let p = 0; p < ink.length; p += 2) {
      const x = ink[p], y = ink[p + 1], cx = box(x), cy = box(y);
      let best = -1, near = 1e9;
      for (let j = cy - 1; j <= cy + 1; j++) for (let i = cx - 1; i <= cx + 1; i++) for (let k = first[j * cols + i]; k >= 0; k = next[k]) {
        const e = (at[2 * k] - x) ** 2 + (at[2 * k + 1] - y) ** 2;
        if (e < near) { near = e; best = 3 * k; }
      }
      if (best >= 0) { sum[best] += x; sum[best + 1] += y; sum[best + 2]++; }
    }
    for (let k = 0; k < n; k++) if (sum[3 * k + 2]) { at[2 * k] = sum[3 * k] / sum[3 * k + 2]; at[2 * k + 1] = sum[3 * k + 1] / sum[3 * k + 2]; }
    await pause();
  }
  return at.map((v, i) => (v - (i % 2 ? SIZE : PAD)) / SIZE);
}

/** Which of the points b each of the points a goes to, so that neighbours stay neighbours and few ways cross. */
export async function matched(a, b) {
  const n = a.length / 2, A = Int32Array.from({length: n}, (_, i) => i), B = A.slice(), to = new Int32Array(n);
  // both clouds are halved again and again, across the longer side of the first one
  const halve = ([lo, hi]) => {
    const p = A.subarray(lo, hi), q = B.subarray(lo, hi), mid = (lo + hi) >> 1;
    const side = o => { let l = 1e9, m = -1e9; for (const i of p) { l = Math.min(l, a[2 * i + o]); m = Math.max(m, a[2 * i + o]); } return m - l; };
    const o = side(0) >= side(1) ? 0 : 1;
    p.sort((i, j) => a[2 * i + o] - a[2 * j + o]);
    q.sort((i, j) => b[2 * i + o] - b[2 * j + o]);
    return [[lo, mid], [mid, hi]];
  };
  for (let parts = [[0, n]]; parts.length; parts = parts.flatMap(halve).filter(([lo, hi]) => hi - lo > 1)) await pause();
  A.forEach((i, k) => { to[i] = B[k]; });
  // then two points swap their goals wherever that makes their ways shorter
  for (let turn = 0; turn < 4; turn++) for (let k = 0; k < n; k++) for (let m = 1; m <= 12 && k + m < n; m++) {
    const i = A[k], j = A[k + m], p = to[i], q = to[j];
    if ((a[2 * i] - a[2 * j]) * (b[2 * p] - b[2 * q]) + (a[2 * i + 1] - a[2 * j + 1]) * (b[2 * p + 1] - b[2 * q + 1]) < 0) { to[i] = q; to[j] = p; }
  }
  return to;
}
