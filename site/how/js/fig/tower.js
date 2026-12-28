// How many planes does it take? The program's whole search, repeated 96 times: with some of the five planes taken away, and with
// the start of the recording known more or less well. The right place is a lighthouse built of its planes. It stands in water as
// high as luck got in that run, and mist lies on the water. The program says "located" where the lamp stands clear of both.
import {stage, calm, C, text, line, dot} from '../lib/stage.js';
import {row, choice, tries, says, tells, h} from '../lib/ui.js';
import {clamp, mix} from '../lib/physics.js';
import {json} from '../lib/data.js';
import {often} from './flood.js';

const PLANES = [['PC-12', 'Pilatus PC-12'], ['King Air', 'King Air 350'], ['Comanche', 'Twin Comanche'], ['Caravan', 'Cessna Caravan'], ['helicopter', 'R44 helicopter']];
const WHEN = [['date', 'the day'], ['30 min', 'half an hour'], ['15 s', '15 seconds']];
const VOTERS = [1, 2];                                       // the planes that may vote for the right place in the program's first, strict round
const TOP = 48, ALL = 31, NIGHT = '#061a38', DARK = '#10264a', VERDICT = {l: 'located', a: 'ambiguous', n: 'not located'};
const flew = n => PLANES.map((_, k) => k).filter(k => n >> k & 1);
const listed = a => a.length < 2 ? a.join('') : `${a.slice(0, -1).join(', ')} and ${a.at(-1)}`;
const nth = n => n + (['th', 'st', 'nd', 'rd'][n % 100 > 10 && n % 100 < 14 ? 0 : n % 10] || 'th');

/** A run of fewer.json: how high luck got, and where it gets only once in 5 and once in 50 recordings, from the best 51 wrong places as in
 *  verdict.py. If a wrong place came first, it isn't among those, and its height follows from the luck that the program gave it.
 *  adds: what each of the five planes brings to the right place, off: how far that lies from the microphone, m. */
function read([outcome, rank, points, off, adds, luck, wrong]) {
  const floor = wrong[50], wide = wrong.slice(0, 51).reduce((s, v) => s + v - floor, 5), at = e => floor + wide * ((50 / e) ** (1 / 55) - 1);
  return {outcome, rank, points, off, adds, luck, sea: [Math.max(wrong[0], rank === 1 ? 0 : at(luck)), at(.2), at(.02)]};
}

