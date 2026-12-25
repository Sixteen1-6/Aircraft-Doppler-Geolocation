// The 67 recordings of the blind test, asked again with clues: the state, the hum, the birds. Each clue sweeps over the marks and turns
// those whose answer it changes. The marks stand for the totals and for nothing else.
import {stage, C, calm, text, line, pin} from '../lib/stage.js';
import {row, choice, says, tells, readout, h} from '../lib/ui.js';
import {clamp, mix, ease} from '../lib/physics.js';
import {FACES, box, wrapped} from './results.js';

const KINDS = [
  {n: 27, name: 'like those it was built with', words: '27 recordings like those that the program and the hum clock were built with: 25 to 40 minutes by day, by volunteers of the Eclipse Soundscapes project.'},
  {n: 20, name: 'from other recorders', words: '20 recordings from other recorders, places and years: quiet places, streets, a city park, the coast and the mountains.'},
  {n: 20, name: 'ordinary hours', words: '20 ordinary hours, from other recorders too. We picked them without looking at the planes, so they show what to expect when you put a recorder outside.'},
];
// Of each kind: how many were located, all of them right, and how many were ambiguous. No answer named a wrong place.
const TOLD = {
  date: {name: 'Only the date', from: 'With nothing but the date', found: [[7, 3], [13, 1], [3, 1]], clues: []},
  state: {name: 'The state', from: 'With the right state', found: [[9, 7], [14, 1], [3, 1]], clues: ['state']},
  hum: {name: 'The hum', from: 'With the hum', found: [[12, 3], [14, 1], [3, 3]], clues: ['hum']},
  birds: {name: 'The birds', from: 'With the birds', found: [[8, 4], [13, 1], [3, 2]], clues: ['birds']},
  both: {name: 'Hum and birds', from: 'With the hum and the birds', found: [[13, 2], [14, 1], [3, 5]], clues: ['hum', 'birds']},
  all: {name: 'All three', from: 'With all three', found: [[14, 5], [15, 3], [3, 2]], clues: ['state', 'hum', 'birds']},
};
const located = way => TOLD[way].found.map(([n]) => n), sum = v => v.reduce((a, b) => a + b, 0);
const FACE = {right: FACES.right, new: g => { FACES.right(g); pin(g, 0, 17, {edge: C.ink}); }, several: FACES.several, none: FACES.none};
const faces = way => KINDS.flatMap(({n}, j) => {              // the marks of the three kinds one after another
  const [right, several] = TOLD[way].found[j], before = TOLD.date.found[j][0];
  return Array.from({length: n}, (_, i) => i < before ? 'right' : i < right ? 'new' : i < right + several ? 'several' : 'none');
});
const BACK = .5, SWEEP = 1.7, APART = .5, TURN = .3, WIDE = 90;                // seconds: back to the date alone, one clue's way, from clue to clue, turning a mark; px beside the picture

// ---- the clues, on their way across at x, from y0 to y1; t: seconds
const UTAH = [[0, 0], [.53, 0], [.53, .2], [1, .2], [1, 1], [0, 1], [0, 0]];
const FLOCK = [[0, .5], [-26, .36], [-22, .66], [-52, .22], [-47, .81], [-80, .09], [-72, .94]];
const CLUES = {
  state(g, x, y0, y1) {
    const tall = (y1 - y0) * .86, w = tall * .76, y = y0 + (y1 - y0) * .07, at = UTAH.map(([a, b]) => [x + (a - 1) * w, y + b * tall]);
    g.save();
    g.globalAlpha *= .1; g.fillStyle = C.you; g.beginPath(); for (const p of at) g.lineTo(...p); g.fill();
    g.restore();
    line(g, at, {color: C.you, width: 2.5});
  },
  hum(g, x, y0, y1, t) {
    for (let k = 0; k < 4; k++) {
      const pts = [];
      for (let y = y0; y <= y1; y += 3) pts.push([x - k * 13 + Math.sin(y / 11 - t * 22 - k * .8) * 9 * Math.sin(Math.PI * (y - y0) / (y1 - y0)), y]);
      line(g, pts, {color: C.hear, width: 2.5, alpha: 1 - k * .26});
    }
  },
  birds(g, x, y0, y1, t) {
    FLOCK.forEach(([dx, at], i) => {
      const y = mix(y0, y1, at), up = 7 * Math.sin(t * 15 + i * 1.7) - 2, a = x + dx;
      g.save();
      g.strokeStyle = C.hear; g.lineWidth = 3; g.lineCap = g.lineJoin = 'round';
      g.beginPath(); g.moveTo(a - 15, y - up); g.quadraticCurveTo(a - 7, y - 5 - up * .3, a, y); g.quadraticCurveTo(a + 7, y - 5 - up * .3, a + 15, y - up); g.stroke();
      g.restore();
    });
  },
};

