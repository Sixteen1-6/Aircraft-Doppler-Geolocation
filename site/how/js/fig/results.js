// The results of the two tests, one mark for each recording. The marks stand for the numbers only: on every switch they
// go back to the shelf and are dealt out anew, so nothing here says how a particular recording came out.
import {stage, C, calm, text, line, dot, pin} from '../lib/stage.js';
import {row, choice, button, readout, h} from '../lib/ui.js';
import {random, clamp, mix, ease} from '../lib/physics.js';

const KINDS = ['right', 'wrong', 'several', 'none'];
const NAMES = {right: 'Located, right', wrong: 'Located, wrong', several: 'Ambiguous', none: 'No answer'};
const TESTS = {
  start: {n: 20, counts: {right: 5, wrong: 0, several: 6, none: 9}, title: '20 recordings, 40 minutes each',
    facts: {right: 'all within 400 m', wrong: 'no wrong place', several: 'it can’t decide', none: 'it won’t guess'},
    words: 'With the start time given, it located 5 of 20 recordings, and all five places were right, within 400 m.'},
  date: {n: 10, counts: {right: 1, wrong: 1, several: 4, none: 4}, title: '10 of the recordings, and only their date',
    facts: {right: 'about 400 m off', wrong: 'about 70 km off', several: 'none of its places was right', none: 'it won’t guess'},
    words: 'In a blind test on ten of the recordings, it found the right place once, about 400 m off. The other “located” answer was wrong by about 70 km, and none of the places it offered as “ambiguous” was right.'},
};
const LIFT = .55, SPREAD = 2.2, FALL = .75;                   // seconds: back to the shelf, first to last mark, one fall

// Which mark goes where, and as the how-manieth of its kind.
const deal = (test, seed) => {
  const next = random(seed), list = KINDS.flatMap(k => Array(test.counts[k]).fill(k));
  for (let i = list.length - 1; i > 0; i--) { const j = Math.floor(next() * (i + 1)); [list[i], list[j]] = [list[j], list[i]]; }
  const seen = {};
  return list.map(kind => ({kind, at: seen[kind] = (seen[kind] ?? -1) + 1}));
};

// The marks, drawn around 0, 0 and about 36 units tall.
const recording = (g, i) => {                                 // a little piece of sound
  const next = random(i + 3);
  for (let k = 0; k < 6; k++) { const x = k * 5 - 12.5, a = 4 + next() * 9; line(g, [[x, -a], [x, a]], {color: C.hear, width: 2.6}); }
};
const OUTCOME = {
  right: g => pin(g, 0, 17),
  wrong: g => {
    pin(g, 0, 17, {hollow: true});
    dot(g, 0, -7, 7, C.bg);
    for (const a of [-1, 1]) line(g, [[-4 * a, -11], [4 * a, -3]], {color: C.you, width: 2.4});
  },
  several: g => { for (const [x, y] of [[-11, 15], [0, 5], [11, 15]]) pin(g, x, y, {size: .56, hollow: true}); },
  none: g => { g.setLineDash([4, 4]); dot(g, 0, 0, 12, null, C.soft); },
};
const put = (g, glyph, x, y, size, alpha) => {
  g.save();
  g.globalAlpha *= alpha; g.translate(x, y); g.scale(size, size);
  glyph(g);
  g.restore();
};

