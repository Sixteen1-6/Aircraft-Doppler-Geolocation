// The one line of maths as a picture that moves. It is the real hour: at every place on the map, the five planes would have
// drawn five curves. How well these lie on the five lines that were heard gives points, and a plane that passed there and that
// nobody heard takes some away. Every piece of the formula and of the sentence has its place in the picture.
import {stage, calm, C, text, line, dot, plane, pin, colour} from '../lib/stage.js';
import {h, row, button, says, tells, pausing} from '../lib/ui.js';
import {clamp, mix, ease} from '../lib/physics.js';
import {flyby, START, SIDE, OPEN} from '../lib/flyby.js';
import {json, stacks} from '../lib/data.js';
import {view, coast, scale} from '../lib/maps.js';

/** Lights up what belongs together: everything in home with the same data-piece, by mouse, finger or keyboard.
 *  change(name or null) is told what is lit. */
export function pieces(home, change = () => {}) {
  const all = [...home.querySelectorAll('[data-piece]')];
  let lit = null;
  const show = name => {
    if (name === lit) return;
    lit = name;
    for (const e of all) {
      e.classList.toggle('on', e.dataset.piece === name);
      if (e.matches('[role=button]')) e.setAttribute('aria-pressed', e.dataset.piece === name);
    }
    change(name);
  };
  const of = e => e.target.closest?.('[data-piece]')?.dataset.piece || null;
  home.addEventListener('pointerover', e => { if (e.pointerType === 'mouse') show(of(e)); });
  home.addEventListener('pointerleave', e => { if (e.pointerType === 'mouse') show(null); });
  home.addEventListener('click', e => show(of(e)));
  home.addEventListener('focusin', e => { if (of(e)) show(of(e)); });
  home.addEventListener('keydown', e => {                    // a word that acts as a button: the space bar must not scroll the page
    if (e.target.matches('[role=button]') && [' ', 'Enter'].includes(e.key)) { e.preventDefault(); show(of(e)); }
  });
}

// What each piece means, the chapter about it, and the place that shows it best: [east, north] in metres from the microphone.
const PIECES = {
  answer: ['The place where the points are highest is the answer.', '#exact', 'How sharp the answer is', [-33, -56]],
  best: ['Every place is tried. Each dot here is one of them, and the larger it is, the more points it has.', '#country', 'Thousands of places fit by coincidence'],
  heard: ['Five lines were heard that a plane of the day can explain. Each of them adds its points.', '#trace', 'Following a faint line through the noise', [150, 260]],
  worth: ['How many times likelier the right plane fits like this than luck. The logarithm of that gives the points.', '#score', 'A good fit earns points', [80, 60]],
  share: ['The share: the part of the heard line that lies on the curve. It is drawn in white here.', '#score', 'A good fit earns points', [420, 520]],
  curve: ['What this plane would have sounded like at this place. Its note is higher while it comes, and lower once it leaves.', '#wave', 'A plane’s note falls as it passes', [620, 900]],
  silent: ['A plane that passed close by and wasn’t heard takes points away: the hollow ones.', '#quiet', 'Silent planes cost points', [0, 5000]],
};
const BEST = {pin: PIECES.answer[3], start: START + .2};     // the answer, where the page's own measure gives the program's 42.0 points
const FULL = 42, WINDOW = [-.1e3, 3.3e3, 11.4e3];            // points; middle of the map and metres from its south to its north
// How exactly a curve has to lie on its line depends on how steady engine and wind were. For each plane the tolerance of the
// program (match.py) that suits it at the right place, and what that means in rows of pitch and in seconds.
const SUITS = [4, 2, 3, 2, 2], WIDE = {2: [.5, .5], 3: [1, .8], 4: [2, .8]};
const PINK = 'rgba(255, 106, 169, .24)', plain = v => Math.abs(v) < .05 ? '0' : v.toFixed(1).replace('-', '−');
const seconds = Array.from({length: 2 * SIDE + 1}, (_, i) => i - SIDE);

