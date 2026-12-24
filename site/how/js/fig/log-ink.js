// The ten stamps of the flight log, each drawn in one ink. A stamp is 200 units wide, a wide one 420, and its middle is at 0, 0.
// White is where the ink leaves the paper free: the prints are laid over the paper by multiplying (.print in chapters.css).
import {mix, clamp} from '../lib/physics.js';

let ids = 0;                                                  // names for the parts of a drawing that others refer to
const DATE = '8 SEP 2026', INK = 'fill="currentColor" stroke="none"', PAPER = 'fill="#fff" stroke="none"', TAU = 2 * Math.PI;
const PLANE = 'M0 -13L2.4 -8L2.4 -4L14 0L14 3L2.2 2L1.6 8L6 11L6 13L0 12L-6 13L-6 11L-1.6 8L-2.2 2L-14 3L-14 0L-2.4 -4L-2.4 -8Z';
const PIN = 'M0 0C-5 -11 -12 -16 -12 -24A12 12 0 0 1 12 -24C12 -16 5 -11 0 0Z';
// The waves of the postmark are the real hum of that hour: how far the power grid was from 60 Hz, ten minutes in each line.
const HUM = ['LJGECB?:89?FKMOOLE=879<??<85115<AEJLJF', 'JMPMGA>?CECA@CHOROJE@<;=AEHJIC90*(+/48', '>@CFMUYWSQQPNH@;87889730/037;<<<==>AGM',
  'EJJF@?CGE;205;>>>?@@@@BDGJMNMLJGB<625>', '?IOQRQOMMLJGEEFFEDEEDC@:646:>?<9763.*)', '7:>??=>?BEGGEB?>===>@EIJGC???><=ADDDEJ'];

// ---- pieces
const n1 = x => +x.toFixed(1), at = (x, y, turn = 0, k = 1) => `transform="translate(${x} ${y}) rotate(${turn}) scale(${k})"`;
const line = (d, w = 3, more = '') => `<path d="${d}" stroke-width="${w}" ${more}/>`, fill = (d, how = INK, more = '') => `<path d="${d}" ${how} ${more}/>`;
const ring = (r, w, x = 0, y = 0) => `<circle cx="${x}" cy="${y}" r="${r}" stroke-width="${w}"/>`;
const spot = (r, x, y, how = INK) => `<circle cx="${x}" cy="${y}" r="${r}" ${how}/>`;
const poly = pts => `M${pts.map(p => p.map(n1).join(' ')).join('L')}Z`;
const disc = (r, x = 0, y = 0) => `M${x - r} ${y}a${r} ${r} 0 1 1 ${2 * r} 0a${r} ${r} 0 1 1 ${-2 * r} 0z`;
const box = (x, y, w, h, r) => {
  const bend = (dx, dy) => `a${r} ${r} 0 0 1 ${dx * r} ${dy * r}`;
  return `M${x + r} ${y}h${w - 2 * r}${bend(1, 1)}v${h - 2 * r}${bend(-1, 1)}h${2 * r - w}${bend(-1, -1)}v${2 * r - h}${bend(1, -1)}z`;
};
/** A plane whose wings are `span` wide. rim: a white edge, to set it off from the lines under it. */
const plane = (x, y, turn, span, rim = 0) => {
  const where = at(x, y, turn, span / 28), edge = `<path ${where} d="${PLANE}" fill="#fff" stroke="#fff" stroke-width="${56 * rim / span}"/>`;
  return (rim ? edge : '') + fill(PLANE, INK, where);
};
/** Only what of a drawing lies inside a shape. */
const inside = (shape, art) => { const id = `cut${++ids}`; return `<clipPath id="${id}"><path d="${shape}"/></clipPath><g clip-path="url(#${id})">${art}</g>`; };
const pin = (x, y, k, turn = 0) => fill(PIN, INK, at(x, y, turn, k)) + `<circle ${at(x, y, turn, k)} cy="-24" r="4.6" ${PAPER}/>`;
/** A line of words, in the middle of x (or beginning or ending there). */
const text = (words, y, size, {x = 0, gap = .07, side = 'middle', how = INK} = {}) => {
  const from = n1(x + {start: 0, middle: .5, end: 1}[side] * gap * size);                    // the gap after the last letter doesn't count
  return `<text x="${from}" y="${y}" font-size="${size}" letter-spacing="${n1(gap * size)}" text-anchor="${side}" ${how}>${words}</text>`;
};
/** Words on a circle round x, y: over the top, or below it (low) and still the right way up. */
const bow = (words, r, size, {low = false, gap = .1, x = 0, y = 0} = {}) => {
  const id = `bow${++ids}`, s = low ? 0 : 1, a = low ? -r : r;
  return `<path id="${id}" stroke="none" d="M${x} ${y + a}A${r} ${r} 0 0 ${s} ${x} ${y - a}A${r} ${r} 0 0 ${s} ${x} ${y + a}"/>`
    + `<text font-size="${size}" letter-spacing="${n1(gap * size)}" text-anchor="middle" ${INK}><textPath href="#${id}" startOffset="50%">${words}</textPath></text>`;
};
/** A smooth line through points. */
const smooth = pts => {
  const bend = (p, i) => `Q${p.map(n1).join(' ')} ${p.map((a, k) => n1((a + pts[i + 2][k]) / 2)).join(' ')}`;
  return `M${pts[0].map(n1).join(' ')}${pts.slice(1, -1).map(bend).join('')}L${pts.at(-1).map(n1).join(' ')}`;
};
/** A line that falls like the note of a passing plane, from x0 to x1. */
const fall = (x0, x1, high, steep, y = 0) => smooth(Array.from({length: 25}, (_, i) => [mix(x0, x1, i / 24), y + high * Math.tanh((i / 24 - .5) * steep)]));

