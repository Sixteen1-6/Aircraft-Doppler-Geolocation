// The combination lock. The sound says how long after plane 1 plane 2 came, so both flights slide along their paths
// together. One place is at a right angle to both. It has to be as far from each plane as that plane's curve asks for,
// and hear the two the right time apart: three pins that have to line up.
import {stage, C, text, line, dot, plane, pin, calm} from '../lib/stage.js';
import {row, button, choice, slider, h} from '../lib/ui.js';
import {clamp, mix, ease} from '../lib/physics.js';
import {view, coast, scale} from '../lib/maps.js';
import {json} from '../lib/data.js';
import {HEARD, GAP, SLACK, lockAt, bars, square, touch, corner} from './side.js';

const STEP = .5, ENDS = 3;                                    // s between two moments of the trail; how far the scales go, in gate half-widths
const PLACES = [                                              // on a wide map and on a phone
  [['Connecticut', -8200, 14300], ['Long Island Sound', 8200, 10200], ['Long Island', 9800, -11800]],
  [['Long Island Sound', 10400, 10200], ['Long Island', 12700, 700]],
];

/** What the lock shows now, for the picture in the deeper part: now, and functions to call when it changes. */
export const shared = {now: null, tell: new Set()};

/** Clock times in New York. The recording really started at 4:17:30 pm. */
const clock = s => { const t = Math.round(15450 + s); return `${Math.floor(t / 3600)}:${String(Math.floor(t / 60) % 60).padStart(2, '0')}:${String(t % 60).padStart(2, '0')} pm`; };
const minutes = t => `${Math.floor(Math.round(t) / 60)} min ${Math.round(t) % 60} s`;
const far = d => `${(d / 1000).toFixed(d < 99500 ? 1 : 0)} km`;

