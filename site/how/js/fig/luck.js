// The 25 places that sound best, every plane that passed each of them, and one question: does the place have a plane at
// the moment a further plane is heard? Asked at the real moment, and at any other, where a match can only be luck.
import {stage, calm, C, text, line, dot, pin} from '../lib/stage.js';
import {row, choice, button, tries, readout, h} from '../lib/ui.js';
import {clock, clamp, random, ease, mix} from '../lib/physics.js';
import {json} from '../lib/data.js';

const FOURTH = 783;                                           // about when a Cessna Caravan is heard closest (nobody told the program)
const NAMES = {[FOURTH]: 'a fourth plane', 1408.8: 'the third plane'};
const APART = 35;                                             // s: random moments keep this far from every plane heard
const NEAR = 120;                                             // s either side in the close-up

export default async function mount(root) {
  const [luck, {planes}] = await Promise.all([json('luck.json'), json('planes.json')]);
  const {spots, window: WIN, third: THIRD, from, to, chance, bar} = luck, N = spots.length;
  const SEARCH = [planes[0].closest, planes[1].closest], TRUE = spots.findIndex(p => p.km < 1);
  const first = from + WIN, last = to - WIN;

  // For every second of the three hours: which places have a plane heard within 15 s of it.
  const has = spots.map(p => {
    const on = new Uint8Array(to - from + 1);
    for (const [t] of p.planes) on.fill(1, Math.max(0, Math.ceil(t - WIN) - from), Math.max(0, Math.floor(t + WIN) - from + 1));
    return on;
  });
  const fits = m => has.map(on => on[Math.round(m) - from] === 1);
  const count = (...ms) => has.reduce((n, on) => n + ms.every(m => on[Math.round(m) - from]), 0);
  const free = [];
  for (let m = first; m <= last; m++) if ([...SEARCH, THIRD, FOURTH].every(t => Math.abs(m - t) >= APART)) free.push(m);

  // How often 0, 1, 2 … places match. One moment: every free second. Two moments: 40,000 random pairs of them.
  const share = {1: Array(6).fill(0), 2: Array(3).fill(0)}, r = random(11);
  for (const m of free) share[1][Math.min(5, count(m))] += 1 / free.length;
  for (let i = 0; i < 40000; i++) share[2][Math.min(2, count(r.pick(free), r.pick(free)))] += 1 / 40000;
  const mean = {1: free.reduce((n, m) => n + count(m), 0) / free.length, 2: has.reduce((n, on) => n + (free.reduce((k, m) => k + on[m - from], 0) / free.length) ** 2, 0)};
  const luckiest = free.reduce((a, b) => count(b) > count(a) ? b : a);

  const now = {m: THIRD, ask: 'third'}, thrown = [];
  let tween = 0, timer = 0, B = null;
  const moments = () => now.ask === 'both' ? [FOURTH, THIRD] : [now.m], pair = () => now.ask === 'both' ? 2 : 1;

  const box = h('div'), low = h('div'), below = h('div', {class: 'below', hidden: true}, low);         // below: the tally's own picture on narrow screens
  root.classList.add('hold');
  root.append(box);
  const s = stage(box, {ratio: 1.72, narrow: .96, draw});
  const s2 = stage(low, {ratio: 2.8, narrow: 1.6, label: 'How many of the 25 places have a plane at a random moment: none, one, two or more.',
    draw: (g, w, hh) => tally(g, {x: 16, y: 72, w: w - 32, h: hh - 130}, w < 560, 26)});

  function draw(g, w, hh) {
    const small = w < 560, apart = w < 1060, R = small ? {y: 92, h: hh - 92 - 32} : {y: 104, h: hh - 104 - 46}, ms = moments();
    const O = small ? {x: 26, w: w * .47 - 26} : {x: 46, w: apart ? w * .56 - 46 : w * .4};
    const x = O.x + O.w + (small ? 16 : 34), Z = {x, w: apart ? w - x - (small ? 12 : 20) : w * .19};
    const all = ms.map(fits);
    B = {
      small, R, O, Z, ms, all, lit: spots.map((_, i) => all.every(f => f[i])), rh: R.h / N, end: R.y + R.h, sec: 2 * NEAR / Z.w,
      X: m => O.x + (m - from) / (to - from) * O.w, Y: i => R.y + (i + .5) * R.h / N,
    };
    hours(g);
    closeup(g);
    matches(g);
    marker(g);
    below.hidden = !apart;
    if (apart) s2.redraw(); else tally(g, {x: Z.x + Z.w + 44, y: 104, w: w - Z.x - Z.w - 70, h: hh - 104 - 98}, false, 26);
  }

  // three hours, 25 places
  function hours(g) {
    const {small, O, R, X, Y, lit, end, ms, rh} = B, tiny = {size: 12, color: C.soft}, tight = O.w < 450, mid = X((SEARCH[0] + SEARCH[1]) / 2) + 12;
    g.fillStyle = C.sea; g.fillRect(O.x, R.y - 4, O.w, R.h + 8);
    g.fillStyle = C.lift; g.fillRect(X(0), R.y - 4, X(3600) - X(0), R.h + 8);
    text(g, small ? '25 places' : `25 places, the best-sounding one on top${tight ? '' : '. A dot is a plane passing by'}`, O.x, small ? 20 : 26, {color: C.soft, size: small ? 12 : 13});
    for (const t of SEARCH) line(g, [[X(t), R.y - 4], [X(t), end + 4]], {color: C.hear, width: 1, alpha: .45});
    if (small) SEARCH.forEach((t, i) => ms.every(m => Math.abs(X(m) - X(t)) > 9) && text(g, i + 1, X(t), R.y - 10, {size: 12, color: C.hear, align: 'center'}));
    else if (ms.every(m => Math.abs(X(m) - mid) > 60)) text(g, 'planes 1 and 2', mid, R.y - 11, {size: 12, color: C.hear, align: 'center', halo: C.bg});
    spots.forEach((p, i) => {
      line(g, [[O.x, Y(i)], [O.x + O.w, Y(i)]], {color: C.faint, width: 1});
      if (rh > 14 || i % 5 === 4 || !i) text(g, i + 1, O.x - 7, Y(i), {size: 12, color: lit[i] ? C.you : C.soft, bold: lit[i], align: 'right', base: 'middle'});
      for (const [t, d] of p.planes) dot(g, X(t), Y(i), mix(small ? 2.2 : 3.1, small ? 1.2 : 1.5, d / 10000), '#ffffffc0');
    });
    const names = tight ? ['−1 h', 'start', 'end', '+1 h'] : ['an hour before', 'recording starts', 'recording ends', 'an hour after'];
    [from, 0, 3600, to].forEach((t, i) => text(g, names[i], X(t), end + 11, {...tiny, align: ['left', 'center', 'center', 'right'][i], base: 'top'}));
    if (thrown.length) for (const m of thrown.at(-1).ms) dot(g, X(m), end + 4, 2, C.ink);
  }

  // a few minutes around the moment, or around each of the two
  function closeup(g) {
    const {small, R, Z, Y, ms, all, end} = B, zw = (Z.w - 10 * (ms.length - 1)) / ms.length, near = ms.length > 1 ? NEAR / 2 : NEAR, half = WIN / near * zw / 2;
    text(g, small ? 'Close-up' : ms.length > 1 ? 'Close-up of both moments' : 'Close-up: four minutes', Z.x, small ? 20 : 26, {color: C.soft, size: small ? 12 : 13});
    ms.forEach((m, j) => {
      const x = Z.x + j * (zw + 10), mid = x + zw / 2, ZX = t => mid + (t - m) / near * zw / 2;
      g.fillStyle = C.sea; g.fillRect(x, R.y - 4, zw, R.h + 8);
      for (let i = 0; i < N; i++) line(g, [[x, Y(i)], [x + zw, Y(i)]], {color: C.faint, width: 1});
      g.fillStyle = `${C.hear}38`; g.fillRect(mid - half, R.y - 4, 2 * half, R.h + 8);
      line(g, [[mid, R.y - 4], [mid, end + 4]], {color: C.hear, width: 1});
      text(g, short(m), mid, R.y - 13, {size: 13, color: C.hear, bold: true, align: 'center'});
      text(g, `${near / 60} min before`, x, end + 11, {size: 12, color: C.soft, base: 'top'});
      if (ms.length < 2 && !small) text(g, `${near / 60} min after`, x + zw, end + 11, {size: 12, color: C.soft, align: 'right', base: 'top'});
      g.save();
      g.beginPath(); g.rect(x, R.y - 6, zw, R.h + 12); g.clip();
      const hit = [];
      spots.forEach((p, i) => {
        for (const [t] of p.planes) {
          if (all[j][i] && Math.abs(t - m) <= WIN) hit.push([ZX(t), Y(i)]);
          else if (Math.abs(t - m) < near + 9) dot(g, ZX(t), Y(i), small ? 2.6 : 4, C.know);
        }
      });
      g.restore();
      for (const [a, b] of hit) dot(g, a, b, small ? 4 : 6, C.you, C.ink);
    });
  }

  // the places that fit, named when they are few
  function matches(g) {
    const {small, O, Z, Y, rh, lit, ms} = B, few = lit.filter(Boolean).length < (small ? 4 : 9);
    let left = false;                                         // rows close together: every second name goes to the left
    spots.forEach((p, i) => {
      if (!lit[i]) return;
      g.fillStyle = `${C.you}40`;
      g.fillRect(O.x, Y(i) - rh / 2, O.w, rh); g.fillRect(Z.x, Y(i) - rh / 2, Z.w, rh);
      if (!few) return;
      left = rh < 14 && lit[i - 1] && !left;
      const real = i === TRUE, E = ms.length > 1 ? O : Z, x = left ? E.x + 6 : E.x + E.w - 6, words = real ? `${small ? '' : 'the '}real place` : `${far(p)}${small ? '' : ' away'}`;
      const tw = text(g, words, x, Y(i), {size: 12, align: left ? 'left' : 'right', base: 'middle', bold: true, halo: C.sea});
      if (real && E.w > 215) pin(g, left ? x + tw + 11 : x - tw - 11, Y(i) + 7, {size: .45});
    });
  }

  // the moment itself: a line to take hold of
  function marker(g) {
    const {small, O, R, X, ms, end} = B, look = {size: 13, color: C.hear, bold: true, halo: C.bg};
    for (const m of ms) line(g, [[X(m), R.y - 20], [X(m), end + 4]], {color: C.hear, width: 2.5});
    for (const m of ms) dot(g, X(m), R.y - 24, 7, C.hear, C.ink);
    if (ms.length > 1) ms.forEach((m, j) => text(g, short(m), X(m) + (j ? 1 : -1), R.y - 52, {...look, align: j ? 'left' : 'right'}));
    else text(g, small ? short(ms[0]) : when(ms[0]), clamp(X(ms[0]), O.x + (small ? 18 : 78), O.x + O.w - (small ? 20 : 78)), R.y - 53, {...look, align: 'center'});
  }

  // how often luck does it: one dot for each random moment, the outline is where 100 dots end up on average
  function tally(g, H, small, top) {
    const ms = moments(), two = ms.length > 1, v = share[ms.length], cols = v.length, cw = H.w / cols, most = Math.max(...v) * 100;
    const size = n => Math.min(cw * .84 / n, H.h / (most / n + 2)), n = [2, 3, 4, 5, 6, 7, 8, 9, 10].reduce((a, b) => size(b) > size(a) ? b : a);   // dots in a row
    const sp = Math.min(24, size(n)), base = H.y + H.h, mid = k => H.x + (k + .5) * cw;
    const real = two ? count(FOURTH, THIRD) : count(now.ask === 'fourth' ? FOURTH : THIRD), got = Array(cols).fill(0);
    text(g, two ? 'Asked at 100 random pairs of moments' : 'Asked at 100 random moments', H.x, top, {bold: true, size: 13});
    text(g, thrown.length ? `${thrown.length} asked so far, one dot each` : 'The outlines show what to expect', H.x, top + 20, {size: 12, color: C.soft});
    for (const {k: many} of thrown) {
      const k = Math.min(cols - 1, many), i = got[k]++;
      dot(g, mid(k) + (i % n - (n - 1) / 2) * sp, base - (Math.floor(i / n) + .5) * sp, sp * .38, C.know);
    }
    v.forEach((x, k) => {
      const high = x * 100 / n * sp, here = k === real;
      g.strokeStyle = C.line; g.lineWidth = 1.5;
      g.strokeRect(mid(k) - n * sp / 2 - 2, base - high - 1, n * sp + 4, high + 1);
      if (x >= .005) text(g, (x * 100).toFixed(0), mid(k), base - Math.max(high, Math.ceil(got[k] / n) * sp) - 8, {size: 12, color: C.soft, align: 'center'});
      text(g, k === cols - 1 ? `${k}+` : k, mid(k), base + 8, {size: 13, align: 'center', base: 'top', bold: here, color: here ? C.ink : C.soft});
    });
    const rx = mid(real), words = two ? 'the two real moments' : `at ${short(now.ask === 'fourth' ? FOURTH : THIRD)}`;
    line(g, [[rx - 9, base + 27], [rx + 9, base + 27]], {color: C.hear, width: 3});
    text(g, words, clamp(rx, H.x + 34, H.x + H.w - 60), base + 35, {size: 12, color: C.hear, align: 'center', base: 'top', bold: true});
    text(g, small && two ? 'places' : 'places that have a plane', H.x + H.w, base + (H.y > 90 ? 58 : 35), {size: 12, color: C.soft, align: 'right', base: 'top'});
  }

  const mmss = m => clock(m === THIRD ? Math.floor(m) : m);   // 23:28.8 is written 23:28, as everywhere on the page
  const short = m => m < 0 ? `−${mmss(-m)}` : m > 3600 ? `+${mmss(m - 3600)}` : mmss(m);
  const when = m => NAMES[m] ? `${short(m)}, ${NAMES[m]}` : m < 0 ? `${mmss(-m)} before the start` : m > 3600 ? `${mmss(m - 3600)} after the end` : `at ${mmss(m)}`;
  const far = p => `${Math.round(p.km).toLocaleString('en-GB')} km`;

  // ---- the line can be held, and the pictures pulled sideways
  const go = m => { now.ask = 'free'; now.m = clamp(Math.round(m), first, last); show(); };
  s.handle({
    at: () => B ? [B.X(now.ask === 'both' ? THIRD : now.m), B.R.y - 24] : [0, 0], label: 'The moment to ask about', hint: true, cursor: 'ew-resize',
    value: () => `${when(now.m)}: ${count(now.m)} of ${N} places have a plane`,
    move: x => go(from + (x - B.O.x) / B.O.w * (to - from)), nudge: (dx, dy, big) => go(now.m + (dx || -dy) * (big ? 60 : 5)),
  });
  let grab = null;
  s.scrub((x, y, phase) => {
    if (phase === 'start') grab = x > B.Z.x - 8 && x < B.Z.x + B.Z.w ? {x, m: now.ask === 'both' ? THIRD : now.m} : x < B.O.x + B.O.w + 8 && x > B.O.x - 8 ? 'line' : null;
    if (!grab || (phase !== 'start' && phase !== 'move')) return;
    if (grab === 'line') go(from + (x - B.O.x) / B.O.w * (to - from));
    else if (x !== grab.x) go(grab.m - (x - grab.x) * B.sec);
  });

  // ---- controls
  const ask = choice({label: 'Ask about', value: 'third', change: v => pick(v), options: [
    ['third', `${mmss(THIRD)}, the third plane`], ['fourth', `${mmss(FOURTH)}, a fourth plane`], ['both', 'Both planes'], ['free', 'Any other moment']]});
  const one = button('One random moment', () => throwAt(1)), many = button('100 random moments', () => throwAt(100), {main: true});
  const here = readout('Places with a plane now', 'you'), usual = readout('Measured at random moments'), wrong = readout('Estimated from the traffic');
  const note = h('figcaption', {'aria-live': 'polite'});
  root.append(row(ask, many, one), below, h('div', {class: 'readouts'}, here, usual, wrong), tries([
    [`Ask at ${mmss(SEARCH[0])}, plane 1’s own moment`, () => slide(SEARCH[0])],
    ['Find the luckiest second', () => slide(luckiest)],
    ['Now ask with two planes', () => { ask.value = 'both'; pick('both'); throwAt(100); }],
  ]), note);

  function pick(v) {
    if (v === 'free') { slide(2460); return; }
    halt();
    now.ask = v;
    if (v !== 'both') now.m = v === 'fourth' ? FOURTH : THIRD;
    show();
  }
  function slide(m) {
    halt();
    const a = now.m, t0 = performance.now(), ms = calm.matches ? 0 : 700, step = t => {
      const u = ms ? ease(clamp((t - t0) / ms, 0, 1)) : 1;
      go(mix(a, m, u));
      if (u < 1) tween = requestAnimationFrame(step);
    };
    tween = requestAnimationFrame(step);
  }
  const halt = () => { cancelAnimationFrame(tween); clearInterval(timer); timer = 0; };
  let kind = 1;
  function throwAt(n) {                                       // asks at random moments and keeps count
    halt();
    if (kind !== pair() || n > 1 || thrown.length > 99) thrown.length = 0;
    kind = pair();
    const once = () => { const ms = kind > 1 ? [r.pick(free), r.pick(free)] : [r.pick(free)]; thrown.push({ms, k: count(...ms)}); return ms; };
    if (n === 1 && kind === 1) { const [m] = once(); now.ask = 'free'; now.m = m; show(); return; }
    let left = n;
    timer = setInterval(() => {
      do once(); while (--left > 0 && calm.matches);
      if (left <= 0) halt();
      show();
    }, 35);
  }

  function say(ms, n) {                                      // the picture in words
    const [m] = ms, close = t => Math.abs(m - t) <= WIN, event = [THIRD, FOURTH].find(close);
    if (ms.length > 1) return 'Only one place has a plane at both moments, and it is the real one. We looked for the fourth plane for this page, '
      + 'knowing the answer: this is not a result of the program.';
    if (SEARCH.some(close)) return `${n} of ${N} places have a plane here. No wonder: this is one of the two planes the search used to choose them.`;
    if (!n) return 'No place has a plane at this moment.';
    if (event) {
      const at = fits(m), who = spots.filter((_, i) => at[i]).map(p => p === spots[TRUE] ? 'the real one' : `one ${far(p)} away`);
      return `At ${mmss(event)}, when ${NAMES[event]} is heard, ${n} of the ${N} places ${n > 1 ? 'have' : 'has'} a plane: ${who.join(' and ')}.`;
    }
    const why = m < 0 || m > 3600 ? 'The recording wasn’t even running' : 'No plane is heard at its closest then';
    return `${n} of ${N} places ${n > 1 ? 'have' : 'has'} a plane at this moment. ${why}, so ${n > 1 ? 'they match' : 'it matches'} by luck.`;
  }
  function show() {
    many.textContent = `100 random ${pair() > 1 ? 'pairs' : 'moments'}`; one.textContent = `One random ${pair() > 1 ? 'pair' : 'moment'}`;
    if (kind !== pair()) { thrown.length = 0; kind = pair(); }
    ask.value = now.ask;
    const ms = moments(), n = count(...ms), two = ms.length > 1, p = chance ** ms.length;
    here.set(`${n} of ${N}`, two ? 'at both moments' : when(now.m));
    usual.set(`${mean[ms.length].toFixed(1)} of ${N}`, `on average, over ${two ? 'all pairs of moments' : `${free.length.toLocaleString('en-GB')} different seconds`}`);
    wrong.set((p * (N - 1)).toFixed(two ? 2 : 1), `wrong places by luck, “located” needs fewer than ${bar}`);
    const words = say(ms, n), often = thrown.filter(t => t.k >= (two ? 1 : 2)).length;
    const tried = thrown.length < 100 ? '' : ` ${often} of the last 100 random ${two ? 'pairs of moments gave at least one place' : 'moments gave two places or more'}.`;
    if (note.textContent !== words + tried) note.textContent = words + tried;
    s.say(`25 places in rows, a dot for each plane that passed them. ${words}`);
    s.redraw();
  }
  show();
}
