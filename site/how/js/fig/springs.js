// The planes hold the microphone like springs, and the start of the recording too. How hard each one holds, and in which
// direction, follows from the program's least squares (flyby/solve.py) for the real flights and the real lines. Pull the
// microphone away and let it go, unhook a plane, or shake it.
import {stage, watch, calm, C, text, line, dot, plane, pin} from '../lib/stage.js';
import {row, button, tries, says, tells, readout, h} from '../lib/ui.js';
import {clamp, ease, mix, random, solve} from '../lib/physics.js';
import {json} from '../lib/data.js';
import {flyby} from '../lib/flyby.js';

const TOLERANCE = [[3, 4], [2, 2], [.5, .5], [1, .8], [2, .8], [4, .8]];           // pitch (rows) and time (s) that a line may be off: match.py
const VOTES = [500, 500, 20];                                 // m, m, s: how far the program expects the answer from where the votes agreed: solve.py, PRIOR
const IN = Math.sqrt(-2 * Math.log(.05));                     // an ellipse so many errors wide holds 19 of 20
const SPRING = 2.8e5, CLOCK = 11, DRAG = 2.05;                // how fast the picture swings (m²/s², 1/s): only for the eye, they don't change where it comes to rest
const HAND = 4e-4, STEADY = 13;                               // the reader's hand is a spring too, 1/m², and keeps the microphone from swinging, 1/s
const TIGHT = .02;                                            // 1/m: a spring that pulls so hard is fully lit
const ALONE = [
  'Nothing holds it but the votes. They say that it is here, give or take half a kilometre.',
  'Further along plane 1’s steady path the same line is heard, only later. The clock turns with the microphone, and the spring gives way.',
  'Plane 2 slowed down and sank. No two moments of its flight sound alike, so even alone it puts the microphone in the right place.',
  'Plane 3 turned, but 8 kilometres away. Its line falls so gently that it leaves a lot of room.',
  'Plane 4 flew almost straight, 8 kilometres away. Its line falls gently and leaves a lot of room.',
  'The helicopter flew in bends, so every moment sounds a little different. No other plane holds the microphone better by itself.',
];
const FOUR = '1235';                                          // the planes that the program's answer counts: plane 4 is out of its reach by a few hundred metres
const SHAKES = 200;
const TWO = [0, 1], THREE = [0, 1, 2];
const TURNED = {1: [0, 1], 2: [1, 0], 3: [1, 1], 4: [0, 0], 5: [1, 1]};           // on which side the hard and the soft spring of a plane stand: where there is room
const add = (a, b, k = 1) => a.map((r, i) => r.map((v, j) => v + k * b[i][j]));
const inverse = m => m.map((_, i) => solve(m, m.map((_, j) => +(i === j))));      // of a symmetric matrix
const votes = () => THREE.map(i => THREE.map(j => i === j ? 1 / VOTES[i] ** 2 : 0));

/** What one plane says about the place and the start [east, north, start] near `at`: K, how hard it holds them, and b, where it pulls them. Every second of its line
 *  counts by its strength, and less the larger an error is usual there. The engine's own note is a fourth unknown: taken out here, and follow(d) says how it changes. */
function hold(F, {l, f, note, best, closest}, at, wide = 1) {
  const [rows, secs] = TOLERANCE[best], D = 5, A = [0, 1, 2, 3].map(() => [0, 0, 0, 0]), c = [0, 0, 0, 0];
  const [p, e, n] = [[0, 0], [D, 0], [0, D]].map(([x, y]) => F.drawn(l, f, [at[0] + x, at[1] + y], at[2], note).pts);
  for (let i = 1; i < p.length - 1; i++) {
    const [s, r] = p[i], k = Math.floor(s) + 100;
    if (k < l.first || k >= l.last || l.strength[k] <= 0) continue;
    const long = p[i + 1][0] - p[i - 1][0], slope = (p[i + 1][1] - p[i - 1][1]) / long, off = l.level[k] + (s + 100 - k) * (l.level[k + 1] - l.level[k]) - r;
    const usual = ((rows * (.7 + .03 * Math.abs(r - note - closest))) ** 2 + (slope * secs) ** 2) * wide ** 2;
    if (off * off > 25 * usual) continue;
    const w = 10 / l.total * l.strength[k] * long / 2 * Math.exp(-off * off / 2 / usual) / usual;
    const by = [(slope * (e[i][0] - s) - e[i][1] + r) / D, (slope * (n[i][0] - s) - n[i][1] + r) / D, -slope, -1];      // how `off` changes with each unknown
    by.forEach((v, a) => { c[a] -= w * v * off; by.forEach((u, b) => { A[a][b] += w * v * u; }); });
  }
  const free = A[3][3] || 1;
  return {K: THREE.map(a => THREE.map(b => A[a][b] - A[a][3] * A[b][3] / free)), b: THREE.map(a => c[a] - A[a][3] * c[3] / free),
    follow: d => (c[3] - THREE.reduce((s, a) => s + A[a][3] * d[a], 0)) / free};
}

