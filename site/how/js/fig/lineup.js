// The 185 flights that came within 25 km in the hour of the recording, each at the distance it came closest.
import {stage, C, text, line, dot, tip, calm} from '../lib/stage.js';
import {h} from '../lib/ui.js';
import {clamp, clock} from '../lib/physics.js';
import {near, now, here, REACH} from './overhead.js';

const ROWS = [['jet', 'jets', 'A jet'], ['propeller', 'propeller planes', 'A propeller plane'],
  ['helicopter', 'helicopters', 'A helicopter'], ['unknown', 'of unknown type', 'An aircraft of unknown type']];
const big = str => str[0].toUpperCase() + str.slice(1);

export default async function mount(root) {
  const {all} = await near();
  let L = null, over = null, drawn = -1;
  const box = h('div');
  root.append(box);
  const s = stage(box, {ratio: 3.9, narrow: 1.04, draw, label: '185 flights by how close they came: 120 jets, 52 propeller planes, 4 helicopters and 9 of unknown type. '
    + 'Four propeller planes were heard, 3.6 to 8.4 km away. Apart from the jets, most of the others stayed beyond 10 km.'});

  function layout(w, hh) {
    const small = w < 560, tight = w < 900, r = small ? 2.8 : tight ? 3.6 : 4.4, x0 = small ? 16 : tight ? 164 : 190, x1 = w - 26, X = d => x0 + d / REACH * (x1 - x0), gap = small ? 32 : 14, marks = [];
    let y = small ? 32 : 22;
    const rows = ROWS.map(([kind, name], i) => {
      const group = all.filter(o => o.kind === kind).sort((a, b) => a.d - b.d), tall = (small ? [66, 52, 12, 16] : [68, 62, 16, 20])[i], top = y;
      marks.push(...pack(group, X, y + tall / 2, tall, r));
      y += tall + gap;
      return {top, mid: top + tall / 2, name: `${group.length} ${name}`};
    });
    return {w, h: hh, small, tight, r, x0, X, foot: hh - 32, marks, rows};
  }
  function draw(g, w, hh) {
    if (L?.w !== w || L.h !== hh) L = layout(w, hh);
    const {small, tight, X, r, foot, x0} = L;
    for (let d = 0; d <= 25; d += 5) {
      line(g, [[X(d * 1000), 14], [X(d * 1000), foot]], {color: C.faint, width: 1});
      text(g, small && d < 25 ? d : d ? `${d} km` : 'overhead', X(d * 1000), foot + 8, {size: 12, color: C.soft, base: 'top', align: d ? d < 25 ? 'center' : 'right' : 'left'});
    }
    for (const a of L.rows) text(g, a.name, small ? x0 : 26, small ? a.top - 8 : a.mid, {base: small ? 'alphabetic' : 'middle', halo: C.bg});
    for (const m of L.marks) {
      g.globalAlpha = m.o.heard || here(m.o, now.t) ? 1 : .42;
      dot(g, m.x, m.y, m.o.heard ? r + 1.6 : r, m.o.heard ? C.hear : C.know);
    }
    g.globalAlpha = 1;
    for (const m of L.marks) if (m.o.heard) {
      const fourth = m.o.name === 'a fourth plane', name = fourth ? 'a fourth' : tight ? m.o.name.slice(-1) : m.o.name;
      text(g, name, m.x, m.y + (fourth ? 22 : -12), {size: 12, bold: true, color: C.hear, align: 'center', halo: C.bg});
    }
    if (!over) return;
    dot(g, over.x, over.y, r + 5, null, C.know);
    const o = over.o, what = o.heard ? `${big(o.name)}, a ${o.type}` : ROWS.find(a => a[0] === o.kind)[2];
    tip(g, `${what}\n${(o.d / 1000).toFixed(1)} km away at ${clock(o.t)}`, over.x, over.y, {w});
  }

  const closest = (x, y) => L?.marks.map(m => [Math.hypot(m.x - x, m.y - y), m]).filter(a => a[0] < 18).sort((a, b) => a[0] - b[0])[0]?.[1];
  s.hover((x, y) => { over = x === null ? null : closest(x, y); });
  s.tap((x, y) => {
    const m = closest(x, y);
    if (!m) return;
    now.visit(clamp(m.o.t - 60, 0, 3599));
    document.querySelector('[data-fig="overhead"] .stage').scrollIntoView({block: 'center', behavior: calm.matches ? 'instant' : 'smooth'});
  });
  now.changed = () => { if (Math.abs(now.t - drawn) > 20) { drawn = now.t; s.redraw(); } };
  root.append(h('figcaption', {}, 'Each point is one of the 185 flights, at the distance it came closest. Bright: it is within 25 km at the moment the map shows. '
    + 'Blue: heard in the recording. Point at one to see what it was, or press it to see it pass on the map.'));
}

/** Puts the points of a row side by side where they would cover each other: first up and down, then a little to the side. */
function pack(group, X, mid, tall, r) {
  const put = [], step = r + .6, zigzag = n => Math.ceil(n / 2) * (n % 2 ? 1 : -1) * step;
  for (const o of group) {
    for (let side = 0, found = false; !found; side++) {
      const x = X(o.d) + zigzag(side);
      for (let n = 0; !found && Math.abs(zigzag(n)) <= tall / 2; n++) {
        const y = mid + zigzag(n);
        if (put.every(q => Math.hypot(q.x - x, q.y - y) >= 2 * r + 1)) { put.push({x, y, o}); found = true; }
      }
    }
  }
  return put;
}
