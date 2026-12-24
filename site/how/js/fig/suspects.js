// Ten falling lines without a plane, as a small detective game. Choose an aircraft that passed just then: the curve it would have
// drawn runs down the whole picture, looks for the height where it covers most of the line, and snaps on or doesn't.
import {stage, C, text, line, dot, colour, calm} from '../lib/stage.js';
import {row, button, says, tells, h} from '../lib/ui.js';
import {json, stacks, hour} from '../lib/data.js';
import {listen, glide} from '../lib/sound.js';
import {clamp, clock, ease, mix} from '../lib/physics.js';

const SIDE = 100, ROWS = 181, ROW = .005, MID = 90;                // a line in stacks.webp: seconds each way, rows of half a percent
const FALL = 1.25, HOME = .45, FLASH = .8;                         // s: down the whole picture, back to the best place, the click
const SPEED = 6;                                                   // how much faster than it was a line is played

// How well luck does, a check made for this page: some 320 other fly-overs of that day within 16 km, each laid on the line at 21
// moments, from 30 s before it to 30 s after, and measured like the suspects. How many tries that makes, the share that 99 of 100 of
// them stay below, and how many cover as much of the line as each suspect, in the order of `passed`.
const LUCK = {
  3: [6804, .54, 0, 3654], 4: [6804, .64, 0, 2474], 6: [6783, .69, 5181], 8: [6783, .7], 9: [6783, .5, 2694], 10: [6720, .7, 2, 313, 3860, 4716, 4434],
  12: [6804, .52, 2170, 1724], 13: [6741, .63, 771, 1567, 17], 14: [6783, .53, 9, 1302], 15: [6741, .71, 4666, 5500],
};
// The ten in the order in which they were heard: which line, how it is called once it is explained, and what there is to say about it then.
const CASES = [
  [10, '777', 'The Boeing 767 came closer, half a minute earlier, but it draws another curve.'],
  [8, '', 'It begins with a burst of noise, wobbles and then hums on at one height, like an engine that somebody starts on the ground. We don’t know what it was.'],
  [14, '737 MAX', 'At 880 metres it was the closest aircraft of the whole hour, and this is the steepest line of them all.'],
  [3, 'A321neo', 'It was on its way to landing. What whistled on it at 533 hertz, we don’t know.'],
  [4, 'CRJ-900', 'It took the same way down as the other airliners that were heard, along a wide left turn.'],
  [12, '', 'The line goes down in steps, like stairs, and a plane that passes glides down without any. Some machine slowed down here. We don’t know which.'],
  [13, 'plane 1', 'It is the beginning of plane 1’s own line. When the program painted that line over, this first piece stayed behind and was found later as a line of its own.'],
  [15, '', 'Short stairs again, and only for half a minute. We don’t know what it was.'],
  [9, '', 'Stairs once more: this pitch falls in jumps, and a flying plane has no reason to jump. We don’t know what it was.'],
  [6, '', 'The line falls and then runs level from one second to the next. The line of a plane bends gently. We don’t know what it was.'],
];
const FIRST = 3;                                                   // the clearest one, at 15:59
const SUM = 'Four are airliners on their way to landing, one is a lost piece of plane 1’s line, and five stay open.';

