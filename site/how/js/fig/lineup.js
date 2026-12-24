// The 185 flights that came within 25 km in the hour of the recording, each at the distance it came closest.
import {stage, C, text, line, dot, tip, calm} from '../lib/stage.js';
import {row, button, tries, says, tells, h} from '../lib/ui.js';
import {clamp, clock} from '../lib/physics.js';
import {near, now, here, called, REACH} from './overhead.js';

const ROWS = [['jet', 'jets', 'A jet'], ['propeller', 'propeller planes', 'A propeller plane'],
  ['helicopter', 'helicopters', 'A helicopter'], ['unknown', 'of unknown type', 'An aircraft of unknown type']];

export default async function mount(root) {
  const {all} = await near(), nearest = list => list.sort((a, b) => a.d - b.d);
  let L = null, over = null, picked = null, drawn = -1;       // over: pointed at, picked: chosen with a click, a tap or a button
  const box = h('div');
  root.append(box);
  const s = stage(box, {ratio: 3.9, narrow: 1.04, draw, label: '185 flights by how close they came: 120 jets, 52 propeller planes, 4 helicopters and 9 of unknown type. '
    + 'Four propeller planes and a helicopter were heard, 3.6 to 8.4 km away, and four airliners. Apart from the jets, most of the others stayed beyond 10 km.'});

  function layout(w, hh) {
    const small = w < 560, tight = w < 900, r = small ? 2.8 : tight ? 3.6 : 4.4, x0 = small ? 16 : tight ? 164 : 190, x1 = w - 26;
    const X = d => x0 + d / REACH * (x1 - x0), gap = small ? 32 : 14, marks = [];
    let y = small ? 32 : 22;
    const rows = ROWS.map(([kind, name], i) => {
      const group = nearest(all.filter(o => o.kind === kind)), tall = (small ? [66, 52, 12, 16] : [68, 62, 16, 20])[i], top = y;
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
    for (const m of L.marks) {                                 // heard: planes 1 to 5 as full points, airliners as rings
      g.globalAlpha = m.o.heard || here(m.o, now.t) ? 1 : .42;
      if (m.o.heard && !m.o.number) dot(g, m.x, m.y, r + .8, C.bg, C.hear);
      else dot(g, m.x, m.y, m.o.heard ? r + 1.6 : r, m.o.heard ? C.hear : C.know);
    }
    g.globalAlpha = 1;
    for (const m of L.marks) if (m.o.number) {                 // above the point; plane 4 stands close under plane 3, and above plane 5 is the name of its row
      const [x, y, align] = {4: [0, 22, 'center'], 5: [10, 4, 'left']}[m.o.number] || [0, -12, 'center'];
      text(g, tight ? m.o.number : `plane ${m.o.number}`, m.x + x, m.y + y, {size: 12, bold: true, color: C.hear, align, halo: C.bg});
    }
    const m = L.marks.find(m => m.o === (over || picked));
    if (!m) return;
    dot(g, m.x, m.y, r + 5, null, C.know);
    tip(g, `${name(m.o)}\n${(m.o.d / 1000).toFixed(1)} km away at ${clock(m.o.t)}`, m.x, m.y, {w});
  }
  const name = o => o.heard ? called(o) : ROWS.find(a => a[0] === o.kind)[2];

  // ---- one flight in words
  const say = says();
  function story(o) {
    if (!o) return 'Each point is one of the 185 flights, at the distance it came closest. The blue ones were heard: planes 1 to 5, and as rings four airliners that whistled.';
    const far = o.d < 1000 ? `${Math.round(o.d / 100) * 100} metres` : `${(o.d / 1000).toFixed(1)} kilometres`;
    const end = o.number ? ', and it was heard.' : o.heard ? '. It whistled on its way to landing, and that left a line.'
      : o.kind === 'jet' ? '. It roared, and a roar leaves no line.' : o.d < 10000 ? '. It left no line in the recording.' : '. From that far away it can hardly be heard.';
    return `${name(o)}${o.number ? ',' : ''} came as close as ${far} at ${clock(o.t)}${end}`;
  }
  const tell = () => say.set(story(over || picked));
  const pick = o => { picked = o; over = null; see.disabled = !o; tell(); s.redraw(); };

  const closest = (x, y) => L?.marks.map(m => [Math.hypot(m.x - x, m.y - y), m.o]).filter(a => a[0] < 18).sort((a, b) => a[0] - b[0])[0]?.[1] || null;
  s.hover((x, y) => { over = x === null ? null : closest(x, y); tell(); });
  s.tap((x, y) => pick(closest(x, y)));
  now.changed = () => { if (Math.abs(now.t - drawn) > 20) { drawn = now.t; s.redraw(); } };
  const see = button('See it pass on the map', () => {
    now.visit(clamp(picked.t - 60, 0, 3599));
    const map = document.querySelector('[data-fig="overhead"]');
    (map.querySelector('.stage') || map).scrollIntoView({block: 'center', behavior: calm.matches ? 'instant' : 'smooth'});
  }, {main: true});
  root.append(tells(say), row(see), tries([
    ['The closest of all', () => pick(nearest([...all])[0])],
    ['The closest small plane that was silent', () => pick(nearest(all.filter(o => !o.heard && o.kind !== 'jet'))[0])],
    ['The farthest that was heard', () => pick(nearest(all.filter(o => o.heard)).at(-1))],
  ]), h('figcaption', {}, 'Point at or tap a flight to see what it was. The bright ones are within 25 km at the moment that the map above shows.'));
  pick(null);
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
