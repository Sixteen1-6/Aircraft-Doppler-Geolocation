// One search over a whole country and a whole day: what is left after each step, and the 4,299 places at its end.
import {stage, calm, C, text, line, dot, pin, tip} from '../lib/stage.js';
import {row, button, choice, readout, says, tells, h} from '../lib/ui.js';
import {clamp, ease, mix} from '../lib/physics.js';
import {json, flights} from '../lib/data.js';
import {newYork} from './day.js';
import {joined} from '../lib/maps.js';

const W = 975, H = 610, UNIT = 4900.8, STEP = 240, GAP = 918.6, NEAR = 19000 / UNIT;      // UNIT: metres in one unit of the map
const RIM = 34;                                               // some flights reach this far beyond the map's edges
const FROM = -1, TO = 24, BINS = 100;                         // the start times that are possible, hours UTC
const SPEEDS = [[106, 173], [79, 130]];                       // m/s: the planes that can have drawn curve 1 and curve 2
const HOLD = 3.4, RAIN = 3;                                   // seconds a step stays, and the time in which the places appear
const START = 73050 / 3600, HALF = {hour: .5, five: 5 / 60};            // when our recording truly started; how well it is known, hours
const TOWNS = [['Del Rio, Texas', 403.5, 516, -1], ['Pensacola, Florida', 672.5, 479.2, 1], ['Enid, Oklahoma', 463.3, 358.7, 0]];
const AROUND = 100000 / UNIT;                                 // the dashed rings: 100 km
const thousands = n => n.toLocaleString('en-US'), million = (n, digits = 1) => `${(n / 1e6).toFixed(digits)} million`;