/** Where a list of [x, y] has x, in between by a straight line. NaN outside. */
function along(pts, x) {
  let a = 0, b = pts.length - 1;
  if (b < 1 || x < pts[0][0] || x > pts[b][0]) return NaN;
  while (b - a > 1) { const m = (a + b) >> 1; if (pts[m][0] <= x) a = m; else b = m; }
  return mix(pts[a][1], pts[b][1], (x - pts[a][0]) / (pts[b][0] - pts[a][0]));
}
/** The point of a way [[t, east, north, height], …] that is nearest to a pin, and the direction there. */
function nearest(way, [e, n]) {
  let k = 1, best = Infinity;
  for (let i = 1; i < way.length - 1; i++) { const d = Math.hypot(way[i][1] - e, way[i][2] - n, way[i][3]); if (d < best) { best = d; k = i; } }
  return spot(way, way[k][0]);
}
function spot(way, t) {
  const k = clamp(Math.floor((t - way[0][0]) / (way[1][0] - way[0][0])), 0, way.length - 2), [p, q] = [way[k], way[k + 1]], u = clamp((t - p[0]) / (q[0] - p[0]), 0, 1);
  return {t, e: mix(p[1], q[1], u), n: mix(p[2], q[2], u), up: mix(p[3], q[3], u), turn: Math.atan2(q[1] - p[1], q[2] - p[2])};
}

/** The coast in the data is a chain of straight pieces. With its corners cut off twice it is a coast again. */
const round = ring => [0, 1].reduce(q => q.flatMap(([x, y], i) => {
  const [a, b] = q[(i + 1) % q.length], u = Math.min(.25, 350 / (Math.hypot(a - x, b - y) || 1));
  return [[mix(x, a, u), mix(y, b, u)], [mix(x, a, 1 - u), mix(y, b, 1 - u)]];
}), ring);