// ---- silhouettes from above, nose up
const SHAPES = {
  airliner: 'M0-15.5C1.1-14.6 1.7-12.8 1.7-10.6V-4.6L15 5.8V7.8L1.7 3.6 1.4 10 5.6 13.2V14.7L0 13.4-5.6 14.7V13.2L-1.4 10-1.7 3.6-15 7.8V5.8L-1.7-4.6V-10.6C-1.7-12.8-1.1-14.6 0-15.5ZM4.7-5.4H6.7V0H4.7ZM-6.7-5.4H-4.7V0H-6.7Z',
  tail: 'M0-15.5C1-14.4 1.5-12.6 1.5-10.6V-2L12.5 6V7.8L1.5 4.4V5.4H4.3V10H1.4L1.2 11.6 5 13.6V15L0 14-5 15V13.6L-1.2 11.6-1.4 10H-4.3V5.4H-1.5V4.4L-12.5 7.8V6L-1.5-2V-10.6C-1.5-12.6-1-14.4 0-15.5Z',
  propeller: 'M-5-14H5V-12.8H1L2.4-8V-4L14 0V3L2.2 2 1.6 8 6 11V13L0 12-6 13V11L-1.6 8-2.2 2-14 3V0L-2.4-4V-8L-1-12.8H-5Z',
};
const shape = name => /CRJ|Gulfstream|Challenger|Hawker/.test(name) ? 'tail' : /Cessna|Pilatus/.test(name) ? 'propeller' : 'airliner';
function icon(name, size) {
  const [svg, path] = ['svg', 'path'].map(tag => document.createElementNS('http://www.w3.org/2000/svg', tag));
  for (const [k, v] of Object.entries({viewBox: '-16 -16 32 32', width: size, height: size, 'aria-hidden': 'true'})) svg.setAttribute(k, v);
  if (/unknown/.test(name)) svg.classList.add('open');
  path.setAttribute('d', SHAPES[shape(name)]);
  svg.append(path);
  return svg;
}

// ---- measuring

/** The part of line l that lies on a curve [[s, rows from its own note], …], for any own note (rows of the line): the program's
 *  measure (flyby/match.py) with one of its tolerances, a row and 0.8 seconds. */
function shares(l, pts) {
  const heard = l.strength.map((v, i) => v > 0 ? i : -1).filter(i => i >= 0), total = l.strength.reduce((a, b) => a + b, 0), on = [];
  pts.forEach(([s, r], i) => {
    const a = Math.floor(s + SIDE), rise = l.level[a + 1] - l.level[a], stands = (pts[Math.min(i + 1, pts.length - 1)][0] - pts[Math.max(i - 1, 0)][0]) / 2;
    if (a < heard[0] || a + 1 > heard.at(-1) || l.strength[a] <= 0) return;
    on.push([l.level[a] + (s + SIDE - a) * rise - r, .5 / ((.7 + .03 * Math.abs(r)) ** 2 + (.8 * Math.min(8, Math.abs(rise))) ** 2), l.strength[a] * stands / total]);
  });
  return note => Math.min(1, on.reduce((sum, [off, v, w]) => sum + w * Math.exp(-((off - note) ** 2) * v), 0));
}
/** The own note with the largest share, to a tenth of a row. hill: the shares of all own notes, half a row apart. */
function best(share, hill) {
  let top = hill.indexOf(Math.max(...hill)) / 2;
  for (const n of Array.from({length: 11}, (_, i) => top + (i - 5) / 10)) if (share(n) > share(top)) top = n;
  return top;
}
/** A smooth curve through points that are a few seconds apart, one point a second (Catmull and Rom's spline). */
function smooth(pts) {
  const out = [];
  for (let i = 0; i < pts.length - 1; i++) {
    const [a, b, c, d] = [-1, 0, 1, 2].map(k => pts[clamp(i + k, 0, pts.length - 1)]), n = Math.max(1, Math.round(c[0] - b[0]));
    for (let k = 0; k < n; k++) {
      const u = k / n;
      out.push([0, 1].map(j => b[j] + u / 2 * (c[j] - a[j] + u * (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j] + u * (3 * (b[j] - c[j]) + d[j] - a[j])))));
    }
  }
  return [...out, pts.at(-1)].filter(([s]) => Math.abs(s) <= SIDE);
}

/** One aircraft that passed at the moment of line l: a row of lines.json `passed`, with its curve and how well that fits. */
function suspect(l, [name, , near, height, speed, late, , , pts], as) {
  const share = shares(l, pts), hill = Array.from({length: 2 * ROWS - 1}, (_, i) => share(i / 2)), note = best(share, hill);
  const k = pts.findIndex(([, r]) => r <= 0), [a, b] = [pts[Math.max(0, k - 1)], pts[Math.max(0, k)]];         // where the curve is at its own note
  return {name: name.replace('aircraft of', 'Aircraft of'), near, height, speed, at: l.near + late, share, hill, note, most: share(note), as,
    curve: smooth(pts), own: k < 1 ? a[0] : mix(a[0], b[0], a[1] / (a[1] - b[1] || 1)), tried: false};
}