// ---- outlines that take some working out
/** A square with the teeth of a postage stamp. */
const teeth = (half, bites, r) => {
  const gap = half / bites - r;
  const side = (dx, dy) => `l${n1(dx * gap)} ${n1(dy * gap)}a${r} ${r} 0 0 0 ${n1(dx * 2 * r)} ${n1(dy * 2 * r)}l${n1(dx * gap)} ${n1(dy * gap)}`.repeat(bites);
  return `M${-half} ${-half}${side(1, 0)}${side(0, 1)}${side(-1, 0)}${side(0, -1)}z`;
};
/** A round seal with a wavy rim. */
const seal = (r, waves, deep) => poly(Array.from({length: waves * 8}, (_, i) => {
  const a = i / waves / 8 * TAU, q = r - deep * (1 - Math.abs(Math.cos(a * waves / 2)));
  return [q * Math.sin(a), -q * Math.cos(a)];
}));
const eight = (w, h, c) => poly([[-w + c, -h], [w - c, -h], [w, -h + c], [w, h - c], [w - c, h], [-w + c, h], [-w, h - c], [-w, -h + c]]);
const diamond = r => poly([[0, -r], [r, 0], [0, r], [-r, 0]]);
const SHACKLE = 'M-54 -20V-44A54 54 0 0 1 54 -44V-36H31V-44A31 31 0 0 0 -31 -44V-20Z', HANDLE = 'M36 45L45 36L96 85A8 8 0 0 1 85 96Z';