export default async function mount(root) {
  const [F, S, {land}] = await Promise.all([flyby(), stacks(), json('planes.json')]), shores = land.map(round);
  const five = F.pairs([0, 0], START).map(({l, f}) => {
    const on = l.level.filter((_, i) => l.strength[i] > 0), hi = Math.min(180, Math.max(...on) + 22), lo = Math.max(0, Math.min(...on) - 22);
    return {l, f, hi, lo, way: F.way(f, START + l.t - 170, START + l.t + 170), image: colour(S.sheet(l.j).px, S.w, S.h), heard: seconds.map((s, i) => [s, l.strength[i] > 0 ? l.level[i] : NaN])};
  });

  /** Everything the formula says about a place. The start is the one that suits the five planes best. */
  function weigh(place, start = F.clock(place, F.clock(place, START, 12, 3), 2, 1)) {
    const all = F.place(place, start), lines = five.map(({l, f}, k) => {
      const held = all.matches.find(m => m.l === l && m.f === f), {share, note, closest, near} = F.judge(l, f, place, start, SUITS[k]);
      return {share, note, middle: closest + note, points: held ? held.worth : 0, held: Boolean(held), far: !held && near > OPEN.reach, pts: F.drawn(l, f, place, start, note).pts};
    });
    return {pin: place, start, lines, silent: all.silent.filter(s => s.cost >= .05), cost: all.cost, points: lines.reduce((s, l) => s + l.points, 0) - all.cost};
  }
  /** The part of line k that lies on its curve: the seconds that count at least half. */
  function on(k) {
    const {pts, middle} = me.lines[k], {heard} = five[k], [a, b] = WIDE[SUITS[k]];
    return heard.map(([s, r], i) => {
      const c = along(pts, s), rise = Math.min(8, Math.abs((heard[i + 1]?.[1] || r) - r));
      return [s, Math.abs(c - r) <= 1.18 * Math.hypot(a * (.7 + .03 * Math.abs(c - middle)), rise * b) ? r : NaN];
    });
  }
  /** Only the number, for the many places of the map. */
  const quick = place => { const start = F.clock(place, START, 8, 4), a = F.place(place, start); return a.matches.reduce((s, m) => s + (five.some(p => p.l === m.l && p.f === m.f) ? m.worth : 0), 0) - a.cost; };

  let me = weigh([-1500, 1300]), lit = null, mine = calm.matches, L = null, V = null, turn = 4.7, tween = 0, scan = null, swept = false, held = 0;
  const tried = [];                                          // [east, north, points] of the places the pin has been to
  function go(place, start) {
    if (V) place = [clamp(place[0], V.E(46), V.E(L.map[2] - 46)), clamp(place[1], V.N(L.map[3] - 26), V.N(40))];
    me = weigh(place, start);
    if (tried.every(([a, b]) => Math.hypot(a - me.pin[0], b - me.pin[1]) > 240)) tried.push([...me.pin, me.points]);
  }

  // ---- words
  const say = says();
  function words() {
    if (performance.now() < held || say.matches(':hover')) return;                    // the way to the chapter stays for a moment
    const [loud] = [...me.silent].sort((a, b) => b.cost - a.cost), n = me.lines.filter(l => l.points > 1).length;
    say.set(me.points > 36 ? 'All five curves lie on their lines. No other place in the country has as many points.'
      : loud?.cost > 1.2 ? `Here ${/^([aA]|H160|RV)/.test(loud.f.type) ? 'an' : 'a'} ${loud.f.type} passed ${(loud.near / 1000).toFixed(1)}\u00a0km away, and nobody heard it. That costs ${plain(loud.cost)} points.`
        : me.points > 17 ? 'Close. The curves begin to lie on their lines.'
          : n > 1 ? `${['', '', 'Two', 'Three', 'Four', 'Five'][n]} of the five curves lie on their lines here, more or less. The others earn hardly any points.`
            : 'The pink curves miss the blue lines here. So this place has hardly any points.');
    s.say(`A map with the ways of five planes, and a place you can move. Beside it the five lines that were heard, and the curves these planes would draw at the place: ${plain(me.points)} points.`);
  }
  function light(name) {
    lit = name;
    if (name) {
      const [what, to, title] = PIECES[name];
      say.replaceChildren(`${what} `, h('a', {href: to}, document.querySelector(`${to} h2`)?.textContent || title));
      held = Infinity;
      if (!s.playing && !mine && PIECES[name][3]) go(PIECES[name][3], name === 'answer' ? BEST.start : undefined);
    } else { held = performance.now() + 5000; setTimeout(words, 5100); }
    s.redraw();
  }
  /** Goes through all the places of the map, half a kilometre apart, from the north to the south. */
  function* places() {
    const [e0, e1] = [V.E(0), V.E(L.map[2])], [n0, n1] = [V.N(L.map[3]), V.N(0)];
    for (let n = Math.floor(n1 / 500) * 500; n > n0; n -= 500) for (let e = Math.ceil(e0 / 500) * 500; e < e1; e += 500) { tried.push([e, n, quick([e, n])]); yield; }
  }

  // ---- the picture
  const box = h('div');
  root.append(box, tells(say));
  const s = stage(box, {draw, auto: true, ratio: 1.3, narrow: .8});
  const stop = () => { cancelAnimationFrame(tween); mine = true; s.pause(); };
  root.append(row(pausing(s, () => { cancelAnimationFrame(tween); mine = false; }), button('Go to the best place', () => slide(BEST))),
    h('figcaption', {}, 'The real hour with its five planes. The place moves by itself until you drag it, and for every place the start that suits it best is taken.'));
  function slide({pin: to, start}) {
    const from = me.pin, t0 = performance.now(), step = t => {
      const u = ease(clamp((t - t0) / 1300, 0, 1));
      go([mix(from[0], to[0], u), mix(from[1], to[1], u)], u === 1 ? start : undefined);
      held = 0; words(); s.redraw();
      if (u < 1) tween = requestAnimationFrame(step);
    };
    stop();
    tween = requestAnimationFrame(step);
  }

  /** Where everything goes: the map, and beside it (or below, on a phone) five small pictures with a share and points each. */
  function plan(w, high) {
    if (w >= 560) {
      const left = Math.round(w - clamp(w * .53, 330, 430)), x = left + 38, end = w - 14, pw = end - x - 136, top = 34, each = (high - top - 104) / 5, y = k => top + k * each;
      return {map: [0, 0, left, high], heads: [[x, 22], [end - 74, 22], [end, 22]], pics: [0, 1, 2, 3, 4].map(k => [x, y(k) + 4, pw, each - 8]),
        number: ([px, py, , ph]) => [px - 14, py + ph / 2 + 5], share: ([, py, , ph]) => [end - 74, py + ph / 2 + 6, 'right'], points: ([, py, , ph]) => [end, py + ph / 2 + 7, 'right'],
        silent: [x, y(5) + 26, end], rule: [x, y(5) + 42, end], total: [x, y(5) + 84, end],
        zones: {heard: [x - 28, top - 2, end - x + 38, 5 * each + 4], share: [end - 126, top - 2, 60, 5 * each + 4], worth: [end - 62, top - 2, 72, 5 * each + 4], silent: [x - 28, y(5) + 5, end - x + 38, 32]}};
    }
    const down = Math.round(high - 212), each = (w + 4) / 5, y = down + 30;
    return {map: [0, 0, w, down], heads: [[2, down + 19], [w - 2, down + 19]], pics: [0, 1, 2, 3, 4].map(k => [k * each + 2, y, each - 8, 78]),
      number: ([px, py, pw]) => [px + pw - 9, py + 15], share: ([px, py, pw, ph]) => [px + pw / 2, py + ph + 19, 'center'], points: ([px, py, pw, ph]) => [px + pw / 2, py + ph + 42, 'center'],
      silent: [2, y + 153, w / 2 + 6], rule: [0, y + 128, w], total: [w / 2 + 26, y + 156, w - 4],
      zones: {heard: [0, y - 3, w, 126], share: [0, y + 81, w, 21], worth: [0, y + 102, w, 24], silent: [0, y + 133, w / 2 + 14, 32]}};
  }

  const aim = () => {                                        // round and round, and back to the microphone each time
    const far = 1750 * (1 - Math.cos(turn)), way = 2.6 + turn * .8, wide = Math.min(1, (V.E(L.map[2] - 50) - V.E(50)) / 7000);
    return [far * Math.sin(way) * wide, far * Math.cos(way) * (Math.cos(way) > 0 ? 1.1 : .45)];
  };
  let told = 0;
  function draw(g, w, high, t, dt) {
    const small = w < 560;
    L = plan(w, high);
    const [, , mw, mh] = L.map, half = WINDOW[2] / 2, wide = half * mw / mh;
    V = view([WINDOW[0] - wide, WINDOW[1] - half, WINDOW[0] + wide, WINDOW[1] + half], mw, mh);
    if (!mine && dt) {                                       // it wanders. While a piece is lit it goes to a place that shows it
      const to = lit && PIECES[lit][3];
      if (!lit) turn += dt * .4;
      const [e, n] = to || (lit ? me.pin : aim()), k = 1 - Math.exp(-dt * (to ? 5 : 9));
      const there = lit === 'answer' && Math.hypot(me.pin[0] - e, me.pin[1] - n) < 5;
      go(there ? to : [mix(me.pin[0], e, k), mix(me.pin[1], n, k)], there ? BEST.start : undefined);
      if (performance.now() - told > 300) { words(); told = performance.now(); }
    }
    if (lit === 'best') scan ||= places();                   // once; what it has found stays on the map
    if (scan && !swept) for (const t0 = performance.now(); performance.now() - t0 < 7;) if (scan.next().done) { swept = true; break; }

    const only = (...names) => !lit || names.includes(lit) ? 1 : .42;
    map(g, mw, mh, small, only);
    if (small) { g.fillStyle = C.bg; g.fillRect(0, mh, w, high - mh); }
    const zone = L.zones[lit];
    if (zone) { g.fillStyle = PINK; g.beginPath(); g.roundRect(...zone, 6); g.fill(); }
    // the bill: a small picture for each line, its share and its points
    const [first, second, third] = L.heads;
    const n = text(g, 'heard', ...first, {size: 13, bold: true, color: C.hear}), soft = {size: 13, color: C.soft, align: 'right'}, last = lit === 'worth' ? 'likelier' : 'points';
    text(g, 'predicted', first[0] + n + 12, first[1], {size: 13, bold: true, color: C.you});
    if (small) text(g, `share and ${last}`, ...second, soft);
    else { text(g, 'share', ...second, soft); text(g, last, ...third, soft); }
    me.lines.forEach((l, k) => {
      const at = L.pics[k], [sx, sy, sa] = L.share(at), [px, py, pa] = L.points(at);
      g.globalAlpha = only('heard', 'share', 'curve', 'worth');
      panel(g, k, at);
      text(g, String(k + 1), ...L.number(at), {size: 13, bold: true, halo: C.bg, align: small ? 'center' : 'right'});
      g.globalAlpha = only('heard', 'share');
      if (l.far) text(g, 'too far', sx, sy, {size: 13, color: C.soft, align: sa});              // it isn't asked about a plane that far away
      else text(g, `${Math.round(100 * l.share)} %`, sx, sy, {size: lit === 'share' ? 16 : 14, bold: lit === 'share', align: sa});
      g.globalAlpha = only('heard', 'worth') * (l.held ? 1 : .6);
      if (lit === 'worth') text(g, times(l.points), px, py, {size: small ? 12 : 14, bold: true, align: pa});
      else text(g, plain(l.points), px, py, {size: 19, head: true, align: pa});
      if (small && k < 4 && lit !== 'worth') text(g, '+', px + (w + 4) / 10 - 1, py - 1, {size: 14, color: C.soft, align: 'center'});
    });
    g.globalAlpha = only('silent');
    text(g, 'silent planes', ...L.silent.slice(0, 2), {size: 14});
    text(g, me.cost >= .05 ? `−${me.cost.toFixed(1)}` : '0', L.silent[2], L.silent[1], {size: 19, head: true, align: 'right'});
    g.globalAlpha = 1;
    g.fillStyle = C.line; g.fillRect(L.rule[0], L.rule[1], L.rule[2] - L.rule[0], 1);
    text(g, small ? '=' : 'points of this place', ...L.total.slice(0, 2), {size: small ? 18 : 14, color: small ? C.soft : C.ink});
    const tw = small ? text(g, 'points', L.total[2], L.total[1], {size: 14, align: 'right'}) + 8 : 0;
    text(g, plain(me.points), L.total[2] - tw, L.total[1] + (small ? 1 : 4), {size: small ? 28 : 36, head: true, color: C.you, align: 'right'});
    if (scan && !swept || lit === 'curve' && !calm.matches) s.redraw();
  }
  /** Points as a number of times: how much likelier the right plane makes such a fit than luck. */
  function times(points) {
    const v = Math.exp(points), n = +v.toPrecision(v < 100 ? 1 : 2);
    return points === 0 ? '–' : v < .95 ? `${v.toFixed(1)}×` : `${n.toLocaleString('en-GB')}×`;
  }

  /** The line that was heard, from its picture, and the curve of its plane at the place on the map. */
  function panel(g, k, [x, y, w, high]) {
    const {hi, lo, image, heard} = five[k], {pts, far} = me.lines[k], X = a => x + (a + SIDE) / (2 * SIDE) * w, Y = r => y + (hi - r) / (hi - lo) * high;
    g.save();
    g.beginPath(); g.roundRect(x, y, w, high, 4); g.clip();
    g.fillStyle = C.deep; g.fillRect(x, y, w, high);
    g.imageSmoothingEnabled = true;
    g.save(); g.globalAlpha *= .6; g.drawImage(image, 0, 180 - hi, 201, hi - lo, x, y, w, high); g.restore();
    line(g, heard, {X, Y, color: C.hear, width: 2});
    if (lit === 'share' && !far) line(g, on(k), {X, Y, width: 7});
    line(g, pts, {X, Y, color: C.you, width: lit === 'curve' ? 3.4 : 2, alpha: lit === 'share' ? .6 : 1});
    if (lit === 'curve') {                                   // the plane flies by once more, and this is what arrives from it
      const p = fly(k), a = p.t + Math.hypot(p.e - me.pin[0], p.n - me.pin[1], p.up) / 343 - me.start - five[k].l.middle;
      dot(g, X(a), Y(along(pts, a)), 5, C.ink, C.bg);
    }
    g.restore();
  }
  /** Where plane k is while its passage is shown again, 14 times faster than it was. */
  const fly = k => {
    const {way} = five[k], near = nearest(way, me.pin);
    return calm.matches ? near : spot(way, near.t + (performance.now() / 1000 * 26 % 150) - 75);
  };

  let ground = null;                                         // sea and land don't change, so they are drawn once
  function chart(w, high) {
    const k = Math.min(2, devicePixelRatio || 1);
    if (ground?.at !== `${w} ${high} ${k}`) {
      const c = Object.assign(document.createElement('canvas'), {width: Math.round(w * k), height: Math.round(high * k), at: `${w} ${high} ${k}`}), g = c.getContext('2d');
      g.scale(k, k);
      coast(g, shores, V, w, high);
      ground = c;
    }
    return ground;
  }
  function map(g, w, high, small, only) {
    const [px, py] = [V.X(me.pin[0]), V.Y(me.pin[1])];
    g.save();
    g.beginPath(); g.rect(0, 0, w, high); g.clip();
    g.drawImage(chart(w, high), 0, 0, w, high);
    g.globalAlpha = only('best', 'answer');
    for (const [e, n, p] of tried) {
      const u = clamp(p / FULL, 0, 1), x = V.X(e), y = V.Y(n);
      if (Math.abs(x - px) < 46 && y > py + 6 && y < py + 27) continue;            // the words under the pin stay clear
      g.globalAlpha = only('best', 'answer') * (.4 + .6 * u);
      dot(g, x, y, 1.3 + (small ? 5 : 7) * u ** .8, C.you);
    }
    five.forEach(({way}, k) => {
      const p = lit === 'curve' ? fly(k) : nearest(way, me.pin), x = V.X(p.e), y = V.Y(p.n), fits = me.lines[k].held;
      g.globalAlpha = only('heard', 'curve', 'share', 'worth');
      line(g, way.map(q => [V.X(q[1]), V.Y(q[2])]), {width: 1.3, alpha: fits ? .75 : .35});
      if (lit === 'curve') line(g, [[px, py - 24], [x, y]], {width: 1.3, color: C.you, dash: [3, 5]});
      if (fits || lit === 'curve') craft(g, x, y, p.turn, String(k + 1), true);
    });
    g.globalAlpha = only('silent');
    for (const q of me.silent) {                             // hollow: it passed, and nobody heard it
      if (lit === 'curve' && five.some(p => p.f === q.f)) continue;
      const way = F.way(q.f, q.t - 130, q.t + 130);
      if (way.length < 2) continue;
      const p = spot(way, q.t);
      line(g, way.map(a => [V.X(a[1]), V.Y(a[2])]), {width: 1.3, alpha: .5, dash: [2, 5]});
      craft(g, V.X(p.e), V.Y(p.n), p.turn, q.cost > .15 || lit === 'silent' ? `−${q.cost.toFixed(1)}` : '', false, lit === 'silent' ? 34 : 24);
    }
    g.globalAlpha = 1;
    if (lit === 'answer') {
      dot(g, V.X(BEST.pin[0]), V.Y(BEST.pin[1]), 16, null, C.ink);
    }
    pin(g, px, py, {size: ['answer', 'best'].includes(lit) ? 1.2 : 1});
    text(g, 'the place x', px, py + (lit === 'answer' ? 33 : 20), {size: 14, bold: true, color: C.you, halo: C.sea, align: 'center'});
    if (!small || w > 380) scale(g, V, 2000, 14, high - 14);
    g.restore();
  }
  function craft(g, x, y, turn, words, full, size = 24) {
    plane(g, x, y, turn, {size, color: full ? C.know : C.sea, edge: full ? C.bg : C.know});
    const [a, b] = [Math.cos(turn), Math.sin(turn)], off = size * .62 + 6;      // the words stand beside it, on the side away from the place
    const side = a * (x - V.X(me.pin[0])) + b * (y - V.Y(me.pin[1]) + 18) > 0 ? 1 : -1;
    text(g, words, x + a * side * off, y + b * side * off + 5, {size: full ? 13 : 15, bold: true, halo: C.sea, align: 'center'});
  }

  s.handle({
    label: 'The place', hint: true, size: 56, at: () => V ? [V.X(me.pin[0]), V.Y(me.pin[1]) - 18] : [0, 0], value: () => `${plain(me.points)} points`,
    move: (x, y) => { stop(); held = 0; go([V.E(x), V.N(y + 18)]); words(); },
  });
  s.tap((x, y) => { if (x < L.map[2] && y < L.map[3]) { stop(); held = 0; go([V.E(x), V.N(y)]); words(); } });
  if (calm.matches) go([700, 900]);
  words();
  pieces(root.closest('section'), light);
}