/** Where the program's own steps lead with only some of the planes, [{l, f}, …]: from `at`, then once more from eight sides around what that found. The place with
 *  the most points wins. It stops after each of the nine runs, for the next frame. (solve.py, _solve and solve) */
function* settle(F, planes, at) {
  const once = from => {
    let x = [...from], who = '', points = 0;
    for (let turn = 0; turn < 5; turn++) {
      const m = planes.map(p => ({...F.judge(p.l, p.f, x, x[2], turn < 2 ? turn : null), ...p})).filter(v => v.value > 0), now = m.map(v => v.l.j).join();
      points = m.reduce((s, v) => s + v.worth, 0);
      if (!m.length || turn === 4 || now === who && turn > 2) break;
      who = now;
      for (let step = 0; step < 4; step++) {
        const all = m.map(v => hold(F, v, x, step ? 1 : 1.5)), K = all.reduce((s, q) => add(s, q.K), votes());
        const d = solve(K, THREE.map(i => all.reduce((s, q) => s + q.b[i], (from[i] - x[i]) / VOTES[i] ** 2)));
        const part = Math.min(1, 300 / Math.hypot(d[0], d[1]), 6 / Math.abs(d[2]));
        x = x.map((v, i) => v + part * d[i]);
        all.forEach((q, i) => { m[i].note += q.follow(d.map(v => part * v)); });
        if (Math.abs(d[0]) + Math.abs(d[1]) < 2 && Math.abs(d[2]) < .03) break;
      }
    }
    return {x, points};
  };
  let best = once(at);
  const [e, n, s] = best.x;
  for (const a of [-1, 1]) for (const b of [-1, 1]) for (const c of [-1, 1]) {
    yield;
    const q = once([e + 400 * b, n + 400 * a, s + 4 * c]);
    if (q.points > best.points) best = q;
  }
  return best.x;
}

/** The ellipse of a spread (3 x 3, the place comes first): half its length and width, and how far it is turned, from east anticlockwise. */
function ellipse(V) {
  const [a, b, c] = [V[0][0], V[0][1], V[1][1]], mid = (a + c) / 2, off = Math.hypot((a - c) / 2, b);
  return {long: Math.sqrt(mid + off), wide: Math.sqrt(Math.max(0, mid - off)), turn: Math.atan2(2 * b, a - c) / 2};
}

/** The five planes, each with its two springs at right angles: the hard and the soft direction of what it says about the place, as long as the clock stands still.
 *  [{n, l, f, K, on, u: 0 loose to 1 hooked, copter, springs: [{a: its direction, from east anticlockwise, k: 1/m², d: its wire, px}, …]}, …] */
function hooked(F, home) {
  const planes = F.pairs(home, home[2]).map((m, i) => {
    const {K} = hold(F, m, home), {long, wide, turn} = ellipse(K);
    return {n: i + 1, l: m.l, f: m.f, K, on: true, u: 1, copter: /helicopter/.test(m.f.type),
      springs: [[turn, long], [turn + Math.PI / 2, wide]].map(([a, k], j) => ({a: a + Math.PI * TURNED[i + 1][j], k: k * k}))};
  });
  const all = planes.flatMap(p => p.springs), most = Math.max(...all.map(q => q.k));
  for (const q of all) q.d = (q.k / most) ** .25;              // a real spring gets harder with the fourth power of its wire
  return planes;
}

