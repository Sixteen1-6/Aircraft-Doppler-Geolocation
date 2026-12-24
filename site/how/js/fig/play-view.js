// Chapter "play": what is where on the stage in every phase: the map, the camera, the way up the hill, the predicted lines.
// run is the state play.js keeps: phase and u (how far the phase is, 0 to 1), the pin, the sky, and what the search has sent.
import {clamp, mix, ease, compare, SOUND} from '../lib/physics.js';
import {view} from '../lib/maps.js';
import {WORLD} from './play-world.js';

const [W, S, E, N] = WORLD.box;
export const LONG = WORLD.minutes * 60;
export const soft = u => ease(clamp(u, 0, 1));
export const isOver = run => run.phase === 'reveal' || run.phase === 'done';
export const isFound = run => run.verdict === 'Located';
/** Did at least two curves find their planes at one place? Without that there is nothing to climb. */
export const isMet = run => run.found?.answers[0]?.pairs.length > 1 && Boolean(run.spot);

/** Where map and picture go in w x h pixels. */
export function layout(w, h) {
  const small = w < 560, mh = Math.round(Math.min(w * (N - S) / (E - W), h - (small ? 150 : 176))), left = small ? 34 : 44;
  return {small, map: {w, h: mh}, strip: {x: left, y: mh + 32, w: w - left - 12, h: h - mh - 32 - 28}};
}
/** The view of the whole sky. On a low, wide map it is limited by the height, and leaves something free at both sides. */
const full = ({w, h}) => ({x: (W + E) / 2, y: (S + N) / 2, r: Math.max((E - W) / 2, (N - S) / 2 * w / h)});
/** cam: the middle of the view and half its width, in metres. */
export const frame = (cam, {w, h}) => view([cam.x - cam.r, cam.y - cam.r * h / w, cam.x + cam.r, cam.y + cam.r * h / w], w, h, {cover: false});

/** Seconds for each curve while places go out, all of them together, and which curve it is after t seconds. */
const beat = k => [.4, .9, .7, .4][k] ?? .25;
export const crossing = K => Math.max(1.4, Array.from({length: K}, (_, k) => beat(k)).reduce((a, b) => a + b, .15));
export function turn(u, K) {
  let t = u * crossing(K), k = 0;
  while (k < K - 1 && t > beat(k)) t -= beat(k++);
  return [k, clamp(t / beat(k), 0, 1)];
}

/** How far out the camera is: 1 shows the whole map, 0 the found spot. */
export function far(run) {
  const {phase, u} = run;
  if (!isMet(run) || !(isOver(run) || phase === 'climb' || phase === 'doubt')) return 1;
  if (phase === 'climb') return 1 - soft(u * 2);
  if (phase === 'doubt') return 0;
  return isFound(run) ? soft(run.out) : phase === 'done' ? 1 : soft(u * 1.7);
}

/** Zooms evenly from one view to another, and keeps the goal steady while doing so. */
function toward(a, b, u) {
  const r = a.r * (b.r / a.r) ** u, k = a.r === b.r ? 1 - u : (r - b.r) / (a.r - b.r);
  return {x: mix(b.x, a.x, k), y: mix(b.y, a.y, k), r};
}
export function camera(run, map) {
  const {phase, u, spot, pin, error} = run, out = far(run), whole = full(map);
  if (out === 1) return whole;
  let near = {x: spot.x, y: spot.y, r: 2600};
  if (isOver(run) && isFound(run)) {                         // on to the real pin, as close as the error asks for
    const end = error > 3500 ? whole : {x: (spot.x + pin.x) / 2, y: (spot.y + pin.y) / 2, r: Math.max(error * 9, 650)};
    near = toward(near, end, phase === 'done' ? 1 : soft(u * 1.7));
  }
  return toward(near, whole, out);
}

/** The way from the best square up to the found spot, and where the climb is now. */
const way = run => run.path ||= [{x: run.square[0], y: run.square[1], start: run.found.answers[0].start}, ...run.spot.way, run.spot];
export function here(run) {
  if (run.phase !== 'climb') return run.spot;
  const p = way(run), a = soft((run.u - .4) / .55) * (p.length - 1), i = Math.min(p.length - 2, Math.floor(a));
  const [x, y, start] = ['x', 'y', 'start'].map(k => mix(p[i][k], p[i + 1][k], a - i));
  return {x, y, start, at: i};
}
export const trail = (run, now) => run.phase === 'climb' ? [...way(run).slice(0, now.at + 1), now] : way(run);

/** The curves the matched planes would draw for a microphone where the search is now: [[t, f], …] for each traced curve,
 *  or null for one without a plane. Null altogether before the climb. */
export function predicted(run) {
  if (!isMet(run) || !(isOver(run) || run.phase === 'climb' || run.phase === 'doubt')) return null;
  return run.phase === 'climb' ? predict(run, here(run)) : run.still ||= predict(run, run.spot);
}
function predict(run, {x, y, start}) {
  const out = run.curves.map(() => null);
  for (const [j, id] of run.found.answers[0].pairs) {
    const c = run.curves[j], t = start + c.heard, half = reach(c), track = run.sky[id].track.filter(p => p[0] > t - 150 && p[0] < t + 110);
    if (track.length < 10) continue;
    const {t: when, g, f0} = compare(track, c.points.filter((_, i) => i % 6 === 0).map(([s, f]) => [s + start, f]), [x, y, WORLD.ear], SOUND);
    out[j] = Array.from(when, (s, i) => [s - start, f0 * g[i]]).filter(([s]) => Math.abs(s - c.heard) < half);
  }
  return out;
}
/** Seconds before and after its middle for which a curve is drawn. */
export const reach = c => clamp(1.8 * c.d / c.v, 18, 70);

/** The first of the places that keeps clear of everything taken, or else the roomiest. Other words need twice the room. */
export function roomy(places, taken, clear) {
  let best = places[0], room = -1;
  for (const p of places) {
    const r = Math.min(clear, ...taken.map(([x, y, need = 1]) => Math.hypot(p[0] - x, p[1] - y) / need));
    if (r > room) { room = r; best = p; }
  }
  taken.push([...best, 2]);
  return best;
}
