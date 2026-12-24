// The real data, made by site/tools/how.py and search.py from one run on the Oyster Bay recording. Loaded once, when first needed.
const base = new URL('../../data/', import.meta.url), kept = new Map();

const once = (name, read) => {
  if (!kept.has(name)) kept.set(name, fetch(new URL(name, base)).then(r => { if (!r.ok) throw new Error(`${name}: ${r.status}`); return read(r); })
    .catch(e => { kept.delete(name); throw e; }));
  return kept.get(name);
};

/** A JSON file: planes.json, day.json, us.json, pictures.json, and heard.json, lines.json, places.json, fewer.json of the search. */
export const json = name => once(name, r => r.json());
/** Plain numbers: near.bin (through flyby.js), crowd.bin, land.bin, rain.bin. */
export const bytes = name => once(name, r => r.arrayBuffer());

/** Places where two planes agree, one by one: {n, x, y: on the map of us.json, start: s after midnight UTC}. First some of the whole day's,
 *  then some of those that begin within half an hour of the right start, then all within five minutes of it: counts.rain in places.json. */
export const drops = () => bytes('rain.bin').then(b => {
  const v = new Uint16Array(b), n = v.length / 3, [x, y, start] = [0, 1, 2].map(() => new Float32Array(n));
  for (let i = 0; i < n; i++) { x[i] = v[3 * i] / 60 - 20; y[i] = v[3 * i + 1] / 60 - 20; start[i] = 2 * v[3 * i + 2]; }
  return {n, x, y, start};
});

/** The levels of a grey picture, 0 to 255 row by row from the top: {w, h, px}. */
export const grey = name => once(name, async r => {
  const bmp = await createImageBitmap(await r.blob()), {width: w, height: hh} = bmp, cv = document.createElement('canvas');
  cv.width = w; cv.height = hh;
  const g = cv.getContext('2d', {willReadFrequently: true});
  g.drawImage(bmp, 0, 0);
  bmp.close();
  const d = g.getImageData(0, 0, w, hh).data, px = new Uint8Array(w * hh);
  for (let i = 0; i < px.length; i++) px[i] = d[i * 4];
  return {w, h: hh, px};
});

/** A grey picture with its axes: {w, h, t: [left, right] s, f: [bottom, top] Hz, db, px: levels row by row from the
 *  top, …}. dB(t, f) gives the loudness above the background at a time and a pitch (0 outside the picture). */
export async function picture(name) {
  const [all, {px}] = await Promise.all([json('pictures.json'), grey(name)]), ax = all[name];
  return Object.assign(ax, {px, dB(t, f) {
    const x = Math.floor((t - ax.t[0]) / (ax.t[1] - ax.t[0]) * ax.w), y = Math.floor((ax.f[1] - f) / (ax.f[1] - ax.f[0]) * ax.h);
    if (x < 0 || y < 0 || x >= ax.w || y >= ax.h) return 0;
    const v = px[y * ax.w + x];
    return ax.exact ? v / ax.per_db : ax.db[0] + (v / 255) ** (1 / ax.gamma) * (ax.db[1] - ax.db[0]);
  }});
}

/** The whole hour as the program sees it, on a scale where every octave is equally high: log.webp, or log-raw.webp before the
 *  cleaning. {w, h, px, end: s, X(t), Y(f): a moment and a pitch as column and row of the picture, T(x), F(y): and back}. */
export async function hour(name = 'log.webp') {
  const [{log}, p] = await Promise.all([json('heard.json'), grey(name)]);
  return {...p, end: log.seconds, X: t => t / log.seconds * p.w, T: x => x / p.w * log.seconds,
    Y: f => p.h - Math.log(f / log.low) / log.row, F: y => log.low * Math.exp((p.h - y) * log.row)};
}

/** The fifteen falling lines, each with all its harmonics laid on top of each other. A line is 201 seconds long and 181 rows of
 *  half a percent high; row 90 is the pitch at its middle.
 *    level(j, s, row)   how bright, 0 to 255: line j (from 0), s seconds from its middle, any row between 0 (low) and 180
 *    sheet(j)           {w, h, px} of one line, for colour()
 *    straight(j, curve, half, fine)   the strip along a curve [[s, row], …], bent straight: {w: 201, h: 2 * half * fine + 1, px} */
export async function stacks() {
  const [{stack: {w, h: hh}}, {px}] = await Promise.all([json('heard.json'), grey('stacks.webp')]);
  const level = (j, s, row) => {
    const x = Math.round(s + (w - 1) / 2), k = Math.floor(row), v = row - k;
    if (x < 0 || x >= w || k < 0 || k + 1 >= hh) return 0;
    const at = (j * hh + hh - 1 - k) * w + x;
    return px[at] * (1 - v) + px[at - w] * v;
  };
  return {w, h: hh, level, sheet: j => ({w, h: hh, px: px.subarray(j * w * hh, (j + 1) * w * hh)}),
    straight(j, curve, half = 16, fine = 2) {
      const high = 2 * half * fine + 1, out = new Uint8Array(w * high);
      for (let x = 0, k = 1; x < w; x++) {
        const s = x - (w - 1) / 2;
        while (k < curve.length - 1 && curve[k][0] < s) k++;
        const [a, b] = [curve[k - 1], curve[k]];
        if (!b || s < a[0] - 1 || s > b[0] + 1) continue;
        const mid = a[1] + (b[1] - a[1]) * (s - a[0]) / (b[0] - a[0]);
        for (let y = 0; y < high; y++) out[y * w + x] = level(j, s, mid + half - y / fine);
      }
      return {w, h: high, px: out};
    }};
}

/** The day's flights over the US, one in six: [{kind: 0 jet, 1 propeller, 2 helicopter, 3 unknown, first, path}, …].
 *  Position j of path (x, y pairs on the 975 x 610 map of us.json) is at (first + j) * 240 s after midnight UTC. */
export const flights = async () => {
  const day = await json('day.json');
  return once('flights.bin', async r => {
    const v = new DataView(await r.arrayBuffer()), all = [];
    for (let i = 0; i < v.byteLength;) {
      const kind = v.getUint8(i), first = v.getUint16(i + 1, true), n = v.getUint16(i + 3, true), path = new Float32Array(2 * n);
      let x = v.getInt16(i + 5, true), y = v.getInt16(i + 7, true);
      i += 9;
      path[0] = x / day.px; path[1] = y / day.px;
      for (let j = 1; j < n; j++, i += 2) { path[2 * j] = (x += v.getInt8(i)) / day.px; path[2 * j + 1] = (y += v.getInt8(i + 1)) / day.px; }
      all.push({kind, first, n, path});
    }
    return all;
  });
};