const time = t => [t / 3600, t / 60 % 60, t % 60].map(v => String(Math.floor(v)).padStart(2, '0')).join(':');

export default async function mount(root) {
  const [F, {answer}] = await Promise.all([flyby(), json('places.json')]), exact = answer.off / Math.hypot(answer.east, answer.north);
  const home = [exact * answer.east, exact * answer.north, answer.start];         // the file rounds each to whole metres
  const planes = hooked(F, home), rests = new Map([[FOUR, home], ['', home]]), r = random(11);
  Object.assign(planes[3], {on: false, u: 0});                // where the other sets of planes rest is searched for when they are hooked on
  let x = [...home], v = [0, 0, 0], rest = home, search = null, pulled = null, shake = null;                    // the motion: metres east, north, and seconds
  let shape = null, mid = [...home], V = null, k = 0, trail = [], dots = [], told = 0;                          // what is drawn, which follows a little later

  const box = h('div');
  root.classList.add('hold');
  root.append(box);
  const s = stage(box, {ratio: 1.9, narrow: .84, draw});

  const names = () => planes.filter(p => p.on).map(p => p.n).join('');
  const stiff = (is = p => p.on) => planes.filter(is).reduce((m, p) => add(m, p.K), votes());
  const off = () => x.map((q, i) => q - rest[i]);
  const force = p => p.K.map(q => q.reduce((t, c, i) => t + c * off()[i], 0));     // what plane p pulls with, 1/m, 1/m, 1/s

  function look() {                                           // the next run of the search for the place to rest
    const {done, value} = search.next();
    if (!done) return;
    rests.set(names(), rest = value);
    search = null;
  }

  // ---- the motion: a weight on springs, in the place and in the start at once
  function move(dt) {
    if (search) look();
    for (const p of planes) p.u += clamp(p.on - p.u, -dt / .25, dt / .25);
    if (shake) shaken(dt); else swing(dt);
    const goal = inverse(stiff()), near = 1 - Math.exp(-dt / .25);
    shape = shape.map((q, i) => q.map((c, j) => mix(c, goal[i][j], near)));
    mid = mid.map((q, j) => mix(q, rest[j], near));
    trail.push([x[0], x[1]]);
    if (trail.length > 60) trail.shift();
  }
  function swing(dt) {
    const K = stiff(p => p.on && p.u === 1), d = dt / 5;
    for (let i = 0; i < 5; i++) {
      const at = off();
      const f = K.map((q, j) => (pulled && j < 2 ? HAND * (pulled[j] - x[j]) : 0) - q.reduce((t, c, m) => t + c * at[m], 0));
      v = v.map((q, j) => (q + d * f[j] * (j < 2 ? SPRING : CLOCK)) / (1 + d * (DRAG + (pulled && j < 2 ? STEADY : 0))));
      x = x.map((q, j) => q + d * v[j]);
    }
  }
  function still() {
    return !search && !shake && !pulled && Math.hypot(v[0], v[1]) < 2 && Math.hypot(x[0] - rest[0], x[1] - rest[1]) < 1 && Math.abs(x[2] - rest[2]) < .02
      && Math.hypot(mid[0] - rest[0], mid[1] - rest[1]) < 1 && planes.every(p => p.u === +p.on);
  }

  // ---- shaking: other small errors in the lines would have given other answers, spread like this
  function shaken(dt) {
    shake.t += dt;
    while (shake && shake.t > shake.wait) {
      shake.t -= shake.wait;
      shake.from = shake.to;
      dots.push(shake.to);
      shake.wait = Math.max(.012, shake.wait * .88);
      if (dots.length === SHAKES) { v = [0, 0, 0]; shake = null; tell(); return; }
      shake.to = throwOne();
    }
    x = shake.from.map((q, i) => mix(q, shake.to[i], ease(shake.t / shake.wait)));
  }
  function throwOne() {
    const [a, b, c] = lower(inverse(stiff())), z = [r.normal(), r.normal(), r.normal()];
    return [a, b, c].map((q, i) => rest[i] + q.reduce((t, w, j) => t + w * z[j], 0));
  }

  // ---- the drawing
  const plan = (w, hh) => w < 560 ? {x: w / 2, y: w / 2 + 2, r: w / 2 - 31, small: true, clock: [w - 38, hh - 48, 24]}
    : {x: .42 * w, y: hh / 2, r: hh / 2 - 46, small: false, clock: [.84 * w, hh * .46, .14 * hh]};
  function draw(g, w, hh, t, dt) {
    shape ??= inverse(stiff());
    if (dt) move(dt);
    const B = plan(w, hh), E = ellipse(shape), c = Math.cos(E.turn), z = Math.sin(E.turn);
    const half = Math.max(IN * Math.hypot(E.long * c, E.wide * z) + Math.abs(mid[0] - home[0]), IN * Math.hypot(E.long * z, E.wide * c) + Math.abs(mid[1] - home[1]));
    const want = B.r / half * mix(.7, .92, clamp(Math.log(half / 190) / Math.log(6), 0, 1));
    k = k && dt ? k * (want / k) ** (1 - Math.exp(-dt / .3)) : want;
    V = {k, X: e => B.x + (e - home[0]) * k, Y: n => B.y - (n - home[1]) * k, E: a => home[0] + (a - B.x) / k, N: b => home[1] - (b - B.y) / k};
    g.fillStyle = C.bg; g.fillRect(0, 0, w, hh);
    grid(g, V, w, hh);
    spot(g, V.X(mid[0]), V.Y(mid[1]), E, k);
    hoop(g, B);
    const at = [V.X(x[0]), V.Y(x[1])], size = B.small ? 11 : 17;
    for (const p of planes) springs(g, p, B, at, size + 4);
    for (const [e, n] of dots) dot(g, V.X(e), V.Y(n), B.small ? 1.7 : 2.2, '#ffd3e5', null);
    g.strokeStyle = C.you; g.lineWidth = 2.5;
    g.beginPath(); g.ellipse(V.X(mid[0]), V.Y(mid[1]), IN * E.long * k, IN * E.wide * k, -E.turn, 0, 7); g.stroke();
    for (const p of planes) p.springs.forEach((q, j) => hook(g, p, q, !j, B.small));
    if (!shake) trail.slice(1).forEach((q, i) => line(g, [trail[i], q], {X: V.X, Y: V.Y, color: C.you, width: 2.5, alpha: .8 * (i / trail.length) ** 2}));
    if (pulled) line(g, [at, [V.X(pulled[0]), V.Y(pulled[1])]], {color: C.you, width: 2, dash: [2, 5]});
    microphone(g, ...at, size);
    pin(g, V.X(0), V.Y(0), {size: B.small ? .6 : .75, color: C.know});
    const under = mid[1] > 60 && Math.abs(mid[0]) * k < 70;       // the microphone hangs where the words would stand
    text(g, 'the real place', V.X(0), V.Y(0) + (under ? 18 : B.small ? -29 : -35), {size: 12, bold: true, align: 'center', halo: C.bg});
    pitch(g, 16, hh - 16, k);
    clock(g, ...B.clock, x[2], 1.96 * Math.sqrt(shape[2][2]), mid[2], B.small);
    if (s.playing && s.t - told > .1) { told = s.t; tell(); }
    if (s.playing && still()) { x = [...rest]; v = [0, 0, 0]; trail = []; tell(); s.pause(); }
  }

  function springs(g, p, B, at, rim) {
    const f = force(p);
    for (const q of p.springs) {
      const c = Math.cos(q.a), z = -Math.sin(q.a), d = (B.small ? 3 : 4.4) * q.d, turns = Math.round(B.r / (5 + 2.4 * d));
      q.at = [B.x + B.r * c, B.y + B.r * z];
      const a = Math.atan2(q.at[1] - at[1], q.at[0] - at[0]), tied = [at[0] + rim * Math.cos(a), at[1] + rim * Math.sin(a)];
      const loose = 1.15 * d * turns + 14, end = [0, 1].map(i => mix(q.at[i] - loose * [c, z][i], tied[i], ease(p.u)));       // unhooked, it springs back until its turns touch
      const tension = Math.min(1, Math.abs(f[0] * c - f[1] * z) / TIGHT);
      coil(g, q.at, end, turns, d, p.on ? (dots.length ? .35 : .62) + .38 * tension : .3, !B.small);
    }
  }

  // ---- words and numbers
  const say = says(), away = readout('Off by', 'you'), size = readout('The spot', 'you'), start = readout('The start', 'you');
  const metres = m => m < 995 ? `${m < 100 ? Math.round(m) : Math.round(m / 10) * 10} m` : `${(m / 1000).toFixed(1)} km`;
  const whole = 2 * IN * ellipse(inverse(stiff())).long;       // m: how long the spot is with these four
  function tell() {
    const spread = inverse(stiff()), E = ellipse(spread), long = 2 * IN * E.long, wide = metres(2 * IN * E.wide);
    away.set(metres(Math.hypot(x[0], x[1])), 'from where it really stood');
    size.set(`${(long < 995) === /\d m/.test(wide) ? metres(long).replace(/ k?m/, '') : metres(long)} by ${wide}`, 'holds 19 answers of 20');
    start.set(time(x[2]), `± ${(1.96 * Math.sqrt(spread[2][2])).toFixed(1)} s`);
    say.set(words(long / whole, spread));
    const by = names() ? `planes ${[...names()].join(', ')}` : 'no plane';
    s.say(`A microphone hangs between springs, held by ${by}. It comes to rest ${metres(Math.hypot(rest[0], rest[1]))} from where it really stood.`);
  }
  function words(longer, spread) {
    const on = planes.filter(p => p.on), n = on.map(p => p.n), safe = 'The real place is still inside the pink line.';
    if (shake) return 'Each shake adds a few small errors to the lines, and the answer lands on another dot.';
    if (dots.length) return `${dots.filter(inside(spread)).length} of the ${SHAKES} dots lie inside the pink line. So does the real place.`;
    if (n.length < 2) return ALONE[n[0] ?? 0];
    if (pulled) {
      const pulls = on.map(p => Math.hypot(...force(p).slice(0, 2)));
      return `Plane ${n[pulls.indexOf(Math.max(...pulls))]} pulls back hardest.`;
    }
    if (names() === FOUR) return `Pull the microphone away and let go. Four planes swing it back to ${metres(Math.hypot(...home.slice(0, 2)))} from where it really stood.`;
    if (n.length === 5) return `Plane 4 pulls too now, and it comes to rest ${metres(Math.hypot(...rest.slice(0, 2)))} from where it really stood. ${safe}`;
    const gone = planes.filter(p => p.n !== 4 && !p.on);
    if (gone.length > 1 || planes[3].on) return `Planes ${n.slice(0, -1).join(', ')} and ${n.at(-1)} hold it. ${safe}`;
    const without = `Without ${gone[0].copter ? 'the helicopter' : `plane ${gone[0].n}`}`;
    return `${without} ${longer < 1.1 ? 'the others hold it almost as firmly.' : `it hangs looser: the spot is ${longer.toFixed(1)} times as long.`} ${safe}`;
  }

  function inside(spread) {                                   // is a dot inside the pink line?
    const m = inverse(TWO.map(i => TWO.map(j => spread[i][j])));
    return d => { const [e, n] = [d[0] - rest[0], d[1] - rest[1]]; return e * (m[0][0] * e + 2 * m[0][1] * n) + m[1][1] * n * n < IN * IN; };
  }

  // ---- controls
  function set(on) {
    for (const p of planes) p.on = on.includes(p.n);
    boxes.forEach((b, i) => { b.checked = planes[i].on; });
    const known = rests.get(names());
    search = known ? null : settle(F, planes.filter(p => p.on), home);
    rest = known ?? rest;
    shake = null; dots = [];
    go();
  }
  function go() {                                             // sets it in motion, or, for readers who want less motion, shows where it ends
    if (!calm.matches) { s.play(); return; }
    while (search) look();
    for (const p of planes) p.u = +p.on;
    const hand = THREE.map(i => pulled && i < 2 ? HAND : 0);
    const d = solve(stiff().map((q, i) => q.map((c, j) => c + (i === j ? hand[i] : 0))), hand.map((q, i) => q && q * (pulled[i] - rest[i])));
    x = rest.map((q, i) => q + d[i]);
    mid = [...rest]; shape = null; k = 0;
    tell(); s.redraw();
  }
  function shakeIt() {
    while (search) look();
    pulled = null;
    dots = calm.matches ? Array.from({length: SHAKES}, throwOne) : [];
    shake = calm.matches ? null : {from: [...x], to: throwOne(), t: 0, wait: .5};
    go();
  }
  const ticked = () => set(planes.filter((p, i) => boxes[i].checked).map(p => p.n));
  const boxes = planes.map(p => h('input', {type: 'checkbox', checked: p.on, 'aria-label': `Plane ${p.n}`, onchange: ticked}));
  const which = h('fieldset', {class: 'choice'}, h('legend', {}, 'Planes that hold it'), ...planes.map((p, i) => h('label', {}, boxes[i], h('span', {}, String(p.n)))));
  root.append(tells(say, away, start, size), row(which, button(`Shake it ${SHAKES} times`, shakeIt, {main: true})), tries([
    ['Only plane 1', () => set([1])],
    ['Only plane 2', () => set([2])],
    ['Only the helicopter', () => set([5])],
    ['Without plane 2', () => set([1, 3, 5])],
    ['Plane 4 too', () => set([1, 2, 3, 4, 5])],
    ['The first four', () => set([1, 2, 3, 5])],
  ]), h('figcaption', {}, 'Each plane holds the microphone with a hard spring and, at right angles to it, a soft one. The plane is drawn at the hard one. '
    + 'How hard they are follows from the real flights, the real lines and the program’s own calculation. Its answer counts planes 1, 2, 3 and 5, so plane 4 hangs loose at first. '
    + 'The start is held in the same way, so the second hand swings along. '
    + 'Only the pace of the swinging is made for the eye.'));

  const grip = s.handle({
    at: () => V ? [V.X(x[0]), V.Y(x[1])] : [0, 0], label: 'The microphone: pull it away and let go', hint: true, size: 60,
    value: () => `${metres(Math.hypot(x[0], x[1]))} from where it really stood`,
    move: (a, b) => pull([V.E(a), V.N(b)]),
    nudge: (dx, dy, big) => pull([x[0] + dx * (big ? 200 : 80), x[1] - dy * (big ? 200 : 80)]),
  });
  function pull(to) {
    pulled = to; shake = null; dots = [];
    go();
  }
  for (const end of ['pointerup', 'pointercancel', 'keyup', 'blur']) grip.el.addEventListener(end, () => { if (pulled) { pulled = null; go(); } });
  s.tap((a, b) => {
    const [[far, n]] = planes.flatMap(p => p.springs.map(q => [Math.hypot(q.at[0] - a, q.at[1] - b), p.n])).sort((p, q) => p[0] - q[0]);
    if (far < 40) set(planes.filter(p => p.on !== (p.n === n)).map(p => p.n));
  });
  const eye = watch(box, -Math.min(260, innerHeight / 3), seen => {             // somebody bumps into it when it comes into view
    if (!seen) return;
    eye.disconnect();
    if (!calm.matches) { v = [-1100, 500, 0]; s.play(); }
  });
  tell();
}