// ---- the stamps. edge: the outline. art: what is inside. place: the outline that the log prints in dots, where the edge itself wouldn't do
// (a circle has room for a whole number of dots). block: the outline of the rubber, knob: where one holds it.
const ART = {
  note: {ink: 'hear', edge: disc(95), place: disc(95.5), art: () => ring(88, 1.6) + ring(56, 1.6)
    + bow('FIRST NOTE', 63, 25, {gap: .13}) + bow(`OYSTER BAY, ${DATE}`, 82.5, 13.5, {low: true, gap: .08})
    // the rings of a plane that flies: close in front, wide behind
    + `<g transform="rotate(45)">${[22.5, 34, 46].map(r => ring(r, 3, 0, .42 * r - 19)).join('')}${plane(0, -18, 0, 40, 3)}</g>`},
  lines: {ink: 'hear', edge: teeth(94, 9, 6), place: box(-92, -92, 184, 184, 3), art: () => line(box(-78, -78, 156, 156, 2), 1.8)
    + text('SHARP EYES', -48, 23) + text(DATE, 68, 13, {x: -68, side: 'start'}) + text('5/5', 68, 21, {x: 68, gap: 0, side: 'end'})
    // an eye with its lashes. What it sees falls: five lines, one below the other
    + line('M-70 10C-42 -40 42 -40 70 10C42 58 -42 58 -70 10Z', 3.6) + ring(33, 3.4, 0, 9)
    + inside(disc(31, 0, 9), [-26, -13, 0, 13, 26].map(y => line(fall(-34, 34, 9, 9, 9 + y), 4)).join(''))
    + [[-51, -13], [-29, -25], [0, -31], [29, -25], [51, -13]].map(([x, y]) => line(`M${x} ${y}l${n1(x / 7)} -9`, 3.4)).join('')},
  trace: {wide: true, ink: 'you', edge: eight(206, 88, 32), art: () => line(eight(198, 80, 28.7), 1.6) + line(fall(-176, 140, 46, 8), 5)
    + text('BEAT THE', -22, 36, {x: 187, side: 'end'}) + text('COMPUTER', 44, 30, {x: -187, side: 'start'})
    + text('OYSTER BAY', -57, 14, {x: -162, side: 'start'}) + text(DATE, 69, 14, {x: 158, side: 'end'})
    + `<g ${at(141, 46, 48)}>${fill('M0 0L-9 -20V-66H9V-20Z')}${line('M-3 -24V-62M3 -24V-62', 1.6, 'stroke="#fff"')}${fill('M-6 -13L-9 -20H9L6 -13Z', PAPER)}</g>`},
  places: {ink: 'you', edge: diamond(95), art: () => line('M-55 -10L0 -65L55 -10M-65 22L0 87L65 22', 1.6)
    + `<g transform="rotate(-45)">${text('LONG', -50, 14, {gap: .3})}</g><g transform="rotate(45)">${text('ISLAND', -50, 14, {gap: .3})}</g>`
    + pin(0, -14, 1.15) + fill(box(-99, -10, 198, 32, 3)) + text('COULD BE HERE', 13.5, 20.5, {how: PAPER}) + text('8 SEP', 42, 15) + text('2026', 59, 15)},
  lock: {ink: 'hear', knob: [0, 37], edge: SHACKLE + box(-90, -20, 180, 114, 13), art: () => fill(SHACKLE) + line(box(-83, -13, 166, 100, 8), 1.6)
    + text('LOCK OPEN', 18, 24.5) + text('4:17:30 PM', 46, 20) + text(DATE, 72, 20)},
  vote: {ink: 'you', edge: seal(97, 18, 9), dots: 90, art: () => ring(81, 1.6) + bow('ALL AGREE', 57, 24) + bow(DATE, 75, 14.5, {low: true})
    + text('4:17', 6, 17, {gap: 0}) + [0, 72, 144, 216, 288].map(a => plane(33.5 * Math.sin(a / 360 * TAU), -33.5 * Math.cos(a / 360 * TAU), a + 180, 29)).join('')},
  judge: {ink: 'hear', edge: box(-94, -94, 188, 188, 24), art: () => bow('STRAIGHT', 61, 24) + bow('AND LEVEL', 78, 24, {low: true})
    + ring(53, 3) + fill('M-53 0A53 53 0 0 0 53 0Z') + line('M-44 15H44M-20 38H20', 2, 'stroke="#fff"') + text(DATE, 30.5, 12.5, {how: PAPER})
    + [-60, -40, -20, 0, 20, 40, 60].map(a => line(a % 60 ? 'M0 -46V-40' : 'M0 -46V-36', 2.4, `transform="rotate(${a})"`)).join('')
    + line('M-40 -5H40M0 -5V-22M-12 -17H12', 7, 'stroke="#fff"') + line('M-40 -5H40', 4) + line('M0 -5V-22M-12 -17H12', 3)
    + spot(7.5, 0, -5) + spot(3, 0, -5, PAPER)
    + [[-1, -1, 20], [1, -1, 75], [1, 1, 130], [-1, 1, 50]].map(([a, b, turn]) => ring(8, 2, 76 * a, 76 * b) + line('M-5 0H5', 2, at(76 * a, 76 * b, turn))).join('')},
  hum: {wide: true, ink: 'hear', edge: disc(92, -114), block: box(-207, -94, 414, 188, 24),
    place: `${disc(91.7, -114)}${[-60, -36, -12, 12, 36, 60].map(y => `M-6 ${y}H204`).join('')}`,
    art: () => ring(62, 1.6, -114) + bow('RIGHT ON TIME', 68, 19, {x: -114}) + bow('OYSTER BAY', 85, 14, {low: true, x: -114})
    + text('20:17:29', 3, 25, {x: -114, gap: .02}) + text('UTC', 21, 13, {x: -114}) + text(DATE, 38, 13, {x: -114})
    + HUM.map((row, k) => line(smooth([...row].map((c, i) => [-8 + i * 5.8, -60 + 24 * k - .42 * (c.charCodeAt(0) - 65)])), 3.4)).join('')},
  found: {ink: 'you', knob: [-17, -17], edge: disc(80, -17, -17) + HANDLE, place: `${disc(80.2, -17, -17)}M44 52L85 94A8 8 0 0 0 96 83L55 41`,
    art: () => ring(73, 1.6, -17, -17) + fill(HANDLE) + pin(-17, 26, 1.75)
    + bow('FOUND YOU', 49, 24, {x: -17, y: -17}) + bow(DATE, 67, 13.5, {low: true, x: -17, y: -17})},
  away: {ink: 'you', edge: box(-74, -97, 148, 194, 4), art: () => line(box(-67, -90, 134, 180, 2), 1.6) + text('GOT AWAY', -66, 23, {gap: .05})
    + text('LAST HEARD OF', 66, 13) + text(DATE, 82, 13) + fill(PIN, INK, at(0, 48, 0, 2.45))
    // a hat with its band, and dark glasses
    + fill('M-46 -29C-24 -23 24 -23 46 -29C38 -37 28 -37 24 -37L19 -56C12 -61 6 -53 0 -55C-6 -53 -12 -61 -19 -56L-24 -37C-28 -37 -38 -37 -46 -29Z')
    + line('M-24 -36C-10 -32 10 -32 24 -36', 3, 'stroke="#fff"')
    + line(`${box(-25, -17, 21, 14, 6)}${box(4, -17, 21, 14, 6)}M-4 -12C-2 -14 2 -14 4 -12`, 2.8, 'stroke="#fff"')},
};
const svg = (name, look, inside, rim = 0) => {                // rim: room round it, in units
  const {wide} = ART[name], x = (wide ? 210 : 100) + rim, y = 100 + rim;
  const el = new DOMParser().parseFromString(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="${-x} ${-y} ${2 * x} ${2 * y}" class="${look}${wide ? ' wide' : ''}" `
    + `fill="none" stroke="currentColor" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true">${inside}</svg>`, 'image/svg+xml').documentElement;
  return document.importNode(el, true);
};
/** The print a stamp leaves. */
export function ink(name) {
  const {edge, art, ink: colour} = ART[name], el = svg(name, `ink ${colour}`, line(edge, 4.5) + art()), i = Object.keys(ART).indexOf(name);
  el.style.maskImage = worn();
  el.style.maskPosition = `${-37 * i}px ${-61 * i}px`;
  return el;
}
/** The dotted outline of a place that waits for its stamp. */
export function place(name) {
  const {place: d, edge, dots} = ART[name];
  return svg(name, 'place', `<path d="${d || edge}" ${dots ? `pathLength="${8 * dots}"` : ''}/>`);
}
/** The stamp itself, seen from above: a block in the shape of its print, and the knob one holds it by. */
export function block(name) {
  const {block: d, edge, knob: [x, y] = [0, 0]} = ART[name];
  return svg(name, 'block', line(d || edge, 12, 'fill="currentColor"') + spot(36, x, y, 'class="knob"') + spot(22, x - 5, y - 6, 'class="top"'), 14);
}

/** Worn ink: a tile of noise that lies over a print as a mask. Broad patches where the rubber took less ink, and specks that stayed dry. */
let tile = '';
function worn() {
  if (tile) return tile;
  const n = 256, c = document.createElement('canvas'), px = new ImageData(n, n), patch = new Float32Array(n * n), grain = new Float32Array(n * n);
  let seed = 7;
  const chance = () => (seed = seed * 16807 % 2147483647) / 2147483647, soft = u => u * u * (3 - 2 * u);
  const add = (to, k, much) => {                             // smooth noise in k x k cells, which fits together at the edges of the tile
    const v = Float32Array.from({length: k * k}, chance);
    for (let y = 0; y < n; y++) {
      const q = y * k / n, j = Math.floor(q), t = soft(q - j), up = j * k, low = (j + 1) % k * k;
      for (let x = 0; x < n; x++) {
        const p = x * k / n, i = Math.floor(p), s = soft(p - i), e = (i + 1) % k;
        to[y * n + x] += much * mix(mix(v[up + i], v[up + e], s), mix(v[low + i], v[low + e], s), t);
      }
    }
  };
  add(patch, 5, .65); add(patch, 23, .35); add(grain, 97, .7);
  for (let i = 0; i < n * n; i++) {
    const wet = clamp((grain[i] + .3 * chance() - .4 + .32 * patch[i]) * 8, 0, 1);            // 0: a speck without ink
    px.data[4 * i + 3] = 255 * (.2 + .8 * wet) * Math.min(1, .7 + .5 * patch[i]);
  }
  c.width = c.height = n;
  c.getContext('2d').putImageData(px, 0, 0);
  return tile = `url(${c.toDataURL()})`;
}
