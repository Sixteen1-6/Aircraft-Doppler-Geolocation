// The same votes for a whole country: what each step of the search leaves, and at its end the places where two planes or more agree on
// the start. Then: how few are left if you know roughly when the recording began.
import {stage, calm, C, text, line, dot, pin, tip} from '../lib/stage.js';
import {row, button, slider, readout, says, tells, tries, h} from '../lib/ui.js';
import {clamp, ease, mix, random} from '../lib/physics.js';
import {json, flights, drops, grey} from '../lib/data.js';
import {START} from '../lib/flyby.js';
import {clock, DAY} from './vote-clock.js';
import {several} from './vote-panel.js';
import {atlas, W, H, RIM, BINS} from './coincidence-maps.js';

const HOLD = 3.6, RAIN = 4.6, FALL = .3;                      // s: how long a step stays; one day of rain; one drop
/** How well the start is known: s, and in words. */
const KNOWN = [[DAY, 'only the date'], [21600, 'to 6 hours'], [10800, 'to 3 hours'], [3600, 'to 1 hour'], [1800, 'to half an hour'],
  [900, 'to 15 minutes'], [300, 'to 5 minutes'], [120, 'to 2 minutes'], [60, 'to 1 minute'], [30, 'to 30 seconds'], [15, 'to 15 seconds']];
/** Where the places pile up, on the map of us.json, and who makes them: a check made for this page. Places within 50 km. */
const HEAPS = [
  {button: 'Boston', name: 'Boston', x: 909.6, y: 173.7, n: 8800, side: -1,
    words: 'About 8,800 places lie around Boston, more than anywhere else. The Cessna 402, a small airliner with two propellers, comes and goes there all day long. It has a part in 43 of 100 of them.'},
  {button: 'Vancouver', name: 'Vancouver', x: 95, y: 12.7, n: 7400, side: 1,
    words: 'About 7,400 places lie around Vancouver. The Dash 8 is a larger airliner with propellers, and 147 of its flights came by here that day. It has a part in more than half of these places.'},
  {button: 'One plane, 6,398 places', name: 'a desert in Texas', x: 307.4, y: 463.2, n: 6412, side: -1,
    words: '6,412 places lie in one piece of desert near El Paso, and a single plane made all but 14 of them. A King Air 350 circled there for four hours, and its rounds agree with each other.'}];
const AROUND = 50 / 4.9008;                                   // units: 50 km
const thousands = n => n.toLocaleString('en-US');

