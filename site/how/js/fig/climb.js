// The points of every place around the microphone as a model made of paper sheets, on a table that turns. Every sheet is 2.3 points
// thick: one more, and the place is ten times likelier. One plane alone makes a ridge or a pair of hills; all five together leave one
// sharp peak. Climbers walk over it by the program's own steps (settle in lib/flyby.js), from wherever the reader sets them down.
import {stage, watch, calm, C, text, line, dot, plane, pin} from '../lib/stage.js';
import {row, button, toggle, tries, readout, says, tells, h} from '../lib/ui.js';
import {clamp, ease, mix, km, random} from '../lib/physics.js';
import {json, bytes} from '../lib/data.js';
import {flyby, START, FOUND} from '../lib/flyby.js';

const TEN = Math.log(10), MOST = 50;                          // points: a sheet, which is ten times likelier; for so many there is room in the picture
const FAR = 13600, NEAR = 3900;                               // m from the middle to the edge of the model: all of it, and from close by
const LOW = [32, 41], TURN = -.42;                            // from how many degrees above the table it is seen, on wide and on narrow stages; how it is turned at first, radians
const CLOCKS = [-3, -2, -1, 0, 1, 2, 3];                      // s: starts of the recording that are tried at every place; the best one counts
const EVERY = 500, AGAIN = 17;                                // m between two climbers, as in the search; points: from so many on the program solves a place twice
const FALL = 420, STEP = 125;                                 // ms: a climber comes down, and makes one step
// The grid on which the points are known, m: a line every 100 m around the microphone, further out every 200, then every 400.
const half = [0];
while (half.at(-1) < 14000) half.push(half.at(-1) + (half.at(-1) < 800 ? 100 : half.at(-1) < 4000 ? 200 : 400));
const AXIS = [...half.slice(1).map(v => -v).reverse(), ...half], N = AXIS.length, M = N * N;
const CELL = Uint8Array.from({length: 281}, (_, i) => Math.min(N - 2, AXIS.filter(v => v <= i * 100 - 14000).length - 1));         // the line of the grid before any place
const OUT = Float32Array.from({length: M}, (_, q) => Math.hypot(AXIS[q % N], AXIS[Math.floor(q / N)])), SHEETS = 22;             // m from the middle
// How an outline runs through a cell of the grid, by which of its corners are higher (1, 2, 4, 8 from the south-west against the clock).
// Sides: 0 south, 1 east, 2 north, 3 west. The higher ground is on the left. 21 and 26: opposite corners, joined across the middle.
const RUNS = {1: [[0, 3]], 2: [[1, 0]], 3: [[1, 3]], 4: [[2, 1]], 5: [[0, 3], [2, 1]], 6: [[2, 0]], 7: [[2, 3]], 8: [[3, 2]], 9: [[0, 2]], 10: [[1, 0], [3, 2]],
  11: [[1, 2]], 12: [[3, 1]], 13: [[0, 1]], 14: [[3, 0]], 21: [[0, 1], [2, 3]], 26: [[3, 0], [1, 2]]};

/** A closed line through points as a path with round corners. */
function round(path, loop) {
  const [x0, y0] = loop.at(-1), [x1, y1] = loop[0];
  path.moveTo((x0 + x1) / 2, (y0 + y1) / 2);
  loop.forEach(([x, y], i) => { const [a, b] = loop[(i + 1) % loop.length]; path.quadraticCurveTo(x, y, (x + a) / 2, (y + b) / 2); });
  path.closePath();
}
/** The colours of the sheets, from the table up: the top of each, its side and its edge. */
const RAMP = [[0, 38, 66, 122], [.22, 74, 66, 132], [.42, 146, 70, 136], [.64, 226, 86, 152], [.8, 255, 116, 176], [1, 255, 226, 238]];
const PAPER = Array.from({length: 19}, (_, i) => {
  const u = i / 18, k = Math.max(1, RAMP.findIndex(p => p[0] >= u)), [a, b] = [RAMP[k - 1], RAMP[k]], v = (u - a[0]) / (b[0] - a[0]), c = [1, 2, 3].map(n => mix(a[n], b[n], v));
  const css = f => `rgb(${c.map(f).map(Math.round)})`;
  return {top: css(x => x), side: css((x, n) => x * .5 + [5, 20, 40][n] * .5), edge: css(x => mix(x, 255, .42))};
});

