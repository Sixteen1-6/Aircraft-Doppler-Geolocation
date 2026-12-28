// The bill of one hour at one place. The recording at the bottom is the same everywhere. Above it are the planes that passed this place:
// one whose curve lies on a heard line is tied to it and earns points, and one that should have been heard and left no line has a price.
import {stage, watch, C, text, line, dot, plane, colour, calm} from '../lib/stage.js';
import {row, choice, toggle, readout, says, tells, h} from '../lib/ui.js';
import {clamp, clock, ease, mix, km} from '../lib/physics.js';
import {json, hour} from '../lib/data.js';
import {america} from '../lib/maps.js';

// Where one can stand: the place's rank among those that are left, its button, its name on the bill, how many hours its clocks are behind
// UTC, and what there is to say about it, first of its lines and then of its silent planes. v: what visit() worked out for the place.
const STOPS = [
  {rank: 1, name: 'The microphone', where: 'Oyster Bay', utc: 4, tell: v => [`Four planes earn ${points(v.earned)}. Plane 4 passed a little too far away to be tried.`,
    `Only one more came near, a King Air low over the horizon, and a plane like that is hardly ever heard. Its silence costs ${points(-v.rest)}.`]},
  {rank: 78, name: 'At sea', where: 'Off Rhode Island', utc: 4, tell: v => [`Four planes earn ${points(v.earned)}, and only the microphone earns more.`,
    `But three others came close enough to be heard, and nobody heard them: ${points(-v.losses)} less. With ${points(-v.rest)} for ${v.minor.length} more that one seldom hears, this place falls to ${nth(v.rank)}.`]},
  {rank: 2, name: 'Virginia', where: 'In Virginia', utc: 4, tell: v => ['Only two planes explain a line here, but both of them fit well.',
    `Nobody else came near, so there is nobody to miss. With ${points(v.points)} this is the best of all the wrong places.`]},
  {rank: 840, name: 'West Virginia', where: 'In West Virginia', utc: 4, same: true, pass: 'round', tell: v => ['This is one and the same plane, coming down round after round. '
    + 'Three of its rounds fall on lines, one of them badly.', `The two rounds in between should have been heard as well: ${points(-v.losses)} less.`]},
  {rank: 767, name: 'New York', where: 'Near New York', utc: 4, tell: v => ['Two planes explain two lines, and both fit well.',
    `But the sky is full here. Most of the others stay low over the horizon, where one seldom hears them. A second Caravan came as close as the first and left no line: ${points(-v.losses)} less.`]},
  {rank: 949, name: 'Del Rio', where: 'Near Del Rio', utc: 5, pass: 'pass', tell: v => ['Military pilots learn to fly here, all in the same trainer. '
    + 'One of them explains two lines, and another one a third, but badly.', `One more came by twice, close enough to be heard, and nobody heard it: ${points(-v.losses)} less.`]},
];
const HOUR = 3600, STEP = 12, SURE = .5;                                 // a plane heard more often than this should have been heard
const PAPER = {bg: '#ffffff', ink: '#10264a', soft: '#4a5d7d', line: '#b9c9de', hear: '#0f5fc9', you: '#c2126b'};
const NOTES = [75, 105, 150, 215, 310, 450];                  // Hz: where the empty curve of a silent plane may be drawn
const FLY = .5, DROP = .4, PAUSE = .9, SEEK = 1.3;            // s: a plane arrives, its string falls, the wait before the silent ones, their curve looks for a line

const part = (t, from, long) => clamp((t - from) / long, 0, 1);
const signed = v => Math.abs(v) < .05 ? '0.0' : `${v < 0 ? '−' : '+'}${Math.abs(v).toFixed(1)}`;
const points = v => `${v.toFixed(1)} ${v.toFixed(1) === '1.0' ? 'point' : 'points'}`;
const many = (n, one) => `${n} ${one}${n === 1 ? '' : /s$/.test(one) ? 'es' : 's'}`;
const nth = n => `${n}${n % 100 > 10 && n % 100 < 14 ? 'th' : ['th', 'st', 'nd', 'rd'][n % 10] || 'th'}`;

