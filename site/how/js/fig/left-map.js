// Two cameras for "Our hour so far". One leans back, so that lights can stand on the map as high as their points; the other comes down on the
// map until the last 200 metres fill the view. For that one the map is made of pieces, each finer than the one before: the whole
// country, the coast from New Jersey to Cape Cod, and the coast around Oyster Bay.
import {json} from '../lib/data.js';
import {mix} from '../lib/physics.js';
import {GROUND, LAND, COAST, LIGHT, part, slow, paper, kept} from './night.js';

const FLAT = .3;                                             // how high the map is when it leans back, as a part of its height
/** The map that leans back: e = 0 is the flat one, e = 1 the leaning one. It is seen from so far away that all heights are drawn to
 *  one scale. tall: [[y on the map, points], …] of what must find room above it.
 *  Returns at(e): {y(v): the height on the screen of a place v on the map, up: pixels a point, flat: how much lower things look, draw(g, picture)}. */
export const leaning = tall => kept(V => {
  const {k, y0, h, small} = V, foot = small ? 12 : 26, room = small ? 26 : 34;
  const most = Math.min(small ? 5 : 7, ...tall.map(([y, p]) => (h - foot - k * FLAT * (610 - y) - room) / p));
  return e => {
    const a = e * Math.acos(FLAT), flat = Math.cos(a), top = mix(y0 + 610 * k, h - foot, e) - 610 * k * flat, y = v => top + flat * k * v;
    return {y, flat, up: most * Math.sin(a) / Math.sin(Math.acos(FLAT)), draw(g, picture) { g.drawImage(picture, 0, top - flat * y0, V.w, V.h * flat); }};
  };
});

export const put = (g, m) => g.transform(m.a, m.b, m.c, m.d, m.e, m.f);
const size = m => Math.hypot(m.a, m.b);

/** Rings of points as paths: the land, the sea around it, and the coast without the edges along which the piece was cut out of
 *  a larger map. to: from its units to those of the country's map; from: the scale, in pixels a unit, at which it begins to show. */
export function piece(rings, box, to, from) {
  const [x0, y0, x1, y1] = box, land = new Path2D(), coast = new Path2D(), sea = new Path2D();
  const cut = (p, q) => p[0] === q[0] && (p[0] === x0 || p[0] === x1) || p[1] === q[1] && (p[1] === y0 || p[1] === y1);
  for (const ring of rings) {
    let up = true;
    ring.forEach((p, i) => {
      const q = ring[(i + 1) % ring.length];
      if (i) land.lineTo(...p); else land.moveTo(...p);
      if (cut(p, q)) { up = true; return; }
      if (up) coast.moveTo(...p);
      coast.lineTo(...q);
      up = false;
    });
    land.closePath();
  }
  sea.rect(x0, y0, x1 - x0, y1 - y0); sea.addPath(land);      // what lies in only one of the two is water
  return {box, land, sea, coast, to, on: k => part(k, from, from)};
}

/** The coast from New Jersey to Cape Cod (coast.json): each point is written as the way from the last one. */
export async function northeast() {
  const {box, grid, land} = await json('coast.json');
  const rings = land.map(steps => { let x = 0, y = 0; return steps.flatMap((d, i) => i % 2 ? [] : [[x += d, y += steps[i + 1]]]); });
  return piece(rings, box.map(v => v * grid), new DOMMatrix().scale(1 / grid), 1.6);
}

/** Lets the map fade into the night where the words are: at the right on a laptop, below on a phone. */
export function shade(g, {w, h, free}, on) {
  const fade = free < w ? g.createLinearGradient(free * .78, 0, free * 1.03, 0) : g.createLinearGradient(0, h - 44, 0, h);
  for (let i = 0; i <= 5; i++) fade.addColorStop(i / 5, `rgba(5, 21, 45, ${slow(i / 5)})`);
  g.globalAlpha = Math.min(1, on); g.fillStyle = fade; g.fillRect(0, 0, w, h); g.globalAlpha = 1;
}

/** view(e): the camera's matrix, from the units of the country's map to pixels, for 0 <= e <= 1. Its scale grows evenly in e,
 *  times 2 ** steps in all. Returns draw(g, e) and ready(): paints a little of what will be needed, call it in each quiet frame. */
export function closer({shape, states}, pieces, {w, h, thin}, view, steps) {
  const all = [{land: shape, coast: shape, to: new DOMMatrix(), on: () => 1}, ...pieces], lights = [];
  const covers = ({box, to}, m) => !box || [[0, 0], [w, 0], [0, h], [w, h]].every(([x, y]) => {
    const p = m.multiply(to).inverse().transformPoint({x, y});
    return p.x > box[0] && p.x < box[2] && p.y > box[1] && p.y < box[3];
  });
  // the pieces that show, from the finest one on that fills the view alone
  const needed = (m, least) => {
    const k = size(m), shown = all.filter(p => p.on(k) >= least);
    return shown.slice(shown.findLastIndex(p => p.on(k) === 1 && covers(p, m)));
  };

  // The light on the water is slow to draw and soft, so it is painted ahead: small, twice as wide as the view, for every doubling of the scale
  function light(i) {
    const m = view(i / steps), cv = paper(w / 2, h / 2), g = cv.getContext('2d');
    g.setTransform(.25, 0, 0, .25, w / 8, h / 8);
    g.lineJoin = 'round';
    for (const p of needed(m, .5)) {
      const to = m.multiply(p.to), [x0, y0, x1, y1] = p.box || [];
      g.save(); put(g, to);
      if (p.box) { g.beginPath(); g.rect(x0, y0, x1 - x0, y1 - y0); g.clip(); g.clearRect(x0, y0, x1 - x0, y1 - y0); }
      for (const [wide, alpha] of LIGHT) { g.strokeStyle = `rgba(125, 184, 255, ${alpha})`; g.lineWidth = wide * thin / size(to); g.stroke(p.coast); }
      g.restore();
    }
    return {cv, back: m.inverse()};
  }

  return {
    ready() { if (lights.length <= steps + 1) lights.push(light(lights.length)); },
    draw(g, e) {
      const m = view(e), k = size(m), z = e * steps, i = Math.floor(z);
      for (const p of needed(m, .001)) {
        const to = m.multiply(p.to), [x0, y0, x1, y1] = p.box || [];
        g.save(); g.globalAlpha = p.on(k);
        if (p.box) {
          g.save(); put(g, to);
          g.fillStyle = GROUND; g.fill(p.sea, 'evenodd');
          g.beginPath(); g.rect(x0, y0, x1 - x0, y1 - y0);
          g.restore(); g.clip();
        }
        for (const j of [i, i + 1]) {
          const {cv, back} = lights[j] ||= light(j);
          g.save(); g.globalAlpha *= 1 - Math.abs(z - j); put(g, m.multiply(back)); g.drawImage(cv, -w / 2, -h / 2, 2 * w, 2 * h); g.restore();
        }
        put(g, to);
        g.fillStyle = LAND; g.fill(p.land);
        g.strokeStyle = `rgba(${COAST}, ${.5 - .25 * part(k, 500, 2500)})`;             // close by, the coast lies only roughly where we draw it
        g.lineWidth = 1 / size(to); g.stroke(p.coast);
        g.restore();
      }
      const lines = 1 - part(k, 12, 18);
      if (lines) { g.save(); put(g, m); g.globalAlpha = lines; g.strokeStyle = `rgba(${COAST}, .13)`; g.lineWidth = .8 / k; g.stroke(states); g.restore(); }
    },
  };
}
