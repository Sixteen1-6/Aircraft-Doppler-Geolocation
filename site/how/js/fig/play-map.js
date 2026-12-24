// Chapter "play", the map: planes in the air, squares that go out, lines that cross, the hill, and the pin.
import {C, text, line, dot, plane, pin} from '../lib/stage.js';
import {clamp, mix, nearest} from '../lib/physics.js';
import {coast} from '../lib/maps.js';
import {WORLD} from './play-world.js';
import {GRID} from './play-find.js';
import {LONG, soft, isOver, isFound, isMet, frame, turn, far, camera, here, trail, roomy} from './play-view.js';

const [W, S, E, N] = WORLD.box, CELLS = GRID.nx * GRID.ny;

// ---- squares

const tiles = document.createElement('canvas');
tiles.width = GRID.nx; tiles.height = GRID.ny;

/** The squares after some of the curves: how strongly each is lit (softly while there are many), and when it changes, the
 *  worst first. map: the best total of every square, top: the best of them, squares: how many are still in the race. */
function field({map, top, squares: count}) {
  const order = new Float32Array(CELLS), full = .95 - .65 * Math.sqrt(count / CELLS);
  Uint32Array.from(map.keys()).sort((a, b) => map[a] - map[b]).forEach((c, i) => { order[c] = i / CELLS; });
  return {level: Float32Array.from(map, x => full * clamp(1 + (x - top) / 6, 0, 1) ** 1.6), order};
}
const ALL = {level: new Float32Array(CELLS).fill(.3)};

/** Draws the squares on their way from one field to the next. */
function squares(g, v, from, to, u, alpha = 1) {
  const t = tiles.getContext('2d'), im = t.createImageData(GRID.nx, GRID.ny);
  for (let c = 0; c < CELLS; c++) {
    const x = u >= 1 ? to.level[c] : mix(from.level[c], to.level[c], clamp((u * 1.2 - to.order[c]) / .2, 0, 1));
    const at = ((GRID.ny - 1 - Math.floor(c / GRID.nx)) * GRID.nx + c % GRID.nx) * 4;
    im.data[at] = 255; im.data[at + 1] = 106; im.data[at + 2] = 169; im.data[at + 3] = 255 * x;
  }
  t.putImageData(im, 0, 0);
  g.save();
  g.globalAlpha = alpha;
  g.imageSmoothingEnabled = false;
  g.drawImage(tiles, v.X(W), v.Y(N), (E - W) * v.k, (N - S) * v.k);
  g.restore();
}

/** The hill of brightness around the found spot, as a small picture that fades out at its border. */
export function hillPicture({hill, n}) {
  const lo = Math.min(...hill), hi = Math.max(...hill), mid = (n - 1) / 2, cv = document.createElement('canvas'), g = cv.getContext('2d');
  cv.width = cv.height = n;
  const im = g.createImageData(n, n);
  hill.forEach((x, i) => {
    const edge = clamp(2.4 * (1 - Math.hypot(i % n - mid, Math.floor(i / n) - mid) / mid), 0, 1), up = (x - lo) / (hi - lo || 1);
    im.data.set([255, 106, 169, 235 * edge * up ** 2.2], ((n - 1 - Math.floor(i / n)) * n + i % n) * 4);
  });
  g.putImageData(im, 0, 0);
  return cv;
}

// ---- planes

function path(g, v, f, {alpha, width = 1}) {
  line(g, f.track.filter((_, i) => i % 5 === 0).map(p => [v.X(p[1]), v.Y(p[2])]), {color: C.know, width, alpha});
}

/** Every plane in the air at time T of the log, with a short trail. near(x, y, h) is called for each. */
function traffic(g, v, sky, T, size, near) {
  for (const {track: a} of sky) {
    const i = Math.floor((T - a[0][0]) / WORLD.step);
    if (i < 0 || i >= a.length - 1) continue;
    const u = (T - a[i][0]) / WORLD.step, x = mix(a[i][1], a[i + 1][1], u), y = mix(a[i][2], a[i + 1][2], u), tail = [];
    for (let k = Math.max(0, i - 24); k <= i; k += 4) tail.push([v.X(a[k][1]), v.Y(a[k][2])]);
    line(g, [...tail, [v.X(x), v.Y(y)]], {color: C.know, width: 1.5, alpha: .28});
    near?.(x, y, a[i][3]);
    plane(g, v.X(x), v.Y(y), Math.atan2(a[i + 1][1] - a[i][1], a[i + 1][2] - a[i][2]), {size});
  }
}

