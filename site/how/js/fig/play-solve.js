// Chapter "play": the whole chain from sound to answer, one step after the other. What goes in is the sound, the flight log
// and the hours in which the recording may have begun. The pin is not among it.
import {look, trace} from './play-trace.js';
import {search, retell, climb, luck, judge, GRID, place} from './play-find.js';
import {WORLD} from './play-world.js';

/** Yields undefined now and then, to let others work, and {step, …} when a step is done. */
export function* solve(sound, sky, range) {
  const pic = yield* look(sound), {usual, nt, nf, f0, df} = pic.raw;
  const raw = grey(pic.raw, usual - 4, usual + 26), clean = grey(pic.clean, 2, 17);
  yield {step: 'picture', picture: {raw, clean, w: Math.ceil(nt / 2), h: Math.ceil(nf / 2), f: [f0 - df / 2, f0 + (nf - .5) * df]}};
  const curves = yield* trace(pic);
  yield {step: 'curves', curves};
  if (!curves.length) { yield {step: 'judged', verdict: 'Not located', lucky: [], answers: []}; return; }
  const found = yield* search(curves, sky, range), {answers} = found, best = answers[0];
  yield {step: 'found', answers, left: yield* retell(curves, found)};
  const spot = best?.pairs.length ? yield* climb(pic.flat, best, curves, sky) : null;
  yield {step: 'climbed', spot, square: best && place(Math.floor((best.y - WORLD.box[1]) / GRID.step) * GRID.nx + Math.floor((best.x - WORLD.box[0]) / GRID.step))};
  const lucky = curves.length > 1 ? yield* luck(curves, found) : [];
  yield {step: 'judged', lucky, answers, ...judge(answers, lucky)};
}

/** A picture as grey levels at half size, high pitch on top. */
function grey(S, lo, hi) {
  const w = Math.ceil(S.nt / 2), h = Math.ceil(S.nf / 2), out = new Uint8Array(w * h);
  for (let i = 0; i < S.nt; i++) for (let j = 0; j < S.nf; j++) {
    const at = (h - 1 - (j >> 1)) * w + (i >> 1), u = Math.min(1, Math.max(0, (S.v[i * S.nf + j] - lo) / (hi - lo)));
    out[at] = Math.max(out[at], 255 * u ** .9);
  }
  return out;
}