export default async function mount(root) {
  const {planes, others, land, box} = await json('planes.json');
  // The jets: picked by hand from all aircraft of that hour. see: the part of the map to show, on a wide map and on a phone.
  const pairs = {
    real: {a: planes[0], b: planes[1], names: ['Plane 1', 'Plane 2'], from: -60, to: 70, at: -22, see: [[-19000, -15500, 17000, 15500], [-16000, -11000, 17300, 12700]]},
    never: {a: others[152], b: others[71], names: ['Jet A', 'Jet B'], from: -1356, to: -1247, at: -1330, see: [[-29000, -18500, 7000, 12500], [-32000, -15800, 7800, 12600]]},
    luck: {a: others[88], b: others[21], names: ['Jet C', 'Jet D'], from: 408, to: 520, at: 424, see: [[-20000, -25000, 16000, 6000], [-21000, -24500, 17000, 2500]]},
  };
  for (const p of Object.values(pairs)) {
    p.run = Array.from({length: Math.round((p.to - p.from) / STEP) + 1}, (_, i) => lockAt(p.a.track, p.b.track, p.from + i * STEP));
    const open = p.run.filter(m => m.open);
    p.open = open.length ? [open[0].s, open.at(-1).s] : null;
    p.lo = p.hi = p.at;                                        // the start times seen so far
  }
  let p = pairs.real, m = lockAt(p.a.track, p.b.track, p.at), cam = p.see, drop = 0, ring = 0, tried = false;
  let V = null, M = null;

  const host = h('div');
  root.classList.add('hold');
  root.append(host);
  const s = stage(host, {ratio: root.clientWidth < 900 ? 1.75 : 1.9, narrow: .66, draw});

  // ---- the drawing
  function draw(g, w, h) {
    const small = w < 560;
    M = small ? {w, h: h * .5} : {w: w * (w < 900 ? .56 : .62), h};
    V = look(cam[+small]);
    g.save();
    g.beginPath(); g.rect(0, 0, M.w, M.h); g.clip();
    map(g, small);
    g.restore();
    const pad = w < 900 ? 22 : 36;
    lock(g, small ? {x: 16, y: M.h, w: w - 32, h: h - M.h} : {x: M.w + pad, y: 0, w: w - M.w - 2 * pad, h}, small);
  }

  /** All of see on the map, moved a little where the coast in the data ends. */
  function look(see) {
    const k = Math.max(Math.min(M.w / (see[2] - see[0]), M.h / (see[3] - see[1])), M.w / (box[2] - box[0]), M.h / (box[3] - box[1]));
    const half = [M.w / 2 / k, M.h / 2 / k], at = [0, 1].map(i => clamp((see[i] + see[i + 2]) / 2, box[i] + half[i], box[i + 2] - half[i]));
    return view([at[0] - half[0], at[1] - half[1], at[0] + half[0], at[1] + half[1]], M.w, M.h);
  }
  function map(g, small) {
    coast(g, land, V, M.w, M.h);
    const X = V.X(m.x), Y = V.Y(m.y), both = [[m.a, p.a, m.d1], [m.b, p.b, m.d2]], taken = [[X - 14, Y - 44, X + 14, Y]];      // where the pin, the planes and words stand
    both.forEach(([q], i) => { const x = V.X(q.p[0]), y = V.Y(q.p[1]); taken.push([x - 16, y - 16, x + 16, y + 16, i]); });
    const say = (words, x, y, style) => {
      const long = text(g, words, x, y, {size: 12, halo: C.sea, ...style}), left = x - {left: 0, center: .5, right: 1}[style.align] * long;
      taken.push([left - 4, y - 14, left + long + 4, y + 8]);
    };
    for (const [, who] of both) line(g, who.track.map(q => [V.X(q[1]), V.Y(q[2])]), {color: C.know, width: 1.6, alpha: .55});

    const seen = p.run.filter(q => q.s >= p.lo - .01 && q.s <= p.hi + .01), at = q => [V.X(q.x), V.Y(q.y)];
    line(g, seen.map(at), {color: C.you, width: 2, alpha: .4});
    line(g, seen.map(q => q.open ? at(q) : [NaN, NaN]), {color: C.you, width: 7, alpha: .9});

    for (const [q] of both) {                                  // you are somewhere on this line …
      const n = [-q.u[1] * 90000, q.u[0] * 90000];
      line(g, [-1, 1].map(k => [V.X(q.p[0] + k * n[0]), V.Y(q.p[1] + k * n[1])]), {color: C.you, width: 1.3, dash: [3, 6], alpha: .75});
    }
    both.forEach(([q], i) => bars(g, V, q, HEARD[i].k, {width: (small ? 5 : 7) + 3 * m.fits[i], alpha: m.fits[i] ? 1 : .7}));       // … and on these parts, says the curve
    both.forEach(([q, , d], i) => {
      const x = V.X(q.p[0]), y = V.Y(q.p[1]), long = Math.hypot(X - x, Y - y);
      line(g, [[x, y], [X, Y]], {color: C.you, width: 2.5});
      if (long > 24) square(g, V, q, m.x, m.y, {color: C.you, size: small ? 9 : 12});
      if (long < 90) return;
      const other = both[1 - i][0].p, out = Math.sign((X - x) * (V.Y(other[1]) - y) - (Y - y) * (V.X(other[0]) - x)) || 1;
      const nx = out * (Y - y) / long, ny = -out * (X - x) / long, u = Math.min(.5, .3 * Math.min(M.w, M.h) / long);       // beside the line, on its outer side
      const align = nx > .3 ? 'left' : nx < -.3 ? 'right' : 'center', [before, after] = {left: [6, 62], right: [62, 6], center: [34, 34]}[align];
      const tx = clamp(x + (X - x) * u + nx * 12, before, M.w - after), ty = clamp(y + (Y - y) * u + ny * 12, 14, M.h - 14);
      say(far(d), tx, ty, {size: 13, color: C.you, bold: true, align, base: 'middle'});
    });
    if (tried && p === pairs.real) {
      dot(g, V.X(0), V.Y(0), 4, C.ink, C.bg);
      const x = V.X(0), y = V.Y(0), side = taken.some(q => touch(q, [x - 72, y + 4, x - 8, y + 34])) ? 1 : -1;
      ['the real', 'microphone'].forEach((w, i) => say(w, x + 8 * side, y + 16 + 14 * i, {align: side < 0 ? 'right' : 'left'}));
    }
    both.forEach(([q], i) => {                                 // the name stands between the path and the pink line, on the free side if it fits there
      const [e, n] = q.u, x = V.X(q.p[0]), y = V.Y(q.p[1]), [long, high] = small ? [44, 12] : [64, 30], free = X < x ? 1 : -1;
      const spots = [[1, 1], [1, -1], [-1, 1], [-1, -1]].map(([a, b]) => corner([e, -n], a, b, long, high, small ? 7 : 9)).sort((a, b) => (b[0] - a[0]) * free);
      const box = ([a, b]) => [x + a - long / 2, y + b - high / 2, x + a + long / 2, y + b + high / 2];
      const inside = ([a, b, c, d]) => a > 6 && b > 6 && c < M.w - 6 && d < M.h - 6, fits = c => inside(box(c)) && !taken.some(q => q[4] !== i && touch(q, box(c)));
      const mid = spots.find(fits) || spots.find(c => inside(box(c))) || spots[0], [a, b, c, d] = box(mid), [edge, align] = mid[0] > 0 ? [a, 'left'] : [c, 'right'];
      plane(g, x, y, Math.atan2(e, n), {size: small ? 28 : 36});
      say(p.names[i], edge, small ? d - 1 : b + 12, {size: small ? 12 : 14, bold: true, align});
      if (!small) say(clock(q.t), edge, d - 1, {align});
    });
    for (const [name, east, north] of PLACES[+small]) {
      const x = V.X(east), y = V.Y(north), half = 3.4 * name.length;
      if (x < half || x > M.w - half || y < 14 || y > M.h - 30 || taken.some(q => touch(q, [x - half, y - 11, x + half, y + 3]))) continue;
      text(g, name, x, y, {size: 12, color: C.soft, align: 'center'});
    }
    if (ring > 0 && ring < 1) { g.save(); g.globalAlpha = 1 - ring; g.strokeStyle = C.you; g.lineWidth = 3; g.beginPath(); g.arc(X, Y, 8 + ring * 70, 0, 7); g.stroke(); g.restore(); }
    pin(g, X, Y - drop, {hollow: !m.open, size: m.open ? 1.15 : .9});
    scale(g, V, 5000, p === pairs.real ? M.w - 16 - 5000 * V.k : 16, M.h - 16);       // where no path goes
  }

  /** Three pins on three scales. The gate in the middle is what the sound allows. */
  function lock(g, B, small) {
    const tight = small || B.w < 330 || B.h < 500, short = B.h < 250, cx = B.x + B.w / 2, gate = B.w * .16, reach = B.w / 2 - 8, H = short ? 8 : tight ? 11 : 15;
    const L = small ? {head: 28, key: 47, top: short ? 88 : 94, foot: 13} : tight ? {head: 36, key: 57, top: 130, foot: 18} : {head: 58, key: 86, top: 212, foot: 40};
    const gap = Math.min(small ? 90 : 122, (B.h - L.top - L.foot - (short ? 37 : 56)) / 2), Y = i => B.y + L.top + gap * i, size = tight ? 12 : 14;
    const count = ['Nothing fits here.', 'One of three fits.', 'Two of three fit.', 'All three fit.'][m.fits.filter(Boolean).length];
    text(g, m.open && p !== pairs.real ? 'All three fit, by luck.' : count, B.x, B.y + L.head, {size: tight ? 20 : 27, head: true});
    const blue = text(g, 'Blue: what the sound allows.', B.x, B.y + L.key, {size, color: C.hear});
    text(g, small ? 'Pink: this place.' : 'Pink: what this place gives.', small ? B.x + blue + 10 : B.x, B.y + L.key + (small ? 0 : size * 1.5), {size, color: C.you});

    if (m.open) {                                              // the three gates become one
      g.save(); g.fillStyle = C.hear; g.globalAlpha = .35; g.fillRect(cx - gate, Y(0), 2 * gate, Y(2) - Y(0)); g.restore();
    }
    const to = B.w < 250 ? 'To' : 'Distance to', low = i => p.names[i][0].toLowerCase() + p.names[i].slice(1);
    const rows = [
      [`${to} ${low(0)}`, far(m.d1), m.want[0].map(far)],
      [`${to} ${low(1)}`, far(m.d2), m.want[1].map(far)],
      [B.w < 250 ? 'Between them' : 'Time between them', minutes(m.gap), [-1, 1].map(k => minutes(GAP + k * SLACK))],
    ];
    rows.forEach(([name, value, ends], i) => {
      const y = Y(i);
      text(g, name, B.x, y - H - 9, {size: tight ? 13 : 15});
      text(g, value, B.x + B.w, y - H - 9, {size: tight ? 13 : 16, bold: true, color: C.you, align: 'right'});
      line(g, [[B.x, y], [B.x + B.w, y]], {color: C.ink, width: 2, alpha: .3});
      g.save();
      g.beginPath(); g.roundRect(cx - gate, y - H, 2 * gate, 2 * H, 4);
      g.fillStyle = m.fits[i] ? C.hear : C.bg; g.fill();
      g.strokeStyle = C.hear; g.lineWidth = 2; g.stroke();
      g.restore();
      dot(g, cx + clamp(m.off[i], -ENDS, ENDS) * reach / ENDS, y, tight ? 7 : 9, C.you, C.bg);
      if (gap > 80) [-1, 1].forEach((k, j) => text(g, ends[j], cx + k * (gate + 5), y + H + 16, {size: 12, color: C.hear, align: k < 0 ? 'right' : 'left'}));
    });
    const end = m.open ? `The microphone was ${far(Math.hypot(m.x, m.y))} away.` : !p.open && p.lo <= p.from && p.hi >= p.to ? 'It never opens.' : '';
    text(g, end, B.x, B.y + B.h - L.foot, {size: tight ? 15 : 19, head: true});
  }

  // ---- moving
  const running = {};
  function animate(what, ms, f, end = () => {}) {
    cancelAnimationFrame(running[what]);
    if (calm.matches) { f(1); end(); s.redraw(); return; }
    const t0 = performance.now(), step = t => {
      const u = clamp((t - t0) / ms, 0, 1);
      f(u);
      s.redraw();
      if (u < 1) running[what] = requestAnimationFrame(step); else end();
    };
    running[what] = requestAnimationFrame(step);
  }
  function set(at) {
    const was = m.open;
    m = lockAt(p.a.track, p.b.track, clamp(at, p.from, p.to));
    p.lo = Math.min(p.lo, m.s); p.hi = Math.max(p.hi, m.s);
    start.value = m.s;
    if (m.open && !was) { animate('drop', 520, u => { drop = 46 * (1 - ease(u)); ring = u; }); if (p === pairs.real && !tried) { tried = true; tell(); } }
    s.say(`Left, a map with two flights that slide along their paths together. Right, three pins. ${m.fits.filter(Boolean).length} of them stand in their gates: `
      + `distance to the first plane ${far(m.d1)}, to the second ${far(m.d2)}, time between them ${minutes(m.gap)}.`);
    shared.now = {...m, names: p.names};
    for (const f of shared.tell) f(shared.now);
    s.redraw();
  }
  function sweep() {
    p.lo = p.hi = p.from;
    animate('slide', 5200, u => set(mix(p.from, p.to, u)), () => {
      if (p.open) animate('slide', 900, u => set(mix(p.to, (p.open[0] + p.open[1]) / 2, ease(u))));
    });
  }

  // ---- controls
  const by = at => { cancelAnimationFrame(running.slide); set(at); };          // moved by hand: stop what is running
  const start = slider({label: 'Recording started at', min: p.from, max: p.to, step: STEP, value: p.at, write: clock, kind: 'you', change: by});
  const which = choice({label: 'Which two flights', value: 'real', options: [['real', 'Planes 1 and 2'], ['never', 'Two jets'], ['luck', 'Two other jets']], change: pick});
  const cap = h('figcaption', {'aria-live': 'polite'});
  root.append(row(start, button('Try every moment', sweep, {main: true})), row(which), cap);

  function tell() {
    cap.textContent = p === pairs.real
      ? tried ? `All three fit if the recording started between ${clock(p.open[0])} and ${clock(p.open[1])}. The thick pink line holds the places that go with it.`
        : 'Dashed pink: at a right angle to each path, where you would have to be. Blue on the map: as far away as that plane’s curve asks for. The flights and the coast are real.'
      : `Two ${p.open ? 'other ' : ''}jets that passed in the same hour, at speeds that would suit the two curves. `
        + 'Jets make no clear note, which would rule them out as well. Here only their paths count.';
  }
  function pick(v) {
    cancelAnimationFrame(running.slide);
    p = pairs[v];
    tell();
    start.input.min = p.from; start.input.max = p.to;
    const was = cam;
    animate('cam', 900, u => { cam = was.map((see, i) => see.map((x, j) => mix(x, p.see[i][j], ease(u)))); });
    set(p.at);
  }
  [0, 1].forEach(i => s.handle({
    at: () => { const q = i ? m.b : m.a; return V ? [V.X(q.p[0]), V.Y(q.p[1])] : [0, 0]; },
    label: i ? 'Second plane on its path' : 'First plane on its path', hint: !i,
    value: () => `Start ${clock(m.s)}, ${m.fits.filter(Boolean).length} of three fit`,
    move: (x, y) => {                                          // to the nearest point of its path, not too far from where it is
      let best = [Infinity, m.s];
      for (let k = -60; k <= 60; k++) {
        const q = p.run[clamp(Math.round((m.s - p.from) / STEP) + k, 0, p.run.length - 1)], e = i ? q.b.p : q.a.p, d = Math.hypot(V.X(e[0]) - x, V.Y(e[1]) - y);
        if (d < best[0]) best = [d, q.s];
      }
      by(best[1]);
    },
    nudge: (dx, dy, big) => by(m.s + (dx || -dy) * (big ? 5 : STEP)),
  }));
  set(p.at);
  tell();
}