function open(all, S, [k, short, tale]) {
  const l = all[k - 1], [tries, far, ...as] = LUCK[k], passed = l.passed.map((p, i) => suspect(l, p, as[i]));
  if (k === 13) {                                                  // plane 1, which was closest half a minute after this line
    const [name, , near, height, speed, late, , , pts] = all[0].passed[0], later = all[0].middle - l.middle;
    passed.push(suspect(l, [`Plane 1, a ${name}`, 0, near, height, speed, all[0].near + late - l.near, 0, 0, pts.map(([s, r]) => [s + later, r])], as[2]));
  }
  passed.sort((a, b) => a.at - b.at);
  const loud = Math.max(...l.strength), tone = l.tones.reduce((a, b) => b[1] > a[1] ? b : a)[0];
  return {k, l, short, tale, tries, far, passed, right: short ? passed.reduce((a, b) => b.most > a.most ? b : a) : null, tone, tones: l.tones.length,
    done: false, path: l.level.map((r, i) => [i - SIDE, l.strength[i] > .1 * loud ? r : NaN]), loud, lit: lit(S.sheet(k - 1), l), hz: r => tone * Math.exp((r - MID) * ROW)};
}
/** The picture of a line with the line itself in full light and all the rest in the dusk. */
function lit({w, h: hh, px}, l) {
  const out = new Uint8Array(px.length);
  for (let x = 0; x < w; x++) for (let y = 0; y < hh; y++) {
    const near = l.strength[x] > 0 ? Math.exp(-(((hh - 1 - y - l.level[x]) / 5) ** 2)) : 0;
    out[y * w + x] = Math.min(255, px[y * w + x] * (.52 + .7 * near));
  }
  return colour(out, w, hh);
}

