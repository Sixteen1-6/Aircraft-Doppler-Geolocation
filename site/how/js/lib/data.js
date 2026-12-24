// The real data, made by site/tools/how.py from one run on the Oyster Bay recording. Loaded once, when first needed.
const base = new URL('../../data/', import.meta.url), kept = new Map();

const once = (name, read) => {
  if (!kept.has(name)) kept.set(name, fetch(new URL(name, base)).then(r => { if (!r.ok) throw new Error(`${name}: ${r.status}`); return read(r); })
    .catch(e => { kept.delete(name); throw e; }));
  return kept.get(name);
};

/** A JSON file: planes.json, day.json, spots.json, quiet.json, luck.json, us.json or pictures.json. */
export const json = name => once(name, r => r.json());

/** A grey picture with its axes: {w, h, t: [left, right] s, f: [bottom, top] Hz, db, px: levels row by row from the
 *  top, …}. dB(t, f) gives the loudness above the background at a time and a pitch (0 outside the picture). */
export async function picture(name) {
  const [all, bmp] = await Promise.all([json('pictures.json'), once(name, async r => createImageBitmap(await r.blob()))]);
  const ax = all[name];
  if (!ax.px) {
    const cv = document.createElement('canvas');
    cv.width = ax.w; cv.height = ax.h;
    const g = cv.getContext('2d', {willReadFrequently: true});
    g.drawImage(bmp, 0, 0);
    bmp.close();
    const d = g.getImageData(0, 0, ax.w, ax.h).data;
    ax.px = new Uint8Array(ax.w * ax.h);
    for (let i = 0; i < ax.px.length; i++) ax.px[i] = d[i * 4];
    ax.dB = (t, f) => {
      const x = Math.floor((t - ax.t[0]) / (ax.t[1] - ax.t[0]) * ax.w), y = Math.floor((ax.f[1] - f) / (ax.f[1] - ax.f[0]) * ax.h);
      if (x < 0 || y < 0 || x >= ax.w || y >= ax.h) return 0;
      const v = ax.px[y * ax.w + x];
      return ax.exact ? v / ax.per_db : ax.db[0] + (v / 255) ** (1 / ax.gamma) * (ax.db[1] - ax.db[0]);
    };
  }
  return ax;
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