/** The triangle L with L times its mirror image = a symmetric matrix: turns three independent errors into the errors of the place and the start (Cholesky). */
function lower(m) {
  const L = THREE.map(() => [0, 0, 0]);
  for (const i of THREE) for (let j = 0; j <= i; j++) {
    const q = m[i][j] - L[i].reduce((t, c, n) => t + (n < j ? c * L[j][n] : 0), 0);
    L[i][j] = i === j ? Math.sqrt(q) : q / L[j][j];
  }
  return L;
}

// ---- things to draw

function grid(g, {k, X, Y, E, N}, w, hh) {                      // a line every 100 m, and every kilometre
  g.strokeStyle = '#8fbdf5'; g.lineWidth = 1;
  for (const step of [100, 1000]) {
    if (step * k < 14) continue;
    g.globalAlpha = .13 * clamp((step * k - 14) / 50, 0, 1);
    g.beginPath();
    for (let i = Math.ceil(E(0) / step); i * step < E(w); i++) { const a = Math.round(X(i * step)) + .5; g.moveTo(a, 0); g.lineTo(a, hh); }
    for (let i = Math.ceil(N(hh) / step); i * step < N(0); i++) { const b = Math.round(Y(i * step)) + .5; g.moveTo(0, b); g.lineTo(w, b); }
    g.stroke();
  }
  g.globalAlpha = 1;
}

