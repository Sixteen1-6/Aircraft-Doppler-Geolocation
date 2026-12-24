// The night sky over the lower 48 states: every sixth flight of one real day, as moving lights, and a microphone that
// nobody knows the place of. It tries one spot after another, each time with the two propeller planes nearest to it.
import {stage, calm, C, text, dot, pin} from '../how/js/lib/stage.js';
import {flights, json} from '../how/js/lib/data.js';
import {joined} from '../how/js/lib/maps.js';
import {clamp, ease, mix, random} from '../how/js/lib/physics.js';

const FAST = 900, FROM = 17.2 * 3600, STEP = 240;             // times faster than life; the first moment shown, s UTC
const STAY = 3.2, HOP = .55;                                  // seconds at one spot, and on the way to the next
const W = 975, H = 610;                                       // the sheet that us.json is drawn on

/** The states as shapes for a canvas: {land, states}, on the sheet of 975 x 610. */
let kept;
export const country = () => kept ??= json('us.json').then(us => ({land: new Path2D(joined(us.outline)), states: new Path2D(us.states)}));

/** The night behind everything, a little lighter around x, y. */
export function night(g, w, h, x, y) {
  const deep = g.createRadialGradient(x, y, 0, x, y, Math.max(w, h) * .8);
  deep.addColorStop(0, '#0b2c59'); deep.addColorStop(1, '#05152d');
  g.fillStyle = deep; g.fillRect(0, 0, w, h);
}

/** Paints the country at night. k: pixels a unit of the sheet. */
export function paintCountry(g, {land, states}, k, {glow = true} = {}) {
  g.lineJoin = 'round';
  if (glow) for (const [width, alpha] of [[26, .05], [15, .07], [7, .1]]) { g.strokeStyle = `rgba(125, 184, 255, ${alpha})`; g.lineWidth = width / k; g.stroke(land); }
  const ground = g.createLinearGradient(0, 0, 0, H);
  ground.addColorStop(0, '#24497e'); ground.addColorStop(1, '#16345f');
  g.fillStyle = ground; g.fill(land);
  g.strokeStyle = 'rgba(143, 189, 245, .2)'; g.lineWidth = .8 / k; g.stroke(states);
  g.strokeStyle = 'rgba(143, 189, 245, .7)'; g.lineWidth = 1 / k; g.stroke(land);
}