/** The places that hear plane f at the distance d: a line on each side of its path, for some seconds before and after t. */
function sides(f, d, t, seconds) {
  const r = Math.sqrt(Math.max(0, d * d - (f.h - WORLD.ear) ** 2)), a = f.track.filter(p => Math.abs(p[0] - t) < seconds), out = [[], []];
  for (let i = 0; i < a.length - 1; i += 3) {
    const dx = a[i + 1][1] - a[i][1], dy = a[i + 1][2] - a[i][2], n = Math.hypot(dx, dy) / r;
    out[0].push([a[i][1] - dy / n, a[i][2] + dx / n]);
    out[1].push([a[i][1] + dy / n, a[i][2] - dx / n]);
  }
  return out;
}

/** What speaks for answer a: its planes, one after the other as u grows, each where it was when it was closest, with the
 *  lines of places its curve allows. All the lines cross at a. */
function witnesses(g, v, run, a, u, alpha, small) {
  const size = small ? 20 : 28, off = size * .85, planes = [];
  for (const [j, id] of a.pairs) {
    const f = run.sky[id], t = a.start + run.curves[j].heard, q = nearest(f.track.filter(p => Math.abs(p[0] - t) < 90), [a.x, a.y, WORLD.ear]);
    if (q.at) planes.push({j, f, t, x: v.X(q.at[0]), y: v.Y(q.at[1]), heading: q.heading, on: soft((u * (a.pairs.length + 1.5) - planes.length) / 1.5)});
  }
  const taken = [[v.X(a.x), v.Y(a.y)], ...planes.map(p => [p.x, p.y])];
  g.save();
  for (const {j, f, t, on} of planes) if (on) {
    g.globalAlpha = alpha * on;
    path(g, v, f, {alpha: .5, width: 1.2});
    for (const side of sides(f, run.curves[j].d, t, 130 * on)) line(g, side.map(p => [v.X(p[0]), v.Y(p[1])]), {color: C.you, width: small ? 1.6 : 2, alpha: .8});
  }
  for (const {j, x, y, heading, on} of planes) if (on) {
    g.globalAlpha = alpha * on;
    plane(g, x, y, heading, {size});
    const out = Math.atan2(y - taken[0][1], x - taken[0][0]), round = [0, .7, -.7, 1.4, -1.4, 2.2, -2.2, 3.1];
    const [a, b] = roomy(round.map(q => [x + off * Math.cos(out + q), y + off * Math.sin(out + q)]), taken, off * .8);
    text(g, String(j + 1), a, b, {bold: true, size: small ? 13 : 16, align: 'center', base: 'middle', halo: C.sea});
  }
  g.restore();
}

// ---- the whole map

export function drawMap(g, run, map, small) {
  const cam = camera(run, map), v = run.view = frame(cam, map), {phase} = run;
  g.save();
  g.beginPath(); g.rect(0, 0, map.w, map.h); g.clip();
  coast(g, run.land, v, map.w, map.h);
  const head = phase === 'idle' || phase === 'record' ? inTheAir(g, v, run, small) : phase === 'clean' || phase === 'trace' ? everywhere(g, v, run)
    : !run.found ? null : phase === 'cross' ? placesGoOut(g, v, run) : placeStays(g, v, run, cam, small);
  thePin(g, v, run, small);
  g.fillStyle = C.bg;                                        // beside the sky, where a low map is wider than it
  for (const [a, b] of [[0, v.X(W)], [v.X(E), map.w]]) if (b > a) g.fillRect(a, 0, b - a, map.h);
  if (head) {                                                // a number and what it counts
    const wide = text(g, head[0].toLocaleString('en-GB'), 16, small ? 30 : 46, {size: small ? 24 : 38, head: true, halo: C.sea});
    text(g, head[1], small ? 16 : 24 + wide, small ? 48 : 45, {size: small ? 12 : 15, halo: C.sea});
  }
  const want = 90 / v.k, p = 10 ** Math.floor(Math.log10(want)), m = want / p < 2 ? p : want / p < 5 ? 2 * p : 5 * p;        // a scale bar of a round length
  g.fillStyle = C.ink;
  g.fillRect(map.w - 16 - m * v.k, map.h - 15, m * v.k, 2.5);
  text(g, m < 1000 ? `${m} m` : `${m / 1000} km`, map.w - 16, map.h - 22, {size: 12, color: C.soft, align: 'right', halo: C.sea});
  g.restore();
}

/** Before and during the recording: the planes, and lines from those that can be heard. */
function inTheAir(g, v, {phase, t, u, idle, start, sky, pin: mic}, small) {
  const px = v.X(mic.x), py = v.Y(mic.y), heard = (x, y, h) => {
    const near = clamp(1.25 - Math.hypot(x - mic.x, y - mic.y, h) / 7000, 0, 1);
    if (near) line(g, [[v.X(x), v.Y(y)], [px, py - 24]], {color: C.hear, width: 1 + 2.5 * near, alpha: near});
  };
  if (phase === 'record') for (let k = 0; k < 3; k++) {
    const q = (t * .9 + k / 3) % 1;
    g.globalAlpha = .5 * (1 - q);
    dot(g, px, py - 10, 14 + 46 * q, null, C.you);
    g.globalAlpha = 1;
  }
  traffic(g, v, sky, phase === 'idle' ? idle : start + u * LONG, small ? 17 : 22, phase === 'record' ? heard : null);
}