function spot(g, x, y, {long, wide, turn}, k) {                 // the glow of all the places that the errors allow
  g.save();
  g.translate(x, y); g.rotate(-turn); g.scale(long * k, wide * k);
  const f = g.createRadialGradient(0, 0, 0, 0, 0, 3);
  for (let i = 0; i <= 8; i++) f.addColorStop(i / 8, `rgba(255, 106, 169, ${(.5 * Math.exp(-((i / 8 * 3) ** 2) / 2)).toFixed(3)})`);
  g.fillStyle = f; g.beginPath(); g.arc(0, 0, 3, 0, 7); g.fill();
  g.restore();
}

function hoop(g, {x, y, r}) {
  g.beginPath(); g.arc(x, y, r, 0, 7);
  for (const [color, width] of [[C.deep, 9], ['#2b5a99', 6], ['#8fbdf5', 1.5]]) { g.strokeStyle = color; g.lineWidth = width; g.stroke(); }
}

/** A coil spring between two points, seen from the side: the far half of every turn is darker. d: how thick the wire is, px. edge: a dark rim keeps
 *  springs apart that cross (left out on phones, where it can't be seen and drawing takes longest). */
function coil(g, [x0, y0], [x1, y1], turns, d, light, edge) {
  const L = Math.hypot(x1 - x0, y1 - y0) || 1, wide = 2.5 + 1.6 * d, end = Math.min(8, L / 4), step = (L - 2 * end) / turns;
  const half = (from, side) => {                              // half a turn is half a cosine wave: one Bézier curve
    g.beginPath();
    for (let i = 0; i < turns; i++) {
      const u = end + (i + from) * step;
      g.moveTo(u, side); g.bezierCurveTo(u + .182 * step, side, u + .318 * step, -side, u + .5 * step, -side);
    }
  };
  g.save();
  g.translate(x0, y0); g.rotate(Math.atan2(y1 - y0, x1 - x0));
  g.lineCap = 'round'; g.strokeStyle = C.know; g.lineWidth = d;
  g.globalAlpha = .38 * light;
  half(.5, wide); g.stroke();
  half(0, -wide);
  g.moveTo(0, 0); g.lineTo(end, -wide); g.moveTo(L - end, -wide); g.lineTo(L, 0);
  if (edge) { g.globalAlpha = 1; g.strokeStyle = C.bg; g.lineWidth = d + 2; g.stroke(); }
  g.globalAlpha = light; g.strokeStyle = C.know; g.lineWidth = d; g.stroke();
  g.restore();
}

