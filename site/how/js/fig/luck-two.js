// The 25 places asked at two moments: when the third plane is heard, and when a fourth one is, which nobody told the
// program about. Only the real place has a plane at both.
import {stage, C, text} from '../lib/stage.js';
import {h} from '../lib/ui.js';
import {json} from '../lib/data.js';
import {rows, label, minutes, has, name, mmss, HOUR, FOURTH} from './luck-rows.js';

export default async function mount(root) {
  const {spots, window: WIN, third} = await json('luck.json'), asked = [[FOURTH, 'the fourth plane'], [third, 'the third plane']];
  const fits = spots.map(p => asked.filter(([m]) => has(p, m, WIN)).map(([m]) => m));

  const box = h('div');
  root.append(box);
  stage(box, {ratio: 2.8, narrow: .92, draw, label: '25 places in rows, with a dot for each plane that passed them during the recording. At 13:03 and at 23:28 two places have a plane. Only the real place has one both times.'});

  function draw(g, w, hh) {
    const small = w < 560, left = small ? 18 : 30, top = small ? 66 : 56, O = {x: left, y: top, w: w - left - (small ? 12 : 204), h: hh - top - 28}, end = O.y + O.h;
    const {X, Y} = rows(g, O, spots, {
      lit: fits.map(f => [0, .36, 1][f.length]), hit: t => asked.some(([m]) => Math.abs(t - m) <= WIN), size: small ? 1.9 : 2.7,
      under(X) {
        const wide = Math.max(3, 2 * WIN / HOUR * O.w);
        g.fillStyle = `${C.hear}60`;
        for (const [m] of asked) g.fillRect(X(m) - wide / 2, top - 6, wide, end - top + 6);
      },
    });
    let apart = -4;                                           // px: the two rows with one match are neighbours, too close for their names on a phone
    fits.forEach((f, i) => {
      if (!f.length) return;
      const both = f.length > 1, when = both ? ': at both' : small ? '' : `: at ${mmss(f[0])}`;
      label(g, spots[i], small ? X(third) : O.x + O.w + 12, Y(i) + (small && !both ? apart : 0), {inside: small, words: name(spots[i]) + when});
      if (!both) apart = 4;
    });
    asked.forEach(([m, plane], i) => text(g, `${mmss(m)}, ${plane}`, small && !i ? O.x : X(m), top - (small && !i ? 36 : 14), {color: C.hear, bold: true, align: small && !i ? 'left' : 'center'}));
    minutes(g, X, end + 8, small);
  }
}
