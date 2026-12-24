// Chapter "country": a map inside a 24-hour clock. Where everything is, and the part of the picture that never moves: the map with all
// flights of the day, and the ring of the clock, dark by night and bright by day.
import {C, text, line} from '../lib/stage.js';
import {clamp, mix} from '../lib/physics.js';
import {coast} from '../lib/maps.js';

export const DAY = 86400, NOON = 57600;                       // s; noon in New York, in seconds after midnight UTC
export const CENTRE = [900, 2300], WIDE = 7200;               // m from the microphone: the middle of the map; and how far the map goes
export const LANES = 5;                                       // of the lens beside the clock

/** A time of day as an angle: noon on top, midnight below. */
export const turn = t => (t - NOON) / DAY * 2 * Math.PI;
const pad = n => String(n).padStart(2, '0');
/** 73050 is "4:17:30" and, with after, "4:17:30 pm": the clock in New York, four hours behind UTC. */
export const clock = (t, after = true) => {
  const s = ((Math.round(t) - 14400) % DAY + DAY) % DAY, hour = Math.floor(s / 3600);
  return `${hour % 12 || 12}:${pad(Math.floor(s / 60) % 60)}:${pad(s % 60)}${after ? hour < 12 ? ' am' : ' pm' : ''}`;
};
/** Seconds into the recording: 779 is "12:59". */
export const into = s => `${Math.floor(Math.round(s) / 60)}:${pad(Math.round(s) % 60)}`;

/** Places everything in w x h pixels. cx, cy, R: the clock; foot: where the marks on its rim begin; per: pixels a point; v: the map, metres to
 *  pixels and back; P: the panel beside or below it; box: the lens in it. */
export function layout(w, h, land, ways) {
  const small = w < 560, out = small ? 32 : 40, R = small ? w / 2 - out : Math.min(h / 2 - out, w * .245), cx = small ? w / 2 : R + out + 16, cy = small ? R + out - 4 : h / 2;
  const k = R / WIDE, v = {k, X: e => cx + (e - CENTRE[0]) * k, Y: n => cy - (n - CENTRE[1]) * k, E: x => CENTRE[0] + (x - cx) / k, N: y => CENTRE[1] - (y - cy) / k};
  const L = {w, h, small, R, cx, cy, v, foot: R + (small ? 7 : 10), per: small ? .7 : 1.55};
  const x = small ? 16 : cx + R + clamp(w * .075, 44, 96), wide = w - x - (small ? 16 : clamp(w * .03, 14, 40));
  const high = small ? Math.min(37, (h - cy - R - 84) / LANES) : clamp((h - 150) / LANES, 34, 70), top = small ? cy + R + out + 14 : (h - LANES * high - 100) / 2 + 26;
  L.P = {x, w: wide, top, high};
  L.box = {x, y: top + (small ? 12 : 48), w: small ? Math.min(110, wide * .36) : clamp(wide * .37, 84, 180), h: LANES * high};
  L.face = face(L, land, ways);
  return L;
}
/** The place on the clock of a time of day, r pixels from the middle. */
export const spot = (L, t, r) => [L.cx + Math.sin(turn(t)) * r, L.cy - Math.cos(turn(t)) * r];

const mixed = u => `rgb(${[[10, 126], [40, 170], [84, 226]].map(([a, b]) => Math.round(mix(a, b, u))).join()})`;

/** The still part, on a canvas of its own: {cv, x, y, side}. */
function face({w, h, small, R, cx, cy, v}, land, ways) {
  const cv = document.createElement('canvas'), g = cv.getContext('2d'), px = Math.min(2, devicePixelRatio || 1), half = R + 12, ring = small ? 5 : 7;
  cv.width = cv.height = Math.ceil(2 * half * px);
  g.scale(px, px);
  g.translate(half - cx, half - cy);
  g.save();
  g.beginPath(); g.arc(cx, cy, R, 0, 7); g.clip();
  coast(g, land, v, w, h);
  for (const way of ways) line(g, way.map(q => [v.X(q[1]), v.Y(q[2])]), {width: 1, alpha: .1});
  g.restore();
  g.lineWidth = ring;
  for (let i = 0; i < 288; i++) {
    const a = i / 288 * 2 * Math.PI - Math.PI / 2, sun = Math.cos((i / 288 * 24 - .9) / 24 * 2 * Math.PI);
    g.strokeStyle = mixed(clamp(.42 + sun * 1.5, 0, 1));
    g.beginPath(); g.arc(cx, cy, R + ring / 2, a - .002, a + 2 * Math.PI / 288 + .004); g.stroke();
  }
  g.lineWidth = 1; g.strokeStyle = C.line;
  g.beginPath(); g.arc(cx, cy, R + ring + .5, 0, 7); g.stroke();
  for (let i = 0; i < 24; i++) {
    const a = i / 24 * 2 * Math.PI, long = i % 6 ? small ? 4 : 6 : small ? 8 : 11, at = r => [cx + Math.sin(a) * r, cy - Math.cos(a) * r];
    line(g, [at(R - long), at(R)], {color: C.soft, width: i % 6 ? 1 : 2, alpha: .8});
  }
  const far = R - (small ? 13 : 18), size = small ? 12 : 14, style = {size, color: C.soft, halo: C.bg, base: 'middle'};
  text(g, 'noon', cx, cy - far - 1 + size / 2, {...style, align: 'center'});
  text(g, 'midnight', cx, cy + far - size / 2, {...style, align: 'center'});
  text(g, '6 am', cx - far, cy, style);
  text(g, '6 pm', cx + far, cy, {...style, align: 'right'});
  return {cv, x: cx - half, y: cy - half, side: cv.width / px};
}