export default function mount(root) {
  let test = 'start', before = null, marks = deal(TESTS.start, 5), old = [], t0 = 0, turn = 5, hot = null, bins = [];
  const box = h('div');
  root.append(box);
  const s = stage(box, {ratio: 2.5, narrow: .77, draw, label: ''});

  // Places in pixels: the shelf on top, four trays below. Side by side where there is room for that, else one under the other.
  const layout = (w, h) => w < 900 ? rows(w, h, w < 560) : columns(w, h);
  function columns(w, h) {
    const m = 26, gap = 14, bw = (w - 2 * m - 3 * gap) / 4, step = (w - 2 * m) / 20, top = 118, foot = h - 88;
    const cell = Math.min(74, (bw - 16) / 3, (foot - top - 12) / 2.8);                        // three marks to a row
    return {
      size: cell / 46, lying: 1, type: [17, 16, 14], title: [m, 36],
      shelf: i => [m + step * (i + .5), 72],
      bins: KINDS.map((k, j) => ({k, x: m + j * (bw + gap), y: top, w: bw, h: foot - top})),
      slot: (b, i) => [b.x + b.w / 2 + cell * (i % 3 - 1), b.y + b.h - 8 - cell * (.42 + .92 * Math.floor(i / 3))],
      words: b => ({n: [b.x + 2, foot + 54, 50], name: [b.x + 42, foot + 34], fact: [b.x + 42, foot + 54], wrap: b.w - 44}),
    };
  }
  function rows(w, h, small) {
    const m = small ? 8 : 18, long = small ? 10 : 20, step = (w - 2 * m - 8) / long, y0 = small ? 116 : 98, rh = (h - y0) / 4;
    const per = small ? 5 : 10, from = small ? 144 : 230, col = (w - 2 * m - from - 4) / per, size = Math.min(1.1, col / 42), nx = small ? 36 : 50;
    return {
      size, lying: .74, type: small ? [14, 13, 12] : [16, 15, 13], title: [m + 6, small ? 24 : 30],
      shelf: i => [m + 4 + step * (i % long + .5), (small ? 48 : 60) + 33 * Math.floor(i / long)],
      bins: KINDS.map((k, j) => ({k, x: m, y: y0 + rh * j, w: w - 2 * m, h: rh - 8})),
      slot: (b, i, n) => [b.x + from + col * (i % per + .5), b.y + b.h / 2 + size * 37 * ((Math.ceil(n / per) - 1) / 2 - Math.floor(i / per))],
      words: b => {
        const y = b.y + b.h / 2;
        return {n: [b.x + 10, y + (small ? 10 : 14), small ? 30 : 40], name: [b.x + nx, y - (small ? 8 : 4)], fact: [b.x + nx, y + (small ? 9 : 14)], wrap: from - nx};
      },
    };
  }

  function draw(g, w, h, t) {
    const L = layout(w, h), now = TESTS[test], e = calm.matches ? 1e9 : t - t0, wait = before ? LIFT + .15 : .5;
    bins = L.bins;
    text(g, now.title, ...L.title, {size: L.type[0], color: C.hear, bold: true});
    for (const b of bins) {
      const on = hot === b.k;
      g.fillStyle = on ? '#ffffff1c' : C.lift;
      g.globalAlpha = on ? 1 : .55;
      g.beginPath(); g.roundRect(b.x, b.y, b.w, b.h, 6); g.fill();
      g.globalAlpha = 1;
    }
    for (let i = 0; i < 20; i++) {                            // the empty places on the shelf
      const [x, y] = L.shelf(i);
      line(g, [[x - 9, y + 17], [x + 9, y + 17]], {color: C.line, width: 1.5});
      if (i >= now.n && (e > LIFT || !before)) put(g, q => recording(q, i), x, y, L.lying, .22);
    }
    const down = {right: 0, wrong: 0, several: 0, none: 0};
    if (before && e < LIFT) {                                 // everything back up first
      const u = ease(clamp(e / LIFT, 0, 1));
      old.forEach((m, i) => {
        const a = L.slot(bins.find(b => b.k === m.kind), m.at, TESTS[before].counts[m.kind]), b = L.shelf(i);
        put(g, OUTCOME[m.kind], mix(a[0], b[0], u), mix(a[1], b[1], u), mix(L.size, L.lying, u), 1 - u);
        put(g, q => recording(q, i), mix(a[0], b[0], u), mix(a[1], b[1], u), L.lying, u * (i < now.n ? 1 : .22));
      });
    } else marks.forEach((m, i) => {
      const u = clamp((e - wait - i * SPREAD / now.n) / FALL, 0, 1), a = L.shelf(i), b = L.slot(bins.find(q => q.k === m.kind), m.at, now.counts[m.kind]);
      const x = mix(a[0], b[0], ease(u)), y = mix(a[1], b[1], u * u), turned = clamp((u - .35) / .4, 0, 1);
      if (u === 1) down[m.kind]++;
      if (turned < 1) put(g, q => recording(q, i), x, y, L.lying, 1 - turned);
      if (turned) put(g, OUTCOME[m.kind], x, y, mix(L.lying, L.size, turned), turned * (hot && hot !== m.kind ? .45 : 1));
    });
    for (const b of bins) {
      const p = L.words(b), dim = hot && hot !== b.k ? .6 : 1;
      g.globalAlpha = dim;
      text(g, String(down[b.k]), p.n[0], p.n[1], {size: p.n[2], head: true});
      text(g, NAMES[b.k], ...p.name, {size: L.type[1], bold: true});
      wrapped(g, now.facts[b.k], ...p.fact, p.wrap, L.type[2]);
      g.globalAlpha = 1;
    }
    if (e > wait + SPREAD + FALL + .1) s.pause();
  }
  function wrapped(g, words, x, y, max, size) {
    text(g, '', x, y, {size});
    let row = '';
    for (const word of words.split(' ')) {
      if (row && g.measureText(`${row} ${word}`).width > max) { text(g, row, x, y, {size, color: C.soft}); y += size + 4; row = word; } else row = row ? `${row} ${word}` : word;
    }
    text(g, row, x, y, {size, color: C.soft});
  }

  const which = choice({label: 'What the program was told', value: 'start', options: [['start', 'The start time and the date'], ['date', 'Only the date']], change: to});
  const right = readout('Right place found', 'you'), wrong = readout('Wrong place claimed'), said = h('p', {'aria-live': 'polite'});
  root.append(row(which, button('Sort them again', () => to(test))), h('div', {class: 'readouts'}, right, wrong),
    h('figcaption', {}, said, h('p', {}, 'All of these recordings are 40 minutes long, from volunteers of the Eclipse Soundscapes project. '
      + 'The marks stand for the numbers, not for particular recordings.')));

  function to(name) {
    before = test; old = marks;
    test = name; marks = deal(TESTS[test], ++turn);
    t0 = s.t;
    show();
    if (calm.matches) s.redraw(); else s.play();
  }
  function show() {
    const {n, counts: c, words} = TESTS[test];
    right.set(`${c.right} of ${n}`);
    wrong.set(c.wrong ? `${c.wrong} of ${n}` : 'none');
    said.textContent = words;
    s.say(`${n} recordings sorted into four outcomes: ${KINDS.map(k => `${NAMES[k].toLowerCase()} ${c[k]}`).join(', ')}.`);
  }

  // Pointing at a tray lights up its words below the picture, and the other way round.
  const notes = [...(root.closest('.chap') || document).querySelectorAll('[data-kind]')];
  const heat = k => { if (k !== hot) { hot = k; for (const el of notes) el.classList.toggle('on', el.dataset.kind === k); s.redraw(); } };
  s.hover((x, y) => heat(x === null ? null : bins.find(b => x >= b.x && x <= b.x + b.w && y >= b.y && y <= b.y + b.h + (s.w < 900 ? 0 : 90))?.k ?? null));
  for (const el of notes) { el.addEventListener('pointerenter', () => heat(el.dataset.kind)); el.addEventListener('pointerleave', () => heat(null)); }

  show();
  if (!calm.matches) new IntersectionObserver((all, me) => { if (all.some(e => e.isIntersecting)) { me.disconnect(); t0 = s.t; s.play(); } }, {threshold: .35}).observe(box);
}
