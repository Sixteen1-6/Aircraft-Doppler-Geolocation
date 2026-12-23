// Sound, planes and curves. Metres, seconds, hertz. The program's own formulas are in
// audio-flyover-geolocation/…/afg/physics.py; these are the same ones for the page.
export const SOUND = 343;                                    // speed of sound in air at 20 degrees, m/s

export const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
export const mix = (a, b, u) => a + (b - a) * u;
export const ease = u => u < .5 ? 2 * u * u : 1 - 2 * (1 - u) * (1 - u);
export const clock = s => { const n = Math.round(Math.abs(s)); return `${s < 0 ? '−' : ''}${Math.floor(n / 60)}:${String(n % 60).padStart(2, '0')}`; };
export const km = (m, n = 1) => `${(m / 1000).toFixed(n)} km`;
export const median = v => { const s = [...v].sort((a, b) => a - b), n = s.length; return n % 2 ? s[n >> 1] : (s[n / 2 - 1] + s[n / 2]) / 2; };

// Random numbers that are the same on every visit.
export function random(seed = 1) {
  let a = seed >>> 0;
  const next = () => {
    a = a + 0x6D2B79F5 | 0;
    let t = Math.imul(a ^ a >>> 15, 1 | a);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };
  next.between = (lo, hi) => lo + (hi - lo) * next();
  next.normal = () => Math.sqrt(-2 * Math.log(1 - next())) * Math.cos(2 * Math.PI * next());
  next.pick = list => list[Math.floor(next() * list.length)];
  return next;
}

// ---- one straight pass: speed v, distance d at the closest point, own note f0, closest at time tc

/** What is heard at time t. sent: when that sound left the plane; r: how far away the plane was then; rate: how fast
 *  that distance was growing (m/s, minus while it comes closer); f: the pitch heard. Exact, sound travel included. */
export function pass(t, {v, d, f0 = 1, tc = 0}, c = SOUND) {
  const T = t - tc, q = c * c - v * v;
  const s = (c * c * T - Math.sqrt(c * c * v * v * T * T + d * d * q)) / q;
  const r = c * (T - s), rate = v * v * s / r;
  return {sent: s + tc, r, rate, f: f0 / (1 + rate / c)};
}

/** The highest and the lowest pitch of a straight pass: far away before, far away after. */
export const limits = ({v, f0 = 1}, c = SOUND) => [f0 / (1 - v / c), f0 / (1 + v / c)];

/** Speed and own note from the pitch long before and long after. */
export const fromLimits = (hi, lo, c = SOUND) => ({v: c * (hi - lo) / (hi + lo), f0: 2 * hi * lo / (hi + lo)});

/** How steep the fall is when the plane is closest, Hz a second (as the sound leaves it). */
export const slope = ({v, d, f0}, c = SOUND) => -f0 * v * v / (c * d);

/** Fits v, d, f0 and tc to heard points [[t, f], …]: least squares, with points far off the line counting less.
 *  Levenberg and Marquardt's method. Returns the curve and how far the points are off it (rms, Hz). */
export function fitPass(points, start, {steps = 40, fixed = [], c = SOUND, soft = 1.5} = {}) {
  const names = ['v', 'd', 'f0', 'tc'].filter(k => !fixed.includes(k));
  const scale = {v: 10, d: 300, f0: 1, tc: 1};
  const bounds = {v: [20, 330], d: [50, 30000], f0: [5, 2000], tc: [-1e9, 1e9]};
  const error = p => {
    let sum = 0;
    const e = points.map(([t, f]) => { const x = f - pass(t, p, c).f; sum += soft ? soft * soft * Math.log1p((x / soft) ** 2) : x * x; return x; });
    return {e, sum};
  };
  let p = {...start}, now = error(p), damp = 1e-2;
  for (let it = 0; it < steps; it++) {
    const J = names.map(k => {
      const h = scale[k] * 1e-3, q = {...p, [k]: p[k] + h};
      return points.map(([t, ], i) => ((points[i][1] - pass(t, q, c).f) - now.e[i]) / h * scale[k]);
    });
    const w = now.e.map(x => soft ? 1 / (1 + (x / soft) ** 2) : 1), n = names.length;
    const A = [], b = [];
    for (let i = 0; i < n; i++) {
      A.push(J.map(col => col.reduce((s, x, k) => s + x * J[i][k] * w[k], 0)));
      b.push(-J[i].reduce((s, x, k) => s + x * now.e[k] * w[k], 0));
    }
    const M = A.map((row, i) => row.map((x, j) => i === j ? x * (1 + damp) + 1e-12 : x)), step = solve(M, b);
    if (!step) break;
    const q = {...p};
    names.forEach((k, i) => { q[k] = clamp(p[k] + step[i] * scale[k], ...bounds[k]); });
    const then = error(q);
    if (then.sum < now.sum) {
      const small = now.sum - then.sum < 1e-7 * now.sum;
      p = q; now = then; damp = Math.max(1e-7, damp / 4);
      if (small) break;
    } else if ((damp *= 6) > 1e6) break;
  }
  return {...p, rms: Math.sqrt(now.e.reduce((s, x) => s + x * x, 0) / points.length), errors: now.e};
}

