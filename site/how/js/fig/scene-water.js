// Water for the scene "Your turn": a sheet of small cells, each with its height and its speed up or down. Every cell is
// pulled towards the heights around it. That is all: rings, their crowding in front of whatever moves, and how they
// cross and pass through each other come by themselves.
import {clamp, mix} from '../lib/physics.js';
import {light, rgba} from './scene-kit.js';

const STEP = 1 / 120, EDGE = 14;                             // seconds from one state to the next; cells around the picture in which waves die away

// How a slope looks, from the darkest side (0) to the brightest (511): the light falls on what faces us.
const TONES = Uint32Array.from({length: 512}, (_, i) => {
  const u = (i - 256) / 256, a = Math.abs(u), k = clamp((a - .42) / .5, 0, 1);
  return u < 0 ? rgba(0, 4, 14, .92 * a) : rgba(Math.round(mix(105, 240, k)), Math.round(mix(168, 247, k)), 255, Math.min(.96, 1.25 * a));
});

/** Still water under a picture of w by h pixels, seen from low above: a ring looks `tilt` times as high as it is wide.
 *  cell: pixels; speed: of the waves, pixels a second; bright: how strongly slopes show; dim(b): how clearly the water is
 *  seen, from the top (0) to the bottom (1). Heights are in pixels, places are those of the picture. */
export function water(host, w, h, {cell, tilt, speed, bright, dim}) {
  const deep = cell * 1.5, W = Math.ceil(w / cell) + 2 * EDGE, H = Math.ceil(h / tilt / deep) + 2 * EDGE;
  const up = new Float32Array(W * H), go = new Float32Array(W * H), tone = new Float32Array(W * H), side = (speed * STEP / cell) ** 2, ahead = (speed * STEP / deep) ** 2;
  const near = (i, n) => 1 - Math.min(1, i / EDGE, (n - 1 - i) / EDGE);
  const keep = Float32Array.from({length: W * H}, (_, o) => .9972 - .13 * Math.max(near(o % W, W), near(Math.floor(o / W), H)) ** 2);
  const seen = Float32Array.from({length: H}, (_, j) => bright * dim(clamp((j - EDGE + .5) * deep * tilt / h, 0, 1)));
  const {px, show} = light(host, W, H, cell, deep * tilt, EDGE), col = x => x / cell + EDGE - .5, row = y => y / tilt / deep + EDGE - .5;
  let late = 0;

  function step() {
    for (let j = 1; j < H - 1; j++) for (let o = j * W + 1, end = o + W - 2; o < end; o++) {
      go[o] = (go[o] + side * (up[o - 1] + up[o + 1] - 2 * up[o]) + ahead * (up[o - W] + up[o + W] - 2 * up[o])) * keep[o];
    }
    for (let o = 0; o < up.length; o++) up[o] += go[o];
  }
  return {
    /** Lets time go by. each(seconds) is called ahead of every small step, for what pushes the water all the time. */
    run(seconds, each) { for (late += seconds; late >= STEP; late -= STEP) { each(STEP); step(); } },
    /** Raises the water around a place by this much (or lowers it), in a round hill about 4 x wide across. */
    push(x, y, much, wide) {
      const a = col(x), b = row(y), p = wide / cell, q = wide / deep;
      for (let j = Math.max(1, Math.ceil(b - q * 3)); j <= Math.min(H - 2, b + q * 3); j++) for (let i = Math.max(1, Math.ceil(a - p * 3)); i <= Math.min(W - 2, a + p * 3); i++) {
        up[j * W + i] += much * Math.exp(-(((i - a) / p) ** 2 + ((j - b) / q) ** 2) / 2);
      }
    },
    height(x, y) {
      const a = clamp(col(x), 0, W - 2), b = clamp(row(y), 0, H - 2), i = a | 0, j = b | 0, u = a - i, v = b - j, o = j * W + i;
      return (up[o] * (1 - u) + up[o + 1] * u) * (1 - v) + (up[o + W] * (1 - u) + up[o + W + 1] * u) * v;
    },
    show() {
      for (let j = 1; j < H - 1; j++) for (let o = j * W + 1, end = o + W - 2, k = seen[j]; o < end; o++) {
        const slope = ((up[o + W] - up[o - W]) * .8 + (up[o + 1] - up[o - 1]) * .35) * k;
        tone[o] = 31.9 * slope / (1 + Math.abs(slope));
      }
      for (let j = 1; j < H - 1; j++) for (let o = j * W + 1, end = o + W - 2; o < end; o++) {              // a little softer: no steps from cell to cell
        px[o] = TONES[256 + 4 * tone[o] + tone[o - 1] + tone[o + 1] + tone[o - W] + tone[o + W] | 0];
      }
      show();
    },
  };
}
