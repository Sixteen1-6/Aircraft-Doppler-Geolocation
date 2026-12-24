// The 25 places that sound best, one row each, the best on top, and a white dot for every plane that passed one of them
// while the recording ran. Drawn in the main picture of the chapter and in the one about the fourth plane.
import {C, text, line, dot, pin} from '../lib/stage.js';
import {clock} from '../lib/physics.js';

export const HOUR = 3600;
export const FOURTH = 783;                                    // about when a Cessna Caravan is heard closest (nobody told the program)
export const mmss = m => clock(Math.floor(m));                // the third plane, at 1408.8 s, is written 23:28 everywhere on the page
export const has = (place, m, near) => place.planes.some(([t]) => Math.abs(t - m) <= near);
export const name = p => p.km < 1 ? 'the real place' : `${Math.round(p.km).toLocaleString('en-GB')} km away`;

/** Draws the rows into the box {x, y, w, h}. lit: how bright each row is (0 to 1), hit(t): is a plane heard at t a match
 *  in such a row, under(X): what goes below the dots. Returns seconds and rows to pixels. */
export function rows(g, {x, y, w, h}, spots, {lit, hit, under, size}) {
  const each = h / spots.length, X = t => x + t / HOUR * w, Y = i => y + (i + .5) * each, hits = [];
  g.fillStyle = C.sea; g.fillRect(x, y, w, h);
  spots.forEach((_, i) => {
    g.save(); g.globalAlpha = .42 * lit[i]; g.fillStyle = C.you; g.fillRect(x, y + i * each, w, each); g.restore();
    line(g, [[x, Y(i)], [x + w, Y(i)]], {color: C.faint, width: 1});
  });
  under(X);
  spots.forEach(({planes}, i) => {
    for (const [t] of planes) if (t >= 0 && t <= HOUR) if (hit(t)) hits.push([X(t), Y(i)]); else dot(g, X(t), Y(i), size, C.know);
  });
  for (const [a, b] of hits) dot(g, a, b, 2 * size, C.you, C.ink);
  return {X, Y};
}

/** The name of a row: in the margin at x. On a phone it stands on the row itself (inside), left or right of x. */
export function label(g, p, x, y, {words = name(p), inside = false, left = false} = {}) {
  if (inside) { text(g, words, x + (left ? -12 : 12), y + 1, {size: 12, bold: true, base: 'middle', align: left ? 'right' : 'left', halo: C.sea}); return; }
  if (p.km < 1) pin(g, x + 6, y + 8, {size: .5});
  text(g, words, x + (p.km < 1 ? 18 : 0), y + 1, {size: 12, bold: true, base: 'middle'});
}

/** The time along the bottom. */
export function minutes(g, X, y, small) {
  for (let t = 0; t <= HOUR; t += small ? 1200 : 600) text(g, clock(t), X(t), y, {size: 12, color: C.soft, base: 'top', align: !small || t % HOUR ? 'center' : t ? 'right' : 'left'});
}