function everywhere(g, v, {phase, u}) {
  squares(g, v, null, ALL, 1, phase === 'clean' ? soft(u) : 1);
  return [CELLS, 'possible places, each 500 m wide'];
}

const lit = (run, k) => run.fields[k] ||= field(run.found.left[k]);

/** One curve after the other: the flights that could have drawn it, and the squares where all of them still fit. */
function placesGoOut(g, v, run) {
  const {left} = run.found, [k, part] = turn(run.u, left.length), now = left[k], before = left[k - 1];
  for (const id of now.flights) path(g, v, run.sky[id], {alpha: (now.flights.length > 30 ? .15 : .45) * soft(part * 2)});
  if (k) for (const id of before.flights) if (!now.flights.includes(id)) path(g, v, run.sky[id], {alpha: .2 * (1 - soft(part * 1.6))});
  squares(g, v, k ? lit(run, k - 1) : ALL, lit(run, k), part);
  return [Math.round(mix(k ? before.squares : CELLS, now.squares, soft(part * 1.1))), k ? `still fit ${k + 1} curves` : 'fit one curve, with some plane at some time'];
}

/** From the crossing lines to the answer. Close by there is the hill, far out the squares and the planes. */
function placeStays(g, v, run, cam, small) {
  const {phase, u, found: {answers: [best], left}} = run, out = far(run), over = isOver(run), sure = isFound(run), meet = phase === 'meet';
  if (out && !(over && isMet(run))) squares(g, v, null, lit(run, left.length - 1), 1, out);
  if (!isMet(run)) return [left[0].squares, run.curves.length === 1 ? 'places fit the one curve' : 'places fit one curve, and none fits two'];
  if (!meet) for (const [, id] of best.pairs) path(g, v, run.sky[id], {alpha: .5, width: 1.5});
  if (out) witnesses(g, v, run, best, meet ? u : 1, out, small);
  if (meet) return [left.at(-1).squares, 'left, and all the lines cross there'];
  if (sure || !over) { climbed(g, v, run, (1 - out) * clamp(.2 + cam.r / 3200, 0, 1), over ? 1 - soft(u * 1.7) : 1); return null; }
  for (const [i, a] of [...run.rivals.entries()].reverse()) pin(g, v.X(a.x), v.Y(a.y), {hollow: true, size: i ? .8 : 1.05, alpha: out});
  return [run.rivals.length, run.rivals.length === 1 ? 'place fits, but hardly better than luck' : 'places fit about equally well'];
}

/** The hill of brightness, and the way up to where the search is now. bright, way: how strongly to draw them. */
function climbed(g, v, run, bright, way) {
  const {spot} = run, now = here(run), steps = trail(run, now).map(p => [v.X(p.x), v.Y(p.y)]);
  g.globalAlpha = bright;
  g.drawImage(run.hill, v.X(spot.x - spot.size), v.Y(spot.y + spot.size), 2 * spot.size * v.k, 2 * spot.size * v.k);
  g.globalAlpha = way;
  line(g, steps, {color: C.you, width: 2});
  for (const [x, y] of steps.slice(0, -1)) dot(g, x, y, 3, C.you, C.bg);
  g.globalAlpha = 1;
  dot(g, v.X(now.x), v.Y(now.y), 9, null, C.ink);
  dot(g, v.X(now.x), v.Y(now.y), 4, C.you);
}

/** The microphone's pin: there at first, then gone, and back at the end, with the distance to the found spot. */
function thePin(g, v, run, small) {
  const {phase, u, spot} = run, x = v.X(run.pin.x), y = v.Y(run.pin.y);
  if (phase === 'idle' || phase === 'record') pin(g, x, y, {size: 1.15});
  if (phase === 'clean' && u < .7) pin(g, x, y, {size: 1.15, hollow: true, alpha: 1 - u / .7});
  if (!isOver(run)) return;
  const down = phase === 'done' ? 1 : soft((u - .45) / .55);
  if (isFound(run) && down > .95 && far(run) < .5) {
    const sx = v.X(spot.x), sy = v.Y(spot.y), right = x >= sx, apart = Math.hypot(x - sx, y - sy) > 60;
    line(g, [[sx, sy], [x, y]], {color: C.ink, width: 2, dash: [5, 4]});
    text(g, run.miss, apart ? (x + sx) / 2 + 14 : x + (right ? 22 : -22), apart ? (y + sy) / 2 + 18 : y + 5,
      {size: small ? 16 : 20, bold: true, halo: C.sea, align: apart || right ? 'left' : 'right'});
  }
  if (down) pin(g, x, y - 160 * (1 - down) ** 2, {size: 1.25, alpha: down});
}