export default async function mount(root) {
  const data = await json('fewer.json'), runs = Object.fromEntries(WHEN.map(([w]) => [w, data[w].map(v => v && read(v))]));    // null: not finished yet
  const sum = v => v.reduce((a, b) => a + b, 0), total = n => WHEN.map(([w]) => runs[w][n]?.points).find(v => v > 0) ?? sum(data.best[n]);
  const middle = v => v.sort((a, b) => a - b)[v.length >> 1], levels = (w, i) => runs[w].filter(Boolean).map(r => r.sea[i]);
  const usual = Object.fromEntries(WHEN.map(([w]) => [w, [0, 1, 2].map(i => middle(levels(w, i)))]));                    // the sea of an unfinished run
  // The planes' blocks. Where the program never came to the right place, they are what it would have given them there
  const blocks = ({n, when}) => runs[when][n]?.rank ? runs[when][n].adds : data.best[n];
  // Plane 4 passed 8.4 km from the microphone, and the program tries only planes within 8 km of where it begins. So it counts in some runs only
  const missed = r => r?.rank && r.off < 900 && now.n >> 3 & 1 && !r.adds[3];
  const now = {n: ALL, when: 'date'}, run = () => runs[now.when][now.n], high = [...blocks(now)], sea = [...run()?.sea || usual.date];
  let shine = 0, G = null, marks = null;

  const box = h('div'), chart = h('div'), beside = h('div', {class: 'runs'}, chart);
  root.classList.add('hold');
  root.append(box);
  const s = stage(box, {ratio: 1.23, narrow: 1.05, draw, auto: true});

  function layout(w, hh) {
    const small = w < 560, base = hh - (small ? 14 : 30), u = (base - (small ? 58 : 74)) / TOP;
    return {w, h: hh, small, L: small ? 32 : 60, base, u, mid: w * (small ? .63 : .6), Y: p => base - p * u, half: p => (small ? 57 : 88) * (1 - .34 * p / TOP)};
  }
  function draw(g, w, hh, t, dt) {
    if (G?.w !== w || G.h !== hh) G = layout(w, hh);
    const to = blocks(now), r = run(), level = r?.sea || usual[now.when], k = calm.matches || !dt ? 1 : 1 - Math.exp(-6 * dt), lit = r?.rank === 1 ? r.outcome : 'n';
    high.forEach((v, i) => { high[i] = mix(v, to[i], k); });
    sea.forEach((v, i) => { sea[i] = mix(v, level[i], k); });
    shine = calm.matches ? +(lit === 'l') : clamp(shine + (lit === 'l' ? dt : -dt * 3) / .7, 0, 1);
    const sky = g.createLinearGradient(0, 0, 0, G.Y(sea[0]));
    sky.addColorStop(0, '#04122a'); sky.addColorStop(1, '#0c3262');
    g.fillStyle = sky; g.fillRect(0, 0, w, hh);
    tower(g, t, lit);
    mist(g, t);
    waves(g, t);
    names(g);
    scale(g, !!r);
    verdict(g, r);
  }

  // ---- the lighthouse
  function tower(g, t, lit) {
    const {mid, Y, half, small} = G, all = sum(high), top = Y(all);
    let p = 0, light = true;
    if (shine) beam(g, mid, top - (small ? 11 : 15), t);
    for (const v of high) {
      if (v < .05) continue;
      const a = Y(p), b = Y(p + v), [wa, wb] = [half(p), half(p + v)], round = g.createLinearGradient(mid - wa, 0, mid + wa, 0);
      for (const [at, color] of light ? [[0, '#dfeafa'], [.3, '#ffffff'], [1, '#c3d5ee']] : [[0, '#a9c3e6'], [.3, '#cfe0f7'], [1, '#8fabd3']]) round.addColorStop(at, color);
      g.beginPath(); g.moveTo(mid - wa, a); g.lineTo(mid + wa, a); g.lineTo(mid + wb, b); g.lineTo(mid - wb, b); g.closePath();
      g.fillStyle = round; g.fill();
      light = !light; p += v;
    }
    // the gallery, the lantern and its roof. The gallery is as high as the points
    const wide = half(all) + (small ? 4 : 7), room = wide * .46, thick = small ? 3 : 4, tall = small ? 14 : 20, roof = small ? 14 : 20, y = top - thick - tall;
    if (lit === 'a') glow(g, mid, y + tall / 2, small ? 46 : 78, .75);
    g.fillStyle = lit === 'n' ? '#143a6d' : C.you; g.fillRect(mid - room, y, 2 * room, tall);
    if (lit !== 'n') { g.fillStyle = '#ffe9f3'; g.fillRect(mid - room * .5, y + 2, room, tall - 4); }
    g.strokeStyle = g.fillStyle = '#e6eefb'; g.lineWidth = small ? 1.5 : 2; g.strokeRect(mid - room, y, 2 * room, tall);
    g.fillRect(mid - wide, top - thick, 2 * wide, thick);
    g.beginPath(); g.moveTo(mid - room - 4, y); g.quadraticCurveTo(mid, y - roof, mid + room + 4, y); g.closePath(); g.fill();
  }
  function beam(g, x, y, t) {                                // it goes round: long to the sides, short and bright when it points at us
    const side = calm.matches ? .9 : Math.cos(t * .8), long = (G.small ? 300 : 620) * Math.abs(side), wide = long * .13 + 5;
    glow(g, x, y, (G.small ? 40 : 70) * (1 + 1.2 * (1 - Math.abs(side)) ** 3), .8 * shine);
    for (const d of [-1, 1]) {
      const ray = g.createLinearGradient(x, 0, x + d * long, 0);
      ray.addColorStop(0, `rgba(255, 170, 206, ${.75 * shine})`); ray.addColorStop(1, 'rgba(255, 106, 169, 0)');
      g.beginPath(); g.moveTo(x, y - 4); g.lineTo(x + d * long, y - wide); g.lineTo(x + d * long, y + wide); g.lineTo(x, y + 4); g.closePath();
      g.fillStyle = ray; g.fill();
    }
  }
  function names(g) {                                        // which plane a block is, and what it brings: to be read under water too
    const {mid, Y, half, small} = G, water = Y(sea[0]);
    let p = 0;
    high.forEach((v, i) => {
      const foot = Y(p), top = Y(p + v), cut = clamp(water, top, foot), dry = cut - top > foot - cut, [a, b] = dry ? [top, Math.min(foot, cut)] : [Math.max(top, cut + (small ? 5 : 8)), foot];
      const y = (a + b) / 2, two = !small && b - a > 38, w = half(p + v) - (small ? 7 : 14), size = small ? 12 : 14, color = dry ? DARK : '#d5e4f9';
      p += v;
      if (b - a < (small ? 13 : 15)) return;                                // a block that the water's surface cuts is named in its larger part
      if (2 * w < 72 && b - a > 32) {                        // too narrow for both beside each other
        text(g, `plane ${i + 1}`, mid, y - 8, {size, bold: true, color, align: 'center', base: 'middle'});
        text(g, v.toFixed(1), mid, y + 8, {size, color, align: 'center', base: 'middle'});
        return;
      }
      text(g, `plane ${i + 1}`, mid - w, y + (two ? -8 : 0), {size, bold: true, color, base: 'middle'});
      text(g, v.toFixed(1), Math.min(mid + w, G.w - 80), y + (two ? -8 : 0), {size, color, align: 'right', base: 'middle'});      // clear of the words on the right on a small phone
      if (two) text(g, PLANES[i][1], mid - w, y + 10, {size: 12, color, base: 'middle'});
    });
  }

  // ---- luck: the water, and the mist above it
  function mist(g, t) {
    const {w, Y, small} = G, [low, five, fifty] = sea.map(Y), bank = g.createLinearGradient(0, low, 0, fifty);
    for (const [at, alpha] of [[0, .62], [clamp((low - five) / (low - fifty), 0, 1), .46], [1, .1]]) bank.addColorStop(at, `rgba(178, 204, 238, ${alpha})`);
    g.fillStyle = bank; g.fillRect(0, fifty, w, low - fifty);
    g.fillStyle = C.ink; g.globalAlpha = .07;
    for (let i = 0; i < 9; i++) {                            // it drifts
      const long = (small ? 90 : 190) * (1 + .5 * Math.sin(i * 5)), x = (i * 137 + t * (5 + i % 4 * 3)) % (w + 2 * long) - long;
      g.beginPath(); g.ellipse(x, mix(low, fifty, (i * .37) % .85 + .05), long, (low - fifty) * .13 + 3, 0, 0, 7); g.fill();
    }
    g.globalAlpha = 1;
  }
  function waves(g, t) {
    const {w, h: hh, Y, small} = G;
    for (const [low, up, speed, step, color] of [[0, 3, .9, .021, '#2f6db4a0'], [small ? 5 : 8, 3.6, -.7, .016, '#0a2c5ca8']]) {
      g.beginPath(); g.moveTo(0, hh);
      for (let x = 0; x <= w + 6; x += 6) g.lineTo(x, Y(sea[0]) + low + up * Math.sin(x * step + t * speed) + up * .4 * Math.sin(x * step * 2.3 - t * speed * 1.4));
      g.lineTo(w, hh); g.closePath();
      g.fillStyle = color; g.fill();
    }
  }
  function scale(g, known) {
    const {w, L, Y, small, mid, half} = G, x = w - (small ? 6 : 22), [low, five, fifty] = sea.map(Y), halo = '#1d4f8d';
    for (let p = 0; p <= 40; p += 10) text(g, p, L - 8, Y(p), {size: 12, color: C.soft, align: 'right', base: 'middle', halo: NIGHT});
    text(g, 'points', small ? 4 : 16, Y(small ? 43.5 : TOP) + 2, {size: 12, color: C.soft, halo: NIGHT});
    const under = five - fifty < 18;                         // the lines are too close for words between them
    for (const [y, words, at] of [[fifty, 'luck: 1 in 50', -5], [five, 'luck: 1 in 5', under ? 13 : -5]]) {
      line(g, [[mid + half(28) + (small ? 6 : 16), y], [w, y]], {width: 1.2, dash: [3, 5], alpha: known ? .9 : .4});
      text(g, words, x, y + at, {size: 12, align: 'right', halo: '#24487a'});
    }
    const words = !known ? ['not worked', 'out yet'] : small ? ['best wrong', `place: ${sea[0].toFixed(1)}`] : [`${sea[0].toFixed(1)}, the best wrong place`];
    words.forEach((v, i) => text(g, v, x, Math.max(low + (small ? 20 : 26), five + (under ? 28 : 10)) + 15 * i, {size: 12, align: 'right', halo}));
  }
  function verdict(g, r) {                                   // what the program said, and why
    const {L, small} = G, x = L + (small ? 16 : 26), y = small ? 36 : 78;
    text(g, r ? VERDICT[r.outcome] : 'no verdict yet', x, y, {size: small ? 30 : 46, head: true, halo: NIGHT});
    if (!r || !now.n) return;
    const why = r.rank === 1 && small && r.luck < .001 ? ['luck gets this high', 'in fewer than 1 of', '1,000 recordings'] : r.rank === 1 ? ['luck gets this high in', `${share(r)} recordings`] : r.rank || r.outcome === 'a' ? ['the best place is', 'a wrong one']
      : ['the program never came', 'to the right place'];
    why.forEach((v, i) => text(g, v, x + 1, y + (small ? 18 : 26) + i * (small ? 16 : 20), {size: small ? 12 : 15, halo: NIGHT}));
    if (missed(r)) ['plane 4 is too far', 'away to count'].forEach((v, i) => text(g, v, x + 1, y + (small ? 26 + 16 * why.length : 78) + i * (small ? 15 : 18), {size: small ? 12 : 14, color: C.soft, halo: NIGHT}));
  }

  // ---- all the runs in a table: three rows for the start, six columns for the number of planes
  const SETS = [0, 1, 2, 3, 4, 5].map(k => Array.from({length: 32}, (_, n) => n).filter(n => flew(n).length === k)
    .sort((a, b) => (total(b) ?? 0) - (total(a) ?? 0) || a - b));                    // the highest tower first: one spot means the same planes in all three rows
  function columns(w, hh) {
    const small = w < 420, flat = w > hh, side = small ? 72 : 112, top = small ? 52 : 92, tall = (hh - top - (small ? 32 : 54)) / 3;
    const wide = flat ? [.6, .9, 1.4, 1.4, .9, .6] : [.7, .8, 1.35, 1.35, .8, .7], sum = k => wide.slice(0, k).reduce((a, b) => a + b, 0);
    const unit = (w - side - (small ? 10 : 28)) / sum(6), gap = flat ? 14 : Math.min(20, tall / 5.8);
    return {small, top, tall, gap, near: flat ? 14 : Math.min(gap, unit * .48), across: flat ? [1, 2, 4, 4, 2, 1] : [1, 1, 2, 2, 1, 1],
      at: k => side + unit * (sum(k) + wide[k] / 2)};
  }
  const table = stage(chart, {ratio: .82, narrow: 1.5, draw(g, w, hh) {
    const {small, top, tall, gap, near, at, across} = columns(w, hh), size = small ? 12 : 13, x0 = small ? 14 : 24, r = small ? 5 : 6.6;
    marks = [];
    g.fillStyle = '#082247'; g.fillRect(0, 0, w, hh);
    text(g, small ? 'All 96 runs' : 'All 96 runs at a glance', x0, small ? 24 : 44, {size: small ? 15 : 18, head: true});
    text(g, 'planes in the sky', (at(0) + at(5)) / 2, small ? 24 : 66, {size, color: C.soft, align: 'center'});
    for (let k = 0; k <= 5; k++) text(g, k, at(k), top - 9, {size, bold: true, align: 'center'});
    WHEN.forEach(([when, name], j) => {
      const y0 = top + j * tall, y = y0 + tall / 2, here = when === now.when, words = j ? name.replace('an ', 'an\u00a0').split(' ') : [name];
      if (here) { g.fillStyle = '#ffffff12'; g.fillRect(0, y0, w, tall); }
      line(g, [[0, y0], [w, y0]], {color: C.faint, width: 1});
      words.forEach((v, i) => text(g, v, x0, y + 16 * (i - (words.length - 1) / 2), {size, base: 'middle', bold: here}));
      SETS.forEach((sets, k) => sets.forEach((n, i) => {
        const cols = across[k], full = Math.min(cols, sets.length - i + i % cols), rows = Math.ceil(sets.length / cols);
        const x = at(k) + (i % cols - (full - 1) / 2) * near, v = y + (Math.floor(i / cols) - (rows - 1) / 2) * gap;
        marks.push({n, when, x, y: v});
        sign(g, x, v, runs[when][n]?.outcome, r);
        if (n === now.n && here) { g.beginPath(); g.arc(x, v, r + 3.5, 0, 7); g.strokeStyle = C.ink; g.lineWidth = 2; g.stroke(); }
      }));
    });
    let x = x0 + 5;
    for (const kind of 'lan') {
      sign(g, x, hh - (small ? 16 : 28), kind, r);
      x += 12 + text(g, VERDICT[kind], x + 12, hh - (small ? 12 : 24), {size}) + (small ? 16 : 24);
    }
  }});
  function sign(g, x, y, kind, r) {
    if (kind === 'l') { glow(g, x, y, r * 2.4, .55); dot(g, x, y, r, C.you); dot(g, x, y, r * .42, C.ink); }
    else if (kind === 'a') { g.beginPath(); g.arc(x, y, r * .82, 0, 7); g.strokeStyle = C.you; g.lineWidth = r * .38; g.stroke(); }
    else if (kind) dot(g, x, y, r * .42, '#8ba6cf');
    else text(g, '?', x, y, {size: 12, color: C.soft, align: 'center', base: 'middle'});
  }
  table.scrub((x, y, phase) => {
    if (phase === 'end') return;
    const far = m => (m.x - x) ** 2 + (m.y - y) ** 2, {n, when} = marks.reduce((a, b) => far(b) < far(a) ? b : a);
    if (n !== now.n || when !== now.when) set({n, when});
  });
  table.canvas.style.cursor = 'pointer';
  table.say('The verdicts of all 96 runs in a table: three rows for how well the start is known, six columns for how many of the five planes were in the sky.');

  // ---- controls
  const say = says(), planes = h('fieldset', {class: 'choice'}, h('legend', {}, 'Planes in the sky')), ticks = PLANES.map(([name], k) => {
    const input = h('input', {type: 'checkbox', id: `tower-${k + 1}`, checked: true, onchange: () => set({n: now.n ^ 1 << k})});
    planes.append(h('label', {}, input, h('span', {}, `${k + 1} ${name}`)));
    return input;
  });
  const start = choice({label: 'The start is known to', value: 'date', options: WHEN, change: v => set({when: v})});
  root.append(tells(say), row(planes, start), beside, tries([
    ['Only planes 1 and 2', () => set({n: 3, when: 'date'})],
    ['The same with a good clock', () => set({n: 3, when: '15 s'})],
    ['And plane 3 as well', () => set({n: 7, when: '15 s'})],
    ['No plane at all', () => set({n: 0, when: 'date'})],
  ]), h('figcaption', {}, 'Each run is the program’s whole search, with some of the five planes taken out of the recording and out of the flight data. ',
    'It is a check made for this page.'));
  s.tap((x, y) => {                                          // a tap on a block takes its plane away
    let p = 0;
    high.some((v, i) => { const hit = y < G.Y(p) && y > G.Y(p + v) && Math.abs(x - G.mid) < G.half(p); p += v; if (hit) set({n: now.n ^ 1 << i}); return hit; });
  });

  function set(change) {
    Object.assign(now, change);
    ticks.forEach((input, k) => { input.checked = now.n >> k & 1; });
    start.value = now.when;
    words();
    s.redraw(); table.redraw();
  }
  const share = r => r.luck && r.luck < .001 ? 'fewer than 1 of 1,000' : often(r.luck || 1).join(' of ');      // rarer than that the program doesn't say either: it hangs on a few places
  function because(r, who) {
    if (r.rank === 1 && r.outcome === 'l') return `The right place has ${r.points.toFixed(1)} points, and luck gets that high in ${r.luck < .001 ? '' : 'only '}${share(r)} recordings.`
      + (missed(r) ? ' Plane 4 doesn’t count in this run: the program tries only planes within 8 kilometres of where it begins, and this one passed at 8.4.' : '');
    if (r.rank === 1) return `The right place comes first with ${r.points.toFixed(1)} points, but luck gets that high in ${share(r)} recordings.`;
    if (!who.length) return 'There is nothing to find, and the program says so.';
    if (r.rank) return `${r.off > 900 ? 'The best place within two kilometres of the microphone' : 'The right place'} comes only ${nth(r.rank)}. Wrong ones fit better.`;
    const votes = who.filter(k => VOTERS.includes(k));
    return (votes.length ? `Only plane ${votes} votes for the right place, and it takes two. ` : 'None of these planes is clear enough to vote for the right place. ')
      + 'So the program never looked at it.';
  }
  function words() {
    const r = run(), who = flew(now.n).map(k => k + 1);
    const set = who.length === 5 ? 'With all five planes' : who.length ? `With plane${who.length > 1 ? 's' : ''} ${listed(who)}` : 'With none of the five planes';
    const about = `${set} and ${now.when === 'date' ? 'nothing but the date' : `the start known to ${WHEN.find(([w]) => w === now.when)[1]}`}`;
    say.set(`${about}: ${r ? `${VERDICT[r.outcome]}. ${because(r, who)}` : 'this run isn’t finished, so its verdict is not worked out yet.'}`);
    s.say(`A lighthouse built of planes stands in water as high as luck gets. ${say.textContent}`);
  }
  words();
}

function glow(g, x, y, r, alpha) {
  const soft = g.createRadialGradient(x, y, 0, x, y, r);
  soft.addColorStop(0, `rgba(255, 106, 169, ${alpha})`); soft.addColorStop(1, 'rgba(255, 106, 169, 0)');
  g.fillStyle = soft; g.fillRect(x - r, y - r, 2 * r, 2 * r);
}