/** host: the box to fill. where(w, h): the place of the sheet in it, as {x, y, w}. */
export async function sky(host, where) {
  const shapes = await country(), sheet = document.createElement('canvas'), roll = random(11), spots = [];
  const test = document.createElement('canvas').getContext('2d');
  let all = [], at = null, from = null, since = 0, box = null;

  // Where flight f is at step q of the day (a whole number and a part), or null
  const spot = (f, q) => {
    const j = q - f.first, a = Math.floor(j);
    if (a < 0 || a >= f.n - 1) return null;
    const u = j - a, p = f.path;
    return [mix(p[2 * a], p[2 * a + 2], u), mix(p[2 * a + 1], p[2 * a + 3], u)];
  };
  const small = f => f.kind === 1 || f.kind === 2;             // propeller planes and helicopters: the ones that help
  const step = t => (FROM + t * FAST) / STEP % 360;

  // The next spot to try: near some small plane that is in the air just now, and on land
  function next(q) {
    const up = all.filter(f => small(f) && spot(f, q) && spot(f, q + 4));
    for (let n = 0; n < 40 && up.length; n++) {
      const [x, y] = spot(roll.pick(up), q), p = [x + roll.between(-14, 14), y + roll.between(-14, 14)];
      if (test.isPointInPath(shapes.land, ...p) && (!at || Math.hypot(p[0] - at[0], p[1] - at[1]) > 60)) return p;
    }
    return [640, 250];
  }

  function paint(w, h) {
    const r = Math.min(2, devicePixelRatio || 1), g = sheet.getContext('2d'), b = where(w, h);
    box = {...b, k: b.w / W, for: `${w} ${h}`};
    sheet.width = Math.round(w * r); sheet.height = Math.round(h * r);
    g.scale(r, r);
    night(g, w, h, b.x + b.w / 2, b.y + b.w * .3);
    g.translate(b.x, b.y); g.scale(box.k, box.k);
    paintCountry(g, shapes, box.k);
  }

  function draw(g, w, h, t) {
    if (box?.for !== `${w} ${h}`) paint(w, h);
    g.drawImage(sheet, 0, 0, w, h);
    const q = step(t), {x, y, k} = box, X = a => x + a * k, Y = b => y + b * k, size = clamp(k * 1.7, .9, 1.9);
    for (const kind of [false, true]) {                        // jets faint, then the planes that help
      g.beginPath();
      const heads = [];
      for (const f of all) {
        if (small(f) !== kind) continue;
        const p = spot(f, q);
        if (!p) continue;
        const o = spot(f, q - (kind ? 2.2 : 1)) || p;
        g.moveTo(X(o[0]), Y(o[1])); g.lineTo(X(p[0]), Y(p[1]));
        if (kind) heads.push(p);
      }
      g.strokeStyle = kind ? '#ffffff66' : '#8fbdf52b'; g.lineWidth = size * .7; g.stroke();
      g.fillStyle = C.know;
      for (const p of heads) g.fillRect(X(p[0]) - size / 2, Y(p[1]) - size / 2, size, size);
    }
    if (!all.length) return;
    if (!at || t - since > STAY + HOP) {
      if (at) { spots.push([...at, t]); if (spots.length > 16) spots.shift(); }
      from = at; at = next(q); since = t;
      if (!from) from = at;
    }
    for (const [a, b, then] of spots) { g.globalAlpha = clamp(1 - (t - then) / 50, .15, .8); dot(g, X(a), Y(b), 3.2, null, C.you); }
    g.globalAlpha = 1;
    const u = calm.matches ? 1 : clamp((t - since) / HOP, 0, 1), e = ease(u);
    const px = X(mix(from[0], at[0], e)), py = Y(mix(from[1], at[1], e)) - Math.sin(Math.PI * u) * 26;
    if (u === 1) {
      const near = all.filter(small).map(f => spot(f, q)).filter(Boolean).map(p => [Math.hypot(p[0] - at[0], p[1] - at[1]), p]).sort((a, b) => a[0] - b[0]).slice(0, 2);
      const on = calm.matches ? 1 : clamp((t - since - HOP) / .4, 0, 1);
      g.lineWidth = 1.2;
      for (const [, p] of near) {
        g.strokeStyle = '#ffffff'; g.globalAlpha = .75 * on;
        g.beginPath(); g.moveTo(px, py); g.lineTo(mix(px, X(p[0]), on), mix(py, Y(p[1]), on)); g.stroke();
        dot(g, X(p[0]), Y(p[1]), 3.4 * on, C.know);
        for (let j = 0; j < 3; j++) {                          // its sound on the way
          const v = ((t * .55 + j / 3) % 1);
          g.globalAlpha = (1 - v) * .8 * on; g.strokeStyle = C.hear;
          g.beginPath(); g.arc(X(p[0]), Y(p[1]), 4 + v * 26, 0, 7); g.stroke();
        }
      }
      g.globalAlpha = 1;
    }
    pin(g, px, py, {size: clamp(w / 900, .8, 1.15), edge: '#05152d'});
    text(g, '?', px, py - 24 * clamp(w / 900, .8, 1.15) + 5, {size: 15, color: C.you, align: 'center', head: true, halo: '#05152d'});
  }
  const s = stage(host, {draw, auto: true, label: 'Night map of the lower 48 states with the planes of one day as moving lights. A pin with a question mark tries one place after another.'});
  flights().then(f => { all = f; s.redraw(); }, () => {});     // without them it is still a map
  return s;
}
