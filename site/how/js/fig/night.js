// The United States at night and the pink places on it, as "The search" and "The places left" show them.
import {C} from '../lib/stage.js';
import {joined} from '../lib/maps.js';
import {clamp} from '../lib/physics.js';

export const GROUND = '#05152d', LAND = '#0a2146', COAST = '143, 189, 245';
export const LIGHT = [[34, .04], [20, .05], [10, .07]];        // the light on the water along a coast: three wide lines, px and alpha
export const slow = v => v * v * (3 - 2 * v);
export const part = (t, from, long) => clamp((t - from) / long, 0, 1);      // how much of something is done at the time t
export const paper = (w, h) => { const cv = document.createElement('canvas'); cv.width = Math.round(w); cv.height = Math.round(h); return cv; };

let shapes = null;
/** The country's shapes in the units of the 975 x 610 map (us.json), made once for all pictures. */
export const country = us => shapes ||= {shape: new Path2D(joined(us.outline)), states: new Path2D(us.states)};

/** What suits a map of the scale k: the radius of a place, how far its light reaches, and how wide the light on the water is. */
export const sizes = k => ({r: Math.min(1.5, .7 + 1.2 * k), soft: Math.min(22, 2 + 27 * k), thin: Math.min(1, 1.35 * k)});

/** The night map as a picture of w x h. k, x0, y0: its scale and where its corner is. */
export function night(w, h, {shape, states}, {k, x0, y0}) {
  const px = Math.min(2, devicePixelRatio || 1), cv = paper(w * px, h * px), g = cv.getContext('2d');
  g.setTransform(px * k, 0, 0, px * k, px * x0, px * y0);
  g.lineJoin = 'round';
  for (const [wide, alpha] of LIGHT) { g.strokeStyle = `rgba(125, 184, 255, ${alpha})`; g.lineWidth = wide * sizes(k).thin / k; g.stroke(shape); }
  g.fillStyle = LAND; g.fill(shape);
  g.strokeStyle = `rgba(${COAST}, .13)`; g.lineWidth = .8 / k; g.stroke(states);
  g.strokeStyle = `rgba(${COAST}, .5)`; g.lineWidth = 1 / k; g.stroke(shape);
  return cv;
}

/** Where many places lie close together, the night glows: a small, soft picture to lay over all of w x h with HAZE alpha.
 *  at: x, y, x, y … of the places in pixels; which: the numbers of those that count; soft: how far the light of one reaches. */
export const HAZE = .32;
export function haze(at, which, w, h, soft) {
  const W = Math.ceil(4 * w / soft), H = Math.ceil(4 * h / soft), sum = new Float32Array(W * H), cv = paper(W, H), g = cv.getContext('2d'), im = g.createImageData(W, H);
  for (const i of which) {
    const x = at[2 * i] * W / w - .5, y = at[2 * i + 1] * H / h - .5;
    for (let b = Math.max(0, Math.ceil(y - 4)); b <= Math.min(H - 1, y + 4); b++) for (let a = Math.max(0, Math.ceil(x - 4)); a <= Math.min(W - 1, x + 4); a++) {
      sum[b * W + a] += .09 * Math.max(0, 1 - Math.hypot(a - x, b - y) / 4) ** 2;
    }
  }
  for (let i = 0; i < W * H; i++) { im.data[4 * i] = 255; im.data[4 * i + 1] = 106; im.data[4 * i + 2] = 169; im.data[4 * i + 3] = 255 * (1 - Math.exp(-sum[i])); }
  g.putImageData(im, 0, 0);
  return cv;
}

/** Keeps what is slow to make as long as the picture has the same size. V: what its layout gave, with a Map called made. */
export const kept = make => V => { if (!V.made.has(make)) V.made.set(make, make(V)); return V.made.get(make); };
/** The same for a part of the picture that doesn't change: draw(g, V) runs once. */
export const still = draw => kept(V => {
  const px = Math.min(2, devicePixelRatio || 1), cv = paper(V.w * px, V.h * px), g = cv.getContext('2d');
  g.scale(px, px);
  draw(g, V);
  return cv;
});
export function lay(g, V, picture, alpha = 1) { if (alpha) { g.globalAlpha = alpha; g.drawImage(picture, 0, 0, V.w, V.h); g.globalAlpha = 1; } }

export const disc = (g, x, y, r) => { g.beginPath(); g.arc(x, y, r, 0, 6.2832); g.fill(); };
/** Small discs, one for each number in which, those that pass a test. They are quick only in the screen's own pixels. */
export function dots(g, at, which, r, test) {
  const px = g.getTransform().a;
  g.save(); g.setTransform(1, 0, 0, 1, 0, 0);
  for (const i of which) if (!test || test(i)) disc(g, px * at[2 * i], px * at[2 * i + 1], px * r);
  g.restore();
}

/** One of the last places, large, with a soft light around it. */
export function glowing(g, x, y, r, on = 1) {
  g.fillStyle = C.you;
  g.globalAlpha = .16 * on; disc(g, x, y, r * 2.6);
  g.globalAlpha = Math.max(.25, on); disc(g, x, y, r);
  g.globalAlpha = 1;
}
