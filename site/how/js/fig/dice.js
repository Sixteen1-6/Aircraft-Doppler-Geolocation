// What is a share worth? Throw planes at a heard line: real ones of that day, picked at random, each at a random moment. How much of
// the line lies on their curve is the slot into which a grain falls. Then comes the right plane, and the ladder at its grain counts
// how many times more often right planes land there than random ones: every rung is another ten times, or 2.3 points.
import {stage, watch, calm, C, HEAD, text, line, dot, plane, lut} from '../lib/stage.js';
import {row, button, choice, tries, readout, says, tells, h} from '../lib/ui.js';
import {clamp, ease, mix, random} from '../lib/physics.js';
import {bytes, stacks} from '../lib/data.js';
import {flyby, START, SIDE, LONG} from '../lib/flyby.js';

const HERE = [0, 0];                                          // the right plane is laid on the line as it passed the real microphone
const SLOTS = 40, BESIDE = 90;                                // slots of the pile; s that a plane passes too early or too late at most
const STEP = 6, HELD = 35, MORE = 16;                         // crowd.bin: s from point to point, points of a curve; points put on at each end
const SHORT = 14, TEN = Math.log(10);                         // a short line that nobody knows; points that are ten times
// From match.py: how close to the curve counts, for pitch and time, and the shares that right planes have then.
const CLOSE = {2: [.5, .5], 3: [1, .8], 4: [2, .8]}, RIGHT = {2: [5.5, 3.3], 3: [5.5, 1.9], 4: [5.5, 1.1]};
const FLY = .55, PACK = .45, DROP = .32, RUNG = .26;          // seconds: a curve is drawn, its bits are pushed together, a grain falls, the ladder grows by a rung

const percent = v => `${Math.round(v * 100)}\u00a0%`, whole = n => n.toLocaleString('en-US');
/** Two or three digits are enough: 17, 3,800, 4.1 million, 234,000. */
function round(n, digits = 2) {
  const p = 10 ** Math.max(0, Math.floor(Math.log10(n)) + 1 - digits), v = Math.round(n / p) * p;
  return v < 1e6 ? whole(v) : `${+(v / 1e6).toFixed(digits - 1)}\u00a0million`;
}

/** The random planes of the day, each as the rows of its curve. Far away a pitch settles, the slower the further: so the ends go on. */
function planes(raw) {
  return Array.from({length: raw.length / HELD}, (_, i) => {
    const own = Array.from(raw.subarray(i * HELD, (i + 1) * HELD), v => v / 100), half = (HELD - 1) / 2;
    const beyond = v => {
      const slope = (v[0] - v[3]) / 3;
      let at = v[0];
      return Array.from({length: MORE}, (_, k) => at += slope * ((half - 1.5) / (half + .5 + k)) ** 3);
    };
    return [...beyond(own).reverse(), ...own, ...beyond([...own].reverse())];
  });
}
/** How often a right plane's share falls into each slot: a beta distribution. */
function rights([a, b]) {
  const fine = 200, sum = Array.from({length: SLOTS}, (_, k) => {
    let s = 0;
    for (let i = 0; i < fine; i++) { const x = (k + (i + .5) / fine) / SLOTS; s += x ** (a - 1) * (1 - x) ** (b - 1); }
    return s;
  }), all = sum.reduce((x, y) => x + y, 0);
  return sum.map(v => Math.max(.001, v / all));
}

