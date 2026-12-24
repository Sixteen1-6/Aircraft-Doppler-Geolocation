// Flights as light on a dark map: every plane in the air is a bright point with a tail where it has just been, and all
// the flights of the day together leave faint lines. Thousands of them, so it is done pixel by pixel in long lists.
const STEP = 240;                                            // seconds between two positions of a flight

/** The flights of data.js as long lists: number i is seen from step first[i] to last[i], its x, y pairs start at at[i]. */
export function pack(flights) {
  const first = Int32Array.from(flights, f => f.first), last = Int32Array.from(flights, f => f.first + f.n - 1), at = new Int32Array(flights.length);
  let n = 0;
  flights.forEach((f, i) => { at[i] = n; n += f.path.length; });
  const path = new Float32Array(n);
  flights.forEach((f, i) => path.set(f.path, at[i]));
  return {first, last, at, path};
}

/** Where all of them flew: a canvas of w x h pixels in which more flights make a brighter line. scale: pixels a map unit;
 *  left, top: the pixel of the map that the canvas begins with. Works in short pieces, and gives up when wanted() is false. */
export async function routes({first, last, at, path}, {scale, left, top, w, h}, wanted) {
  const sum = new Float32Array(w * h), cv = document.createElement('canvas'), g = cv.getContext('2d');
  let since = performance.now();
  const rest = async () => {
    if (performance.now() - since < 6) return;
    await new Promise(r => setTimeout(r));
    since = performance.now();
  };
  for (let i = 0; i < first.length; i++) {
    for (let a = at[i], end = a + 2 * (last[i] - first[i]); a < end; a += 2) {
      let x = path[a] * scale - left, y = path[a + 1] * scale - top;
      const dx = path[a + 2] * scale - left - x, dy = path[a + 3] * scale - top - y, n = Math.ceil(Math.max(Math.abs(dx), Math.abs(dy)));
      if (!n || Math.min(x, x + dx) < 1 || Math.min(y, y + dy) < 1 || Math.max(x, x + dx) > w - 2 || Math.max(y, y + dy) > h - 2) continue;
      const flat = Math.abs(dx) > Math.abs(dy), side = flat ? w : 1;
      for (let k = 0; k < n; k++, x += dx / n, y += dy / n) {  // each dot of the line is shared by the two pixels it lies between
        const o = (y | 0) * w + (x | 0), u = flat ? y % 1 : x % 1;
        sum[o] += 1 - u; sum[o + side] += u;
      }
    }
    if (i % 64 === 0) { await rest(); if (!wanted()) return null; }
  }
  const px = Math.min(2, devicePixelRatio || 1), light = Uint8Array.from({length: 4096}, (_, i) => 255 * (1 - Math.exp(-((i * px / 208) ** .8))));
  cv.width = w; cv.height = h;
  for (let y = 0; y < h; y += 40) {
    const part = g.createImageData(w, Math.min(40, h - y)), all = new Uint32Array(part.data.buffer);
    for (let i = 0, o = y * w; i < all.length; i++, o++) if (sum[o]) all[i] = light[Math.min(4095, sum[o] * 8 | 0)] << 24 | 0xfff4e8;
    g.putImageData(part, 0, y);
    await rest();
    if (!wanted()) return null;
  }
  return cv;
}