function hook(g, p, q, hard, small) {                           // where a spring hangs on the hoop: the plane at the hard one, its number at both
  const [a, b] = q.at, c = Math.cos(q.a), z = -Math.sin(q.a), color = p.on ? C.know : C.soft;
  dot(g, a, b, small ? 3 : 4, color, C.bg);
  const far = !hard ? 0 : small ? 13 : 19, name = far + (small ? 12 : !hard ? 15 : p.copter ? 22 : 18);
  if (hard) {
    if (p.copter) copter(g, a + far * c, b + far * z, -q.a, small ? 19 : 28, p.on ? 1 : .45);
    else plane(g, a + far * c, b + far * z, Math.PI / 2 - q.a, {size: small ? 20 : 30, alpha: p.on ? 1 : .45});
  }
  text(g, String(p.n), a + name * c, b + name * z, {size: 13, bold: hard, align: 'center', base: 'middle', color});
}

/** The scale of a map as something everybody has stood on: a football pitch, 105 by 68 m. Its lower left corner is at x, y. */
export function pitch(g, x, y, k) {
  const box = (a, b, w, hh) => g.strokeRect(a, b, w, hh);
  g.save();
  g.translate(x, y - 68 * k); g.scale(k, k);
  g.strokeStyle = C.soft; g.lineWidth = 1 / k; g.fillStyle = C.lift;
  g.fillRect(0, 0, 105, 68); box(0, 0, 105, 68);
  if (k > .25) {
    for (const [deep, wide] of [[16.5, 40.3], [5.5, 18.3]]) { box(0, 34 - wide / 2, deep, wide); box(105 - deep, 34 - wide / 2, deep, wide); }
    g.beginPath(); g.moveTo(52.5, 0); g.lineTo(52.5, 68); g.moveTo(61.65, 34); g.arc(52.5, 34, 9.15, 0, 7); g.stroke();
  }
  g.restore();
  text(g, 'football pitch, 105 m', x, y - 68 * k - 8, {size: 12, color: C.soft, halo: C.bg});
}

