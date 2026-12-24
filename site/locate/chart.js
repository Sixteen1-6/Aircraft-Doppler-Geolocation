// The surroundings of a microphone as a night chart: rings of distance, and the planes that passed on their real paths.
// Metres east and north of the microphone, seconds of the recording.
import {C, text, line, plane, dot} from '../how/js/lib/stage.js';
import {clamp, median, SOUND, where} from '../how/js/lib/physics.js';

export const AROUND = 10_000;                                  // m: the outer ring
const EVERY = 8;                                               // s between two points of a path in the report

/** The report's tracks with a time at every point. A path is cut where the plane left the chart in between; leg is the
 *  piece on which it came closest: [[t, east, north, height], ...], t: when the sound left it, s of the recording. */
export function timed(tracks) {
  return tracks.map(p => {
    const n = p.path.length, long = p.path.slice(1).map((q, i) => Math.hypot(q[0] - p.path[i][0], q[1] - p.path[i][1]));
    const most = 2.5 * (long.length ? median(long) : 0) + 50, pieces = [[]];
    p.path.forEach((q, i) => { if (i && long[i - 1] > most) pieces.push([]); pieces.at(-1).push(q); });
    let best = {off: Infinity};
    for (const piece of pieces) piece.forEach((q, i) => {      // where on which piece the closest point lies
      const b = piece[i + 1] || q, u = [b[0] - q[0], b[1] - q[1]], uu = u[0] ** 2 + u[1] ** 2;
      const v = uu ? clamp(((p.at[0] - q[0]) * u[0] + (p.at[1] - q[1]) * u[1]) / uu, 0, 1) : 0;
      const off = Math.hypot(p.at[0] - q[0] - v * u[0], p.at[1] - q[1] - v * u[1]);
      if (off < best.off) best = {off, piece, i: i + v};
    });
    const then = p.t - p.distance / SOUND;
    return {...p, pieces, leg: n > 1 && best.piece.length > 1 ? best.piece.map((q, i) => [then + (i - best.i) * EVERY, ...q, p.height]) : null};
  });
}

/** Where a timed track is at second t, or null when it is not on the chart then: [east, north, height, heading]. */
export function position(track, t) {
  const l = track.leg;
  if (!l || t < l[0][0] || t > l.at(-1)[0]) return null;
  const a = where(l, t - 2), b = where(l, t + 2);
  return [...where(l, t), Math.atan2(b[0] - a[0], b[1] - a[1])];
}

/** The rings and the north mark. v: {x, y, k}: the microphone's place in pixels, and pixels a metre. */
export function rings(g, v, {names = true} = {}) {
  g.save();
  for (const r of [2500, 5000, AROUND]) {
    g.strokeStyle = r === AROUND ? '#8fbdf580' : '#8fbdf540'; g.lineWidth = 1;
    g.beginPath(); g.arc(v.x, v.y, r * v.k, 0, 7); g.stroke();
    if (names) text(g, `${r / 1000} km`, v.x, v.y + r * v.k - 6, {size: 12, color: C.soft, align: 'center', halo: '#05152d'});
  }
  const n = v.y - AROUND * v.k;
  g.strokeStyle = '#8fbdf5'; g.beginPath(); g.moveTo(v.x, n); g.lineTo(v.x, n + 9); g.stroke();
  text(g, 'N', v.x, n + 22, {size: 12, bold: true, color: C.soft, align: 'center'});
  g.restore();
}

/** Every path. main(track) says which ones stand out. */
export function paths(g, tracks, v, main) {
  const X = e => v.x + e * v.k, Y = n => v.y - n * v.k;
  for (const p of [...tracks].sort((a, b) => main(a) - main(b))) for (const piece of p.pieces) {
    line(g, piece, {X, Y, color: main(p) ? C.know : C.soft, width: main(p) ? 1.8 : 1.2, alpha: main(p) ? .75 : p.line ? .35 : .28, dash: p.line ? null : [3, 5]});
  }
}

/** One plane at second t with its sound around it: a ring for every so many seconds. */
export function flying(g, p, t, v, {size = 26, every = 3, name = true, reach = AROUND * 1.25} = {}) {
  const at = position(p, t), X = e => v.x + e * v.k, Y = n => v.y - n * v.k;
  g.save();
  g.strokeStyle = C.hear;
  for (let e = Math.floor(t / every) * every; t - e < reach / SOUND; e -= every) {
    const from = position(p, e), r = from && Math.sqrt(Math.max(0, (SOUND * (t - e)) ** 2 - from[2] ** 2));
    if (!r) continue;
    g.globalAlpha = .6 * (1 - r / reach) ** 1.6;
    if (g.globalAlpha < .01) continue;
    g.lineWidth = 1.2;
    g.beginPath(); g.arc(X(from[0]), Y(from[1]), r * v.k, 0, 7); g.stroke();
  }
  g.restore();
  if (!at) return null;
  plane(g, X(at[0]), Y(at[1]), at[3], {size, edge: '#05152d'});
  if (name) text(g, p.name || p.icao, X(at[0]) + size * .7, Y(at[1]) - 8, {size: 13, halo: '#05152d'});
  return at;
}

/** What reaches the microphone at second t: where the plane was when that sound left it, or null. */
export function heardFrom(p, t) {
  let s = t - p.distance / SOUND;
  for (let i = 0; i < 12; i++) {
    const at = position(p, s);
    if (!at) return null;
    s = t - Math.hypot(at[0], at[1], at[2]) / SOUND;
  }
  return position(p, s);
}

export const mark = (g, v, t = 0) => {                         // the microphone, seen from above
  const u = t % 2 / 2;
  g.save();
  g.strokeStyle = C.you; g.globalAlpha = 1 - u; g.lineWidth = 2;
  g.beginPath(); g.arc(v.x, v.y, 7 + 16 * u, 0, 7); g.stroke();
  g.restore();
  dot(g, v.x, v.y, 7, C.you, '#05152d');
};
