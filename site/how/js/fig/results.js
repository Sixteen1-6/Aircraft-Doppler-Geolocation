// The blind test: 67 recordings, one mark for each. The marks stand for the totals and for nothing else: before every change all of
// them are turned over and mixed in a heap, and then dealt out anew, so that none can be followed from one picture to the next.
import {stage, C, calm, text, line, dot, pin, plane} from '../lib/stage.js';
import {row, choice, says, tells, h} from '../lib/ui.js';
import {random, clamp, mix, ease} from '../lib/physics.js';
import {interval} from './sample.js';

const ALL = {right: 23, wrong: 0, several: 5, none: 39}, HOURS = {right: 3, wrong: 0, several: 1, none: 16};      // the ordinary hours are among the 67
const REST = Object.fromEntries(Object.keys(ALL).map(k => [k, ALL[k] - HOURS[k]]));
const FLOWN = [                                               // by how many of its fly-overs a plane explains
  {planes: 2, n: 35, right: 0, name: '2 or fewer', words: 'Two fly-overs or fewer: none of 35. With so little to go on, some wrong place nearly always fits as well.'},
  {planes: 3, n: 5, right: 2, name: '3', words: 'Three fly-overs: 2 of 5. Sometimes that is enough.'},
  {planes: 4, n: 27, right: 21, name: '4 or more', words: 'Four fly-overs or more: 21 of 27. For the other six it said that it wasn’t sure.'},
];
const ANSWERS = [
  ['right', 'Located, right', 'Located: one place stands alone. All 23 were right, within 750\u00a0m. Of the 20 ordinary hours it was 3.'],
  ['wrong', 'Located, wrong', 'Located, but wrong: none. It is the worst outcome, because it looks like a good answer. It didn’t happen here, but it can.'],
  ['several', 'Ambiguous', 'Ambiguous: the program has a place in mind, but another one comes close, or luck isn’t rare enough to be sure.'],
  ['none', 'Not located', 'Not located: luck does as well as the best place. It is still named, but only as a guess.'],
];
const [LEAST, MOST] = interval(3, 20).map(p => Math.round(p * 100));       // of 100 ordinary hours: 3 and 38
const GATHER = .42, DEAL = .7, FLY = .5, TURN = .26;          // seconds: into the heap, first mark to last, one mark's way, turning one over
const NEXT = .4, CROSS = .9;                                  // seconds from plane to plane, and for one to cross a field

// ---- the marks, drawn around 0, 0 and about 36 units tall
const sound = (g, i) => {                                     // turned over: a little piece of sound
  g.fillStyle = C.hear;
  g.beginPath();
  for (let k = 0; k < 6; k++) { const a = 4 + (i * 7 + k * k * 5 + k * 3) % 10; g.rect(k * 5 - 13.8, -a, 2.6, 2 * a); }
  g.fill();
};
const glow = document.createElement('canvas');
{
  glow.width = glow.height = 96;
  const g = glow.getContext('2d'), fade = g.createRadialGradient(48, 48, 0, 48, 48, 48);
  fade.addColorStop(0, '#ff6aa966'); fade.addColorStop(.5, '#ff6aa922'); fade.addColorStop(1, '#ff6aa900');
  g.fillStyle = fade; g.fillRect(0, 0, 96, 96);
}
export const FACES = {
  right: g => { g.drawImage(glow, -44, -48, 88, 88); pin(g, 0, 17); },
  several: g => pin(g, 0, 17, {hollow: true}),
  none: g => { g.globalAlpha *= .75; dot(g, 0, 0, 10, null, C.soft); },
};
const kinds = c => ['right', 'several', 'none'].flatMap(k => Array(c[k]).fill(k));
export const box = (g, x, y, w, h, color, alpha) => { g.save(); g.globalAlpha *= alpha; g.fillStyle = color; g.beginPath(); g.roundRect(x, y, w, h, 6); g.fill(); g.restore(); };
/** Words in several lines, no wider than max. */
export const wrapped = (g, words, x, y, max, size, align = 'left') => {
  let now = '';
  text(g, '', x, y, {size});                                  // sets the type, to measure with
  for (const word of words.split(' ')) {
    if (now && g.measureText(`${now} ${word}`).width > max) { text(g, now, x, y, {size, color: C.soft, align}); y += size + 4; now = word; } else now = now ? `${now} ${word}` : word;
  }
  text(g, now, x, y, {size, color: C.soft, align});
};

