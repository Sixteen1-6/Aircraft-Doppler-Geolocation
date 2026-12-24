// Two maps: the coast around Oyster Bay in metres, and the lower 48 states on a 975 x 610 sheet.
import {C, text} from './stage.js';

/** Fits a box [west, south, east, north] (metres) into w x h pixels, filling them. Returns X, Y (metre to pixel),
 *  E, N (pixel to metre) and k (pixels a metre). */
export function view(box, w, h, {cover = true} = {}) {
  const bw = box[2] - box[0], bh = box[3] - box[1], k = (cover ? Math.max : Math.min)(w / bw, h / bh);
  const cx = (box[0] + box[2]) / 2, cy = (box[1] + box[3]) / 2;
  return {k, X: x => w / 2 + (x - cx) * k, Y: y => h / 2 - (y - cy) * k, E: a => cx + (a - w / 2) / k, N: b => cy - (b - h / 2) / k};
}

/** The sea and the land. land: rings of [east, north] metres (planes.json). */
export function coast(g, land, v, w, h, {sea = C.sea, fill = C.land, edge = C.coast} = {}) {
  g.save();
  g.fillStyle = sea; g.fillRect(0, 0, w, h);
  g.beginPath();
  for (const ring of land) { ring.forEach(([x, y], i) => i ? g.lineTo(v.X(x), v.Y(y)) : g.moveTo(v.X(x), v.Y(y))); g.closePath(); }
  g.fillStyle = fill; g.fill();
  if (edge) { g.strokeStyle = edge; g.lineWidth = .8; g.globalAlpha *= .7; g.stroke(); }
  g.restore();
}

/** A scale bar: metres long, its left end at x, y. */
export function scale(g, v, metres, x, y, words = `${metres / 1000} km`) {
  g.save();
  g.fillStyle = C.ink; g.fillRect(x, y, metres * v.k, 2.5);
  text(g, words, x, y - 6, {size: 12, color: C.soft, halo: C.bg});
  g.restore();
}

/** The country's outline comes in loose pieces of coast and border. Joined end to end they are closed shapes, which can
 *  be filled. Takes and gives SVG path data. */
export function joined(outline) {
  const left = new Set(outline.split('M').slice(1).map(piece => piece.split('L'))), at = new Map(), shapes = [];
  for (const p of left) for (const end of [p[0], p.at(-1)]) at.set(end, [...at.get(end) || [], p]);
  for (const first of left) {
    left.delete(first);
    const shape = [...first];
    while (shape.at(-1) !== shape[0]) {
      const next = at.get(shape.at(-1)).find(p => left.has(p));
      if (!next) break;
      left.delete(next);
      shape.push(...(next[0] === shape.at(-1) ? next : [...next].reverse()).slice(1));
    }
    shapes.push(shape);
  }
  return shapes.map(p => `M${p.join('L')}Z`).join('');
}

/** The US outline as paths, drawn into w x h pixels. Returns {draw(g), X, Y, k}. us: us.json. */
export function america(us, w, h, {pad = 0} = {}) {
  const k = Math.min((w - 2 * pad) / 975, (h - 2 * pad) / 610), x0 = (w - 975 * k) / 2, y0 = (h - 610 * k) / 2;
  const outline = new Path2D(joined(us.outline)), states = new Path2D(us.states);
  return {
    k, X: x => x0 + x * k, Y: y => y0 + y * k, E: a => (a - x0) / k, N: b => (b - y0) / k,
    draw(g, {fill = C.sea, line = '#ffffff', alpha = .8} = {}) {
      g.save();
      g.translate(x0, y0); g.scale(k, k);
      if (fill) { g.fillStyle = fill; g.fill(outline); }
      g.strokeStyle = line;
      g.globalAlpha *= alpha * .3; g.lineWidth = .7 / k; g.stroke(states);
      g.globalAlpha /= .3; g.lineWidth = 1.2 / k; g.stroke(outline);
      g.restore();
    },
  };
}