export default async function mount(root) {
  const [{land}, F, raw] = await Promise.all([json('planes.json'), flyby(), bytes('land.bin')]), r = random(3);
  const {pin: summit, start: BEGAN} = F.settle(FOUND.pin, FOUND.start).at(-1);                 // the top, as this measure finds it
  const near = v => AXIS.reduce((best, a, i) => Math.abs(a - v) < Math.abs(AXIS[best] - v) ? i : best, 0);
  const TOP = near(summit[1]) * N + near(summit[0]);          // the place of the grid that stands for it

  // ---- the points: for every plane and every start one number at every place of the grid
  const own = [0, 1, 2, 3, 4].map(() => CLOCKS.map(() => new Float32Array(M))), field = new Float32Array(M), sum = new Float32Array(M);
  {                                                           // rough at first: land.bin, a place every 400 m, starts 3 s and 1 s off
    const rough = new Uint8Array(raw), at = (k, c, i, j) => rough[((k * 4 + c) * 71 + j) * 91 + i] / 12;
    const cell = (v, most) => { const i = Math.min(most - 2, Math.floor(v)); return [i, v - i]; };
    own.forEach((v, k) => {
      for (let q = 0; q < M; q++) {
        const [i, x] = cell((AXIS[q % N] + 18000) / 400, 91), [j, y] = cell((AXIS[Math.floor(q / N)] + 14000) / 400, 71);
        for (let c = 0; c < 4; c++) v[2 * c][q] = mix(mix(at(k, c, i, j), at(k, c, i + 1, j), x), mix(at(k, c, i, j + 1), at(k, c, i + 1, j + 1), x), y);
        between(v, q);
      }
    });
  }
  function between(v, q) { for (const c of [1, 3, 5]) v[c][q] = (v[c - 1][q] + v[c + 1][q]) / 2; }
  const rest = AXIS.flatMap((y, j) => AXIS.map((x, i) => [Math.hypot(x, y), j * N + i])).filter(p => p[0] <= 4100).sort((a, b) => b[0] - a[0]);
  /** Works out the points of some more places exactly, those near the microphone first. */
  function refine(until) {
    while (rest.length && performance.now() < until) {
      const [far, q] = rest.pop(), close = far < 1000, place = q === TOP ? summit : [AXIS[q % N], AXIS[Math.floor(q / N)]], began = q === TOP ? BEGAN : START;
      CLOCKS.forEach((d, c) => { if (close || !(c % 2)) F.pairs(place, began + d).forEach((m, k) => { own[k][c][q] = m.value > 0 ? Math.max(0, m.worth) : 0; }); });
      if (!close) own.forEach(v => between(v, q));
    }
  }

  // ---- the landscape
  const counts = [true, false, false, false, false], weight = [calm.matches ? 1 : 0, 0, 0, 0, 0];          // which planes count, and how far each has grown, 0 to 1
  let sheets = [], tops = [];
  /** Adds up the planes that count, for every place with the start that suits it best. */
  function add() {
    field.fill(0);
    CLOCKS.forEach((_, c) => {
      sum.fill(0);
      own.forEach((v, k) => { const w = ease(weight[k]), a = v[c]; if (w) for (let q = 0; q < M; q++) sum[q] += w * a[q]; });
      for (let q = 0; q < M; q++) if (sum[q] > field[q]) field[q] = sum[q];
    });
    // hill tops, the highest first
    const high = [...field.keys()].filter(q => field[q] > 6).sort((a, b) => field[b] - field[a]), at = q => [AXIS[q % N], AXIS[Math.floor(q / N)]];
    tops = [];
    for (const q of high) {
      const [x, y] = at(q), top = field[q] >= Math.max(field[q - 1], field[q + 1], field[q - N], field[q + N]);
      if (top && Math.hypot(x, y) < 12500 && !tops.some(t => Math.hypot(t.x - x, t.y - y) < 2500)) tops.push({x, y, v: field[q]});
    }
    tops = tops.filter(t => t.v >= Math.min(9, .6 * tops[0].v)).slice(0, 4);
  }
  const links = new Int32Array(2 * M * SHEETS).fill(-1);      // from every side of a cell that an outline crosses to the next
  /** Cuts the sheets: for each the outline of everything that has more points, as far out as the model reaches. */
  function cut(reach) {
    const starts = Array.from({length: SHEETS}, () => []), at = q => OUT[q] < reach ? field[q] : -1;
    for (let j = 0; j < N - 1; j++) for (let i = 0, q = j * N; i < N - 1; i++, q++) {
      const a = at(q), b = at(q + 1), c = at(q + N + 1), d = at(q + N), side = [q, M + q + 1, q + N, M + q];
      const top = Math.min(SHEETS - 1, Math.floor(Math.max(a, b, c, d) / TEN));
      for (let l = Math.max(1, Math.floor(Math.min(a, b, c, d) / TEN) + 1); l <= top; l++) {
        const v = l * TEN, kind = (a >= v) + 2 * (b >= v) + 4 * (c >= v) + 8 * (d >= v), joined = (kind === 5 || kind === 10) && a + b + c + d >= 4 * v;
        for (const [from, to] of RUNS[joined ? kind + 16 : kind]) { links[2 * M * l + side[from]] = side[to]; starts[l].push(side[from]); }
      }
    }
    // where an outline crosses a line of the grid: where the points are just enough, or where the model ends
    const crossing = (e, v) => {
      const q = e % M, north = e >= M, r = q + (north ? N : 1), i = q % N, j = Math.floor(q / N), x = AXIS[i], y = AXIS[j];
      const long = north ? AXIS[j + 1] - y : AXIS[i + 1] - x, fits = at(q) >= v, other = fits ? r : q;
      let u = (v - field[q]) / (field[r] - field[q]);
      if (OUT[other] >= reach) {
        const edge = Math.sqrt(reach * reach - (north ? x * x : y * y)), along = north ? y : x;
        const rim = ((along + long / 2 > 0 ? edge : -edge) - along) / long;
        u = field[other] >= v ? rim : fits ? Math.min(u, rim) : Math.max(u, rim);
      }
      return north ? [x, y + u * long] : [x + u * long, y];
    };
    sheets = [];
    for (let l = 1; l < SHEETS && starts[l].length; l++) {
      const path = new Path2D(), base = 2 * M * l;
      for (const first of starts[l]) {
        const loop = [];
        for (let e = first; links[base + e] >= 0;) { loop.push(crossing(e, l * TEN)); const to = links[base + e]; links[base + e] = -1; e = to; }
        if (loop.length > 2) round(path, loop);
      }
      sheets.push(path);
    }
  }
  /** The points at any place of the landscape. */
  function height(x, y) {
    const cell = v => CELL[clamp(Math.floor(v / 100) + 140, 0, 280)], i = cell(x), j = cell(y), q = j * N + i;
    const a = (x - AXIS[i]) / (AXIS[i + 1] - AXIS[i]), b = (y - AXIS[j]) / (AXIS[j + 1] - AXIS[j]);
    return (field[q] * (1 - a) + field[q + 1] * a) * (1 - b) + (field[q + N] * (1 - a) + field[q + N + 1] * a) * b;
  }
  /** The height of the sheet on which one stands there, in points. */
  const floor = (x, y) => TEN * clamp(Math.floor(height(x, y) / TEN), 0, sheets.length);

  // ---- the view: turned by `turn`, from the side (tilt 0) or from above (1), as far as `reach`
  const eye = {turn: TURN, tilt: 0, reach: FAR}, goal = {...eye};
  let V = null;
  function plan(w, hh) {
    const small = w < 560, pad = small ? 12 : 22, room = hh - pad - (small ? 52 : 44), up = mix(LOW[+small], 90, ease(eye.tilt)) * Math.PI / 180, flat = Math.sin(up);
    const unit = Math.cos(up) * room * (small ? .74 : .56) / MOST, back = 12 * unit * clamp((FAR - eye.reach) / (FAR - NEAR), 0, 1);  // close by, a ridge ends at the far edge
    const wide = Math.min(w / 2 - pad, (room - back) / 2 / flat, (room - MOST * unit) / flat), cy = hh - pad - wide * flat - (small ? 4 : 6);
    return {small, cx: w / 2, cy, k: wide / eye.reach, flat, up: unit, sin: Math.sin(eye.turn), cos: Math.cos(eye.turn), reach: eye.reach, wide};
  }
  const X = (x, y) => V.cx + V.k * (x * V.cos - y * V.sin), Y = (x, y, z) => V.cy - V.k * V.flat * (x * V.sin + y * V.cos) - z * V.up;
  /** The place on the plane at height z that is seen at a point of the picture. */
  const ground = (px, py, z) => { const a = (px - V.cx) / V.k, b = (V.cy - z * V.up - py) / V.k / V.flat; return [a * V.cos + b * V.sin, b * V.cos - a * V.sin]; };
  /** The place that is seen at a point of the picture, or null beside the model. */
  function under(px, py) {
    for (let l = sheets.length; l >= 0; l--) { const p = ground(px, py, l * TEN); if (Math.hypot(...p) < V.reach && (!l || height(...p) >= l * TEN)) return p; }
    return null;
  }
  /** Whether a sheet stands before a place at height z. */
  function hidden(x, y, z) {
    const {sin, cos, reach} = V, a = x * cos - y * sin, b0 = x * sin + y * cos, per = V.up / V.k / V.flat;        // per: m towards us for a point more of height
    for (let l = Math.round(z / TEN) + 1; l <= sheets.length; l++) {
      const b = b0 - (l * TEN - z) * per;
      if (a * a + b * b < reach * reach && height(a * cos + b * sin, b * cos - a * sin) >= l * TEN) return true;
    }
    return false;
  }

  // ---- the model
  const shore = new Path2D(), ways = F.pairs([0, 0], START).map(({f, l}) => F.way(f, START + l.t - 260, START + l.t + 260).map(p => p.slice(1, 3)));
  for (const ring of land) round(shore, ring.flatMap((p, i) => {                            // only the corners of the coast are rounded
    const q = ring[(i + 1) % ring.length], u = Math.min(.5, 500 / (Math.hypot(q[0] - p[0], q[1] - p[1]) || 1)), part = v => [mix(p[0], q[0], v), mix(p[1], q[1], v)];
    return [p, part(u), part(1 - u)];
  }));
  /** Draws with f on a sheet at height z, in metres east and north. */
  function on(g, z, f) {
    g.save();
    g.transform(V.k * V.cos, -V.k * V.flat * V.sin, -V.k * V.sin, -V.k * V.flat * V.cos, V.cx, V.cy - z * V.up);
    f();
    g.restore();
  }
  function model(g, rough) {
    const {cx, cy, k, flat, up, reach, wide, small} = V, disc = new Path2D();
    const thin = Math.max(1, Math.ceil(TEN * up / (rough ? 8 : 5)));                         // a sheet's side: its outline drawn so many times, one above the other
    disc.arc(0, 0, reach, 0, 7);
    g.fillStyle = '#05152e';
    g.beginPath(); g.ellipse(cx, cy + (small ? 5 : 8) * (1 - eye.tilt), wide + 1, wide * flat + 1, 0, 0, 7); g.fill();
    on(g, 0, () => {
      g.clip(disc);
      g.fillStyle = C.sea; g.fill(disc);
      g.fillStyle = C.land; g.fill(shore);
      g.strokeStyle = C.coast; g.lineWidth = .9 / k; g.globalAlpha = .6; g.stroke(shore);
      ways.forEach((way, i) => { if (weight[i]) line(g, way, {color: C.know, width: (small ? 1.5 : 2) / k, alpha: ease(weight[i]) / .6}); });
    });
    sheets.forEach((path, i) => {
      const {top, side, edge} = PAPER[Math.min(18, i)];
      for (let e = 1; e <= thin; e++) on(g, (i + e / thin) * TEN, () => {
        g.fillStyle = e < thin ? side : top; g.fill(path);
        if (e === thin) { g.strokeStyle = edge; g.lineWidth = 1 / k; g.stroke(path); }
      });
    });
  }

  // ---- climbers
  let team = [], waiting = [], ordered = 0;                   // those on their way; places from which the crowd still has to set out, and how many it is in all
  /** Sends a climber out. Its steps are the program's own; from more than 17 points it sets out once more, as the program does. */
  function send(place, delay = 0) {
    const way = F.settle(place, F.clock(place, START)), {pin: end, start} = way.at(-1);
    if (F.pairs(end, start).reduce((s, m) => s + (m.value > 0 ? Math.max(0, m.worth) : 0), 0) > AGAIN) way.push(...F.settle(end, start).slice(1));
    const path = way.map(p => p.pin), away = p => Math.hypot(p[0] - summit[0], p[1] - summit[1]), off = away(path.at(-1));
    const c = {path, off, made: off < 120, from: away(place), begin: performance.now() + delay};
    team.push(c);
    return c;
  }
  const dim = c => ordered && !c.made;                        // who got stuck in the crowd
  function climbers(g, now) {
    const {small, reach} = V, size = small ? 2.8 : 4.2, inside = p => Math.hypot(...p) < reach;
    let still = true;
    const onto = p => { const z = floor(...p); return !inside(p) || hidden(...p, z) ? [NaN, NaN] : [X(...p), Y(...p, z)]; };
    for (const c of team) {
      const t = calm.matches ? 1e9 : now - c.begin, most = c.path.length - 1, u = clamp((t - FALL) / STEP, 0, most), i = Math.floor(u);
      c.at = i < most ? [0, 1].map(n => mix(c.path[i][n], c.path[i + 1][n], u - i)) : c.path[most];
      c.fall = clamp(1 - t / FALL, 0, 1); c.done = u === most;
      still &&= c.done;
      if (c.view !== drawn) { c.view = drawn; c.way = []; }   // where it has walked, as it looks from here
      while (c.way.length <= i && !c.fall) c.way.push(onto(c.path[c.way.length]));
      const width = !ordered ? 2 : !c.made ? 1 : small ? 1.2 : 1.6;
      if (u > 0) line(g, c.done ? c.way : [...c.way, onto(c.at)], {color: C.ink, width, alpha: c.done && dim(c) ? .35 : .85});
    }
    for (const c of team) if (c.fall < 1 && inside(c.at)) {
      const z = floor(...c.at), stuck = c.done && dim(c);
      g.globalAlpha = c.fall ? 1 - c.fall * .6 : hidden(...c.at, z) ? .25 : 1;
      dot(g, X(...c.at), Y(...c.at, z) - c.fall ** 2 * (small ? 90 : 150), ordered ? stuck ? size * .8 : size : size * 1.4, stuck ? '#9fb6d8' : C.ink, C.bg);
      g.globalAlpha = 1;
    }
    return still;
  }

  // ---- drawing
  const box = h('div');
  root.classList.add('hold');
  root.append(box);
  const s = stage(box, {ratio: 1.95, narrow: .92, draw});
  const paper = h('canvas'), pg = paper.getContext('2d');     // the model by itself: it is drawn again only when something about it has changed
  let awake = false, last = 0, frames = 0, stale = true;      // stale: the points have to be added up again
  let drawn = '', trimmed = 0;                                // what the model on paper looks like, and how far out its sheets are cut
  watch(box, 0, v => { awake = v; if (v) s.redraw(); });
  watch(box, 1200, v => { if (!v) { paper.width = paper.height = 0; drawn = ''; } });

  /** Lets the hills grow and the view turn for dt seconds. Tells whether there is still a way to go. */
  function approach(dt) {
    let moving = false;
    counts.forEach((yes, k) => {
      if (weight[k] === +yes) return;
      weight[k] = clamp(weight[k] + (yes ? dt : -dt) / .8, 0, 1);
      moving = stale = true;
    });
    for (const [key, per, stop] of [['turn', 9, .002], ['reach', 5, 8]]) if (eye[key] !== goal[key]) {
      const gap = goal[key] - eye[key];
      eye[key] = Math.abs(gap) < stop ? goal[key] : eye[key] + gap * (1 - Math.exp(-dt * per));
      moving = true;
    }
    if (eye.tilt !== goal.tilt) { eye.tilt += clamp(goal.tilt - eye.tilt, -1.2 * dt, 1.2 * dt); moving = true; }
    return moving;
  }
  function draw(g, w, hh) {
    const now = performance.now(), dt = calm.matches ? 9 : Math.min(.05, (now - last) / 1000), moving = approach(dt);
    last = now;
    let refined = false;
    if (rest.length && !moving) { refine(now + 7); refined = !rest.length; stale ||= refined || ++frames % 40 === 0; }
    if (stale) { add(); tally(); stale = false; trimmed = 0; }
    if (trimmed !== eye.reach) { cut(eye.reach); trimmed = eye.reach; drawn = ''; }
    V = plan(w, hh);
    const rough = moving || held || compass.held, key = [w, hh, eye.turn, eye.tilt, eye.reach, rough].join();
    if (drawn !== key) {
      const sharp = rough ? 1 : Math.min(2, devicePixelRatio || 1);
      drawn = key;
      paper.width = Math.round(w * sharp); paper.height = Math.round(hh * sharp);
      pg.scale(sharp, sharp);
      model(pg, rough);
    }
    g.drawImage(paper, 0, 0, w, hh);
    if (waiting.length && !moving) crowd(now);
    const still = climbers(g, now);
    labels(g);
    if (still && !waiting.length && !moving && telling) { const f = telling; telling = null; f(); }
    if (refined && !team.length && !telling) words();
    if (awake && (moving || rest.length || waiting.length || !still)) s.redraw();
  }
  /** Names and numbers: how many points the hill tops have, where the microphone was, which way is north. */
  function labels(g) {
    const {small, reach, wide, flat} = V, left = small ? 12 : 24, on = some(), mic = floor(0, 0);
    on.forEach(k => fly(g, k));
    if (!hidden(0, 0, mic)) pin(g, X(0, 0), Y(0, 0, mic), {size: small ? .62 : .8});
    let first = null;
    tops.forEach((t, i) => {
      const z = floor(t.x, t.y), px = X(t.x, t.y), py = Y(t.x, t.y, z);
      if (ordered || Math.hypot(t.x, t.y) > reach * .97 || i && (hidden(t.x, t.y, z) || first && Math.abs(px - first[0]) < 60 && Math.abs(py - first[1]) < 60)) return;
      first ??= [px, py];
      const size = i ? small ? 12 : 14 : small ? 18 : 24, up = Math.hypot(t.x, t.y) < 700 ? small ? 27 : 36 : small ? 6 : 8;           // over the microphone's own pin
      text(g, i ? t.v.toFixed(0) : `${t.v.toFixed(0)} points`, px, py - up, {size, head: !i, bold: true, align: 'center', color: i ? C.ink : C.you, halo: C.bg});
    });
    const title = on.length === 5 ? 'All five planes' : on.length > 1 ? `Planes ${list(on)}` : on.length ? `Plane ${list(on)} alone` : 'No plane at all';
    text(g, title, left, small ? 22 : 32, {size: small ? 14 : 17, bold: true});
    text(g, 'one sheet more: ten times likelier', left, small ? 40 : 53, {size: small ? 12 : 13, color: C.soft});
    const [x, y] = north(), metres = reach > 8000 ? 5000 : 1000, low = V.cy + wide * flat - 2;
    dot(g, x, y, small ? 10 : 12, C.bg, C.soft);
    text(g, 'N', x, y + .5, {size: small ? 12 : 13, bold: true, align: 'center', base: 'middle'});
    g.fillStyle = C.soft; g.fillRect(left, low, metres * V.k, 2);
    text(g, km(metres, 0), left, low - 7, {size: 12, color: C.soft});
  }
  const north = () => [X(0, V.reach), Y(0, V.reach, 0)];
  /** The numbers of some planes, as one says them: 1, 2 and 5. */
  const list = on => on.map(k => k + 1).join(', ').replace(/, (\d)$/, ' and $1');
  /** Plane k on its way over the ground, where it leaves the model. */
  function fly(g, k) {
    const way = ways[k], i = way.findLastIndex(p => Math.hypot(...p) < V.reach * .9);
    if (i < 1 || hidden(...way[i], 0)) return;
    const [a, b] = [way[i - 1], way[i]], x = X(...b), y = Y(...b, 0), size = V.small ? 20 : 28;
    g.save();
    g.globalAlpha = ease(weight[k]);
    g.translate(x, y); g.scale(1, V.flat);
    plane(g, 0, 0, Math.atan2(X(...b) - X(...a), (Y(...a, 0) - Y(...b, 0)) / V.flat), {size});
    g.restore();
    text(g, `${k + 1}`, x + size * .62, y - size * .3, {size: V.small ? 12 : 14, bold: true, halo: C.bg});
  }

  // ---- words and controls
  let telling = null, held = false;                           // what is said when everything has come to rest; held: a hand is turning it
  const ALL = [0, 1, 2, 3, 4], some = () => ALL.filter(k => counts[k]);
  const far = m => m < 995 ? `${Math.round(m / 10) * 10} m` : km(m), points = v => `${v.toFixed(0)} points`;
  const say = says(), highest = readout('Highest top', 'you'), second = readout('The next hill'), done = readout('Reached the top', 'you');
  const ALONE = ['Plane 1 alone makes a long ridge. All along it, the plane would have sounded nearly the same.',
    'Plane 2 alone makes two hills, one on each side of its path. It sounds alike from both.',
    'Plane 3 flew a turn. That leaves one wide, rough hill, and a small one near its path.',
    'Plane 4 was far away. It leaves two low hills, one on each side of its path.',
    'Plane 5, the helicopter, wound its way along. Only on one small hill would it have sounded like that.'];
  /** What the landscape of these planes looks like. */
  function about(on) {
    const [a, b] = tops, off = a && Math.hypot(a.x, a.y);
    if (!on.length || !a) return 'Without planes there are no points, and without points there are no hills.';
    if (on.length === 1) return ALONE[on[0]];
    if (on.length === 5) return `All five together leave one sharp peak, ${Math.round((a.v - b.v) / TEN)} sheets higher than any hill around it.`;
    if (on.length === 2 && on[1] === 1) return 'Plane 2 adds two hills, one on each side of its path. Where one stands on the ridge, the points add up.';
    return `With planes ${list(on)} the highest top stands ${off < 700 ? 'where the microphone was' : `${km(off)} from the microphone`}.`;
  }
  function tally() { const [a, b] = tops, no = some().length ? '…' : 'none'; highest.set(a ? points(a.v) : no); second.set(b ? points(b.v) : no); }
  function words(sentence) {
    const on = some(), missing = ALL.filter(k => !counts[k]);
    say.set(sentence || about(on));
    done.hidden = !ordered; second.hidden = !!ordered;
    main.textContent = ordered ? 'Start again' : !missing.length ? 'Send out climbers' : on.length === 1 && counts[0] ? 'Add plane 2'
      : missing.length === 1 ? `Add plane ${missing[0] + 1}` : 'Add all the others';
    chips.forEach((c, k) => c.setAttribute('aria-pressed', String(counts[k])));
    above.on = goal.tilt > .5; closer.on = goal.reach < 8000;
    s.say(`The points of every place around the microphone as a landscape of paper sheets on a map. ${say.textContent} The highest top has ${highest.textContent}.`);
  }
  /** Other planes count: the landscape grows into its new shape, without climbers. */
  function use(set) {
    ALL.forEach(k => { counts[k] = set.includes(k); });
    team = []; waiting = []; ordered = 0;
    telling = words;
    words(set.length > 1 ? 'At every place the points of these planes are added up.' : 'Every place gets the points that this plane is worth there.');
    s.redraw();
  }
  function view(tilt, reach) { goal.tilt = tilt; goal.reach = reach; if (calm.matches) Object.assign(eye, goal); s.redraw(); }
  /** One climber for every 500 m of the grid. */
  function go() {
    use(ALL); view(.18, NEAR);
    for (let y = -3500; y <= 3500; y += EVERY) for (let x = -3500; x <= 3500; x += EVERY) if (Math.hypot(x, y) <= 3500) waiting.push([x, y]);
    waiting.sort(() => r() - .5);
    ordered = waiting.length;
    done.set('…');
    words(`${ordered} climbers set out, one every 500 metres.`);
    telling = () => {
      const up = team.filter(c => c.made), furthest = Math.max(...up.map(c => c.from));
      done.set(`${up.length} of ${ordered}`);
      words(`${up.length} of ${ordered} reach the top. The furthest of them began ${km(furthest)} away. The others are stuck on side hills or halfway up.`);
    };
  }
  function crowd(now) { while (waiting.length && performance.now() < now + 9) send(waiting.pop(), 60); }
  /** One climber, set down by hand, or at a place that is seen well when the landscape lies as at first. */
  function drop(place, turned = false) {
    if (some().length < 5) use(ALL);
    if (ordered || team.length > 30) { team = []; waiting = []; ordered = 0; }
    if (turned) goal.turn = TURN + 2 * Math.PI * Math.round((eye.turn - TURN) / 2 / Math.PI);
    if (Math.hypot(...place) < .9 * NEAR) view(goal.tilt, NEAR);
    const c = send(place), from = `Set down ${far(c.from)} from the top, it`;
    words(`A climber, set down ${far(c.from)} from the top.`);
    telling = () => {
      const v = height(...c.path.at(-1)), stuck = v < TEN ? 'finds no slope to climb.' : `is stuck: ${points(v)}, and still ${far(c.off)} to go.`;
      words(`${from} ${c.made ? `got there in ${c.path.length - 1} steps.` : stuck}`);
    };
    s.redraw();
  }
  const main = button('', () => {
    const on = some();
    if (ordered) { use([0]); view(0, FAR); } else if (on.length === 5) go(); else use(on.length === 1 && counts[0] ? [0, 1] : ALL);
  }, {main: true});
  const above = toggle({label: 'From above', change: v => view(+v, goal.reach)});
  const closer = toggle({label: 'Closer', change: v => view(goal.tilt, v ? NEAR : FAR)});
  const flip = k => use(ALL.filter(i => i === k ? !counts[i] : counts[i]));
  const chips = ALL.map(k => h('button', {type: 'button', class: 'chip', onclick: () => flip(k)}, h('span', {}, 'Plane\u00a0'), `${k + 1}`));
  const which = h('div', {class: 'chips', role: 'group', 'aria-label': 'Planes that count'}, h('small', {}, 'Planes that count'), ...chips);
  root.append(tells(say, highest, second, done), row(main, which, above, closer), tries([
    ['Set one down 600 m from the top', () => drop([summit[0] + 70, summit[1] - 596], true)],
    ['Set one down 2 km away', () => drop([summit[0] + 1529, summit[1] - 1289], true)],
  ]), h('figcaption', {}, 'Every sheet is 2.3 points thick. Drag the landscape to turn it, and tap it to set a climber down.'));

  let grab = null;                                            // where the landscape was taken hold of, how it lay then, and how far the hand has gone
  s.tap((x, y) => { const p = grab?.far < 7 && under(x, y); if (p) drop(p); });
  s.scrub((x, y, phase) => {
    if (phase === 'start') grab = {x, y, far: 0, ...goal};
    held = phase !== 'end' && grab.far > 7;
    grab.far = Math.max(grab.far, Math.hypot(x - grab.x, y - grab.y));
    if (grab.far < 7) return;
    goal.turn = eye.turn = grab.turn + (x - grab.x) / V.wide;
    if (!V.small) { goal.tilt = eye.tilt = clamp(grab.tilt + (y - grab.y) / 300, 0, 1); above.on = goal.tilt > .5; }
  });
  s.canvas.style.cursor = 'grab';
  const compass = s.handle({at: () => V ? north() : [-99, -99], label: 'Turn the landscape: this is north', size: 48, hint: true,
    value: () => `turned by ${Math.round(goal.turn * 180 / Math.PI)} degrees`,
    move: (x, y) => { goal.turn = eye.turn = Math.atan2((V.cy - y) / V.flat, x - V.cx) - Math.PI / 2; },
    nudge: (dx, dy, big) => { goal.turn -= dx * (big ? .5 : .12); goal.tilt = clamp(goal.tilt - dy * .1, 0, 1); }});
  for (const end of ['pointerup', 'pointercancel']) compass.el.addEventListener(end, s.redraw);
  use([0]);
}