function copter(g, x, y, turn, size, alpha) {                   // a helicopter from above
  const r = size / 2;
  g.save();
  g.globalAlpha = alpha;
  g.translate(x, y); g.rotate(turn);
  line(g, [[-1.1 * r, 0], [.3 * r, 0]], {width: Math.max(1.4, size / 14)});
  g.fillStyle = C.know; g.beginPath(); g.ellipse(.25 * r, 0, .52 * r, .27 * r, 0, 0, 7); g.fill();
  for (const a of [.6, .6 + Math.PI / 2]) line(g, [[.25 * r - r * Math.cos(a), -r * Math.sin(a)], [.25 * r + r * Math.cos(a), r * Math.sin(a)]], {width: Math.max(1, size / 22)});
  g.restore();
}

function microphone(g, x, y, r) {                               // seen from above: a ball of wire mesh in the ring that holds the springs
  dot(g, x, y, r + 4, C.bg, C.know);
  const f = g.createRadialGradient(x - r * .35, y - r * .4, r * .1, x, y, r);
  f.addColorStop(0, '#ffc4dd'); f.addColorStop(.45, C.you); f.addColorStop(1, '#b8336f');
  dot(g, x, y, r, f);
  g.save();
  g.beginPath(); g.arc(x, y, r - 1, 0, 7); g.clip();
  g.strokeStyle = '#0a285066'; g.lineWidth = 1;
  g.beginPath();
  for (let i = -2 * r; i <= 2 * r; i += 4) { g.moveTo(x + i - r, y - r); g.lineTo(x + i + r, y + r); g.moveTo(x + i + r, y - r); g.lineTo(x + i - r, y + r); }
  g.stroke();
  g.restore();
}