// ---- three ways to lay them out, for a stage of w x H. Each gives slots for the marks, {x, y, size, face, turn: when it is turned
// over}, zones to point at, {x, y, w, h, words}, and what stands behind and in front of the marks e seconds after the change.

/** Three fields. Planes cross them one after another, and only the last one of each field decides. */
function byPlanes(w, H) {
  const small = w < 560, m = small ? 10 : 28, gap = small ? 8 : 20, pad = small ? 7 : 14, top = small ? 108 : 124, foot = H - (small ? 84 : 104);
  let cell = 0, cols;
  for (let rows = 3; rows < 12; rows++) {                     // the shape that makes the marks largest
    const c = FLOWN.map(f => Math.max(2, Math.ceil(f.n / rows))), size = Math.min((w - 2 * m - 2 * gap - 6 * pad) / (c[0] + c[1] + c[2]), (foot - top - 2 * pad) / rows, 62);
    if (size > cell) { cell = size; cols = c; }
  }
  const spare = (w - 2 * m - 2 * gap - 6 * pad - cell * (cols[0] + cols[1] + cols[2])) / 3, sky = top - (small ? 20 : 26), low = foot + 24;
  const start = GATHER + DEAL + FLY * .5, slots = [];
  let x = m;
  const fields = FLOWN.map((f, j) => {
    const b = {...f, x, y: top, w: cols[j] * cell + 2 * pad + spare, h: foot - top, last: start + (f.planes - 1) * NEXT};
    for (let i = 0; i < f.n; i++) {
      const y = foot - pad - cell * (Math.floor(i / cols[j]) + .5);
      slots.push({x: x + pad + spare / 2 + cell * (i % cols[j] + .5), y, size: cell / 47, face: i < f.right ? 'right' : 'none', turn: b.last + CROSS * (low - y) / (low - sky)});
    }
    x += b.w + gap;
    return b;
  });
  const lane = (b, k) => b.x + b.w * (k + .5) / b.planes, height = (e, k) => mix(low, sky, clamp((e - start - k * NEXT) / CROSS, 0, 1));
  const behind = (g, e, over) => {
    text(g, 'Fly-overs that a plane explains', m + 2, small ? 22 : 30, {size: small ? 13 : 15, color: C.soft});
    for (const b of fields) {
      box(g, b.x, b.y, b.w, b.h, C.lift, b === over ? 1 : .55);
      text(g, b.name, b.x + b.w / 2, small ? 52 : 66, {size: small ? 20 : 27, head: true, align: 'center'});
      for (let k = 0; k < b.planes; k++) if (height(e, k) < foot) line(g, [[lane(b, k), foot], [lane(b, k), height(e, k)]], {color: C.know, width: small ? 1 : 1.5, alpha: .2});
      g.save();
      g.globalAlpha *= clamp((e - b.last - CROSS * .7) / .4, 0, 1);
      const mid = b.x + b.w / 2, big = small ? Math.min(25, w / 15) : 38;
      text(g, `${b.right} of ${b.n}`, mid, foot + (small ? 28 : 40), {size: big, head: true, align: 'center', color: b.right ? C.you : C.ink});
      text(g, 'located', mid, foot + (small ? 45 : 60), {size: small ? 12 : 14, color: C.soft, align: 'center'});
      g.restore();
    }
    const a = fields[0].x, z = fields[1].x + fields[1].w, y = foot + (small ? 55 : 73);
    line(g, [[a, y - 5], [a, y], [z, y], [z, y - 5]], {color: C.soft, width: 1, alpha: .7});
    text(g, 'most ordinary hours are here', (a + z) / 2, y + (small ? 17 : 20), {size: small ? 12 : 14, align: 'center'});
  };
  const front = (g, e) => {
    for (const b of fields) for (let k = 0; k < b.planes; k++) {
      const y = height(e, k);
      if (y < low) plane(g, lane(b, k), y, 0, {size: small ? 19 : Math.min(30, b.w / b.planes * .85), alpha: clamp((foot + 8 - y) / 20, 0, 1)});
    }
  };
  return {slots, zones: fields, behind, front};
}