export default async function mount(root) {
  const [{accounts, places}, {lines}, us, sky] = await Promise.all([json('places.json'), json('lines.json'), json('us.json'), hour()]);
  const sound = colour(sky.px, sky.w, sky.h);
  // every line as it is heard: one path for each of its harmonics, the strongest first
  const heard = lines.map(l => [...l.tones].sort((a, b) => b[1] - a[1]).map(([hz]) =>
    l.level.flatMap((r, i) => l.strength[i] > 0 ? [[l.middle - 100 + i, hz * Math.exp((r - 90) * .005), l.strength[i]]] : [])));
  const stops = STOPS.map(visit);
  let spot = stops[1], old = null, one = null, knob = 1650, age = calm.matches ? 99 : 0, count = 1, counted = true, told = false, L = null;

  /** Everything the picture needs to know about one place. */
  function visit(stop) {
    const a = accounts.find(p => p.rank === stop.rank), planes = [
      ...a.earns.map(([l, type, near, height, speed, at, share, points, , curve]) => ({line: l - 1, type, near, height, speed, at, share, points, curve})),
      ...a.silent.map(([type, near, height, speed, at, chance, points, , curve]) => ({type, near, height, speed, at, chance, points, curve})),
    ];
    for (const p of planes) p.kind = 'line' in p ? 'heard' : p.chance < SURE ? 'minor' : 'silent';
    planes.sort((p, q) => p.at - q.at);
    for (const p of planes) if (p.kind !== 'minor') {
      p.path = p.curve.flatMap((y, i) => y === null ? [] : [[p.at + (i - 6) * STEP, y / 100]]);
      p.note = p.kind === 'heard' ? tuned(p) : free(p, planes);
    }
    const of = kind => planes.filter(p => p.kind === kind), sum = list => list.reduce((s, p) => s + p.points, 0);
    const [ties, silent, minor] = ['heard', 'silent', 'minor'].map(of), step = Math.min(.3, 1.8 / ties.length);
    ties.forEach((p, i) => { p.from = .2 + step * i; });
    const then = ties.at(-1).from + FLY + DROP + PAUSE;
    silent.forEach((p, i) => { p.from = then + .45 * i; });
    minor.forEach((p, i) => { p.from = then + .9 * i / minor.length; });
    const earned = a.points - a.cost;
    return {...stop, ...a, planes, ties, silent, minor, earned, gains: sum(ties), losses: sum(silent), rest: sum(minor), then, end: then + 1.4 + FLY + SEEK,
      first: 1 + places.filter(p => p[2] - p[5] > earned + .02).length};
  }
  /** How far, in ln, the plane is heard above its own note at second t. NaN where its curve ends. */
  function level(p, t) {
    const u = (t - p.at) / STEP + 6, k = Math.floor(u);
    return u < 0 || u > 12 ? NaN : mix(p.curve[k] ?? NaN, p.curve[Math.min(12, k + 1)] ?? NaN, u - k) / 100;
  }
  function tuned(p) {                                         // the note that puts the most of its line on its curve
    const off = heard[p.line][0].map(([t, f, strength]) => [Math.log(f) - level(p, t), strength]).filter(([y]) => y === y);
    const held = y => off.reduce((sum, [z, strength]) => sum + (Math.abs(z - y) < .02 ? strength : 0), 0);
    return Math.exp(off.map(([y]) => [y, held(y)]).reduce((a, b) => b[1] > a[1] ? b : a)[0]);
  }
  function free(p, planes) {                                  // a note at which its curve is far from every line: nobody knows its own
    const taken = [...heard.flat(2), ...planes.filter(q => q !== p && q.note).flatMap(q => q.path.map(([t, y]) => [t, q.note * Math.exp(y)]))];
    const room = f0 => Math.min(1, ...taken.filter(([t]) => Math.abs(t - p.at) < 150).map(([t, f]) =>
      Math.min(...p.path.map(([a, y]) => Math.hypot((t - a) / 150, Math.log(f / f0) - y)))));
    return NOTES.reduce((a, b) => room(b) > room(a) + .02 ? b : a);
  }

  const box = h('div'), veil = document.createElement('canvas');
  root.append(box);
  const s = stage(box, {ratio: 2.08, narrow: .77, draw, label: ''});

  function layout(w, hh) {
    const small = w < 660, tight = !small && w < 900;
    // the bill: hanging down at the right, or on a phone under the hour and without its single planes
    const B = small ? {x: 12, w: w - 24, y: hh - 180, size: 13, row: 22, brief: true, head: 54, foot: 44, pad: 14, title: 17}
      : {x: w - (tight ? 272 : 326), w: tight ? 254 : 296, y: 0, size: tight ? 12.5 : 13.5, row: Math.min(27, (hh - 158) / 12), head: 74, foot: 62, pad: 20,
        title: tight ? 17 : 19};
    if (B.row < 18) Object.assign(B, {brief: true, row: 26});
    const x = small ? 12 : tight ? 18 : 28, wide = small ? w - 24 : B.x - x - (tight ? 20 : 36), foot = small ? B.y - 46 : hh - 60;
    const tall = small ? 84 : clamp(hh * .37, 120, 220), top = foot - tall;
    const X = t => x + t / HOUR * wide, Y = f => top + sky.Y(f) / sky.h * tall;
    const paths = heard.map(tones => tones.map(pts => { const p = new Path2D(); pts.forEach(([t, f], i) => p[i ? 'lineTo' : 'moveTo'](X(t), Y(f))); return p; }));
    // three rows of planes: those that were heard, those that should have been, and above them those one seldom hears
    const rows = small ? {heard: top - 27, silent: top - 73, minor: 32} : {heard: top - clamp((top - 60) * .24, 40, 62), silent: 60 + (top - 60) * .42, minor: 52};
    for (const v of stops) hang(v, X, rows, small ? [19, 37, 42, x + 16, x + wide - 16] : [27, 47, 52, x + 20, x + wide - 20]);
    return {w, h: hh, small, bill: B, x, wide, foot, tall, top, X, Y, rows, paths, map: america(us, tight ? 72 : small ? 80 : 94, tight ? 45 : small ? 50 : 59, {pad: 1})};
  }
  /** Where the planes hang. Each is moved aside a little if need be, so that no string runs through another plane. */
  function hang(v, X, rows, [other, same, rise, lo, hi]) {
    const list = v.planes.filter(p => p.kind !== 'minor');
    if (v.same) same *= 1.35;                                // room for its loops between the prices
    for (const p of v.planes) { p.x = clamp(X(p.at), lo, hi); p.y = rows[v.same ? 'heard' : p.kind]; }
    v.silent.forEach((q, i) => { const p = v.silent[i - 1]; if (p && !v.same && p.y === q.y && q.x - p.x < same * .3) q.y -= rise; });
    for (let n = 0; n < 80; n++) list.forEach((q, i) => {
      const p = list[i - 1], lack = p ? (p.y === q.y ? same : other) - (q.x - p.x) : 0;
      if (lack > 0) { p.x = Math.max(lo, p.x - lack / 2); q.x = Math.min(hi, q.x + lack / 2); }
    });
  }

  // ---- drawing
  const seen = p => p.kind === 'heard' ? 1 : count, come = (p, after) => part(age, p.from + after, DROP), on = p => come(p, FLY) * seen(p);
  /** The note at which a plane's outline is drawn. A silent plane's goes up and down once and finds no line. */
  function sought(p) {
    const left = p.kind === 'heard' ? 0 : 1 - part(age, p.from + FLY, SEEK);
    return p.note * Math.exp(1.1 * left * Math.sin(9 * left));
  }
  function draw(g, w, hh, t, dt) {
    if (L?.w !== w || L.h !== hh) L = layout(w, hh);
    age += dt;
    count = calm.matches ? +counted : clamp(count + (counted ? 3 : -3) * dt, 0, 1);
    recording(g);
    outlines(g);
    if (spot.same) circling(g);
    if (old && age < .7) for (const p of old.planes) craft(g, p, p.x + (w + 60) * ease(part(age, 0, .7)), p.y, 1);
    for (const p of [...spot.planes].sort((a, b) => (a === one) - (b === one))) hung(g, p);
    names(g);
    grip(g);
    bill(g);
    if (!told && age > spot.then) words();
    if (age > spot.end && count === +counted) s.pause();
  }

  function recording(g) {
    const {x, wide, top, tall, foot, paths, small, X} = L, k = g.getTransform().a;
    if (!L.still) L.still = strip(k, v => {                   // it stays the same, so it is drawn once
      v.fillStyle = C.deep; v.fillRect(x, top, wide, tall);
      v.globalAlpha = .5; v.imageSmoothingQuality = 'high';
      v.drawImage(sound, x, top, wide, tall);
      paths.forEach(tones => tones.forEach((path, n) => trace(v, path, n ? .3 : .55, small ? 1.2 : 1.6)));
    });
    g.drawImage(L.still, x, top, wide, tall);
    g.save();
    g.beginPath(); g.rect(x, top, wide, tall); g.clip();
    for (const p of spot.ties) paths[p.line].forEach((path, n) => trace(g, path, (n ? .55 : 1) * on(p), (small ? 1.2 : 1.6) + (n ? 0 : 1)));
    g.restore();
    line(g, [[x, foot], [x + wide, foot]], {color: C.line, width: 1});
    for (let m = 0; m <= 60; m += wide < 420 ? 20 : 10) {
      text(g, m < 60 ? m : '60 min', X(60 * m), foot + 11, {size: 12, color: C.soft, base: 'top', align: !m ? 'left' : m < 60 ? 'center' : 'right'});
    }
  }
  function trace(g, path, alpha, width) { g.globalAlpha = alpha; g.lineWidth = width; g.lineJoin = g.lineCap = 'round'; g.strokeStyle = C.hear; g.stroke(path); }
  /** A canvas as large as the recording, with k pixels to one, painted by f in the picture's own units. */
  function strip(k, f, cv = document.createElement('canvas')) {
    const {x, top, wide, tall} = L, w = Math.round(wide * k), hh = Math.round(tall * k), v = cv.getContext('2d');
    if (cv.width !== w || cv.height !== hh) { cv.width = w; cv.height = hh; }
    v.setTransform(k, 0, 0, k, -x * k, -top * k);
    v.globalCompositeOperation = 'source-over';
    v.clearRect(x, top, wide + 1, tall + 1);
    f(v);
    return cv;
  }
  function names(g) {
    const {x, wide, foot, small} = L, size = small ? 12 : 13.5;
    text(g, 'The planes that passed here', small ? x + wide : x, small ? 15 : 26, {size, color: C.soft, align: small ? 'right' : 'left'});
    text(g, 'The recording, the same hour everywhere', x, foot + (small ? 38 : 46), {size, color: C.soft});
  }

  function grip(g) {                                          // what one drags along the hour
    const {X, top, foot} = L, x = X(knob);
    line(g, [[x, top], [x, foot]], {width: 1, alpha: one ? .55 : 0});
    dot(g, x, foot, 8, C.ink, C.bg);
  }

  /** One plane and its string, as far as they have come. */
  function hung(g, p) {
    const {small, X, Y, top} = L, tied = p.kind === 'heard', u = part(age, p.from, FLY), v = come(p, FLY);
    if (!u || !seen(p)) return;
    const x = mix(p.x - 120, p.x, ease(u)), y = p.y;
    g.save();
    g.globalAlpha = seen(p);
    if (v && p.path) {
      const from = y + (small ? 12 : 17), end = Y(sought(p)), down = mix(from, end, ease(v)), pts = [[x, from], [x, Math.min(down, top)]];
      if (down > top) pts.push([mix(x, X(p.at), (down - top) / (end - top)), down]);
      line(g, pts, {color: tied ? C.hear : C.you, width: p === one ? 2.4 : 1.4, dash: tied ? null : [3, 4]});
    }
    craft(g, p, x, y, Math.min(1, 3 * u));
    g.globalAlpha = seen(p) * v;
    if (tied) text(g, signed(p.points), x, y - (small ? 13 : 21), {size: small ? 12 : 15, bold: true, color: C.hear, align: 'center', halo: C.bg});
    else if (p.kind === 'silent') tag(g, signed(p.points), x, y - (small ? 13 : 20));
    g.restore();
  }
  function craft(g, p, x, y, alpha) {
    const {small} = L, faint = p.kind === 'minor', size = faint ? small ? 11 : 16 : small ? 24 : 36;
    g.save();
    g.globalAlpha *= alpha * (faint && p !== one ? .45 : 1);
    if (p === one) dot(g, x, y, faint ? 13 : small ? 16 : 25, '#ffffff33');
    if (/helicopter/.test(p.type)) copter(g, x, y, size); else plane(g, x, y, Math.PI / 2, {size});
    g.restore();
  }
  /** Where the lines of these planes should run: a pink outline round every curve, with a breath of pink inside. */
  function outlines(g) {
    const {x, top, wide, tall, small, X, Y} = L, d = small ? 7 : 10;
    const list = spot.planes.filter(p => p.path && come(p, FLY) && seen(p)).sort((a, b) => (a === one) - (b === one));
    strip(g.getTransform().a, v => {
      v.lineCap = v.lineJoin = 'round'; v.strokeStyle = C.you;
      for (const hollow of [false, true]) for (const p of list) {
        v.globalCompositeOperation = hollow ? 'destination-out' : 'source-over';
        v.globalAlpha = hollow ? .88 : ease(come(p, FLY)) * seen(p);
        v.lineWidth = d + (hollow ? 0 : p === one ? 5 : 2.8);
        v.beginPath();
        for (const [t, y] of p.path) v.lineTo(X(t), Y(sought(p) * Math.exp(y)));
        v.stroke();
      }
    }, veil);
    g.drawImage(veil, x, top, wide, tall);
  }
  function tag(g, words, x, y) {                              // a price tag
    const {small} = L, w = small ? 33 : 44, hh = small ? 17 : 22;
    g.fillStyle = C.you;
    g.beginPath(); g.roundRect(x - w / 2, y - hh, w, hh, 4); g.fill();
    text(g, words, x, y - hh / 2 + 1, {size: small ? 12 : 15, bold: true, color: C.deep, align: 'center', base: 'middle'});
  }
  /** One plane that goes round and round: a curly line through all its passes. */
  function circling(g) {
    const list = spot.planes, pts = [], tall = L.small ? 8 : 17;
    list.slice(1).forEach((q, i) => {
      const p = list[i], d = q.x - p.x;
      for (let k = 0; k <= 40 * part(age, q.from, FLY); k++) {
        const u = k / 40, a = 2 * Math.PI * u;
        pts.push([p.x + d * u + d * .3 * Math.sin(a), p.y - tall * (1 - Math.cos(a))]);
      }
    });
    line(g, pts, {color: C.soft, width: 1.2, alpha: .8});
  }

  // ---- the bill
  function bill(g) {
    const {bill: B, small, map} = L, {size, row: step, head, foot, pad} = B, x0 = B.x + pad, x1 = B.x + B.w - pad;
    const rows = [], glide = old ? ease(part(age, 0, .7)) : 1;
    const shown = list => Math.max(...list.map(on)), worth = list => list.reduce((a, p) => a + p.points * on(p), 0);
    const group = (list, name, kind) => {
      if (!list.length) return;
      rows.push({name, points: worth(list), kind, on: shown(list), bold: true});
      if (!B.brief) for (const p of list) rows.push({p, time: clock(p.at), name: p.type.replace(/ (helicopter|trainer)$/, ''), points: p.points, kind, on: on(p)});
    };
    group(spot.ties, `${many(spot.ties.length, 'line')} explained`, 'hear');
    group(spot.silent, `${many(spot.silent.length, spot.pass || 'plane')} nobody heard`, 'you');
    const rest = spot.silent.length ? `${spot.minor.length} more` : many(spot.minor.length, 'plane');
    if (spot.minor.length) rows.push({name: `${rest}, seldom heard`, points: spot.rest, kind: 'soft', on: shown(spot.minor)});
    paper(g, B.x, B.y, B.w, head + rows.reduce((y, r) => y + step * r.on, 0) + foot);
    text(g, spot.where, x0, B.y + (small ? 24 : 34), {size: B.title, head: true, color: PAPER.ink});
    text(g, began(spot), x0, B.y + (small ? 41 : 54), {size: 12, color: PAPER.soft});
    g.save();
    g.translate(x1 - map.X(975), B.y + (small ? 3 : 8));
    map.draw(g, {fill: '#dfe8f4', line: PAPER.soft, alpha: .7});
    dot(g, map.X(mix((old || spot).x, spot.x, glide)), map.Y(mix((old || spot).y, spot.y, glide)), 4.5, PAPER.you, PAPER.bg);
    g.restore();
    let y = B.y + head;
    L.hits = [];
    for (const r of rows) {
      if (!r.on) continue;
      y += step * r.on;
      if (r.p) L.hits.push([y, r.p]);
      g.save();
      g.globalAlpha = part(r.on, .45, .55);                   // first there is room, then the words
      if (r.p && r.p === one) { g.fillStyle = '#e1ebf8'; g.fillRect(B.x + 6, y - step + 4, B.w - 12, step); }
      const color = PAPER[r.kind], base = y - step * .22, left = r.p ? x0 + 48 : x0;
      if (r.time) text(g, r.time, x0 + 38, base, {size, color: PAPER.soft, align: 'right'});
      const long = text(g, r.name, left, base, {size, bold: r.bold, color: r.bold ? color : r.p ? PAPER.ink : PAPER.soft});
      const gain = text(g, signed(r.points), x1, base, {size, color, bold: r.bold, align: 'right'});
      line(g, [[left + long + 7, base - 1], [Math.max(left + long + 7, x1 - gain - 7), base - 1]], {color: PAPER.line, width: 1.2, dash: [.1, 4.5]});
      g.restore();
    }
    const total = Math.round(100 * worth(spot.planes)) / 100;
    y += small ? 8 : 12;
    line(g, [[x0, y], [x1, y]], {color: PAPER.ink, width: 1.4});
    text(g, 'Total points', x0, y + (small ? 23 : 32), {size: small ? 14 : 16, bold: true, color: PAPER.ink});
    text(g, total.toFixed(1).replace('-', '−'), x1, y + (small ? 26 : 38), {size: small ? 26 : 37, head: true, align: 'right', color: PAPER.ink});
  }
  function paper(g, x, y, w, hh) {                            // torn off at the end
    const n = Math.round(w / 9), d = w / n;
    g.fillStyle = PAPER.bg;
    g.beginPath(); g.moveTo(x, y); g.lineTo(x + w, y); g.lineTo(x + w, y + hh);
    for (let i = 0; i < n; i++) { g.lineTo(x + w - d * (i + .5), y + hh + 5); g.lineTo(x + w - d * (i + 1), y + hh); }
    g.closePath(); g.fill();
  }
  function began({start, utc}) {                              // the clock on the wall there
    const m = (Math.floor(start / 60) - 60 * utc + 1440) % 1440, hh = Math.floor(m / 60);
    return `if it began at ${hh % 12 || 12}:${String(m % 60).padStart(2, '0')} ${hh < 12 ? 'am' : 'pm'}`;
  }

  // ---- controls and words
  const say = says(), first = readout('By what it earned'), then = readout('With the silent planes', 'you'), of = `of ${places.length.toLocaleString('en-US')} places`;
  const stand = choice({label: 'Stand at', value: spot.name, options: stops.map(v => [v.name, v.name]), change: name => go(stops.find(v => v.name === name))});
  const silent = toggle({label: 'Count the silent planes', on: true, change: v => { counted = v; one = null; words(); s.play(); }});
  root.classList.add('hold');
  root.append(tells(say, first, then), row(stand, silent), h('figcaption', {}, 'The pink outlines show where the line of each plane should run, worked out '
    + 'from the flight data. How high or low a plane sounds isn’t in that data. So for a plane that nobody heard, the height of the outline means nothing. '
    + 'Numbers are rounded, so a sum can be off by 0.1.'));

  function go(next) {
    old = spot; spot = next; one = null; age = calm.matches ? 99 : 0;
    words();
    if (calm.matches) s.redraw(); else s.play();
  }
  function pick(p) {
    if (p === one) return;
    one = p;
    if (p) knob = p.at;
    words();
  }
  const there = () => spot.planes.filter(p => age > p.from + FLY && (counted || p.kind === 'heard'));       // those one can see
  const least = f => there().reduce((a, b) => a && f(a) <= f(b) ? a : b, null), nearest = x => least(p => Math.abs(p.x - x));
  /** The plane someone points at: itself with its points, its curve or its row on the bill. */
  function under(x, y) {
    const {bill: B, top, foot, small, X, Y} = L, faint = p => p.kind === 'minor';
    if (x > B.x && y > B.y) return L.hits.find(([low]) => y > low - B.row && y <= low)?.[1] || null;
    if (y > foot + 30) return null;
    const hanging = p => Math.hypot(p.x - x, p.y - y - (faint(p) ? 0 : small ? 9 : 12)) + (faint(p) ? 10 : 0);
    const running = p => faint(p) ? Infinity : Math.min(...p.path.map(([t, up]) => Math.hypot(X(t) - x, Y(p.note * Math.exp(up)) - y)));
    const off = y < top ? hanging : running, p = least(off);
    return p && off(p) < (y < top ? 34 : 24) ? p : null;
  }
  let held = false;                                           // someone slides along the hour
  s.scrub((x, y, phase) => { held = phase !== 'end' && (held || x < L.bill.x || y < L.bill.y); if (held) pick(under(x, y) || nearest(x)); });
  s.hover((x, y) => {
    if (held) return;
    const p = x === null ? null : under(x, y);
    s.canvas.style.cursor = p ? 'pointer' : 'default';
    pick(p);
  });
  s.handle({
    at: () => [L ? L.X(knob) : 0, L ? L.foot : 0], hint: true, size: 44, cursor: 'ew-resize', label: 'Moment of the recording', value: () => say.textContent,
    move: x => { knob = clamp((x - L.x) / L.wide, 0, 1) * HOUR; const p = nearest(x); if (p !== one) { one = p; words(); } },
    nudge: d => {
      const list = there(), i = one ? list.indexOf(one) : d > 0 ? -1 : list.length;
      if (d && list.length) pick(list[clamp(i + d, 0, list.length - 1)]);
    },
  });
  const gain = v => v > .05 ? `That earns ${points(v)}.` : v > -.05 ? 'That earns next to nothing.'
    : `All in all that is a poor match. It costs ${points(-v)}, but silence would cost more.`;
  function story(p) {
    const far = `At ${clock(p.at)} a ${p.type} passes, ${km(p.near, 1)} away and ${p.height < 950 ? `only ${Math.round(p.height / 10) * 10} m` : km(p.height, 1)} up.`;
    const share = Math.round(100 * p.share), n = Math.round(100 * p.chance);
    if (p.kind === 'heard') return `${far} ${p.share < .45 ? 'Only ' : ''}${share} % of line ${p.line + 1} lies inside its outline. ${gain(p.points)}`;
    return `${far} Of 100 planes that pass like this, ${n} ${n === 1 ? 'is' : 'are'} heard. `
      + (p.kind === 'silent' ? `This one left no line in the recording: ${points(-p.points)} less.` : 'So its silence costs next to nothing.');
  }
  function words() {
    const [lines, silent] = spot.tell(spot);
    told = age > spot.then;                                   // the silent planes are told about when they come
    say.set(one ? story(one) : !counted ? `Without its silent planes this place has ${points(spot.earned)} and comes ${nth(spot.first)}.` : told ? `${lines} ${silent}` : lines);
    first.set(nth(spot.first), of);
    then.set(told ? nth(spot.rank) : '…', of);
    const where = spot.rank === 1 ? 'at the microphone' : spot.where.replace(/^./, c => c.toLowerCase());
    s.say(`An hour ${where} and its bill: ${points(counted ? spot.points : spot.earned)}. ${say.textContent}`);
  }
  words();
  if (calm.matches) return;
  const eye = watch(box, -200, near => { if (near) { eye.disconnect(); age = 0; s.play(); } });
}

function copter(g, x, y, size) {                              // a helicopter from above
  const r = size / 2;
  line(g, [[x - r * 1.1, y], [x + r * .3, y]], {color: C.know, width: Math.max(1.4, size / 14)});
  g.fillStyle = C.know;
  g.beginPath(); g.ellipse(x + r * .25, y, r * .52, r * .27, 0, 0, 7); g.fill();
  for (const a of [.6, .6 + Math.PI / 2]) {
    const dx = r * Math.cos(a), dy = r * Math.sin(a);
    line(g, [[x + r * .25 - dx, y - dy], [x + r * .25 + dx, y + dy]], {color: C.know, width: Math.max(1, size / 22)});
  }
}
