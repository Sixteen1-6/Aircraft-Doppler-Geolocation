// Why the hum clock adds up twelve multiples of the grid's pitch: several that are lost in noise, each by itself, find the
// start together. First the twelve, each to be switched on or off; then their sum, with the line of the grid on it; below
// that the evidence along this line, summed from left to right, at the right start and at forty others.
import {stage, calm, C, text, line, dot, colour, lut} from '../lib/stage.js';
import {row, button, tries, tells, says, readout, h} from '../lib/ui.js';
import {clamp, median, random} from '../lib/physics.js';
import {HOUR, DAY, NEED, along, loadParts, pitch, prepare, search} from './hum-match.js';

const COUNT = ['', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve'];
const INK = lut([[0, 7, 30, 63], [1, 128, 187, 255]]), RIGHT = 10;            // seconds: a start this close is the right one
const PICKED = [180, 720];                                                    // hertz: alone each gives a wrong start, together the right one
const time = s => new Date(Math.round(s) * 1000).toISOString().slice(11, 19);

export default async function mount(root) {
  const {parts, lines, known} = await loadParts(), grid = lines.east, {w: W, h: H, reach, fine} = parts[0], r = random(5);
  const others = Array.from({length: 200}, () => r.between(0, DAY - HOUR)).filter(s => Math.abs(s - known) > 600).slice(0, 40);
  const add = list => {
    const sum = new Float32Array(W * H);
    for (const p of list) p.px.forEach((v, i) => { sum[i] += v; });
    return prepare(sum, W, H, reach, fine);
  };
  /** Evidence as a picture: what lies half a usual size above the average begins to glow. */
  const paint = ({v}) => {
    const size = Math.sqrt(v.reduce((a, b) => a + b * b, 0) / v.length) || 1;
    return colour(Uint8Array.from(v, x => 255 * clamp((x / size - .5) / 3.5, 0, 1)), W, H, INK);
  };
  for (const p of parts) {
    const strip = add([p]), [e, usual] = along(strip, grid, known);
    p.hertz = p.m * 60;
    p.clear = e.reduce((a, b) => a + b, 0) / usual;           // how plainly it shows the line at the right start
    p.box = h('input', {type: 'checkbox', checked: PICKED.includes(p.hertz)});
    p.box.addEventListener('change', () => { halt(); update(); });
    p.tile = h('label', {}, p.box, paint(strip), h('span', {}, `${p.hertz} Hz`));
  }
  parts.sort((a, b) => a.clear - b.clear);

  // ---- the sum
  let now = null, timer = 0;
  /** The evidence added up along the line that begins at start. */
  const climb = (strip, start) => {
    const [e, usual] = along(strip, grid, start);
    let sum = 0;
    return Array.from(e, x => (sum += x) / usual);
  };
  function update() {
    const on = parts.filter(p => p.box.checked), strip = add(on);
    now = {on, picture: paint(strip)};
    if (on.length) {
      const found = search(strip, grid), {mid, size} = found, faint = others.map(s => climb(strip, s));
      const shared = Array.from({length: W}, (_, k) => median(faint.map(f => f[k]))), last = shared[W - 1];    // a loud moment lifts every start alike
      const level = f => f.map((x, k) => (x - shared[k] + (last - mid) * (k + 1) / W) / size);                // at the end this is the fit
      Object.assign(now, found, {pink: level(climb(strip, known)), faint: faint.map(level)});
    }
    tell();
    s.redraw();
  }
  /** The ones that are switched on, in words. */
  function who() {
    const {on} = now, n = on.length, names = on.map(p => p.hertz).sort((a, b) => a - b);
    if (n === 12) return 'All twelve';
    if (n > 3) return on[n - 1] === parts[n - 1] ? `The ${COUNT[n]} faintest` : `These ${COUNT[n]}`;
    return `${names.slice(0, -1).join(', ')}${n > 1 ? ' and ' : ''}${names.at(-1)} Hz`;
  }

  // ---- the drawing
  const box = h('div'), legend = h('legend', {}, 'The twelve multiples in our hour, the faintest first. Switch them on and off.');
  root.append(h('fieldset', {class: 'tiles'}, legend, ...parts.map(p => p.tile)), box);
  const s = stage(box, {ratio: 2.6, narrow: 1, draw, label: ''});
  function draw(g, w, hh) {
    const small = w < 560, x = small ? 10 : 22, right = w - x, y1 = 32, h1 = (hh - 32 - 34 - 14) * .4, y2 = y1 + h1 + 34, h2 = hh - y2 - 14, soft = {size: 13, color: C.soft};
    const X = k => x + (k + .5) / W * (right - x), Y = m => y1 + h1 / 2 - m / (H * fine) * h1, Z = v => y2 + h2 - (v + 4.5) / 21 * h2;
    text(g, now.on.length ? `${who()} ${now.on.length > 1 ? 'added up' : 'alone'}, and the line of the grid` : 'Nothing added up yet', x, y1 - 10, soft);
    g.imageSmoothingEnabled = true;
    g.drawImage(now.picture, x, y1, right - x, h1);
    g.save();
    g.beginPath(); g.rect(x, y1, right - x, h1); g.clip();
    line(g, Array.from({length: W}, (_, k) => [X(k), Y(pitch(grid, known + 16 + 8 * k))]), {color: C.know, width: 1.3, alpha: .85});
    g.restore();
    text(g, small ? 'Evidence along the line, summed from the left' : 'The evidence along the line, summed from left to right', x, y2 - 10, soft);
    line(g, [[x, Z(0)], [right, Z(0)]], {color: C.line, width: 1});
    if (!now.on.length) return;
    const luck = Z(now.luck.fit), high = {size: 12, color: C.soft, halo: C.bg}, mid = Math.round(W * (small ? .5 : .62));
    for (const f of now.faint) line(g, f.map((v, k) => [X(k), Z(v)]), {color: C.soft, width: 1, alpha: .28});
    line(g, [[x, luck], [right, luck]], {color: C.soft, width: 1, dash: [3, 5]});
    line(g, now.pink.map((v, k) => [X(k), Z(v)]), {color: C.you, width: 2.5});
    dot(g, X(W - 1), Z(now.pink[W - 1]), 5, C.you, C.ink);
    text(g, small ? 'forty other starts' : 'forty other starts of that day', x + 6, Z(-4.2), high);
    text(g, small ? 'luck' : 'as far as luck gets', x + 6, luck - 6, high);
    text(g, 'the right start', X(mid) - 8, Math.min(Z(now.pink[mid]) - 12, luck - 8), {...high, size: 13, bold: true, color: C.you, align: 'right'});
  }

  // ---- in words
  const say = says(), at = readout('The best start'), ahead = readout('Ahead of the next by');
  function tell() {
    const {on, best, lead} = now, right = best && Math.abs(best.s - known) <= RIGHT, one = on.length === 1;
    at.set(best ? time(best.s) : '–', best ? right ? 'the right one' : 'wrong' : '');
    ahead.set(best ? lead.toFixed(1) : '–', `${NEED} is asked for`);
    const all = on.length && `${who()} ${one ? 'alone' : 'together'}`, find = one ? 'finds' : 'find';
    const what = !on.length ? 'Nothing is switched on. Choose one of the small pictures, or several.'
      : !right ? `${all} would give a wrong start. The pink line doesn’t get past luck.`
        : lead < NEED ? `${all} ${find} the right start, but the lead is too small for an answer.`
          : `${all} ${find} the right start, and the lead is large enough for an answer.`;
    say.set(what);
    s.say(`${what}${best ? ` Best start ${time(best.s)}, ahead of the next by ${lead.toFixed(1)}.` : ''}`);
  }

  // ---- hands
  const halt = () => { clearInterval(timer); timer = 0; };
  const only = f => () => { halt(); parts.forEach((p, i) => { p.box.checked = f(p, i); }); update(); };
  const all = only(() => true);
  root.append(tells(say, at, ahead), row(button('Add them one by one', () => {
    if (calm.matches) { all(); return; }
    only((p, i) => i === 0)();
    timer = setInterval(() => {
      const next = parts.find(p => !p.box.checked);
      if (next) { next.box.checked = true; update(); } else halt();
    }, 900);
  }, {main: true})), tries([
    ['180 and 720 Hz', only(p => PICKED.includes(p.hertz))],
    ['The five faintest', only((p, i) => i < 5)],
    ['All twelve', all],
  ]), h('figcaption', {}, 'On the line of the Eastern grid. The pitch is cut into coarser steps than above, so the numbers differ a little. ',
    'The two that are switched on at first were picked for this page, because they show it well.'));
  update();
}