/** Solves A x = b for a small square A (Gauss, with row swaps). Null when it has no single answer. */
export function solve(A, b) {
  const n = b.length, m = A.map((row, i) => [...row, b[i]]);
  for (let i = 0; i < n; i++) {
    let best = i;
    for (let k = i + 1; k < n; k++) if (Math.abs(m[k][i]) > Math.abs(m[best][i])) best = k;
    if (Math.abs(m[best][i]) < 1e-14) return null;
    [m[i], m[best]] = [m[best], m[i]];
    for (let k = i + 1; k < n; k++) {
      const u = m[k][i] / m[i][i];
      for (let j = i; j <= n; j++) m[k][j] -= u * m[i][j];
    }
  }
  const x = Array(n).fill(0);
  for (let i = n - 1; i >= 0; i--) x[i] = (m[i][n] - m[i].slice(i + 1, n).reduce((s, a, j) => s + a * x[i + 1 + j], 0)) / m[i][i];
  return x;
}

// ---- a real flight: track = [[t, east, north, height], …] in time order

/** Where the plane is at time t (between two points: on the straight line). [east, north, height]. */
export function where(track, t) {
  let lo = 0, hi = track.length - 1;
  if (t <= track[0][0]) hi = 1; else if (t >= track[hi][0]) lo = hi - 1;
  while (hi - lo > 1) { const m = lo + hi >> 1; if (track[m][0] <= t) lo = m; else hi = m; }
  const a = track[lo], b = track[hi], u = (t - a[0]) / (b[0] - a[0]);
  return [1, 2, 3].map(k => a[k] + u * (b[k] - a[k]));
}

/** The whole flight as a microphone at mic = [east, north, height] hears it: arrival times t and pitches g (heard
 *  pitch divided by the plane's own). The pitch is the time between two sounds as sent, over the time between them as
 *  they arrive: no approximation. */
export function hear(track, mic, c = SOUND) {
  const [x, y, h = 5] = mic, n = track.length, t = new Float64Array(n - 1), g = new Float64Array(n - 1);
  let r0 = Math.hypot(track[0][1] - x, track[0][2] - y, track[0][3] - h);
  for (let i = 1; i < n; i++) {
    const r = Math.hypot(track[i][1] - x, track[i][2] - y, track[i][3] - h), sent = track[i][0] - track[i - 1][0];
    t[i - 1] = (track[i][0] + track[i - 1][0] + (r + r0) / c) / 2;
    g[i - 1] = sent / (sent + (r - r0) / c);
    r0 = r;
  }
  return {t, g};
}

/** The heard pitch ratio at time s, from what hear() returned. */
export function at({t, g}, s) {
  let lo = 0, hi = t.length - 1;
  if (s <= t[0]) return g[0];
  if (s >= t[hi]) return g[hi];
  while (hi - lo > 1) { const m = lo + hi >> 1; if (t[m] <= s) lo = m; else hi = m; }
  return g[lo] + (g[hi] - g[lo]) * (s - t[lo]) / (t[hi] - t[lo]);
}

/** Compares measured points [[t, f], …] with what a microphone at mic would hear. The plane's own note is not known,
 *  so the one that suits the points best is used (a median). miss: how far the points are off, typically, Hz. */
export function compare(track, heard, mic, c = SOUND) {
  const curve = hear(track, mic, c), g = heard.map(([s]) => at(curve, s));
  const f0 = median(heard.map(([, f], i) => f / g[i]));
  return {...curve, f0, miss: median(heard.map(([, f], i) => Math.abs(f - f0 * g[i])))};
}

/** The moment and the distance (m) of a track's closest point to mic, and when the sound of it arrives. */
export function nearest(track, mic, c = SOUND) {
  const [x, y, h = 5] = mic;
  let best = {d: Infinity};
  for (let i = 1; i < track.length; i++) {
    const a = track[i - 1], b = track[i], u = [b[1] - a[1], b[2] - a[2], b[3] - a[3]], w = [x - a[1], y - a[2], h - a[3]];
    const uu = u[0] ** 2 + u[1] ** 2 + u[2] ** 2, k = uu ? clamp((u[0] * w[0] + u[1] * w[1] + u[2] * w[2]) / uu, 0, 1) : 0;
    const d = Math.hypot(w[0] - k * u[0], w[1] - k * u[1], w[2] - k * u[2]);
    if (d < best.d) best = {d, t: a[0] + k * (b[0] - a[0]), at: [a[1] + k * u[0], a[2] + k * u[1], a[3] + k * u[2]], speed: Math.sqrt(uu) / (b[0] - a[0]), heading: Math.atan2(u[0], u[1])};
  }
  return {...best, heard: best.t + best.d / c};
}