/** A row for each answer. The ordinary hours stand in a band of their own at the right. */
function byAnswer(w, H) {
  const small = w < 640, m = small ? 12 : 28, names = small ? 0 : w < 900 ? 158 : 190, pad = small ? 8 : 18, gap = small ? 10 : 24, count = small ? 0 : 46;
  const top = small ? 86 : 104, foot = H - (small ? 62 : w < 1000 ? 54 : 34), above = small ? 21 : 0, none = small ? 0 : 30, space = small ? 7 : 14;
  const lines = (k, a, b) => Math.max(Math.ceil(REST[k] / a), Math.ceil(HOURS[k] / b));
  let cell = 0, per;
  for (let a = 6; a < 15; a++) for (let b = 3; b < 10; b++) {
    const all = ANSWERS.reduce((n, [k]) => n + lines(k, a, b), 0);
    const size = Math.min((w - 2 * m - names - gap - 2 * pad - count) / (a + b), (foot - top - none - 4 * above - 3 * space) / all);
    if (size > cell) { cell = size; per = [a, b]; }
  }
  const band = {w: 2 * pad + count + per[1] * cell}, left = m + names, slots = [], zones = [];
  band.x = w - m - band.w;
  let y = top;
  for (const [k, name, words] of ANSWERS) {
    const tall = lines(k, ...per) * cell || none;
    for (const [n, x, cols] of [[REST[k], left, per[0]], [HOURS[k], band.x + pad, per[1]]]) {
      for (let i = 0; i < n; i++) slots.push({x: x + cell * (i % cols + .5), y: y + above + cell * (Math.floor(i / cols) + .5), size: cell / 47, face: k});
    }
    zones.push({k, name, words, x: m - 8, y: y - 3, w: w - 2 * m + 16, h: above + tall + 6, mid: y + Math.min(cell, tall) / 2 + 6});
    y += above + tall + space;
  }
  const side = band.x + pad, note = small ? 12 : 14;
  const behind = (g, e, over) => {
    box(g, band.x, 8, band.w, H - 16, C.lift, .55);
    if (over) box(g, over.x, over.y, over.w, over.h, C.hearDim, .35);
    for (const [x, n, of, words, max] of [[m, ALL.right, 67, 'recordings located, none wrong', w], [side, HOURS.right, 20, 'ordinary hours among them', band.w - pad]]) {
      const wide = text(g, String(n), x, small ? 42 : 56, {size: small ? 29 : 44, head: true, color: C.you});
      text(g, ` of ${of}`, x + wide, small ? 42 : 56, {size: small ? 29 : 44, head: true});
      wrapped(g, words, x, small ? 59 : 80, max, small ? 12 : w < 900 ? 13 : 15);
    }
    for (const z of zones) {
      if (small) {
        const wide = text(g, String(ALL[z.k]), m, z.y + 17, {size: 13, bold: true});
        text(g, z.name, m + wide + 6, z.y + 17, {size: 13, color: C.soft});
        text(g, String(HOURS[z.k]), side, z.y + 17, {size: 13, bold: true});
      } else {
        text(g, String(ALL[z.k]), m + 38, z.mid + 3, {size: 28, head: true, align: 'right'});
        text(g, z.name, m + 50, z.mid, {size: w < 900 ? 13 : 15});
        text(g, String(HOURS[z.k]), w - m - pad, z.mid + 3, {size: 28, head: true, align: 'right'});
      }
    }
    wrapped(g, `most of these ${small ? '' : '47 '}were picked because enough planes passed`, left, foot + 16, band.x - left - 12, note);
    wrapped(g, 'picked without looking at the planes', side, foot + 16, band.w - 2 * pad, note);
  };
  return {slots, zones, behind};
}