export default async function mount(root) {
  const [us, all, {counts, hours, accounts}, some, thick] = await Promise.all([json('us.json'), flights(), json('places.json'), drops(), grey('rain.webp')]);
  const steps = [                                             // how many are left, of what, and the same in a sentence
    [counts.aircraft, 'aircraft that day', `${thousands(counts.aircraft)} aircraft flew over or near the country that day. The map draws one flight in six.`],
    [counts.positions, 'positions, without the jets', `Without the jets, ${thousands(counts.planes)} aircraft are left. The program knows where each of them was every 4 seconds.`],
    [counts.spots, 'spots, one every 500 metres', 'The program tries one spot every 500 metres, in the whole country and beside it. Each dot on the map stands for 10,000 of them.'],
    [counts.pairs, 'times a plane passes a spot', 'A plane passes thousands of spots, because it can be heard up to 7 kilometres beside its way. The brighter the map, the more planes went by.'],
    [counts.votes, 'votes for a start', 'Every spot has its own 24-hour clock, and the planes that could have drawn one of our lines there vote. The map shows some of the clocks, and when planes passed there.'],
    [counts.agree, 'places where planes agree', 'At each of these places at least two planes agree on the start of the recording. One of the places is right, and nothing marks it out yet.'],
  ];
  const last = steps.length - 1, {rain, stay, glow} = lights(some, counts.rain, thick), most = Math.max(...hours);
  let step = 0, age = 99, begun = false, running = false, L = null, shown = false, over = null, heap = null;
  let known = 0, wide = DAY;                                  // a row of KNOWN; s, how far starts may be off on the map at this moment
  const wet = {cv: document.createElement('canvas'), list: null, n: 0};                             // the first n places of a list, painted

  const buttons = steps.map(([n, words], i) => h('button', {type: 'button', onclick: () => go(i)}, h('b', {}, thousands(n)), h('span', {}, words)));
  const total = buttons[last].firstChild, list = h('ol', {class: 'steps'}, buttons.map(b => h('li', {}, b))), box = h('div');
  root.append(h('div', {class: 'funnel'}, list, box));
  const s = stage(box, {ratio: 1.36, narrow: 1, draw, label: 'Map of the US with what is left after each step of the search.'});
  /** Shows step i; still: at once, without its small animation. */
  function enter(i, still = false) {
    step = i; age = still ? 99 : 0; begun = true; over = heap = null; wet.list = null;
    if (i < last || !still) { known = when.value = 0; wide = DAY; }
    tell();
    s.play();
  }
  const go = i => { running = false; enter(i); }, run = () => {
    const pressed = document.activeElement === first;
    running = true; shown = false; enter(0);
    if (pressed) again.focus({preventScroll: true});          // the first button is gone now, and this one does the same
  };
  const first = button('Run the search', run);
  first.classList.add('run', 'listen');
  box.append(first);

  function layout(w, hh) {
    const small = w < 560, high = small ? 46 : clamp(hh * .1, 40, 58), strip = {x: small ? 16 : 24, y: hh - high - (small ? 32 : 36), w: w - (small ? 32 : 52), h: high};
    const room = strip.y - (small ? 24 : 14), k = Math.min(w / W, room / H) * .95, m = {k, x: (w - W * k) / 2, y: (room - H * k) * .6};
    const now = {w, h: hh, small, strip, m, atlas: atlas(us, all, k, small)};
    const some = () => {                                      // the maps, a few milliseconds at a time
      if (L !== now) return;
      for (const t0 = performance.now(), {jobs} = now.atlas; jobs.length && performance.now() - t0 < 6;) jobs.shift()();
      if (now.atlas.jobs.length) requestAnimationFrame(some);
      s.redraw();
    };
    requestAnimationFrame(some);
    wet.list = null;
    return now;
  }

  // ---- one picture
  const at = ({x, y}) => [L.m.x + x * L.m.k, L.m.y + y * L.m.k], X = t => L.strip.x + t / DAY * L.strip.w;
  const sheet = (g, map, alpha) => {
    if (!map || alpha <= 0) return;
    const {m} = L;
    g.globalAlpha = alpha;
    g.drawImage(map, m.x - RIM * m.k, m.y - RIM * m.k, (W + 2 * RIM) * m.k, (H + 2 * RIM) * m.k);
    g.globalAlpha = 1;
  };
  function draw(g, w, hh, t, dt) {
    if (L?.w !== w || L.h !== hh) L = layout(w, hh);
    age += dt;
    if (running && step < last && age > HOLD) enter(step + 1);
    const {maps, land} = L.atlas, now = calm.matches ? 99 : age, swap = ease(clamp(now / .8, 0, 1)), ends = step === last, T = ends ? clamp(now / RAIN, 0, 1) * DAY : 0;
    const goal = KNOWN[known][0], left = Math.log(goal / wide);
    wide = calm.matches || Math.abs(left) < .01 ? goal : wide * Math.exp(left * (1 - Math.exp(-dt * 9)));
    sheet(g, land, 1);
    if (step > 0) sheet(g, maps[step - 1], ends ? 1 - clamp(now / 1.4, 0, 1) : 1 - swap);
    if (ends) fallen(g, now, T); else sheet(g, maps[step], step ? swap : 1);
    times(g, T, swap);
    if (!s.playing) return;
    if (ends ? now > RAIN + 1.2 && wide === goal : !running && age > 1) { running = false; s.pause(); }
  }

  /** The places: while they rain down, in the order of their starts, and afterwards those whose start is not too far off. */
  function fallen(g, now, T) {
    const {m, small} = L, raining = now < RAIN + FALL, share = clamp(now / RAIN, 0, 1);
    g.globalAlpha = raining ? share ** 3 : clamp(Math.log(wide / 1800) / Math.log(48), 0, 1) ** 1.4;
    if (g.globalAlpha) g.drawImage(glow, m.x, m.y, W * m.k, H * m.k);
    g.globalAlpha = 1;
    if (raining) soak(rain, until(rain, p => p.t > (now - FALL) / RAIN * DAY));
    else soak(stay, wide < DAY ? until(stay, p => p.off > wide) : 0);
    g.drawImage(wet.cv, 0, 0, L.w, L.h);
    const q = T / DAY * BINS, so = Math.floor(q), sum = raining ? hours.slice(0, so).reduce((a, b) => a + b, 0) + (q - so) * (hours[so] || 0) : counts.agree;
    total.textContent = thousands(Math.round(sum));           // it rises while it rains
    if (!raining && fits.hidden) tell();
    if (raining) falling(g, now);
    else marks(g, clamp((now - RAIN - FALL) / .5, 0, 1));
    if (shown) {
      const [x, y] = at(accounts[0]);
      pin(g, x, y, {size: small ? .8 : 1.1, edge: '#fff'});
      text(g, 'the right place', x - (small ? 12 : 20), y - (small ? 20 : 26), {bold: true, align: 'right', size: small ? 12 : 14, halo: C.bg});
    }
  }
  /** The number of the first place in a sorted list for which f is true. */
  const until = (list, f) => { let a = 0, b = list.length; while (a < b) { const m = a + b >> 1; if (f(list[m])) b = m; else a = m + 1; } return a; };
  /** Paints the first n places of a list on a canvas of their own. While it rains, more are added to those that are there. */
  function soak(list, n) {
    const same = list === wet.list;
    if (same && n === wet.n) return;
    const {w, h: hh, small} = L, {cv} = wet, g = cv.getContext('2d'), px = Math.min(2, devicePixelRatio || 1), from = same && list === rain && n > wet.n ? wet.n : 0;
    if (!from) {
      const [a, b] = [Math.round(w * px), Math.round(hh * px)];
      if (cv.width !== a || cv.height !== b) { cv.width = a; cv.height = b; }
      g.setTransform(px, 0, 0, px, 0, 0); g.clearRect(0, 0, w, hh);
      g.fillStyle = C.you; g.globalAlpha = .85;
    }
    const r = clamp((small ? 26 : 38) / Math.sqrt(list === stay ? n : 5000), small ? .5 : .7, small ? 1.7 : 2.4);
    for (let i = from; i < n; i++) {
      const [x, y] = at(list[i]);
      if (r < .9) g.fillRect(x - r, y - r, 2 * r, 2 * r); else { g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); }
    }
    wet.list = list; wet.n = n;
  }
  function falling(g, now) {
    const high = L.small ? 26 : 48, splash = .25;
    g.strokeStyle = C.you; g.lineWidth = 1.2;
    g.globalAlpha = .75; g.beginPath();
    for (let i = wet.n; i < rain.length; i++) {
      const u = (now - rain[i].t / DAY * RAIN) / FALL;        // 1: it lands
      if (u < 0) break;
      const [x, y] = at(rain[i]);
      g.moveTo(x, y - high * (1 - u) * 1.15 - high * .22); g.lineTo(x, y - high * (1 - u));
    }
    g.stroke();
    g.globalAlpha = .5; g.beginPath();
    for (let i = wet.n - 1; i >= 0; i--) {
      const u = (now - FALL - rain[i].t / DAY * RAIN) / splash;
      if (u > 1) break;
      if (i % 3) continue;
      const [x, y] = at(rain[i]), r = 1 + 5 * Math.max(0, u);
      g.moveTo(x + r, y); g.arc(x, y, r, 0, 7);
    }
    g.stroke();
    g.globalAlpha = 1;
  }

  /** White rings around some of the best places, and what the reader asked about. */
  function marks(g, u) {
    const {m, small, w} = L;
    g.globalAlpha = heap ? .25 : 1;
    for (const p of accounts) if (p !== over && near(p)) { const [x, y] = at(p); dot(g, x, y, (small ? 4 : 5.5) * u, null, C.ink); }
    g.globalAlpha = 1;
    if (heap) {
      const [x, y] = at(heap), r = Math.max(AROUND * m.k, small ? 4 : 6) + 5, size = small ? 13 : 15, a = x + heap.side * (r + 9), align = heap.side < 0 ? 'right' : 'left';
      dot(g, x, y, r, null, C.ink);
      text(g, heap.name, a, y - 1, {size, bold: true, align, halo: C.bg});
      text(g, `${thousands(heap.n)} places`, a, y + size + 3, {size, align, color: C.you, halo: C.bg});
    }
    if (!over || !near(over)) return;
    const [x, y] = at(over);
    dot(g, x, y, small ? 6 : 8, C.you, C.ink);
    tip(g, `${whereabouts(over)}\n${who(over).join('\n')}\nbegan at ${clock(over.start)}`, x, y, {w, size: small ? 12 : 13});
  }
  const near = p => Math.abs(p.start - START) <= wide;
  const whereabouts = ({km, town}) => km < 2 ? `near ${town}` : `${km} km from ${town}`;
  /** The planes that agree at one of the best places: ['5 × Dash 8', …]. */
  const who = ({earns}) => {
    const n = new Map();
    for (const [, type] of earns) n.set(type, (n.get(type) || 0) + 1);
    return [...n].sort((a, b) => b[1] - a[1]).map(([type, k]) => k > 1 ? `${k} × ${type}` : type);
  };

  /** Below the map: the day. Planes in the air, and at the end the starts of all places. */
  function times(g, T, swap) {
    const {strip: a, small, atlas: {bars}} = L, foot = a.y + a.h, b = a.w / BINS, ends = step === last, narrow = ends && known > 0;
    const title = {size: small ? 12 : 13, color: C.soft}, above = a.y - (small ? 8 : 12);
    text(g, ends ? `When ${small ? 'it' : 'the recording'} would have begun` : `Planes in the air${step ? ', without the jets' : ''}`, a.x, above, title);
    text(g, 'New York time', a.x + a.w, above, {...title, align: 'right'});
    const row = (list, top, color, alpha, share = () => 1) => {
      g.fillStyle = color;
      list.forEach((n, j) => { g.globalAlpha = alpha * share(j); if (g.globalAlpha) g.fillRect(a.x + j * b, foot - n / top * a.h, Math.max(1, b - 1), n / top * a.h); });
      g.globalAlpha = 1;
    };
    const planes = i => row(bars[i], Math.max(1, ...bars[0]), C.know, .5 * (ends ? 1 - swap : 1));
    if (!ends || swap < 1) planes(step ? 1 : 0);
    if (ends) row(hours, most, C.you, .9, j => (j + .5) * DAY / BINS > T ? 0 : narrow && Math.abs((j + .5) * DAY / BINS - START) > wide + 450 ? .28 : 1);
    line(g, [[a.x, foot], [a.x + a.w, foot]], {color: C.line, width: 1});
    for (const u of small ? [4, 10, 16, 22] : [0, 4, 8, 12, 16, 20, 24]) {
      const hour = u === 4 ? 'midnight' : u === 16 ? 'noon' : clock(u * 3600).replace(':00:00', ''), align = u ? u < 24 ? 'center' : 'right' : 'left';
      text(g, hour, X(u * 3600), foot + 11, {size: 12, color: C.soft, base: 'top', align});
    }
    if (ends && T < DAY) line(g, [[X(T), a.y - 4], [X(T), foot]], {width: 1.5});
    if (!narrow) return;
    const x0 = X(Math.max(0, START - wide)), x1 = X(Math.min(DAY, START + wide));
    g.fillStyle = '#ffffff24'; g.fillRect(x0, a.y - 4, x1 - x0, a.h + 4);
    line(g, [[X(START), a.y - 4], [X(START), foot]], {width: 1.5});
  }

  // ---- what the reader can do
  const closest = (x, y) => {
    let best = null, d = 22;
    if (L && step === last && age > RAIN) for (const p of accounts) if (near(p)) { const [a, b] = at(p), e = Math.hypot(a - x, b - y); if (e < d) { d = e; best = p; } }
    return best;
  };
  s.hover((x, y) => { const p = x === null ? null : closest(x, y); if (p !== over) { over = p; if (p) heap = null; tell(); } });
  const say = says(), fits = readout('Places that fit', 'you');
  fits.setAttribute('aria-live', 'polite');
  const when = slider({label: 'How well is the start known?', min: 0, max: KNOWN.length - 1, step: 1, value: 0, kind: 'you', write: i => KNOWN[i][1],
    change: i => { known = i; over = heap = null; end(); }});
  const reveal = button('Show the right place', () => { shown = !shown; reveal.textContent = `${shown ? 'Hide' : 'Show'} the right place`; end(); });
  const again = button('Run it again', run), pick = random(7);
  function end() { if (step < last || age < RAIN) { running = false; enter(last, true); } tell(); s.play(); }          // what the reader asks is about the last map
  /** Points at one of the best places, or at a heap, on the map with all places. */
  const point = (place, pile) => { known = when.value = 0; end(); over = place; heap = pile; tell(); };
  /** One of the best places after the other, those with the most planes first. */
  const queue = accounts.filter(p => p.rank > 1).sort((a, b) => b.earns.length - a.earns.length || pick() - .5);
  const next = () => { const p = queue.shift(); queue.push(p); point(p, null); };
  function tell() {
    const ends = step === last;
    buttons.forEach((b, i) => {
      b.toggleAttribute('data-done', i <= step);
      if (i === step) b.setAttribute('aria-current', 'step'); else b.removeAttribute('aria-current');
    });
    first.hidden = begun; again.hidden = !begun;
    fits.hidden = !ends || !calm.matches && age < RAIN + FALL;
    if (!ends) total.textContent = thousands(counts.agree);
    fits.set(thousands(counts.within[KNOWN[known][0]] ?? counts.agree), known ? `with a start up to ${KNOWN[known][1].slice(3)} from ${clock(START)}` : 'with a start at any time of that day');
    say.set(!begun ? 'This is one day of flights. Run the search, and see what each step leaves.'
      : heap ? heap.words
        : over ? `${several(over.earns.length, 'fly-overs')} agree ${whereabouts(over)}: ${who(over).join(', ')}. The recording would have begun at ${clock(over.start)}.`
          : ends && known ? 'Only places with a start inside the bright window are left. The right one is always among them.'
            : ends && shown ? 'The right place is on Long Island, near New York. The votes alone can’t tell it from the others.' : steps[step][2]);
    s.say(`Map of the US. ${say.textContent}`);
    s.redraw();
  }
  tell();
  root.append(tells(say, fits), row(when, reveal, again),
    tries([...HEAPS.map(q => [q.button, () => point(null, q)]), ['One of the best places', next]]),
    h('figcaption', {}, 'The numbers are from one run of the program with our recording. The map shows one flight in six, and all places as a glow. Dots are single places: all of them with a start up '
      + 'to 5 minutes from the right one, and some of the others. White rings mark 48 of the best. Tap one to see who flew there. Who makes the heaps is a check made for this page.'));
}

/** The places as lights: rain, 10,000 of the whole day in order of start; stay, places in order of how far their start is from the right one,
 *  each only once; glow, how thick all of them lie, as a picture. */
function lights({n, x, y, start}, [many, some], {w, h: high, px}) {
  const p = Array.from({length: n}, (_, i) => ({x: x[i], y: y[i], t: start[i], off: Math.abs(start[i] - START)}));
  const stay = p.filter(({off}, i) => i < many ? off > 1800 : i < many + some ? off > 300 : true).sort((a, b) => a.off - b.off);
  const cv = document.createElement('canvas'), g = cv.getContext('2d');
  cv.width = w; cv.height = high;
  const im = g.createImageData(w, high);
  for (let i = 0; i < px.length; i++) {
    const v = px[i] / 255, hot = clamp((v - .62) / .38, 0, 1);
    im.data.set([255, mix(106, 226, hot), mix(169, 238, hot), 255 * clamp(v * 1.35, 0, 1)], 4 * i);
  }
  g.putImageData(im, 0, 0);
  return {rain: p.slice(0, many).sort((a, b) => a.t - b.t), stay, glow: cv};
}