/** The start of the recording as a clock. Its second hand swings too; the arc on the rim is where it ends 19 times of 20. */
function clock(g, x, y, r, start, wide, rest, small) {
  const ray = (turns, from, to, width, color) => {             // a stroke from the middle outwards
    const [c, z] = [Math.cos, Math.sin].map(f => f(2 * Math.PI * turns));
    line(g, [from, to].map(q => [x + q * r * z, y - q * r * c]), {width, color});
  };
  dot(g, x, y, r, C.lift);
  for (let i = 0; i < 12; i++) ray(i / 12, .84, .93, 1.2, C.soft);
  const mid = (rest / 60 - .25) * 2 * Math.PI, half = Math.min(.5, wide / 60) * 2 * Math.PI;
  g.strokeStyle = C.you; g.lineWidth = small ? 3 : 5;
  g.beginPath(); g.arc(x, y, r + (small ? 2.5 : 4.5), mid - half, mid + half); g.stroke();
  ray(start / 43200, -.07, .5, small ? 2 : 3.5, C.know);
  ray(start / 3600, -.11, .76, small ? 1.5 : 2.5, C.know);
  ray(start / 60, -.14, .9, small ? 1.5 : 2, C.you);
  dot(g, x, y, small ? 2 : 3.5, C.you);
  if (small) text(g, time(start), x, y - r - 11, {size: 12, color: C.ink, align: 'center'});
  else {
    text(g, 'the start', x, y - r - 20, {size: 13, color: C.soft, align: 'center'});
    text(g, time(start), x, y + r + 32, {size: 17, bold: true, align: 'center'});
  }
}