export default async function mount(root) {
  const [F, S, raw] = await Promise.all([flyby(), stacks(), bytes('crowd.bin')]), crowd = planes(new Int16Array(raw)), r = random(2);

  // ---- the lines that can be chosen
  const near = F.lines.map((_, j) => .04 + .79 / (1 + ((j + 1) / 4.2) ** 4)), any = near.reduce((a, b) => a + b, 0), off = new Float64Array(SLOTS).fill(-1e6);
  /** A line l, a tolerance t, and the plane m that drew the line. */
  function make(l, t, m = null) {
    const heard = l.level.filter((_, i) => l.strength[i] > 0), top = Math.max(...heard), low = Math.min(...heard), table = l.worth[t];
    // The table has two more things in it, the same for every share: the right three minutes of the hour, and how likely such a line is a plane at all.
    const more = Math.log(F.length / (2 * BESIDE)) + Math.log(near[l.j] / any / (1 - near[l.j]));
    return {l, t, m, right: rights(RIGHT[t]), only: {...l, worth: l.worth.map((w, k) => k === t ? w : off)}, rows: [(top + low) / 2, Math.max(44, (top - low) / 2 + 14)],
      points(s) { const z = clamp(s * SLOTS - .5, 0, SLOTS - 1.001), k = Math.floor(z); return table[k] + (z - k) * (table[k + 1] - table[k]) - more; }};
  }
  const cases = F.pairs(HERE, START).map(m => make(m.l, m.best, m));
  cases.push(make(F.lines[SHORT], 2));
  const usual = cases[1].m.share;                             // the short line has no plane: it gets the share of plane 2

  let c = cases[1], counts = new Uint32Array(SLOTS), log = [], best = -1;             // the line; the pile; every throw as [plane, late, share]; the best of them
  let on = null, act = 0;                                     // the curve on the line; when it came, ms, or 0 when it lies still
  let shown = false, up = 0, stand = 0;                       // whether the right plane has been; rungs of the ladder that stand, and the share at which it stands

  // ---- a curve on the line
  /** Lays a curve on the line: who is a number in the crowd, or 'right'. late: s after the line's own moment. */
  function lay(who, late) {
    const {l, m, t, only} = c, home = l.t - l.middle;
    let pts, note, share, zero = 0;
    if (who === 'right') {
      const start = START - late, q = F.judge(l, m.f, HERE, start, t);
      ({note, share, closest: zero} = q);
      ({pts} = F.drawn(l, m.f, HERE, start, note));
    } else {
      ({note, share} = F.lay(only, crowd[who], STEP, late));
      pts = crowd[who].map((v, i, a) => [home + late + (i - (a.length - 1) / 2) * STEP, v + note]);
    }
    return {who, late, share, pts, zero: zero + note, x: home + late};
  }
  /** How high a curve is at the second t. */
  function height(pts, t) {
    let i = 1;
    while (i < pts.length - 1 && pts[i][0] < t) i++;
    const [a, b] = [pts[i - 1], pts[i]];
    return a[1] + (b[1] - a[1]) * (t - a[0]) / (b[0] - a[0]);
  }
  /** How well every second of the line lies on the curve, and what it adds to the share. */
  function fit(o) {
    if (o.fit) return o.fit;
    const {level, strength, total, first, last} = c.l, [pt, tt] = CLOSE[c.t], well = new Float32Array(LONG), part = new Float32Array(LONG);
    let sum = 0;
    for (let x = first; x < last; x++) {
      const at = height(o.pts, x - SIDE), slope = Math.min(8, Math.abs(level[x + 1] - level[x]));
      if (!strength[x] || x - SIDE < o.pts[0][0] || x - SIDE > o.pts.at(-1)[0]) continue;
      well[x] = Math.exp(-.5 * (level[x] - at) ** 2 / ((pt * (.7 + .03 * Math.abs(at - o.zero))) ** 2 + (tt * slope) ** 2));
      sum += part[x] = well[x] * strength[x] / total;
    }
    const k = sum ? o.share / sum : 0;
    return o.fit = {well, part: part.map(v => v * k)};
  }

  // ---- throwing
  let todo = 0, done = 0, since = 0, spread = 1;              // throws to come, and how many of them are done; from when on, ms, and over how many seconds
  let told = 0, then = null;                                  // when the reader was last told, ms; what happens after the last throw
  let falling = [], ghosts = [];                              // grains in the air; the last few curves
  const slot = share => Math.min(SLOTS - 1, Math.floor(share * SLOTS));
  function one(late = r.between(-BESIDE, BESIDE)) {
    const who = Math.floor(r() * crowd.length), o = [who, late, F.lay(c.only, crowd[who], STEP, late).share];
    if (best < 0 || o[2] > log[best][2]) best = log.length;
    log.push(o);
    return o;
  }
  /** A single plane, slowly enough to watch: its grain is counted when it lands. */
  function single(late) {
    land();
    on = lay(...one(late));
    on.grain = slot(on.share);
    act = performance.now();
    if (calm.matches) { land(); words(); }
  }
  /** Whatever is still on its way arrives. */
  function land() {
    if (on?.grain >= 0) { counts[on.grain]++; on.grain = -1; }
    for (const f of falling) counts[f.k]++;
    falling = []; act = 0;
  }
  function many(n, seconds, after = null) {
    land();
    on = null; todo = n; done = 0; since = performance.now(); spread = seconds; then = after;
  }
  function throwing(now) {
    if (!todo) return;
    const u = clamp((now - since) / 1000 / spread, 0, 1), k = Math.log10(todo) * 1.3;                    // few at first, then more and more
    const goal = calm.matches ? todo : todo * (Math.exp(k * u) - 1) / (Math.exp(k) - 1);
    let o = null, few = 0;
    while (done < goal && done < todo && (calm.matches || performance.now() - now < 7)) {
      o = one(); done++;
      const s = slot(o[2]);
      if (!calm.matches && few++ < 3 && falling.length < 90) falling.push({k: s, t: now, u: Math.random()}); else counts[s]++;
    }
    if (o) { on = lay(o[0], o[1]); ghosts.push(on.pts); if (ghosts.length > 9) ghosts.shift(); }
    if (now - told > 120 || done >= todo) { told = now; count(); }
    if (done >= todo) { todo = 0; ghosts = []; words(); then?.(); then = null; }
  }
  function right() {
    land();
    if (!shown) { shown = true; up = 0; stand = own(); }
    on = c.m && lay('right', 0); act = on ? performance.now() : 0;
    if (calm.matches) { act = 0; up = 99; }
    if (act) say.set('This is the plane that drew the line, at the moment at which it really passed.'); else words();
    s.redraw();
  }

  // ---- drawing
  const box = h('div');
  root.classList.add('hold');
  root.append(box);
  const s = stage(box, {ratio: 1.9, narrow: .8, draw});
  let awake = false, last = 0, V = null;
  watch(box, 0, v => { awake = v; if (v) s.redraw(); });

  const picture = h('canvas', {width: LONG, height: 90}), pg = picture.getContext('2d'), image = pg.createImageData(LONG, 90);
  const cold = lut([[0, 10, 40, 80], [.3, 17, 60, 114], [.62, 74, 138, 220], [1, 125, 184, 255]]);
  const hot = lut([[0, 10, 40, 80], [.3, 60, 100, 160], [.6, 235, 244, 255], [1, 255, 255, 255]]);

  function draw(g, w, hh) {
    const now = performance.now(), dt = Math.min(.05, (now - last) / 1000);
    last = now;
    throwing(now);
    V = plan(w, hh);
    const T = act ? (now - act) / 1000 : 99, after = T - .85 * FLY;
    const drawn = clamp(T / FLY, 0, 1), packed = clamp(after / PACK, 0, 1), fallen = clamp((after - PACK) / DROP, 0, 1);
    if (act && fallen === 1) { land(); words(); }
    heard(g, drawn, packed);
    gauge(g, packed, fallen);
    taken = [];
    const busy = pile(g, now, dt, fallen);
    let slides = false;
    if (shown && !todo && !(act && up === 0)) {
      up = Math.min(99, up + dt / RUNG);
      if (!act) stand = calm.matches || Math.abs(worthy() - stand) < .001 ? worthy() : mix(worthy(), stand, Math.exp(-dt * 9));
      slides = stand !== worthy() || up < 8;
      ladder(g);
    }
    if (best >= 0 && log.length > 20 && !act) winner(g);
    if (awake && (busy || act || todo || slides)) s.redraw();
  }
  function plan(w, h) {
    const small = w < 560, pad = small ? 12 : 30, top = small ? 30 : 34, A = {x: pad, y: top, w: w - 2 * pad, h: Math.round(h * (small ? .25 : .29))};
    const bar = A.y + A.h + (small ? 12 : 16), floor = h - (small ? 46 : 50), high = floor - bar - (small ? 34 : 44), [mid, half] = c.rows;
    return {small, A, bar, floor, high, X: t => A.x + (t + SIDE + .5) / LONG * A.w, Y: v => A.y + A.h / 2 - (v - mid) / half * A.h / 2, at: share => A.x + share * A.w};
  }

  /** The strip of the picture around the line, brighter on the line itself, and white as far as it lies on the curve: f, up to the second head. */
  function paint(f, head) {
    const {level, strength} = c.l, [mid, half] = c.rows, n = picture.height, {data} = image, sheet = S.sheet(c.l.j).px;
    for (let x = 0; x < LONG; x++) {
      const lit = f && x - SIDE <= head ? f.well[x] : 0;
      for (let y = 0; y < n; y++) {
        const v = mid + half - (y + .5) / n * 2 * half, i = Math.floor(v), o = (S.h - 1 - i) * LONG + x, k = (y * LONG + x) << 2;
        const p = i >= 0 && i < S.h - 1 ? sheet[o] + (sheet[o - LONG] - sheet[o]) * (v - i) : 0, d = strength[x] ? Math.abs(v - level[x]) / 6 : 1;
        const close = d < 1 ? (1 - d * d) ** 2 : 0, q = Math.min(255, p * (.4 + .9 * close)) << 2;
        for (let e = 0; e < 3; e++) data[k + e] = cold[q + e] + (hot[q + e] - cold[q + e]) * lit * close;
        data[k + 3] = 255;
      }
    }
    pg.putImageData(image, 0, 0);
  }
  /** The line as it was heard, white where it lies on the curve, and the curve as two rails. */
  function heard(g, drawn, packed) {
    const {A, X, Y, small} = V, {level} = c.l, f = on && fit(on), head = drawn < 1 ? mix(-SIDE, SIDE, drawn) : SIDE + 1;
    paint(f, head);
    g.imageSmoothingEnabled = true;
    g.save();
    g.beginPath(); g.rect(A.x, A.y, A.w, A.h); g.clip();
    g.drawImage(picture, A.x, A.y, A.w, A.h);
    const color = on?.who === 'right' ? C.you : C.know, rail = small ? 5 : 6;
    ghosts.forEach((pts, i) => line(g, pts, {X, Y, color: C.know, width: 1, alpha: .05 + .3 * i / ghosts.length}));
    if (on) {
      const pts = drawn < 1 ? [...on.pts.filter(p => p[0] < head), [head, height(on.pts, head)]] : on.pts;
      for (const d of [-rail, rail]) line(g, pts, {X, Y: v => Y(v) + d, color, width: 1.6, alpha: .95});
    }
    g.restore();
    if (on && drawn < 1) {
      const y = Y(height(on.pts, head)), rise = Y(height(on.pts, head + 4)) - y;
      plane(g, X(head), y, Math.PI / 2 + Math.atan2(rise, X(4) - X(0)), {size: small ? 26 : 34, color});
    }
    // the bits that lie on the curve come down and are pushed together: that is the share
    if (f && packed > 0 && packed < 1) {
      let at = 0;
      g.fillStyle = on.who === 'right' ? C.you : C.ink;
      for (let x = 0; x < LONG; x++) if (f.part[x] > 2e-5) {
        const u = ease(clamp(packed * 1.35 - .35 * x / LONG, 0, 1)), wide = Math.max(.8, mix(A.w / LONG, f.part[x] * A.w, u));
        g.fillRect(mix(X(x - SIDE - .5), V.at(at), u), mix(Y(level[x]) - 2, V.bar, u), wide, mix(4, small ? 7 : 9, u));
        at += f.part[x];
      }
    }
    const over = A.y - (small ? 10 : 12), d = on && Math.round(Math.abs(on.late));
    text(g, c.m ? `Plane ${cases.indexOf(c) + 1}’s line` : 'A short line that nobody knows', A.x, over, {size: small ? 13 : 15, bold: true, color: C.hear});
    if (!on) return;
    const who = on.who !== 'right' ? 'some plane of that day' : d ? `the right plane, ${d} s too ${on.late > 0 ? 'late' : 'early'}` : 'the right plane';
    text(g, who, A.x + A.w, over, {size: small ? 12 : 14, align: 'right', color});
  }

  /** The bar under the line: from nothing to all of it. */
  function gauge(g, packed, fallen) {
    const {A, bar, small, at} = V, high = small ? 7 : 9, color = on?.who === 'right' ? C.you : C.ink;
    g.fillStyle = '#ffffff1c'; g.fillRect(A.x, bar, A.w, high);
    if (!on || packed === 0) return;
    if (packed === 1) { g.fillStyle = color; g.fillRect(A.x, bar, on.share * A.w, high); }
    g.globalAlpha = packed;
    const x = at(on.share) + 9, room = x + 50 < s.w;
    const how = {size: small ? 14 : 17, bold: true, base: 'middle', align: room ? 'left' : 'right', color, halo: C.bg};
    text(g, percent(on.share), room ? x : A.x + A.w, room ? bar + high / 2 : bar + high + 14, how);
    g.globalAlpha = 1;
  }

  // ---- the pile
  let abreast = 0, stretch = 1;                               // grains side by side in a slot; how much taller the pile is drawn while that changes
  let taken = [];                                             // where words stand: [left, top, right, bottom]
  /** Words that the name of the best plane keeps clear of. */
  function put(g, words, x, y, how) {
    const long = text(g, words, x, y, how), left = x - long * {left: 0, center: .5, right: 1}[how.align], mid = how.base === 'middle' ? y : y - .36 * how.size;
    taken.push([left, mid - how.size / 2, left + long, mid + how.size / 2]);
  }
  const tiles = new Map();
  /** A piece of sand: 8 x 8 grains, each so many pixels of the screen wide. */
  function sand(px) {
    if (!tiles.has(px)) {
      const cv = h('canvas', {width: 8 * px, height: 8 * px}), g = cv.getContext('2d'), v = random(px);
      for (let i = 0; i < 64; i++) {
        const x = i % 8 * px, y = (i >> 3) * px;
        g.fillStyle = `rgb(228 238 252 / ${v.between(.68, 1).toFixed(2)})`;
        if (px > 3) { g.beginPath(); g.arc(x + px / 2, y + px / 2, px * .44, 0, 7); g.fill(); } else g.fillRect(x, y, px, px);
      }
      tiles.set(px, g.createPattern(cv, 'repeat'));
    }
    return tiles.get(px);
  }
  function pile(g, now, dt, fallen) {
    const {A, bar, floor, high, small, at} = V, wide = A.w / SLOTS, inner = wide - (small ? 1.5 : 3), most = Math.max(1, ...counts), big = small ? 6.5 : 9;
    const fits = Math.max(Math.ceil(inner / big), Math.ceil(Math.sqrt(most * inner / high)));
    if (abreast && fits !== abreast) stretch *= (fits / abreast) ** 2;
    abreast = fits;
    stretch = calm.matches || Math.abs(stretch - 1) < .004 ? 1 : 1 + (stretch - 1) * Math.exp(-dt * 9);
    const size = inner / fits, dpr = Math.min(2, devicePixelRatio || 1), px = Math.max(1, Math.round(size * dpr)), tall = k => Math.ceil((counts[k] || 0) / fits) * size * stretch;
    V.tall = tall;

    const right = c.right.map(v => shown ? v * log.length / fits * size : 0);
    if (shown) hill(g, right);
    g.fillStyle = C.line; g.fillRect(A.x, floor, A.w, 1.5);
    for (let k = 0; k <= SLOTS; k++) { g.fillStyle = C.faint; g.fillRect(A.x + k * wide - .5, floor - (small ? 7 : 10), 1, small ? 7 : 10); }
    const scale = {size: small ? 12 : 13, color: C.soft, align: 'center'};
    for (let p = 20; p < 100; p += 20) text(g, `${p} %`, at(p / 100), floor + (small ? 17 : 19), scale);
    text(g, '0 %', A.x, floor + (small ? 17 : 19), {...scale, align: 'left'});
    text(g, '100 %', A.x + A.w, floor + (small ? 17 : 19), {...scale, align: 'right'});
    text(g, 'of the line lies on the curve', A.x + A.w / 2, floor + (small ? 34 : 38), scale);

    const left = k => A.x + k * wide + (wide - inner) / 2;
    for (let k = 0; k < SLOTS; k++) if (counts[k]) {
      const full = Math.floor(counts[k] / fits), rest = counts[k] % fits;
      g.save();
      g.translate(left(k), floor);
      g.scale(size / px, size / px * stretch);
      g.fillStyle = sand(px);
      g.fillRect(0, -full * px, fits * px, full * px);
      if (rest) g.fillRect(0, -(full + 1) * px, rest * px, px);
      g.restore();
    }
    // grains on their way down
    const from = bar + 12, drop = (x, k, t, color, r) => { const to = floor - tall(k) - r, y = Math.min(to, from + (to - from) * t * t); dot(g, x, y, r, color); return y >= to; };
    falling = falling.filter(f => {
      const landed = drop(left(f.k) + inner * f.u, f.k, (now - f.t) / 1000 / DROP, '#e4eefc', Math.max(1.6, size / 2));
      counts[f.k] += +landed;
      return !landed;
    });
    if (on?.grain >= 0 && fallen > 0) drop(left(on.grain) + inner / 2, on.grain, fallen, C.ink, Math.max(3, size / 2));
    const grain = small ? 5.5 : 7;
    if (act && on.who === 'right' && fallen > 0) drop(at(own()), slot(own()), fallen, C.you, grain);
    else if (shown && up) { dot(g, at(own()), floor - grain, grain, C.you, C.ink); taken.push([at(own()) - grain, floor - 2 * grain, at(own()) + grain, floor]); }
    Object.assign(V, {right, grain, r: Math.max(3.5, size / 2 + 2)});
    return falling.length > 0 || stretch !== 1;
  }
  /** A ring around the grain of the best random plane, and its name over it if there is room. */
  function winner(g) {
    const {A, small, floor, tall, right, grain, r} = V, share = log[best][2], k = slot(share), x = A.x + (k + .5) / SLOTS * A.w, y = floor - tall(k) - (small ? 3 : 4);
    const half = small ? 33 : 62, mid = Math.min(x, A.x + A.w - half), top = Math.min(y - 8, floor - right[k] - 8), how = {align: 'center', halo: C.bg};
    if (up && Math.abs(x - V.at(own())) < r + grain && floor - y < r + 2 * grain) return;     // the grain of the right plane lies there
    dot(g, x, y, r, null, C.ink);
    if (taken.some(t => t[0] < mid + half && t[2] > mid - half && t[1] < top + 4 && t[3] > top - (small ? 18 : 40))) return;
    if (y - r - top > 4) line(g, [[x, y - r], [x, top + 2]], {width: 1, alpha: .6});
    text(g, small ? `best ${percent(share)}` : `the best of ${whole(log.length)}`, mid, top - 3, {size: small ? 12 : 13, ...how});
    if (!small) text(g, percent(share), mid, top - 21, {size: 15, bold: true, ...how});
  }

  /** Where right planes land, as if as many of them had been thrown. */
  function hill(g, right) {
    const {A, floor, small} = V, pts = right.map((v, k) => [A.x + (k + .5) / SLOTS * A.w, floor - v]);
    g.save();
    g.beginPath(); g.moveTo(A.x, floor); for (const p of pts) g.lineTo(...p); g.lineTo(A.x + A.w, pts.at(-1)[1]); g.lineTo(A.x + A.w, floor); g.closePath();
    g.globalAlpha = .2; g.fillStyle = C.you; g.fill();
    g.restore();
    line(g, pts, {color: C.you, width: 1.3, alpha: .7});
    if (small || Math.max(own(), log[best][2]) > .8) return;
    put(g, A.w < 840 ? 'right planes' : 'where right planes land', A.x + A.w, floor - Math.max(...right.slice(-6)) - 9, {size: 13, color: C.you, align: 'right', halo: C.bg});
  }

  /** The share of the right plane. The short line has none, and gets a share for the sake of argument. */
  const own = () => c.m ? c.m.share : usual;
  /** The share that is worth something: that of the curve that lies on the line. */
  const worthy = () => on ? on.share : own();
  /** The ladder: as high as the points of the share at which it stands. The dots show how high it is for any other share. */
  function ladder(g) {
    const {A, floor, high, small, at} = V, points = c.points(stand), one = high / 16.5, x = at(stand), y = p => floor - p * one, wide = small ? 7 : 10;
    const tip = clamp(points, 0, up * TEN), done = up * TEN >= points, side = A.x + A.w - x > (small ? 74 : 90) ? 1 : -1, pen = {color: C.you, width: small ? 2 : 2.5};
    // the words stand left of the top, or over it if the pile is in the way
    const words = `${points.toFixed(1)} points`, size = small ? 20 : 27;
    g.font = `600 ${size}px ${HEAD}`;
    const long = g.measureText(words).width, left = x - wide - (small ? 7 : 11) - long, over = V.tall(Math.floor((left - A.x) / A.w * SLOTS)) > points * one - size * .8;
    const wx = over ? x - long / 2 : left, wy = y(points) - (over ? size * .8 : side > 0 ? 0 : 18);
    const clear = (px, py) => !done || px < wx - 6 || px > wx + long + 6 || Math.abs(py - wy) > size * .6, price = [];
    for (let v = .02; v <= 1; v += .01) { const p = c.points(v); if (p > 0) price.push([at(v), clear(at(v), y(p)) ? y(p) : NaN]); }
    line(g, price, {color: C.you, width: 1.4, dash: [2, 5], alpha: .8});
    if (points <= 0) return nothing(g, x);
    taken.push([x - wide, y(tip), x + wide, floor]);
    g.fillStyle = '#ff6aa92e'; g.fillRect(x - wide, y(tip), 2 * wide, y(0) - y(tip));
    for (const d of [-wide, wide]) line(g, [[x + d, floor], [x + d, y(tip)]], pen);
    const name = {size: small ? 12 : 13, base: 'middle', align: side > 0 ? 'left' : 'right', color: C.soft, halo: C.bg};
    const top = Math.floor(tip / TEN);
    for (let n = 1; n <= top; n++) {
      const times = whole(10 ** n);
      line(g, [[x - wide, y(n * TEN)], [x + wide, y(n * TEN)]], pen);
      put(g, small ? `×${times}` : n === top && A.x + A.w - x > 190 ? `${times} times as often` : times, x + side * (wide + 7), y(n * TEN), name);
    }
    if (!done) return;
    line(g, [[x - wide, y(points)], [x + wide, y(points)]], pen);
    put(g, words, over ? x : left + long, wy, {size, head: true, color: C.you, base: 'middle', align: over ? 'center' : 'right', halo: C.bg});
  }
  /** Where luck lands more often than right planes: a word over the pile. */
  function nothing(g, x) {
    const {A, floor, small, tall} = V, half = small ? 34 : 46, mid = Math.max(x, A.x + half);
    let high = half;
    for (let k = slot((mid - half - A.x) / A.w); k <= slot((mid + half - A.x) / A.w); k++) high = Math.max(high, tall(k));
    put(g, 'no points', mid, floor - high - 14, {size: small ? 15 : 19, bold: true, color: C.you, align: 'center', halo: C.bg});
  }

  // ---- words and controls
  const say = says(), a = readout('Planes thrown'), b = readout('The best of them');
  const odds = readout('Right planes', 'you'), luck = readout('Random planes'), worth = readout('So it is worth', 'you');
  const name = k => k < 5 ? `Plane ${k + 1}` : 'Nobody, a short one';
  function count() {
    a.set(whole(log.length));
    b.set(best < 0 ? '–' : percent(log[best][2]), 'of the line');
  }
  let ranked = [];                                            // all the shares, the smallest first
  /** What the curve on the line says, or the pile. */
  function sentence(share, points) {
    if (todo) return 'Every grain is a real plane of that day, passing at a random moment.';
    if (act && !shown) return 'Some plane of that day comes by at some moment.';
    const n = log.length, late = stray() ? 0 : Math.round(on?.late ?? 0);
    if (ranked.length !== n) ranked = log.map(o => o[2]).sort((x, y) => x - y);
    if (!shown) {
      return n < 20 ? `Some plane of that day, passing at some moment: ${percent(share)} of the line lies on its curve. A grain falls into that slot.`
        : `Half of the ${whole(n)} planes get less than ${percent(ranked[n >> 1])}. The best one gets ${percent(ranked[n - 1])}.`;
    }
    if (late) return `${Math.abs(late)} s too ${late > 0 ? 'late' : 'early'}, even the right plane has only ${percent(share)} of the line.`;
    if (stray()) {
      const worth = easy(share) ? 'Luck does that all the time, so it is worth nothing.' : 'That is too little to be worth anything.';
      return `This is some plane of that day, with ${percent(share)} of the line. ${points > 0 ? `Such a share is worth ${points.toFixed(1)} points.` : worth}`;
    }
    const above = ranked.filter(v => v >= share).length, luck = `${whole(n)} random planes`;
    const as = above ? `${whole(above)} of ${luck} did as well` : `none of ${luck} came that far`;
    return c.m ? `The right plane gets ${percent(share)}, and ${as}.` : `Nobody knows this short line. To have ${percent(share)} of it would say little: ${as}.`;
  }
  /** Whether one of the random planes lies on the line. */
  const stray = () => Boolean(on) && on.who !== 'right';
  /** How often random planes have such a share, by the pile, and whether they have it more often than right ones. For small shares the table is
   *  no help: it takes everything under 35 % by the widest tolerance to be the work of luck. */
  const often = share => Math.max(1, counts[slot(share)]) / log.length, easy = share => often(share) >= c.right[slot(share)];
  function words() {
    const n = log.length, share = worthy(), points = c.points(share), chance = c.right[slot(share)], k = cases.indexOf(c);
    count();
    odds.set(`1 in ${round(1 / chance)}`, 'land there');
    luck.set(`1 in ${round(1 / (points > 0 ? chance / Math.exp(points) : often(share)))}`, 'land there');
    if (points > 0) worth.set(`${points.toFixed(1)} points`, `${round(Math.exp(points), 3)} times as often`);
    else worth.set('no points', easy(share) ? 'luck does it more often' : 'too little of the line');
    for (const x of [a, b]) x.hidden = shown;
    for (const x of [odds, luck, worth]) x.hidden = !shown;
    if (shown && !stray() && !Math.round(on?.late ?? 0)) chips[k].textContent = `${name(k)}: ${points.toFixed(1)}`;
    say.set(sentence(share, points));
    main.textContent = shown ? !stray() ? 'Start again' : c.m ? 'Back to the right plane' : `Back to ${percent(usual)}`
      : n < 100 ? 'Throw 100' : n < 10000 ? 'Throw 10,000' : 'Now the right plane';
    s.say(`A line that was heard, and below it a pile of grains in 40 slots, one grain for every plane thrown at the line. ${say.textContent}`);
  }
  let idle = calm.matches ? 0 : 5;                            // the first few planes come by themselves
  const mine = f => (...args) => { idle = 0; f(...args); s.redraw(); };
  function empty() {
    land();
    todo = 0; then = null; ghosts = []; on = null;
    counts = new Uint32Array(SLOTS); log = []; ranked = []; best = -1; abreast = 0; stretch = 1;
    shown = false; up = 0;
  }
  const main = button('', mine(() => {
    if (todo) { spread = .01; return; }                       // pressed again: the rest at once
    if (act && on.who === 'right') { land(); words(); return; }
    if (shown && stray()) return right();
    if (shown) { empty(); single(); } else if (log.length < 100) many(100, 2.4); else if (log.length < 10000) many(10000, 3.4); else return right();
    words();
  }), {main: true});
  /** Another line: the pile is thrown again, as many planes as before. */
  function pick(k, n = log.length, end = shown) {
    empty();
    c = cases[k]; which.value = String(k);
    if (n > 20) many(n, 1.2, end ? right : null); else single();
    words();
  }
  const which = choice({label: 'Throw at the line of', value: '1', options: cases.map((_, k) => [String(k), name(k)]), change: mine(v => pick(+v))});
  const chips = which.querySelectorAll('span');
  root.append(tells(say, a, b, odds, luck, worth), row(main, button('Throw one', mine(() => { if (!todo) single(); })), which), tries([
    ['A gentle line: plane 1’s', mine(() => pick(0, 10000, true))],
    ['A short line', mine(() => pick(5, 10000, true))],
    ['Look at the best random plane', mine(() => { if (!todo && best >= 0) show(log[best]); })],
  ]), h('figcaption', {}, 'Drag the curve to another moment. Slide along the pile to see the planes that landed there.'));
  /** Lays a plane that was thrown before on the line again. */
  function show(o) {
    land(); on = lay(o[0], o[1]);
    if (shown) words();
    else say.set(`This one got ${percent(on.share)}. It passed ${Math.round(Math.abs(on.late))} s ${on.late > 0 ? 'after' : 'before'} the moment of the line.`);
  }

  /** How much too late a plane comes that passes at this point of the picture, s. */
  const moment = x => clamp((x - V.X(0)) / V.A.w * LONG - c.l.t + c.l.middle, -BESIDE, BESIDE);
  const inside = () => V && on && !todo && Math.abs(on.x) < SIDE - 2, away = [-99, -99];
  const grip = s.handle({
    at: () => { if (!inside()) return away; const y = V.Y(height(on.pts, on.x)); return y > V.A.y && y < V.A.y + V.A.h ? [V.X(on.x), y] : away; },
    label: 'The moment at which the plane passes', hint: true, size: 52, cursor: 'ew-resize',
    value: () => on ? `${Math.round(on.late)} seconds from the line’s own moment, ${percent(on.share)} of the line lies on the curve` : '',
    move: mine(x => shift(moment(x))),
    nudge: mine((dx, dy, big) => shift(on.late + dx * (big ? 10 : 1))),
  });
  function shift(late) { if (!on || todo) return; land(); on = lay(on.who, clamp(late, -BESIDE, BESIDE)); if (shown) words(); }
  /** Lays a plane on the line that landed in slot k. */
  function browse(k) {
    const there = log.filter(o => slot(o[2]) === k);
    if (there.length) show(there[Math.floor(Math.random() * there.length)]);
  }
  let grab = null;                                            // a hand on the picture: where it came down, how far it has gone, how late the curve was, at which slot it is
  const under = x => slot(clamp((x - V.A.x) / V.A.w, 0, 1));
  s.scrub((x, y, phase) => {
    if (phase === 'start') grab = {x, far: 0, strip: y < V.bar, late: on?.late, k: -1};
    grab.far = Math.max(grab.far, Math.abs(x - grab.x));
    if (grab.far < 7 || todo || phase === 'end') return;
    idle = 0;
    if (grab.strip) shift(grab.late + (x - grab.x) / V.A.w * LONG);
    else if (under(x) !== grab.k) browse(grab.k = under(x));
  });
  s.tap(mine((x, y) => {
    if (todo || grab?.far >= 7) return;
    if (y < V.bar) single(moment(x)); else browse(under(x));
  }));

  single();
  words();
  const demo = () => { if (!idle) return; if (awake && !grip.held) { idle--; single(); s.redraw(); } setTimeout(demo, 2300); };
  if (idle) setTimeout(demo, 2300);
}