/** The planes in the air, on a canvas of w x h pixels. r: how big one of them is, in pixels. */
export function lights({first, last, at, path}, w, h, r) {
  const cv = document.createElement('canvas');
  cv.width = w; cv.height = h;
  const g = cv.getContext('2d'), image = g.createImageData(w, h), level = image.data, all = new Uint32Array(level.buffer);
  const R = Math.ceil(r) + 1, N = 2 * R + 1;                  // a round point, ready for 4 x 4 places within a pixel
  const points = Array.from({length: 16}, (_, k) => Uint8Array.from({length: N * N}, (_, i) =>
    255 * Math.min(1, Math.max(0, r + .5 - Math.hypot(i % N - R - (k & 3) / 4, (i / N | 0) - R - (k >> 2) / 4)))));
  const fade = Float32Array.from({length: 257}, (_, i) => 250 * (1 - i / 256) ** 1.7), thin = (r - .5) / 62500;

  // A piece of a tail from x, y to X, Y. It gets fainter (v to V, of 255) and thinner.
  function streak(x, y, v, X, Y, V) {
    const dx = X - x, dy = Y - y, lx = dx < 0 ? -dx : dx, ly = dy < 0 ? -dy : dy, flat = lx > ly, n = Math.ceil(flat ? lx : ly), edge = R + 1;
    if (!n || (x < edge && X < edge) || (y < lo + edge && Y < lo + edge) || (x > w - edge && X > w - edge) || (y > hi - edge && Y > hi - edge)) return;
    // a runs along the line and b across it, whichever way it goes
    const along = flat ? 4 : 4 * w, side = flat ? 4 * w : 4, min = flat ? 0 : lo, max = (flat ? w : hi) - 1, near = (flat ? lo : 0) + edge, wide = (flat ? hi : w) - edge;
    const da = (flat ? dx : dy) / n, db = (flat ? dy : dx) / n, dv = (V - v) / n;
    let a = (flat ? x : y) + .5, b = (flat ? y : x) + .5;
    for (let k = 0; k < n; k++, a += da, b += db, v += dv) {
      if (a < min || a >= max || b < near || b > wide) continue;
      const half = .5 + thin * v * v, from = b - half, to = b + half, i = from | 0, j = to | 0;
      let o = (a | 0) * along + i * side + 3;
      level[o] += v * (i + 1 - from);                           // the two edges in part, the pixels between them fully
      for (let m = i + 1; m < j; m++) level[o += side] += v;
      level[o + side] += v * (to - j);
    }
  }

  // One flight's tail, from the plane at step s to step end. span: in how many steps it fades out.
  function tail(o, a, b, now, s, end, span, bright, x, y) {
    const back = end < s;
    let v = bright * fade[Math.abs(now - s) / span * 256 | 0];
    while (s !== end) {
      s = back ? Math.max(end, Math.ceil(s) - 1) : Math.min(end, Math.floor(s) + 1);
      const j = s < b ? s | 0 : b - 1, u = s - j, p = o + 2 * (j - a);
      const X = (path[p] + (path[p + 2] - path[p]) * u) * scale - left, Y = (path[p + 1] + (path[p + 3] - path[p + 1]) * u) * scale - top;
      const V = bright * fade[Math.abs(now - s) / span * 256 | 0];
      streak(x, y, v, X, Y, V);
      x = X; y = Y; v = V;
    }
  }

  let scale = 1, left = 0, top = 0, lo = 0, hi = h;
  /** t: seconds after midnight UTC. The tails show the last `back` seconds (and the next `ahead`, while the day runs
   *  backwards). left, top: the pixel of the map in the corner. dim[y]: how bright a row is, 0 to 1. rows: only these. */
  function draw(t, back, ahead, view, dim, rows = [0, h]) {
    const now = t / STEP, from = now - back / STEP, to = now + ahead / STEP, far = (Math.max(back, ahead) / 3600 * 190 + 20) * view.scale;
    ({scale, left, top} = view); [lo, hi] = rows;
    all.fill(0xffeedc, lo * w, hi * w);                       // no light yet: the colour only
    for (let i = 0; i < first.length; i++) {
      const a = first[i], b = last[i];
      if (a > to) break;                                      // they are sorted by their first step
      if (b < from) continue;
      const s = now < a ? a : now > b ? b : now, j = s < b ? s | 0 : b - 1, u = s - j, p = at[i] + 2 * (j - a);
      const x = (path[p] + (path[p + 2] - path[p]) * u) * scale - left, y = (path[p + 1] + (path[p + 3] - path[p + 1]) * u) * scale - top;
      if (x < -far || y < lo - far || x > w + far || y > hi + far) continue;
      const bright = dim[y < 0 ? 0 : y < h ? y | 0 : h - 1];
      if (s <= now) tail(at[i], a, b, now, s, Math.max(a, from), now - from, bright, x, y);
      if (ahead && s >= now) tail(at[i], a, b, now, s, Math.min(b, to), to - now, bright, x, y);
      if (s !== now || x < R + 1 || y < lo + R + 1 || x > w - R - 2 || y > hi - R - 2) continue;
      const X = Math.round(x * 4), Y = Math.round(y * 4), point = points[(X & 3) + 4 * (Y & 3)];
      for (let k = 0, o = 4 * (((Y >> 2) - R) * w + (X >> 2) - R) + 3; k < N * N; o += 4 * (w - N)) {
        for (const e = k + N; k < e; k++, o += 4) level[o] += bright * point[k];
      }
    }
    g.putImageData(image, 0, 0, 0, lo, w, hi - lo);
  }
  return {canvas: cv, draw};
}