/** Three fields side by side, for a stage of w x H: where they are, and where each of the 67 marks stands. */
function lay(w, H) {
  const small = w < 560, m = small ? 10 : 28, gap = small ? 8 : 22, pad = small ? 7 : 16, top = small ? 88 : 104, foot = H - (small ? 58 : 82);
  let cell = 0, cols;
  for (let rows = 2; rows < 14; rows++) {                     // the shape that makes the marks largest
    const c = KINDS.map(({n}) => Math.max(2, Math.ceil(n / rows))), size = Math.min((w - 2 * m - 2 * gap - 6 * pad) / sum(c), (foot - top - 2 * pad) / rows, 58);
    if (size > cell) { cell = size; cols = c; }
  }
  const spare = (w - 2 * m - 2 * gap - 6 * pad - cell * sum(cols)) / 3, slots = [];
  let x = m;
  const fields = KINDS.map((k, j) => {
    const b = {...k, x, y: top, w: cols[j] * cell + 2 * pad + spare, h: foot - top};
    for (let i = 0; i < k.n; i++) slots.push({x: x + pad + spare / 2 + cell * (i % cols[j] + .5), y: foot - pad - cell * (Math.floor(i / cols[j]) + .5)});
    x += b.w + gap;
    return b;
  });
  return {small, top, foot, slots, fields, size: cell / 47};
}