/** The twenty ordinary hours by themselves, and what they say about a hundred others. The other 47 of the 67 wait at the lower edge. */
function ordinary(w, H) {
  const small = w < 560, short = w < 900, m = small ? 14 : 34, W = w - 2 * m, cols = small ? 10 : 20, cell = W / cols, slots = [];
  const top = small ? 81 : Math.max(76, H * .25), foot = top + cell * 20 / cols;
  kinds(HOURS).forEach((face, i) => slots.push({x: m + cell * (i % cols + .5), y: top + cell * (Math.floor(i / cols) + .5), size: Math.min(1.2, cell / 44), face}));
  const each = small ? 24 : 47, tiny = W / each, shelf = H - (small ? 38 : 28), per = small ? 25 : 50, step = W / per, y = H * (small ? .6 : .655);
  for (let i = 0; i < 47; i++) slots.push({x: m + tiny * (i % each + .5), y: shelf + Math.floor(i / each) * 20, size: Math.min(.5, tiny / 34), face: 'aside'});
  const behind = g => {
    const base = small ? 40 : 58, type = small ? 13 : 15, big = {size: small ? 34 : 48, head: true}, under = {size: 13, color: C.soft, align: 'center'};
    const a = text(g, String(HOURS.right), m, base, {...big, color: C.you}), b = text(g, ' of 20', m + a, base, big);
    const words = `ordinary hours located, none wrong${short ? '' : '. They were picked without looking at the planes.'}`;
    text(g, words, small ? m : m + a + b + 18, small ? base + 20 : base, {size: type, color: C.soft});
    if (small) text(g, '1 more was ambiguous, 16 not located', m, foot + 16, {size: 12, color: C.soft});
    else { text(g, '1 ambiguous', m + cell * 3.5, foot + 14, under); text(g, '16 not located', m + cell * 12, foot + 14, under); }
    const wide = text(g, 'Of 100 such hours it would find', m, y - (small ? 40 : 24), {size: type});
    text(g, `anything from about ${LEAST} to ${MOST}`, small ? m : m + wide + 8, y - (small ? 20 : 24), {size: type, bold: true, color: C.you});
    for (let i = 0; i < 100; i++) {
      const sure = i < LEAST, may = i < MOST;
      g.globalAlpha = sure ? 1 : may ? .5 : .32;
      dot(g, m + step * (i % per + .5), y + step * Math.floor(i / per), Math.min(6, step * .33), may ? C.you : C.soft);
    }
    g.globalAlpha = 1;
    const others = small ? 'the other 47, most picked for their planes' : 'The other 47 stand aside. Most of them were picked because enough planes passed.';
    text(g, others, m, shelf - 17, {size: small ? 12 : 13, color: C.soft});
  };
  return {slots, zones: [], behind};
}

const VIEWS = {                                               // words: under the picture; say: the picture itself, for people who can't see it
  planes: {
    lay: byPlanes,
    words: 'Where planes explain four or more of the fly-overs, it usually finds the place. With two or fewer it never did. '
      + 'Most hours have too few small planes near by: of 20 ordinary ones it found 3.',
    say: 'Recordings sorted by how many fly-overs a plane explains. Two or fewer: none of 35 located. Three: 2 of 5. Four or more: 21 of 27. '
      + 'Most ordinary hours have three or fewer: of 20 of them it located 3.',
  },
  answers: {
    lay: byAnswer,
    words: 'It named a place for 23 of the 67, and all 23 were right, within 750\u00a0m. Of the 20 ordinary hours it found 3. '
      + 'In 7 of the 44 others the right place came first, but it wasn’t sure enough to say “located”.',
    say: '67 recordings sorted by answer: 23 located and right, none located and wrong, 5 ambiguous, 39 not located. '
      + 'The 20 ordinary hours among them: 3 located and right, none wrong, 1 ambiguous, 16 not located.',
  },
  hours: {
    lay: ordinary,
    words: 'We picked these 20 hours without looking at which planes flew by. So they show what to expect when you put a recorder outside. '
      + `3 of 20 is a rough number: the true share could be anything from about ${LEAST} to ${MOST} in 100.`,
    say: 'The 20 ordinary hours by themselves: 3 located and right, 1 ambiguous, 16 not located. '
      + `The true share could be anything from about ${LEAST} to ${MOST} in 100.`,
  },
};
const SORTS = [['planes', 'By planes'], ['answers', 'By answer'], ['hours', 'Only the ordinary hours']];
const NOTE = 'A plane that passes twice makes two fly-overs. Right means within 2\u00a0km of the microphone. '
  + 'The marks are mixed before every change: they stand for the numbers, not for particular recordings.';

