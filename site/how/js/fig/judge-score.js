// The score the pictures judge.js and climb.js share: how bright the recording is along the lines two planes would draw
// for a microphone at a place. The same idea as the program's step 4, with only the main note of each plane.
import {hear, at} from '../lib/physics.js';
import {picture} from '../lib/data.js';

const SIDE = 60, FREE = .03, LATE = 3, MIC = 5;               // seconds read on each side; how far the note may move; clock error, s
// How finely to look: seconds between two readings, notes and clock errors tried. fine: when it counts, quick: while a
// finger moves, rough: for a whole map.
const DETAIL = {fine: [.5, 69, 13], quick: [1, 31, 7], rough: [2, 17, 7]};

/** Loads the two pictures and returns score(x, y, detail): {total, late, each: [{s, f0, curve, late}, …]} for a microphone
 *  x metres east and y north of the real one. The planes' own notes may move by 3 %, and one clock error of up to 3 s is
 *  shared by both. score.best: what each plane gets at the real microphone. */
export async function judge(planes) {
  const pictures = await Promise.all([picture('crop1.webp'), picture('crop2.webp')]);
  const column = (ax, t) => Math.floor((t - ax.t[0]) / (ax.t[1] - ax.t[0]) * ax.w);

  function score(x, y, detail = 'fine') {
    const [step, notes, clocks] = DETAIL[detail], n = 2 * SIDE / step + 1;
    const curves = planes.map(p => hear(p.track, [x, y, MIC])), g = new Float64Array(n), col = new Int32Array(n);
    let best = {total: -1};
    for (let c = 0; c < clocks; c++) {
      const late = LATE * (2 * c / (clocks - 1) - 1);
      const each = planes.map((p, k) => {
        const ax = pictures[k], rows = ax.h / (ax.f[1] - ax.f[0]);
        for (let i = 0; i < n; i++) { const t = p.closest - SIDE + i * step; g[i] = at(curves[k], t - late); col[i] = column(ax, t); }
        let top = -1, note = p.f0;
        for (let j = 0; j < notes; j++) {
          const f = p.f0 * (1 + FREE * (2 * j / (notes - 1) - 1));
          let sum = 0;
          for (let i = 0; i < n; i++) { const r = Math.floor((ax.f[1] - f * g[i]) * rows); if (r >= 0 && r < ax.h) sum += ax.px[r * ax.w + col[i]]; }
          if (sum > top) { top = sum; note = f; }
        }
        return {s: top / n / ax.per_db, f0: note, curve: curves[k], late};
      });
      const total = each[0].s + each[1].s;
      if (total > best.total) best = {total, late, each};
    }
    return best;
  }
  score.pictures = pictures;
  score.best = score(0, 0).each.map(e => e.s);
  return score;
}

/** Climbs the hill from a place, one round at a time: look at the eight places around, go to the best one; when none is
 *  better, halve the step. w = climb(score, x, y); w.next() makes one round until w.done. w.around: the places
 *  tried in the last round, [[x, y, score], …]. */
export function climb(score, x, y, {from = 400, to = 25, detail = 'fine'} = {}) {
  const w = {x, y, step: from, total: score(x, y, detail).total, tried: 1, path: [[x, y]], around: [], done: false};
  w.next = () => {
    if (w.done) return;
    let best = null;
    w.around = [];
    for (const a of [-1, 0, 1]) for (const b of [-1, 0, 1]) {
      if (!a && !b) continue;
      const p = [w.x + a * w.step, w.y + b * w.step], total = score(...p, detail).total;
      w.around.push([...p, total]);
      w.tried++;
      if (total > (best?.total ?? w.total) + 1e-9) best = {p, total};
    }
    if (best) { [w.x, w.y] = best.p; w.total = best.total; w.path.push(best.p); } else if (w.step <= to) w.done = true; else w.step /= 2;
  };
  return w;
}