export default function mount(root) {
  let way = 'date', old = 'date', over = null, t0 = -1e9, size = '', plan = null, begun = false;
  const host = h('div');
  root.append(host);
  addEventListener('beforeprint', () => { begun = true; way = pick.value; t0 = -1e9; show(); });              // on paper everything has happened
  const s = stage(host, {ratio: 2.5, narrow: .84, draw, label: ''});
  const start = k => (old === 'date' ? .1 : BACK) + k * APART, front = (w, e, k) => mix(-10, w + WIDE, (e - start(k)) / SWEEP);

  function draw(g, w, H, t) {
    if (size !== `${w} ${H}`) { size = `${w} ${H}`; plan = lay(w, H); }
    const {small, top, foot, slots, fields} = plan, {clues} = TOLD[way], still = calm.matches, e = still ? 1e9 : t - t0, last = clues.length - 1;
    const was = faces(old), base = faces('date'), now = faces(way), n0 = located('date'), n1 = located(way);
    const passed = x => last < 0 ? 0 : start(last) + SWEEP * (x + 10) / (w + WIDE + 10);                       // when the last clue has gone over this place
    fields.forEach((b, j) => {
      const mid = b.x + b.w / 2;
      box(g, b.x, b.y, b.w, b.h, C.lift, b.name === over?.name ? 1 : .55);
      text(g, String(b.n), mid, small ? 32 : 46, {size: small ? 24 : 32, head: true, align: 'center'});
      wrapped(g, b.name, mid, small ? 50 : 70, small ? b.w + 6 : b.w, small ? 12 : 15, 'center');
      const big = {size: small ? Math.min(24, w / 15) : 38, head: true}, u = clamp((e - passed(b.x + b.w)) / .3, 0, 1), y = foot + (small ? 28 : 42), more = clues.length > 0;
      const first = String(n0[j]), then = ` ${n1[j]}`, arrow = ' →', on = more ? ease(u) : 0;              // 7 → 13
      text(g, '', 0, 0, big);
      const a = g.measureText(first).width, c = g.measureText(arrow).width, d = g.measureText(then).width, x0 = mid - (a + on * (c + d)) / 2;
      text(g, first, x0, y, {...big, color: on > .5 ? C.soft : C.you});
      if (on > 0) { g.save(); g.globalAlpha *= on; text(g, arrow, x0 + a, y, {...big, color: C.soft}); text(g, then, x0 + a + c, y, {...big, color: C.you}); g.restore(); }
      text(g, `located of ${b.n}`, mid, foot + (small ? 46 : 63), {size: small ? Math.min(12, w / 26) : 14, color: C.soft, align: 'center'});
    });
    let end = 0;
    slots.forEach((b, i) => {
      const back = clamp(e / TURN, 0, 1), turn = passed(b.x) + (i * 7 % 5) * .03, v = clamp((e - turn) / TURN, 0, 1);
      let face = base[i], wide = 1;
      if (was[i] !== base[i] && back < 1 && e < turn) { wide = Math.abs(Math.cos(Math.PI * back)); if (back < .5) face = was[i]; }
      if (now[i] !== base[i] && v > 0) { wide = Math.abs(Math.cos(Math.PI * v)); if (v >= .5) face = now[i]; }
      const pop = face === 'new' ? 1 + .35 * (1 - clamp((e - turn - TURN) / .5, 0, 1)) * v : 1;
      g.save(); g.translate(b.x, b.y); g.scale(plan.size * pop * wide, plan.size * pop); FACE[face](g); g.restore();
      end = Math.max(end, turn + TURN + .6);
    });
    clues.forEach((clue, k) => {
      const x = front(w, e, k);
      if (x > -10 && x < w + WIDE) { g.save(); g.globalAlpha = .95; CLUES[clue](g, x, top - 4, foot + 4, t); g.restore(); }
    });
    if (e > Math.max(end, last < 0 ? 0 : start(last) + SWEEP) + .2) s.pause();
  }

  const say = says(), total = readout('Located', 'you'), usual = readout('Ordinary hours', 'you'), wrong = readout('Wrong places');
  const pick = choice({label: 'What the program was told', value: 'both', options: Object.entries(TOLD).map(([k, {name}]) => [k, name]), change: to});
  root.append(tells(say, total, usual, wrong), row(pick),
    h('figcaption', {}, 'A filled pin is a place that was found, and right. A white rim means only with the clue. Hollow pins are “ambiguous”, rings “not located”. The marks stand for the numbers, not for particular recordings.'));

  function to(name) {
    old = way; way = name; over = null; t0 = s.t;
    show();
    if (calm.matches) s.redraw(); else s.play();
  }
  function show() {
    const n = located(way), all = sum(n), more = all - sum(located('date')), own = n[0] - TOLD.date.found[0][0], {from} = TOLD[way];
    total.set(`${all} of 67`, more ? `${more} more` : 'with the date alone');
    usual.set('3 of 20', more ? 'as without' : '');
    wrong.set('0', '');
    const where = own === more ? ', made like those it was built with' : `: ${own} made like those it was built with, ${more - own} from other recorders`;
    const words = more ? `${from}, it found ${more} more${where}. Of the ordinary hours it still found 3.` : `${from}, the planes have to do it all. They gave away 23 of the 67 places, 3 of them from ordinary hours.`;
    say.set(over?.words || words);
    s.say(`${from}: ${KINDS.map((k, j) => `${n[j]} of ${k.n} ${k.name}`).join(', ')} located. All ${all} were right.`);
  }
  s.hover((x, y) => {
    const b = x === null || !plan ? null : plan.fields.find(b => x >= b.x && x <= b.x + b.w && y >= 0) || null;
    if (b !== over) { over = b; show(); }
  });
  const go = () => { if (!begun) { begun = true; to(pick.value); } };
  show();
  if (calm.matches) go();
  else new IntersectionObserver((all, me) => { if (all.some(e => e.isIntersecting)) { me.disconnect(); go(); } }, {threshold: .45}).observe(host);
}