export default function mount(root) {
  let view = 'planes', old = null, over = null, t0 = 0, size = '', plan = {}, begun = calm.matches;
  const next = random(67), host = h('div');
  // Which mark goes to which slot, and where it lies in the heap: other ones after every change.
  const mixed = () => Array.from({length: 67}, (_, i) => [next(), i]).sort((p, q) => p[0] - q[0]).map(p => p[1]);
  const heaped = () => Array.from({length: 67}, () => [clamp(next.normal(), -2.4, 2.4), clamp(next.normal(), -1.6, 1.6) * .6]);
  let deal = mixed(), before = deal, heap = heaped();
  root.append(host);
  addEventListener('beforeprint', () => { begun = true; t0 = -1e9; });           // on paper everything has happened
  const s = stage(host, {ratio: 2.45, narrow: .8, draw, label: ''});

  function draw(g, w, H, t) {
    if (size !== `${w} ${H}`) { size = `${w} ${H}`; plan = Object.fromEntries(Object.entries(VIEWS).map(([k, v]) => [k, v.lay(w, H)])); }
    const e = calm.matches ? 1e9 : begun ? t - t0 : 0, now = plan[view], was = plan[old], spread = Math.min(w * .11, H * .16), small = w < 560 ? .55 : .85;
    const lies = i => [w / 2 + heap[i][0] * spread, H * .56 + heap[i][1] * spread];
    if (was && e < GATHER) {                                  // back into the heap
      const u = ease(e / GATHER);
      g.save(); g.globalAlpha = clamp(1 - 1.6 * u, 0, 1); was.behind(g, 1e9); was.front?.(g, 1e9); g.restore();
      heap.forEach((_, i) => {
        const a = was.slots[before[i]], [x, y] = lies(i);
        mark(g, i, a.face, mix(a.x, x, u), mix(a.y, y, u), mix(a.size, small, u), 1 - clamp(2 * u, 0, 1));
      });
      return;
    }
    let end = 0;
    g.save(); g.globalAlpha = was && !calm.matches ? clamp((e - GATHER) / .3, 0, 1) : 1; now.behind(g, e, over); g.restore();
    heap.forEach((_, i) => {                                  // and out of it again
      const b = now.slots[deal[i]], [x, y] = lies(i), start = GATHER + i / 67 * DEAL, u = 1 - (1 - clamp((e - start) / FLY, 0, 1)) ** 3, turn = b.turn ?? start + FLY + .1;
      mark(g, i, b.face, mix(x, b.x, u), mix(y, b.y, u), mix(small, b.size, u), clamp((e - turn) / TURN, 0, 1));
      end = Math.max(end, turn + TURN);
    });
    now.front?.(g, e);
    if (e > end + .6) s.pause();
  }
  /** One mark: v goes from 0, turned over, to 1, its face. Those that stand aside only grow dim. */
  function mark(g, i, face, x, y, size, v) {
    const aside = face === 'aside';
    g.save();
    g.translate(x, y);
    g.scale(size * (aside ? 1 : Math.abs(Math.cos(Math.PI * v))), size);
    if (aside) g.globalAlpha *= 1 - .6 * v;
    if (aside || v < .5) sound(g, i); else FACES[face](g);
    g.restore();
  }

  const say = says();
  root.append(tells(say),
    row(choice({label: 'Sort the 67 recordings', value: view, options: SORTS, change: to})),
    h('figcaption', {}, NOTE));
  function to(name) {
    old = view; before = deal;
    view = name; deal = mixed(); heap = heaped();
    over = null; begun = true;
    t0 = s.t;
    show();
    if (calm.matches) s.redraw(); else s.play();
  }
  function show() {
    say.set((over || VIEWS[view]).words);
    s.say(VIEWS[view].say);
  }
  s.hover((x, y) => {
    const z = x === null ? null : plan[view].zones.find(b => x >= b.x && x <= b.x + b.w && y >= b.y && y <= b.y + b.h) || null;
    if (z !== over) { over = z; show(); }
  });
  show();
  if (!begun) new IntersectionObserver((all, me) => {
    if (!all.some(e => e.isIntersecting)) return;
    me.disconnect();
    if (!begun) { begun = true; t0 = s.t; s.play(); }
  }, {threshold: .35}).observe(host);
}
