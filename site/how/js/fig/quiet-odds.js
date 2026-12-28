// What one silent plane costs. Two places that were equally likely, with a hundred recordings at each. Ours has no line, so all those that
// have one are out, and what is left says how much less likely the place with the plane is. Its logarithm is the price.
import {stage, C, text, line, dot, axes} from '../lib/stage.js';
import {row, slider, readout, says, tells, h} from '../lib/ui.js';
import {clamp} from '../lib/physics.js';
import {json} from '../lib/data.js';

const MOST = 97;                                              // of 100: how many are heard at best
const price = n => -Math.log(1 - n / 100);
// Silent planes from the bills above: the rank of the place, the type, and how the curve calls it. Of several, the one that is heard least.
const FAMOUS = [[1, 'King Air 350', 'the King Air at the microphone'], [78, 'Pilatus PC-12', 'a PC-12 off Rhode Island'], [767, 'Cessna Caravan', 'a Caravan near New York']];

export default async function mount(root) {
  const {accounts} = await json('places.json');
  // [how many of 100 are heard, whose it is]
  const known = FAMOUS.map(([rank, type, words]) => [100 * accounts.find(a => a.rank === rank).silent.findLast(p => p[0] === type)[5], words]);
  let n = 95, P = null;

  const box = h('div');
  root.append(box);
  const s = stage(box, {ratio: 2.9, narrow: .82, draw, label: ''});
  function draw(g, w, hh) {
    const small = w < 560, gap = small ? 20 : 40, tile = small ? (w - 24 - gap) / 20 : Math.min((hh - 104) / 10, w / 42), wide = 10 * tile;
    const x0 = small ? 12 : 28, top = small ? 34 : 46;
    recordings(g, x0, top, tile, 'Place A: a plane passed', n, small);
    recordings(g, x0 + wide + gap, top, tile, 'Place B: none passed', 0, small);
    const x = small ? 44 : x0 + 2 * wide + gap + 86, y = small ? top + wide + 72 : 46, long = w - x - (small ? 16 : 30);
    P = axes(g, {
      x, y, w: long, h: hh - y - (small ? 46 : 58), tr: [0, 100], fr: [0, 3.8], xs: [0, 25, 50, 75, 100], ys: [0, 1, 2, 3],
      yName: 'Price, points', xName: 'Heard, of 100 planes like it',
    });
    line(g, Array.from({length: MOST + 1}, (_, i) => [i, price(i)]), {X: P.X, Y: P.Y, color: C.you, width: 2.5});
    line(g, [[MOST, price(MOST)], [100, price(MOST)]], {X: P.X, Y: P.Y, color: C.you, width: 2.5, dash: [2, 5]});
    known.forEach(([at, words], i) => {
      const a = P.X(at), b = P.Y(price(at)), high = P.Y(small || long < 330 ? 1.75 : 1.08), style = {size: 12, color: C.soft, halo: C.bg};
      if (!i) {                                                // it stands where the curve would run through its words, so they are higher up
        line(g, [[a, b - 6], [a, high + 6]], {width: 1, alpha: .5});
        (long < 230 ? words.split(/ (?=at)/) : [words]).reverse().forEach((part, n) => text(g, part, a - 4, high - 15 * n, style));
      } else if (!small && a - 11 - 6.2 * words.length > x) text(g, words, a - 11, b + 4, {...style, align: 'right'});
      dot(g, a, b, 4, C.ink, C.bg);
    });
    dot(g, P.X(n), P.Y(price(n)), 8, C.you, C.ink);
  }
  /** A hundred recordings from one place: with a line where the plane is heard, and empty where it isn't. */
  function recordings(g, x, y, tile, name, heard, small) {
    const size = small ? 12 : 14;
    text(g, name, x, y - (small ? 10 : 13), {size, bold: true});
    for (let i = 0; i < 100; i++) {
      const a = x + i % 10 * tile, b = y + Math.floor(i / 10) * tile, d = tile - (small ? 2 : 3), out = i < heard;
      g.fillStyle = out ? '#0d2c57' : C.soft;
      g.beginPath(); g.roundRect(a, b, d, d, small ? 2 : 3); g.fill();
      if (out) line(g, [[.14, .3], [.38, .34], [.62, .64], [.86, .7]].map(([p, q]) => [a + p * d, b + q * d]), {color: C.hear, width: small ? 1 : 1.5, alpha: .75});
    }
    text(g, small ? `${100 - heard} have no line` : `${100 - heard} of 100 without a line`, x, y + 10 * tile + (small ? 16 : 21), {size, color: C.soft});
  }

  const say = says(), less = readout('Place A is less likely', 'you'), cost = readout('So the plane costs', 'you');
  const often = slider({label: 'Of 100 planes that pass like it, one hears', min: 0, max: MOST, step: 1, value: n, kind: 'hear', change: v => { n = v; show(); }});
  s.handle({
    at: () => P ? [P.X(n), P.Y(price(n))] : [0, 0], hint: true, size: 52, cursor: 'ew-resize', label: 'How many are heard, of 100', value: () => say.textContent,
    move: x => { n = often.value = Math.round(clamp(P.T(x), 0, MOST)); show(); },
    nudge: d => { n = often.value = clamp(n + d, 0, MOST); show(); },
  });
  root.append(tells(say, less, cost), row(often), h('figcaption', {}, 'Before the recording was heard, both places were equally likely. '
    + 'The light squares are the recordings that could be ours, because ours has no line for this plane.'));
  function show() {
    const times = 100 / (100 - n), words = times < 9.95 ? times.toFixed(1).replace('.0', '') : String(Math.round(times));
    less.set(`${words} times`);
    cost.set(`${price(n).toFixed(1)} points`, `ln ${words}`);
    say.set(n < 30 ? 'One doesn’t expect to hear a plane like this. So it means little that nobody did, and the plane is nearly free.'
      : n < MOST ? `If place A were the right one, ${n > 75 ? 'only ' : ''}${100 - n} of 100 recordings would have no line for this plane. At place B all 100 would have none.`
      : 'More than 97 of 100 are never heard, even right overhead. That is why no silent plane costs more than 3.5 points.');
    s.say(`Two times a hundred recordings, and the price of a silent plane against how often it is heard. ${say.textContent}`);
    s.redraw();
  }
  show();
}