export default async function mount(root) {
  const [us, all, {spots, truth, counts}] = await Promise.all([json('us.json'), flights(), json('spots.json')]);
  const steps = [                                             // how many are left, of what, and the same in a sentence
    [thousands(counts.aircraft), 'aircraft that day', `${thousands(counts.aircraft)} aircraft flew over or near the country that day. The map draws one flight in six.`],
    [million(counts.moments, 0), 'positions to try', `${million(counts.moments, 0)} positions to try, one every 4 seconds for each plane that may have a propeller.`],
    [million(counts.plane1_moments), 'right speed for the first plane', `${million(counts.plane1_moments)} have the right speed for the first plane.`],
    [million(counts.plane2_moments), 'right speed for the second plane', `${million(counts.plane2_moments)} have the right speed for the second plane, which was slower.`],
    [million(counts.nearby_checked), 'pairs, near and 15\u00a0min 19\u00a0s apart',
      `${million(counts.nearby_checked)} pairs are near each other and 15 min 19 s apart. The map draws one pair in 36.`],
    [thousands(counts.spots), 'places where both curves fit', 'Both curves fit at every one of these places. One of them is right, and nothing marks it out yet.'],
  ];
  const shape = joined(us.outline), noted = all.filter(f => f.kind === 1 || f.kind === 3);
  const places = spots.map(([x, y, kept, score, start], i) => ({x, y, kept, score, start, i})).sort((a, b) => a.start - b.start);
  const right = places.find(p => p.i === truth), scored = places.filter(p => p.score !== null).sort((a, b) => b.score - a.score);
  scored.forEach((p, i) => { p.rank = i + 1; });
  const towns = TOWNS.map(([name, x, y, side]) => ({name, x, y, side, n: places.filter(p => Math.hypot(p.x - x, p.y - y) < AROUND).length}));
  const bar = Array.from({length: 6}, () => new Float32Array(BINS)), slot = hour => clamp(Math.floor((hour - FROM) / (TO - FROM) * BINS), 0, BINS - 1);
  for (const p of places) bar[5][slot(p.start)]++;

  let step = 0, age = 99, begun = false, running = false, L = null, over = null, shown = false, known = 'date', middle = START;

  const buttons = steps.map(([n, words], i) => h('button', {type: 'button', onclick: () => go(i)}, h('b', {}, n), h('span', {}, words)));
  const list = h('ol', {class: 'steps'}, buttons.map(b => h('li', {}, b)));
  const box = h('div');
  root.append(h('div', {class: 'funnel'}, list, box));
  const s = stage(box, {ratio: 1.36, narrow: 1, draw, label: 'Map of the US with what is left after each step of the search.'});
  /** Shows step i; still: at once, without its small animation. */
  function enter(i, still = false) {
    step = i; age = still ? 99 : 0; begun = true; over = null;
    if (i < 5) known = when.value = 'date';
    tell();
    s.play();
  }
  const go = i => { running = false; enter(i); }, run = () => {
    const pressed = document.activeElement === first;
    running = true; enter(0);
    if (pressed) again.focus({preventScroll: true});          // the first button is gone now, and this one does the same
  };
  const first = button('Run the search', run);
  first.classList.add('run', 'listen');
  box.append(first);

  // ---- the maps of the steps, painted once for each size, a little at a time
  function layout(w, hh) {
    const small = w < 560, high = small ? 46 : clamp(hh * .105, 40, 58), strip = {x: small ? 16 : 24, y: hh - high - (small ? 32 : 36), w: w - (small ? 32 : 52), h: high};
    const room = strip.y - (small ? 24 : 14), k = Math.min(w / W, room / H) * .95, m = {k, x: (w - W * k) / 2, y: (room - H * k) * .6};
    const px = Math.min(2, devicePixelRatio || 1), sheet = () => {
      const cv = document.createElement('canvas'), g = cv.getContext('2d');
      cv.width = Math.round((W + 2 * RIM) * k * px); cv.height = Math.round((H + 2 * RIM) * k * px);
      g.scale(cv.width / (W + 2 * RIM), cv.height / (H + 2 * RIM));
      g.translate(RIM, RIM);
      g.lineJoin = 'round'; g.strokeStyle = g.fillStyle = C.know; g.lineWidth = .7 / k;
      return g;
    };
    const maps = [], now = {w, h: hh, small, strip, m, maps: []}, jobs = [() => {
      const g = sheet(), outline = new Path2D(shape);
      g.fillStyle = '#123463'; g.fill(outline);
      g.globalAlpha = .16; g.stroke(new Path2D(us.states));
      g.globalAlpha = .5; g.lineWidth = 1.1 / k; g.stroke(outline);
      now.land = g.canvas;
    }];
    for (let i = 0; i < 5; i++) { bar[i].fill(0); jobs.push(() => { maps[i] = sheet(); now.maps[i] = maps[i].canvas; }); }
    const mote = (i, x, y, size, alpha) => { const a = size / k; maps[i].globalAlpha = alpha; maps[i].fillRect(x - a / 2, y - a / 2, a, a); };
    const tally = (i, t) => { for (let q = 0; q < 4; q++) bar[i][slot((t + q * 60) / 3600)] += .25; };          // a position stands for the 4 minutes after it
    for (let a = 0; a < all.length; a += 25) jobs.push(() => {
      for (const f of all.slice(a, a + 25)) {
        maps[0].globalAlpha = f.kind ? .1 : .045;
        maps[0].beginPath();
        for (let j = 0; j < f.n; j++) { maps[0].lineTo(f.path[2 * j], f.path[2 * j + 1]); tally(0, (f.first + j) * STEP); }
        maps[0].stroke();
      }
    });
    for (let a = 0; a < noted.length; a += 25) jobs.push(() => {
      for (const f of noted.slice(a, a + 25)) for (let j = 0; j < f.n; j++) {
        const x = f.path[2 * j], y = f.path[2 * j + 1], v = speed(f, j), t = (f.first + j) * STEP;
        mote(1, x, y, small ? .8 : 1.1, .45); tally(1, t);
        SPEEDS.forEach(([slow, fast], i) => { if (v >= slow && v <= fast) { mote(2 + i, x, y, small ? 1.1 : 1.6, .7); tally(2 + i, t); } });
      }
    });
    jobs.push(...pairs((x, y, t) => { mote(4, x, y, small ? 1.8 : 2.8, .9); bar[4][slot(t / 3600)]++; }));
    const some = () => {
      if (L !== now) return;
      for (const t0 = performance.now(); jobs.length && performance.now() - t0 < 6;) jobs.shift()();
      if (jobs.length) requestAnimationFrame(some);
      s.redraw();
    };
    requestAnimationFrame(some);
    return now;
  }
  /** The mean speed around position j of a drawn flight, m/s. */
  function speed(f, j) {
    const a = Math.max(0, j - 1), b = Math.min(f.n - 1, j + 1);
    return Math.hypot(f.path[2 * b] - f.path[2 * a], f.path[2 * b + 1] - f.path[2 * a + 1]) * UNIT / ((b - a) * STEP);
  }
  /** Among the drawn flights: a moment fit for curve 1, and 15 min 19 s later one fit for curve 2 close by. In small jobs. */
  function pairs(found) {
    const fine = 16, seconds = new Map(), jobs = [];          // looks every 15 s, between the drawn positions too
    const place = (f, t) => {
      const j = clamp(Math.floor(t / STEP - f.first), 0, f.n - 2), u = t / STEP - f.first - j;
      return [0, 1].map(i => mix(f.path[2 * j + i], f.path[2 * j + 2 + i], u));
    };
    const fits = (f, j, i) => { const v = speed(f, j); return v >= SPEEDS[i][0] && v <= SPEEDS[i][1]; };
    const some = f => { for (let a = 0; a < noted.length; a += 25) jobs.push(() => noted.slice(a, a + 25).forEach(f)); };
    some(f => {
      for (let j = 0; j < f.n - 1; j++) if (fits(f, j, 1)) { if (!seconds.has(f.first + j)) seconds.set(f.first + j, []); seconds.get(f.first + j).push(f); }
    });
    some(f => {
      for (let j = 0; j < f.n - 1; j++) if (fits(f, j, 0)) for (let q = 0; q < fine; q++) {
        const t = (f.first + j + q / fine) * STEP, [x, y] = place(f, t);
        for (const o of seconds.get(Math.floor((t + GAP) / STEP)) || []) {
          if (o === f) continue;
          const [u, v] = place(o, t + GAP);
          if (Math.hypot(u - x, v - y) < NEAR) found((x + u) / 2, (y + v) / 2, t);
        }
      }
    });
    return jobs;
  }

  // ---- one picture
  const inside = p => known === 'date' || Math.abs(p.start - middle) <= HALF[known];
  const X = hour => L.strip.x + (hour - FROM) / (TO - FROM) * L.strip.w;
  function draw(g, w, hh, t, dt) {
    if (L?.w !== w || L.h !== hh) L = layout(w, hh);
    age += dt;
    if (running && step < 5 && age > HOLD) enter(step + 1);
    if (s.playing && step === 5 && age > RAIN + 1.2) { running = false; s.pause(); }
    if (s.playing && !running && step < 5 && age > 1) s.pause();
    const {m} = L, now = calm.matches ? 99 : age, swap = ease(clamp(now / .8, 0, 1)), sweep = step === 5 ? mix(FROM, TO, clamp(now / RAIN, 0, 1)) : FROM;
    const sheet = (map, alpha) => {
      if (!map) return;
      g.globalAlpha = alpha;
      g.drawImage(map, m.x - RIM * m.k, m.y - RIM * m.k, (W + 2 * RIM) * m.k, (H + 2 * RIM) * m.k);
      g.globalAlpha = 1;
    };
    sheet(L.land, 1);
    if (step > 0 && swap < 1) sheet(L.maps[step - 1], 1 - swap);
    if (step < 5) sheet(L.maps[step], step ? swap : 1); else rain(g, sweep);
    times(g, sweep, swap);
  }
  const at = p => [L.m.x + p.x * L.m.k, L.m.y + p.y * L.m.k];

  function rain(g, sweep) {
    const {small, w, m} = L, r = small ? 1.4 : 2.1, done = sweep >= TO, narrow = known !== 'date';
    g.fillStyle = C.you;
    for (const p of places) {
      if (p.start > sweep) break;
      const [x, y] = at(p), fresh = done ? 0 : Math.max(0, 1 - (sweep - p.start) / 1.2), on = inside(p), a = narrow && on ? r + 1.4 : r + 3 * fresh;
      g.globalAlpha = on ? .8 : .1;
      g.beginPath(); g.arc(x, y, a, 0, 7); g.fill();
    }
    g.globalAlpha = 1;
    if (done && !narrow && !shown) for (const {name, x, y, n, side} of towns) {
      const a = m.x + x * m.k, b = m.y + y * m.k, ring = AROUND * m.k + 3, size = small ? 12 : 14;
      g.setLineDash([3, 4]); dot(g, a, b, ring, null, C.ink); g.setLineDash([]);
      const [tx, ty, align] = side < 0 ? [a - ring - 8, b + 4, 'right'] : [a, side ? b + ring + 18 : b - ring - 24, 'center'];
      text(g, small ? name.split(',')[0] : name, tx, ty, {size, bold: true, align, halo: C.bg});
      text(g, `${n} places`, tx, ty + size + 3, {size: Math.min(size, 13), align, color: C.soft, halo: C.bg});
    }
    if (shown) {
      const [x, y] = at(right);
      pin(g, x, y, {size: small ? .8 : 1.1, edge: inside(right) ? '#fff' : C.bg, hollow: !inside(right)});           // hollow: it can't be found with this time
      text(g, 'the right place', x - (small ? 12 : 20), y - (small ? 20 : 26), {bold: true, align: 'right', size: small ? 12 : 14, halo: C.bg});
    }
    if (!over || !done) return;
    const [x, y] = at(over);
    dot(g, x, y, r + 5, null, C.ink);
    const sound = !over.kept ? 'Ruled out: a plane that nobody heard' : !over.rank ? 'Not compared with the sound'
      : over.rank === 1 ? 'The sound fits best here' : `The sound fits better at ${thousands(over.rank - 1)} other place${over.rank > 2 ? 's' : ''}`;
    tip(g, `Made here, it would have started at ${newYork(over.start * 3600)}\n${sound}`, x, y, {w});
  }

  function times(g, sweep, swap) {                            // the time of day of everything on the map
    const {strip: a, small} = L, foot = a.y + a.h, b = a.w / BINS, last = step === 5, narrow = last && known !== 'date';
    const title = {size: small ? 12 : 13, color: C.soft}, above = a.y - (small ? 8 : 12);
    text(g, last ? `When ${small ? 'it' : 'the recording'} would have started` : 'Time of the day', a.x, above, title);
    text(g, 'New York time', a.x + a.w, above, {...title, align: 'right'});
    const bars = (i, color, alpha) => {
      const most = Math.max(1, ...bar[i]);
      g.fillStyle = color;
      bar[i].forEach((n, j) => {
        const hour = FROM + (j + .5) / BINS * (TO - FROM);
        if (!n || (i === 5 && hour > sweep)) return;
        g.globalAlpha = alpha * (narrow && Math.abs(hour - middle) > HALF[known] + .13 ? .25 : 1);
        g.fillRect(a.x + j * b, foot - n / most * a.h, Math.max(1, b - 1), n / most * a.h);
      });
      g.globalAlpha = 1;
    };
    if (step > 0 && swap < 1) bars(step - 1, C.know, .5 * (1 - swap));
    bars(step, last ? C.you : C.know, last ? .9 : .5 * (step ? swap : 1));
    line(g, [[a.x, foot], [a.x + a.w, foot]], {color: C.line, width: 1});
    for (const u of small ? [4, 10, 16, 22] : [0, 4, 8, 12, 16, 20, 24]) {
      const words = u === 4 ? 'midnight' : u === 16 ? 'noon' : newYork(u * 3600).replace(':00', '');
      text(g, words, X(u), foot + 11, {size: 12, color: C.soft, base: 'top', align: u < 24 ? 'center' : 'right'});
    }
    if (!narrow) return;
    const x0 = X(middle - HALF[known]), x1 = X(middle + HALF[known]);
    g.fillStyle = '#ffffff24'; g.fillRect(x0, a.y - 4, x1 - x0, a.h + 4);
    line(g, [[X(middle), a.y - 4], [X(middle), foot]], {width: 1.5});
    dot(g, X(middle), foot, 8, C.know, C.bg);
  }

  // ---- what the reader can do
  const closest = (x, y) => {
    let best = null, d = 14;
    if (L && step === 5) for (const p of places) if (inside(p)) { const [a, b] = at(p), e = Math.hypot(a - x, b - y); if (e < d) { d = e; best = p; } }
    return best;
  };
  const point = (x, y) => { over = x === null || y > L.strip.y - 20 ? null : closest(x, y); };
  s.hover(point); s.tap(point);                               // a tap leaves the words standing when the finger is lifted
  const slide = x => { middle = clamp(FROM + (x - L.strip.x) / L.strip.w * (TO - FROM), FROM, TO); tell(); };
  const knob = s.handle({at: () => (L && step === 5 && known !== 'date' ? [X(middle), L.strip.y + L.strip.h] : [-90, -90]),
    label: 'When the recording started', value: () => newYork(middle * 3600), move: slide,
    nudge: (dx, dy, big) => { middle = clamp(middle + (dx - dy) * (big ? 1 : 1 / 12), FROM, TO); tell(); }});
  let sliding = false;
  s.scrub((x, y, phase) => {                                  // pressing the times asks: what if it started then?
    if (phase === 'start') { sliding = step === 5 && y > L.strip.y - 6; if (sliding && known === 'date') { known = when.value = 'hour'; tell(); } }
    if (sliding) slide(x);
  });
  s.canvas.style.cursor = '';
  const say = says(), fits = readout('Places that fit', 'you');
  fits.setAttribute('aria-live', 'polite');
  const when = choice({label: 'What you know about the start of the recording', value: 'date',
    options: [['date', 'Only the date'], ['hour', 'The time, to half an hour'], ['five', 'The time, to 5 minutes']],
    change: v => { known = v; middle = START; over = null; end(); }});
  const reveal = button('Show the right place', () => { shown = !shown; reveal.textContent = `${shown ? 'Hide' : 'Show'} the right place`; end(); });
  const again = button('Run it again', run);
  function end() { if (step < 5) { running = false; enter(5, true); } else tell(); }            // these ask about the last map
  function tell() {
    const last = step === 5, half = HALF[known];
    buttons.forEach((b, i) => {
      b.toggleAttribute('data-done', i <= step);
      if (i === step) b.setAttribute('aria-current', 'step'); else b.removeAttribute('aria-current');
    });
    first.hidden = begun; again.hidden = !begun;
    knob.el.style.display = last && known !== 'date' ? '' : 'none';
    fits.hidden = !last;
    fits.set(thousands(places.filter(inside).length), known === 'date' ? 'at any time of the day'
      : `with a start from ${newYork((middle - half) * 3600)} to ${newYork((middle + half) * 3600)}`);
    say.set(!begun ? 'This is one day of flights. Run the search, and see what is left after each step.'
      : known !== 'date' ? 'Only the places with a start inside the bright window are left. Drag the white point along the day, and others fit.'
        : last && shown ? 'The right place is on Long Island, near New York. The two curves alone can’t tell it from the others.' : steps[step][2]);
    s.say(`Map of the US. ${steps[step][2]}`);
    s.redraw();
  }
  tell();
  root.append(tells(say, fits), row(when, reveal, again),
    h('figcaption', {}, 'The numbers are from one run of the program with our recording. The map shows one flight in six, so only one pair in 36, but all 4,299 places. '
      + 'Point at or tap a place to see when the recording would have started there and how its sound compares with the others.'));
}
