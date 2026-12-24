// The United States at night and the pink lights on it, as "Our hour so far" and "The search" show them. Each light is a place
// where our recording may have been made.
import {C} from '../lib/stage.js';
import {grey} from '../lib/data.js';
import {joined} from '../lib/maps.js';
import {clamp, mix, random} from '../lib/physics.js';

export const GROUND = '#05152d';
export const LAND = '#0a2146';
export const COAST = '143, 189, 245';
export const LIGHT = [[34, .04], [20, .05], [10, .07]];        // the light on the water along a coast: three wide lines, px and alpha
export const slow = v => v * v * (3 - 2 * v);
export const part = (t, from, long) => clamp((t - from) / long, 0, 1);      // how much of something is done at the time t
export const paper = (w, h) => { const cv = document.createElement('canvas'); cv.width = Math.round(w); cv.height = Math.round(h); return cv; };

let shapes = null;
/** The country's shapes in the units of the 975 x 610 map (us.json), made once for all pictures. */
export const country = us => shapes ||= {shape: new Path2D(joined(us.outline)), states: new Path2D(us.states)};

/** On a small map the light on the water is thinner. */
export const thin = k => Math.min(1, 1.35 * k);

/** The night map as a picture of w x h. k, x0, y0: its scale and where its corner is. */
export function night(w, h, {shape, states}, {k, x0, y0}) {
  const px = Math.min(2, devicePixelRatio || 1), cv = paper(w * px, h * px), g = cv.getContext('2d');
  const small = paper(w / 3, h / 3), l = small.getContext('2d');       // the light on the water is soft, and a small picture of it is quick to make
  l.setTransform(k / 3, 0, 0, k / 3, x0 / 3, y0 / 3);
  l.lineJoin = 'bevel';
  for (const [wide, alpha] of LIGHT) { l.strokeStyle = `rgba(125, 184, 255, ${alpha})`; l.lineWidth = wide * thin(k) / k; l.stroke(shape); }
  g.drawImage(small, 0, 0, px * w, px * h);
  g.setTransform(px * k, 0, 0, px * k, px * x0, px * y0);
  g.lineJoin = 'round';
  g.fillStyle = LAND; g.fill(shape);
  g.strokeStyle = `rgba(${COAST}, .13)`; g.lineWidth = .8 / k; g.stroke(states);
  g.strokeStyle = `rgba(${COAST}, .5)`; g.lineWidth = 1 / k; g.stroke(shape);
  return cv;
}

const ACROSS = 16, DOWN = 10;                                // regions of the map, in each of which the lights come on in their own time
/** The region that holds a place, for part() of a crowd. */
export const region = (x, y) => clamp(Math.floor(y / 61), 0, DOWN - 1) * ACROSS + clamp(Math.floor(x / 61), 0, ACROSS - 1);
export const REGIONS = ACROSS * DOWN;

let lights = null;
/** All 442,466 places as one picture of 488 x 305, two units of the map to a pixel. rain.webp says how many lie in each pixel: its levels
 *  go with ln(1 + n), up to 60 of them. A single place is a dim light, and where dozens lie together it is nearly white.
 *  Returns there(f): the picture when only a part of them is there, f of them in all, or f[i] in region i. */
export const crowd = () => lights ||= grey('rain.webp').then(({w, h, px}) => {
  const cv = paper(w, h), g = cv.getContext('2d'), im = g.createImageData(w, h), out = new Uint32Array(im.data.buffer), r = random(8);
  const colour = Uint32Array.from({length: 61}, (_, n) => {
    const v = Math.log1p(n) / Math.log(61), hot = Math.max(0, v - .5) ** 2 * 4, [a, b, c] = [mix(226, 255, v), mix(mix(64, 106, v), 232, hot), mix(mix(140, 169, v), 242, hot)];
    return n && (255 * Math.min(1, .06 + 1.15 * v) << 24 | c << 16 | b << 8 | a);
  });
  const at = [];
  for (let i = 0; i < w * h; i++) if (px[i] > 26) at.push(i);
  // of each pixel: how many places, a random number that decides which of them come first, and how it lies between the middles of four regions
  const n = Float32Array.from(at, i => Math.round(Math.expm1(px[i] / 255 * Math.log(61)))), luck = Float32Array.from(at, () => r());
  const X = at.map(i => clamp(i % w / 30.5 - .5, 0, ACROSS - 1.001)), Y = at.map(i => clamp((i / w | 0) / 30.5 - .5, 0, DOWN - 1.001));
  const home = Uint8Array.from(at, (_, i) => (Y[i] | 0) * ACROSS + (X[i] | 0)), u = Float32Array.from(X, v => v % 1), v = Float32Array.from(Y, v => v % 1);
  let last = null;
  return f => {
    if (f === last) return cv;
    last = f.length ? null : f;
    for (let i = 0; i < at.length; i++) {
      const k = home[i], some = f.length ? (f[k] * (1 - u[i]) + f[k + 1] * u[i]) * (1 - v[i]) + (f[k + ACROSS] * (1 - u[i]) + f[k + ACROSS + 1] * u[i]) * v[i] : f;
      out[at[i]] = colour[Math.min(60, n[i] * some + luck[i] * (some > 0)) | 0];
    }
    g.putImageData(im, 0, 0);
    return cv;
  };
});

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

// The light around a lamp, made once: pink, and gone at the edge.
let halo = null;
function light() {
  if (halo) return halo;
  halo = paper(128, 128);
  const g = halo.getContext('2d'), soft = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  for (let i = 0; i <= 8; i++) soft.addColorStop(i / 8, `rgba(255, 106, 169, ${.62 * (1 - i / 8) ** 2.4})`);
  g.fillStyle = soft; g.fillRect(0, 0, 128, 128);
  return halo;
}
/** One light that matters more than the others: a disc of radius r with a soft light around it. */
export function glowing(g, x, y, r, on = 1) {
  if (on <= 0) return;
  g.globalAlpha = on; g.drawImage(light(), x - 6 * r, y - 6 * r, 12 * r, 12 * r);
  g.fillStyle = C.you; disc(g, x, y, r);
  g.fillStyle = '#ffe6f0'; disc(g, x, y, .55 * r);
  g.globalAlpha = 1;
}