export default async function mount(root) {
  const [{lines: all}, S] = await Promise.all([json('lines.json'), stacks()]), cases = [];
  for (const x of CASES) { cases.push(open(all, S, x)); await new Promise(r => setTimeout(r)); }        // one at a time, so that nothing jerks
  let c = null, a = null, note = 0, age = 99, from = 0, flash = 99, sound = null, whole = null, shown = 0, last = null, B = null;
  // c: the line on the table; a: the aircraft whose curve lies on it, `note` high (rows), for `age` seconds; flash: s since the last
  // click; last: the line that was explained as the tenth

  // ---- the ten
  const thumbs = cases.map(x => {
    const cv = h('canvas', {width: 216, height: 152, 'aria-hidden': 'true'}), who = h('b', {}, '\u00a0');
    return Object.assign(h('button', {type: 'button', 'aria-pressed': 'false', onclick: () => choose(x)}, cv, h('span', {}, clock(x.l.near)), who), {cv, who});
  });
  function thumb(x) {
    const b = thumbs[cases.indexOf(x)], g = b.cv.getContext('2d'), to = {X: s => (s + SIDE) / (2 * SIDE) * 216, Y: r => 152 - r / (ROWS - 1) * 152};
    g.fillStyle = C.bg;
    g.fillRect(0, 0, 216, 152);
    g.globalAlpha = .5;
    g.drawImage(x.lit, 0, 0, 216, 152);
    g.globalAlpha = 1;
    line(g, x.path, {color: '#d6e8ff', width: 5, ...to});
    if (x.done && x.right) line(g, x.right.curve.map(([s, r]) => [s, r + x.right.note]), {color: C.you, width: 4, ...to});
    b.who.textContent = !x.done ? '\u00a0' : x.short || '?';
    b.who.className = x.short ? 'you' : '';
    b.setAttribute('aria-label', `The line heard at ${clock(x.l.near)}${!x.done ? '' : x.right ? `, explained: ${x.right.name}` : ', unexplained'}`);
  }

  // ---- the picture
  const box = h('div');
  const s = stage(box, {ratio: 1.6, narrow: 1.12, draw});
  function draw(g, w, hh, t, dt) {
    const small = w < 480, side = small ? 58 : 104, x0 = small ? 40 : 54, x1 = w - side - (small ? 10 : 16), y0 = 14, y1 = hh - 28;
    B = {x0, x1, y0, y1, xs: x1 + (small ? 8 : 14), xe: w - 10, small, X: v => mix(x0, x1, (v + SIDE) / (2 * SIDE)), Y: r => mix(y1, y0, r / (ROWS - 1))};
    if (a && age < 90) move(dt);
    flash += dt;
    g.imageSmoothingQuality = 'high';
    g.drawImage(c.lit, x0, y0, x1 - x0, y1 - y0);
    if (c.k === 13 && c.done && whole) {                           // the same piece of the hour with plane 1's line put back
      shown = calm.matches ? 1 : Math.min(1, shown + dt / .8);
      g.globalAlpha = shown;
      g.drawImage(whole, x0, y0, x1 - x0, y1 - y0);
      g.globalAlpha = 1;
    }
    scales(g);
    if (sound) cursor(g);
    strip(g);
    if (a) curve(g);
    if (!sound && age >= 90 && flash > FLASH && (shown >= 1 || !(c.k === 13 && c.done))) s.pause();
  }
  function scales(g) {
    const {x0, x1, y0, y1, X, Y, small} = B, every = small ? 60 : 30;
    let last = 1e9;
    for (const f of [30, 40, 50, 60, 70, 80, 90, 100, 120, 140, 160, 180, 200, 250, 300, 350, 400, 450, 500, 600, 700, 800, 900, 1000]) {
      const y = Y(MID + Math.log(f / c.tone) / ROW);
      if (y > y1 - 4 || y < y0 + 8 || last - y < 34) continue;
      last = y;
      line(g, [[x0, y], [x1, y]], {color: C.faint, width: 1});
      text(g, y < y0 + 60 && !small ? `${f} Hz` : f, x0 - 7, y, {size: 12, color: C.soft, align: 'right', base: 'middle'});
    }
    for (let t = Math.ceil((c.l.middle - SIDE + 12) / every) * every; t < c.l.middle + SIDE - (small ? 16 : 6); t += every) {
      line(g, [[X(t - c.l.middle), y0], [X(t - c.l.middle), y1]], {color: C.faint, width: 1});
      text(g, clock(t), X(t - c.l.middle), y1 + 8, {size: 12, color: C.soft, align: 'center', base: 'top'});
    }
  }
  /** At the right edge: how much of the line the curve covers, for every height it can have. */
  function strip(g) {
    const {xs, xe, y0, y1, Y} = B, W = v => mix(xs, xe, v), low = age < FALL ? note : 0, pts = [];
    line(g, [[xs, y0], [xs, y1]], {color: C.line, width: 1});
    line(g, [[W(c.far), y0 + 16], [W(c.far), y1]], {color: C.know, width: 1.5, dash: [2, 5], alpha: .8});
    text(g, 'luck', W(c.far), y0 + 11, {size: 12, color: C.soft, align: 'center'});
    text(g, 'share', xs, y1 + 8, {size: 12, color: C.soft, base: 'top'});
    for (let i = 2 * ROWS - 2; a && i >= 2 * low; i--) pts.push([W(a.hill[i]), Y(i / 2)]);
    if (pts.length < 2) return;
    g.fillStyle = '#ff6aa94d';
    g.beginPath(); g.moveTo(xs, pts[0][1]);
    for (const [x, y] of pts) g.lineTo(x, y);
    g.lineTo(xs, pts.at(-1)[1]); g.fill();
    line(g, pts, {color: C.you, width: 1.5});
  }
  /** The curve as a tube that is open in the middle, so that the line can be seen in it. */
  function curve(g) {
    const {X, Y, x0, x1, y0, y1, xs, xe} = B, settled = age >= 90, fits = settled && a === c.right && Math.abs(note - a.note) < .05, no = settled && a !== c.right;
    const u = clamp(flash / FLASH, 0, 1), shake = no && flash < FLASH ? Math.sin(flash * 34) * 7 * (1 - u) ** 2 : 0, wide = fits ? mix(11, 6.5, ease(u)) : 6.5;
    const pts = a.curve.map(([v, r]) => [X(v) + shake, Y(r + note)]);
    const clear = ([x, y], i) => pts.slice(Math.max(0, i - 14), i + 15).every(([p, q]) => Math.hypot(p - x, q - y) > wide - .5);        // false inside of a sharp bend
    const edge = way => pts.map(([x, y], i) => {
      const [p, q] = [pts[Math.max(0, i - 1)], pts[Math.min(pts.length - 1, i + 1)]], n = Math.hypot(q[0] - p[0], q[1] - p[1]) || 1;
      return [x - way * wide * (q[1] - p[1]) / n, y + way * wide * (q[0] - p[0]) / n];
    }).filter(clear);
    const sides = [edge(1), edge(-1)], color = no ? C.youDim : C.you, own = [X(a.own) + shake, Y(note)];
    g.save();
    g.beginPath(); g.rect(x0, y0, x1 - x0, y1 - y0); g.clip();
    g.fillStyle = fits ? `rgba(255, 106, 169, ${mix(.75, .2, ease(u))})` : no ? '#ff6aa91c' : '#ff6aa938';
    g.beginPath();
    for (const [x, y] of [...sides[0], ...sides[1].reverse()]) g.lineTo(x, y);
    g.fill();
    for (const e of sides) line(g, e, {color, width: fits ? 2.4 : 1.8, dash: no ? [6, 5] : null});
    if (fits && u < 1) dot(g, ...own, 8 + 60 * ease(u), null, `rgba(255, 255, 255, ${1 - u})`);
    g.restore();
    line(g, [own, [xs, own[1]]], {color, width: 1.5, dash: [3, 4]});
    if (a.curve[0][1] < 0) line(g, [own, pts[0]], {color, width: 1.5, dash: [3, 4]});       // the curve begins below the aircraft's own note
    dot(g, ...own, 6, color, '#ffffff');
    dot(g, mix(xs, xe, a.share(note)), own[1], 4.5, '#ffffff');
    const say = {size: 13, bold: true, color: no ? '#ff9cc5' : '#ffc3dc', align: 'right', halo: C.bg}, y = own[1] + (own[1] < y0 + 34 ? 18 : -8);
    text(g, `${Math.round(c.hz(note))} Hz`, x1 - 6, y, say);
    g.fillStyle = C.bg; g.fillRect(mix(xs, xe, c.far) - 1.5, y - 12, 3, 15);                         // the dotted line stops for the number
    text(g, pc(a.share(note)), xe + 2, y, say);
  }
  function cursor(g) {
    const v = sound.first + (performance.now() - sound.t0) / 1000 * SPEED, r = c.l.level[clamp(Math.round(v), 0, 2 * SIDE)];
    if (v > sound.last || v < sound.first) return;
    line(g, [[B.X(v - SIDE), B.y0], [B.X(v - SIDE), B.y1]], {color: C.know, width: 1.5, alpha: .5});
    dot(g, B.X(v - SIDE), B.Y(r), 6, C.know);
  }

  // ---- the curve on its way
  function move(dt) {
    age += dt;
    if (age < FALL) note = mix(ROWS - 5, 3, ease(age / FALL));
    else if (age < FALL + HOME) { from ??= 3; note = mix(from, a.note, ease((age - FALL) / HOME)); }
    else settle();
  }
  function settle() {
    if (age >= 90) return;
    age = 99; note = a.note; a.tried = true; flash = 0;
    if (a === c.right) navigator.vibrate?.(14);
    if (a === c.right || !c.right && c.passed.every(p => p.tried)) finish(c);
    list(); tell();
  }
  function finish(x) {
    x.done = true;
    thumb(x);
    if (x.k === 13 && !whole) lost(x).then(cv => { whole = cv; shown = 0; s.play(); });
    if (cases.every(k => k.done)) last = x;
    begun();
  }
  const lost = async x => {                                        // the window of line 13 cut out of the picture of the whole hour
    const p = await hour(), [x0, x1] = [-SIDE, SIDE].map(v => p.X(x.l.middle + v)), [y0, y1] = [ROWS - 1, 0].map(r => p.Y(x.hz(r)));
    const left = Math.floor(x0), top = Math.floor(y0), w = Math.ceil(x1) - left, high = Math.ceil(y1) - top;
    const px = Uint8Array.from({length: w * high}, (_, i) => p.px[(top + Math.floor(i / w)) * p.w + left + i % w] * .85);
    const cv = h('canvas', {width: 400, height: 362}), g = cv.getContext('2d');
    g.imageSmoothingQuality = 'high';
    g.drawImage(colour(px, w, high), x0 - left, y0 - top, x1 - x0, y1 - y0, 0, 0, 400, 362);
    return cv;
  };
  function lay(p) {
    from = a === p || p.tried ? note : null;
    a = p;
    age = from === null ? 0 : FALL;
    flash = 99;
    if (calm.matches) { settle(); flash = 99; s.redraw(); } else s.play();
    grip.el.hidden = false;
    list(); tell();
  }

  // ---- words
  const say = says(), who = h('div', {class: 'who'}), pc = v => `${Math.round(v * 100)}\u00a0%`;
  const word = n => ['No', 'One', 'Two', 'Three', 'Four', 'Five'][n], far = m => m < 1000 ? `${Math.round(m / 10) * 10}\u00a0m` : `${(m / 1000).toFixed(1)}\u00a0km`;
  const others = ({as}, {tries}) => `Of ${tries.toLocaleString('en-GB')} other curves, ${as ? as.toLocaleString('en-GB') : 'not one'} cover${as === 1 || !as ? 's' : ''} as much.`;
  function tell() {
    const n = c.passed.length, when = `This line was heard at ${clock(c.l.near)}.`, left = c.passed.filter(p => !p.tried).length;
    let words;
    if (!a && c.done) words = `${when} ${n ? 'None of the aircraft fits.' : 'No aircraft can have drawn it.'} ${c.tale}`;
    else if (!a) words = `${when} Choose ${n > 1 ? 'one of the aircraft' : 'the aircraft'}, and the curve it would have drawn is laid on the line.`;
    else if (age < 90) words = `Nobody knows the aircraft’s own note, so its curve is tried at every height.`;
    else if (a === c.right) words = `It snaps on: ${pc(a.most)} of the line lies on the curve of ${/^Plane/.test(a.name) ? 'plane 1' : `the ${a.name}`}. ${others(a, c)} ${c.tale}`;
    else words = `This isn’t the one. At best, ${pc(a.most)} of the line lies on its curve. ${others(a, c)}${c.done && !c.right ? ` ${c.tale}` : left ? ' Try another.' : ''}`;
    if (last === c) words += ` That was the last of the ten. ${SUM}`;
    say.set(words);
    s.say(`The falling line heard at ${clock(c.l.near)}, 200 seconds wide. ${a ? `On it the curve of: ${a.name}.` : ''} ${words}`);
  }
  function list() {
    const at = document.activeElement?.closest?.('.suspect')?.dataset.i;
    const n = c.passed.length, ask = n > 1 ? '. Which one was it?' : n ? '. Was it this one?' : '';
    who.replaceChildren(h('h4', {}, `${word(n)} aircraft passed just then${ask}`), n ? '' : h('p', {}, 'Not within 16 kilometres, jets and all.'), ...c.passed.map((p, i) => {
      const settled = p.tried && !(p === a && age < 90);
      return h('button', {type: 'button', class: `suspect${settled ? p === c.right ? ' yes' : ' no' : ''}`, 'aria-pressed': String(p === a), 'data-i': i, onclick: () => lay(p)},
        icon(p.name, Math.round(clamp(46 - p.near / 600, 24, 44))), h('b', {}, p.name), h('output', {'aria-live': 'off'}, settled ? pc(p.most) : ''),
        h('small', {}, `${clock(p.at)}, ${far(p.near)}\u00a0away, ${far(p.height)}\u00a0up, ${p.speed}\u00a0m/s`));
    }));
    if (at !== undefined) who.querySelector(`[data-i="${at}"]`)?.focus({preventScroll: true});
  }

  // ---- choosing
  function choose(x) {
    c = x; a = null; age = 99; flash = 99; shown = 1;
    stopSound();
    if (!x.passed.length && !x.done) finish(x);
    if (x.done && x.right) { a = x.right; note = a.note; a.tried = true; }
    thumbs.forEach((b, i) => b.setAttribute('aria-pressed', String(cases[i] === x)));
    grip.el.hidden = !a;
    list(); tell();
    s.redraw();
  }
  const onward = () => { const i = cases.indexOf(c), x = [...cases.slice(i + 1), ...cases.slice(0, i)].find(k => !k.done); if (x) choose(x); };
  const next = button('Next line', onward, {main: true});
  const every = button('Show all the answers', () => {
    const over = cases.every(x => x.done);
    for (const x of cases) {
      for (const p of x.passed) p.tried = !over;
      if (over) { x.done = false; thumb(x); } else finish(x);
    }
    last = null;
    if (over) begun();
    choose(over ? cases[FIRST] : c);
    if (!over) say.set(`${SUM} Choose any of the ten to look at it.`);
  });
  const begun = () => { const over = cases.every(x => x.done); next.disabled = over; every.textContent = over ? 'Start again' : 'Show all the answers'; };
  const stopSound = () => { if (sound) hear.click(); };
  const hear = listen('Hear this line', () => {
    const {l, loud} = c, on = l.strength.map((v, i) => v > 0 ? i : -1).filter(i => i >= 0), [first, last] = [on[0], on.at(-1)];
    const pts = Array.from({length: last - first + 1}, (_, i) => [i / SPEED, c.hz(l.level[first + i]), clamp(l.strength[first + i] / loud * 1.6, .05, 1)]);
    sound = {first, last, t0: performance.now() + 60};
    s.play();
    glide(pts, {timbre: c.tones < 3 ? [1, .3, .1] : 'engine', done: () => { sound = null; s.redraw(); }});
  });

  const grip = s.handle({label: 'How high the curve lies: the aircraft’s own note', hint: true, cursor: 'ns-resize',
    value: () => a ? `${Math.round(c.hz(note))} hertz, ${pc(a.share(note))} of the line on the curve` : '',
    at: () => B && a ? [B.X(a.own), B.Y(note)] : [-99, -99],
    move: (x, y) => drag((B.y1 - y) / (B.y1 - B.y0) * (ROWS - 1)),
    nudge: (dx, dy, big) => drag(note - (dy || -dx) * (big ? 10 : 2), true)});
  function drag(to, step) {
    if (age < 90) settle();
    const was = note === a.note, right = a === c.right;
    note = clamp(to, 0, ROWS - 1);
    if (right && Math.abs(note - a.note) < (step ? 1.5 : 4)) note = a.note;
    if (right && !was && note === a.note) { flash = 0; navigator.vibrate?.(14); s.play(); }
    s.redraw();
  }

  root.append(h('div', {class: 'cases', role: 'group', 'aria-label': 'Ten lines by the moment they were heard'}, ...thumbs),
    h('div', {class: 'desk hold'}, box, who, tells(say)), row(next, hear, every),
    h('figcaption', {}, 'Each picture holds one line, 200 seconds wide, with all its multiples laid on top of each other. The dark bands are lines that were found before and '
      + 'painted over. The narrow strip at the right shows how much of the line the curve covers at every height. Luck stays left of the dotted line 99 times in 100.'));
  cases.forEach(thumb);
  choose(cases[FIRST]);
}
