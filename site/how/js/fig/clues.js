// Wrong places, and luck: each has the same small chance to match an extra plane. How many are left after one, two,
// three planes, and how much evidence that takes when many places are tried.
import {stage, C, text, line, dot} from '../lib/stage.js';
import {row, slider, button, tries, readout, h} from '../lib/ui.js';
import {random} from '../lib/physics.js';
import {json} from '../lib/data.js';

const MOST = 10000, PLANES = 5;

export default async function mount(root) {
  const {spots, chance, bar} = await json('luck.json');
  const now = {n: spots.length - 1, one: 1 / chance, m: 1}, tally = {rolls: 0, hit: 0};
  let seed = 4, dice = null;

  const roll = () => {                                        // one number for each place and plane: a match when it is below p
    const r = random(seed++);
    dice = Float32Array.from({length: MOST * PLANES}, r);
  };
  const lucky = i => { let k = 0; for (let j = 0; j < now.m; j++) k += dice[i * PLANES + j] * now.one < 1; return k; };   // how many it matches
  const passed = () => { let k = 0; for (let i = 0; i < now.n; i++) k += lucky(i) === now.m; return k; };
  const expected = () => now.n / now.one ** now.m, any = () => -Math.expm1(now.n * Math.log1p(-(now.one ** -now.m)));

  const box = h('div');
  root.classList.add('hold');
  root.append(box);
  const s = stage(box, {ratio: 2.4, narrow: .92, draw});

  function draw(g, w, hh) {
    const small = w < 560, side = small ? 14 : 26, split = w * (small ? .6 : .68), top = small ? 54 : 46;
    field(g, {x: side, y: top, w: split - side, h: hh - top - side}, small);
    tower(g, {x: split + (small ? 18 : w < 900 ? 40 : 64), y: top, w: small ? 50 : w < 900 ? 94 : 118, h: hh - top - 48}, w - side, small);
  }

  // one dot for each wrong place: dim, brighter when some of the planes match, pink when all of them do
  function field(g, F, small) {
    let size = Math.min(84, Math.sqrt(F.w * F.h / now.n));
    while (Math.floor(F.w / size) * Math.floor(F.h / size) < now.n) size *= .99;
    let cols = Math.floor(F.w / size);
    for (let c = cols; c > cols * .7 && Math.ceil(now.n / c) * size <= F.h; c--) if (now.n % c === 0) { cols = c; break; }   // full rows if they fit
    const x0 = F.x + (F.w - Math.min(cols, now.n) * size) / 2, y0 = F.y + (F.h - Math.ceil(now.n / cols) * size) / 2;
    const big = [];
    let some = 0;
    for (let i = 0; i < now.n; i++) {
      const x = x0 + (i % cols + .5) * size, y = y0 + (Math.floor(i / cols) + .5) * size, k = lucky(i);
      if (k === now.m) { big.push([x, y]); continue; }
      some += k > 0;
      g.fillStyle = k ? '#ffffffa8' : '#ffffff2c';
      if (size > 7) dot(g, x, y, size * .3, g.fillStyle);
      else g.fillRect(x - size * .3, y - size * .3, size * .6, size * .6);
    }
    for (const [x, y] of big) dot(g, x, y, Math.max(big.length < 300 ? 3.5 : 0, size * .34), C.you, size > 7 ? C.ink : null);
    const a = text(g, `${num(now.n)} wrong places`, F.x, small ? 22 : 26, {color: C.soft});
    text(g, `${num(big.length)} lucky`, small ? F.x : F.x + F.w, small ? 41 : 26, {color: C.you, bold: true, align: small ? 'left' : 'right'});
    if (now.m > 1 && F.w - a > 250) text(g, `${num(some)} match some planes`, F.x + a + (F.w - a) / 2 - 20, 26, {color: C.ink, align: 'center'});
  }

  // the evidence of every match, stacked, and the height so many places ask for
  function tower(g, T, right, small) {
    const need = Math.log(now.n / bar), each = Math.log(now.one), total = each * now.m;
    const base = T.y + T.h, Y = v => base - v / Math.max(14, total * 1.03) * T.h;
    text(g, 'Evidence', T.x, small ? 22 : 26, {color: C.soft});
    g.fillStyle = C.faint; g.fillRect(T.x, T.y, T.w, T.h);
    for (let k = 0; k < now.m; k++) {
      const top = Y(each * (k + 1)), high = Y(each * k) - top;
      g.fillStyle = C.ink; g.fillRect(T.x, top + 1, T.w, high - 2);
      const words = `${small ? '' : `plane ${k + 3}: `}${each.toFixed(2)}`;
      if (high > 17) text(g, words, T.x + T.w / 2, top + high / 2, {size: 12, color: C.bg, align: 'center', base: 'middle', bold: true});
    }
    line(g, [[T.x - 7, Y(need)], [Math.min(right, T.x + T.w + 74), Y(need)]], {color: C.you, width: 3});
    text(g, 'needed', T.x + T.w + (small ? 7 : 10), Y(need) - 8, {size: 12, color: C.you, bold: true});
    text(g, need.toFixed(1), T.x + T.w + (small ? 7 : 10), Y(need) + 19, {size: small ? 14 : 16, color: C.you, bold: true});
    text(g, `${total.toFixed(1)} is ${total >= need ? '' : 'not '}enough`, T.x, base + 24, {bold: true, size: small ? 12 : 13});
  }

  const num = v => v.toLocaleString('en-GB');
  const n = slider({label: 'Wrong places tried', min: 1, max: 4, step: .01, value: Math.log10(now.n), write: () => num(now.n), change: v => set({n: Math.round(10 ** v)})});
  const p = slider({label: 'One match by luck', min: Math.log10(2), max: 3, step: .01, value: Math.log10(now.one),
    write: () => `1 in ${num(Math.round(now.one))}`, change: v => set({one: 10 ** v})});
  const m = slider({label: 'Extra planes that must match', min: 1, max: PLANES, step: 1, value: 1, write: v => String(v), change: v => set({m: v})});
  const mean = readout('Lucky ones expected', 'you'), some = readout('At least one'), note = h('figcaption', {'aria-live': 'polite'});
  root.append(row(n, p, m), h('div', {class: 'readouts'}, mean, some), row(button('Roll again', () => again(1), {main: true}), button('Roll 100 times', () => again(100))), tries([
    ['Our run: one plane', () => set({n: spots.length - 1, one: 1 / chance, m: 1})],
    ['A second plane', () => set({n: spots.length - 1, one: 1 / chance, m: 2})],
    ['The same, 3,000 places', () => set({n: 3000, one: 1 / chance, m: 2})],
    ['One clue that luck rarely passes', () => set({n: spots.length - 1, one: 1000, m: 1})],
  ]), note);

  function set(change) {
    Object.assign(now, change);
    tally.rolls = tally.hit = 0;
    show();
  }
  function again(times) {
    for (let i = 0; i < times; i++) { roll(); tally.rolls++; tally.hit += passed() > 0; }
    show();
  }
  function show() {
    n.value = Math.log10(now.n); p.value = Math.log10(now.one); m.value = now.m;
    const e = expected(), k = passed(), what = now.m > 2 ? `all ${now.m} planes by luck` : now.m > 1 ? 'both planes by luck' : 'by luck';
    mean.set(e >= 10 ? num(Math.round(e)) : e >= .995 ? e.toFixed(1) : e >= .01 ? e.toFixed(2) : 'under 0.01', 'on average');
    some.set(any() > .995 ? 'over 99 %' : any() < .01 ? 'under 1 %' : `${(any() * 100).toFixed(0)} %`, 'of all rolls');
    const words = `${k ? `${num(k)} of ${num(now.n)} wrong places match${k > 1 ? '' : 'es'}` : 'No wrong place matches'} ${what} in this roll.`
      + (tally.rolls > 1 ? ` At least one did in ${tally.hit} of your ${tally.rolls} rolls.` : ' The dice are made up. The numbers to start with are those of our run.');
    if (note.textContent !== words) note.textContent = words;
    s.say(`${now.n} wrong places as dots. ${words}`);
    s.redraw();
  }
  roll();
  show();
}
