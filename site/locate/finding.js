// The top of the answer: the country at night with the points that fit best. When one of them is the place, the picture
// goes down to it, and the planes that gave it away fly past on their real paths.
import {stage, calm, C, text, dot, pin} from '../how/js/lib/stage.js';
import {clamp, ease, mix} from '../how/js/lib/physics.js';
import {country, night, paintCountry} from './sky.js';
import {onMap, UNIT} from './place.js';
import {AROUND, flying, mark, paths, rings} from './chart.js';

const DOWN = 2.8, WAIT = 1.9, RACE = 14;                       // s: how long going down takes, and before it; times faster than life

/** points: the report's places. sure: the first one is the place. tracks: from timed(). frame(w, h): {x, y, w} of the
 *  country and {cx, cy, r} of the chart, in pixels. picked(i) is called for a point that was tapped. */
export async function finding(host, {points, sure, tracks, frame, picked = () => {}, zoomed = () => {}}) {
  const shapes = await country(), sheet = document.createElement('canvas'), at = points.map(p => onMap(p.lat, p.lon));
  let box = null, z = 0, goal = 0, chosen = null, still = calm.matches;
  const smooth = (a, b) => { const u = clamp((z - a) / (b - a), 0, 1); return u * u * (3 - 2 * u); };

  function paint(w, h) {
    const r = Math.min(2, devicePixelRatio || 1), g = sheet.getContext('2d');
    box = {...frame(w, h), for: `${w} ${h}`};
    box.k = box.w / 975;
    sheet.width = Math.round(w * r); sheet.height = Math.round(h * r);
    g.scale(r, r);
    night(g, w, h, box.x + box.w / 2, box.y + box.w * .3);
    g.translate(box.x, box.y); g.scale(box.k, box.k);
    paintCountry(g, shapes, box.k);
  }
  const place = i => [box.x + at[i][0] * box.k, box.y + at[i][1] * box.k];

  function draw(g, w, h, t, dt) {
    if (box?.for !== `${w} ${h}`) paint(w, h);
    if (sure && t > WAIT && goal === 0 && !s.stayed) { goal = 1; zoomed(true); }
    if (z !== goal) z = still ? goal : clamp(z + Math.sign(goal - z) * dt / DOWN, 0, 1);
    const near = smooth(.62, 1), e = ease(z);
    if (z === 0) g.drawImage(sheet, 0, 0, w, h);
    else night(g, w, h, mix(box.x + box.w / 2, box.cx, e), mix(box.y + box.w * .3, box.cy, e));
    let px, py, k = box.k;
    if (points.length) {
      const [x0, y0] = place(0);
      [px, py] = [mix(x0, box.cx, e), mix(y0, box.cy, e)];
      k = box.k * (box.r / (AROUND / 1000 / UNIT) / box.k) ** e;
      if (z > 0 && near < 1) {
        g.save();
        g.globalAlpha = 1 - near;
        g.translate(px - at[0][0] * k, py - at[0][1] * k); g.scale(k, k);
        paintCountry(g, shapes, k, {glow: false});
        g.restore();
      }
    }
    // the points, the last one first, so that the best lies on top
    const far = 1 - smooth(.1, .5), size = clamp(w / 1100, .72, 1);
    for (let i = points.length - 1; i >= (sure ? 1 : 0); i--) {
      const age = still ? 1 : clamp((t - .25 - (points.length - 1 - i) * .07) / .35, 0, 1);
      if (!age || !far) continue;
      const x = z ? px + (at[i][0] - at[0][0]) * k : place(i)[0], y = (z ? py + (at[i][1] - at[0][1]) * k : place(i)[1]) - (1 - ease(age)) * 34;
      spot(g, x, y, i, {alpha: age * far, size, on: i === chosen});
    }
    if (chosen !== null && far && !(sure && !chosen)) spot(g, ...(z ? [px + (at[chosen][0] - at[0][0]) * k, py + (at[chosen][1] - at[0][1]) * k] : place(chosen)), chosen, {alpha: far, size: size * 1.35, on: true});
    if (near) {
      const v = {x: box.cx, y: box.cy, k: box.r / AROUND};
      g.save();
      g.globalAlpha = near;
      rings(g, v);
      paths(g, tracks, v, p => p.line);
      for (const p of tracks) if (p.leg && p.line) {
        const [a, b] = [p.leg[0][0], p.leg.at(-1)[0]], now = still ? p.t - p.distance / 343 : a + (t * RACE + p.line * 97) % (b - a);
        flying(g, p, now, v, {size: clamp(w / 40, 20, 28), every: 5, name: box.r > 130});
      }
      mark(g, v, still ? .3 : t);
      g.restore();
    }
    if (sure && points.length && near < 1) {
      const drop = still ? 1 : clamp((t - 1.2) / .45, 0, 1);
      if (drop) {
        g.save();
        g.globalAlpha = drop * (1 - near);
        if (!still) { g.strokeStyle = C.you; g.lineWidth = 2; const u = (t - 1.6) % 1.4 / 1.4; if (u > 0) { g.globalAlpha *= 1 - u; g.beginPath(); g.ellipse(px, py, 34 * u, 16 * u, 0, 0, 7); g.stroke(); g.globalAlpha = drop * (1 - near); } }
        pin(g, px, py - (1 - ease(drop)) * 90, {size: 1.25, edge: '#05152d'});
        g.restore();
      }
    }
    if (!sure && t > .5 + points.length * .07 + .5 && z === goal) s.pause();
  }
  function spot(g, x, y, i, {alpha, size, on}) {
    g.save();
    g.globalAlpha = alpha;
    pin(g, x, y, {size, hollow: !on, edge: '#0a2850'});
    dot(g, x, y - 24 * size, 9.5 * size, on ? C.you : '#0a2850');
    text(g, i + 1, x, y - 24 * size + .5, {size: Math.max(12, 13 * size), bold: true, align: 'center', base: 'middle', color: on ? '#05152d' : C.ink});
    g.restore();
  }
  const s = stage(host, {draw, auto: true, label: ''});
  s.tap((x, y) => {
    if (z || !points.length) return;
    let best = [34, null];
    at.forEach((_, i) => { const [a, b] = place(i), d = Math.hypot(a - x, b - 20 - y); if (d < best[0]) best = [d, i]; });
    if (best[1] !== null) picked(best[1]);
  });
  if (still) { if (sure) { z = goal = 1; zoomed(true); } s.redraw(); }
  return Object.assign(s, {
    choose(i) { chosen = i; if (i !== null && sure && i > 0) this.zoom(false); s.redraw(); },
    /** Down to the place (true) or up to the whole country. */
    zoom(down) { goal = down ? 1 : 0; s.stayed = true; zoomed(down); if (still) s.redraw(); else s.play(); },
  });
}
