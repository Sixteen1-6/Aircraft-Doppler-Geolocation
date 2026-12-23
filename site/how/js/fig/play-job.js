// Chapter "play": runs one search, beside the page (play-worker.js) or, where no worker can start, in small pieces on it.
import {makeSky, record, soft} from './play-world.js';
import {solve} from './play-solve.js';

let worker = null, latest = 0;

export function cancel() { latest++; worker?.terminate(); worker = null; }

/** Starts a job and hands every step to take() when it is done, until the next begin() or cancel(). */
export function begin(task, take) {
  cancel();
  const id = latest;
  let heard = false;
  try {
    worker = new Worker(new URL('./play-worker.js', import.meta.url), {type: 'module'});
    worker.onmessage = e => { heard = true; if (id === latest) take(e.data); };
    worker.onerror = e => { if (!heard && id === latest) { e.preventDefault(); onPage(task, take, id); } };
    worker.postMessage(task);
  } catch { onPage(task, take, id); }
}

async function onPage({world, pin, start, hiss, seed, range}, take, id) {
  const sky = makeSky(world);
  const work = async (steps, each) => {
    for (;;) {
      const t0 = performance.now();
      while (performance.now() - t0 < 10) { const {done, value} = steps.next(); if (done) return value; if (value) each(value); }
      await new Promise(r => setTimeout(r));
      if (id !== latest) return null;
    }
  };
  const sound = await work(record(sky, pin, start, {hiss, seed}));
  if (sound) await work(solve(sound, sky, range), take);
  if (sound && id === latest) take({step: 'sound', sound: soft(sound)});
}
