// Chapter "country": the votes of one spot. They take 60 ms and more, so they are counted beside the page (vote-worker.js), where a
// finger never waits for them, or on the page where no worker can start.
import {flyby} from '../lib/flyby.js';

/** Who may vote: planes up to 8.7 km away whose note falls at most about twice as fast, or half as fast, as the line. */
const WHO = {least: 3, reach: 8700, faint: -6, steepness: .8};
const CREW = Math.max(1, Math.min(3, (navigator.hardwareConcurrency || 2) - 1));      // workers at most

/** The votes of a pin, in order of start: {votes: [{start, line, flight, value, at, near}, …], best: numbers of the votes that agree best, sum: their worth}. */
export function count(F, pin) {
  const votes = F.votes(pin, WHO), best = F.agreement(votes);
  return {votes: votes.map(({start, l, f, value, at, near}) => ({start, line: l.j, flight: f.id, value, at, near})),
    best: best ? best.votes.map(v => votes.indexOf(v)) : [], sum: best?.sum ?? 0};
}

/** Gives ask(pin): a promise of what count() says. Whoever asks for several spots at once keeps several workers busy. */
export function counter() {
  const open = new Map(), crew = [];                           // number of the question: its pin, and who waits for the answer; the workers
  let n = 0, alone = false;
  const answer = (id, a) => { open.get(id)?.done(a); open.delete(id); };
  const here = async id => {                                   // on the page: with a pause before each spot, so that it still moves
    const F = await flyby();
    await new Promise(r => setTimeout(r, 120));
    if (open.has(id)) answer(id, count(F, open.get(id).pin));
  };
  const hire = () => {
    const one = {todo: 0, heard: false, worker: new Worker(new URL('./vote-worker.js', import.meta.url), {type: 'module'})};
    one.worker.onmessage = ({data}) => { one.heard = true; one.todo--; answer(data.id, data.answer); };
    one.worker.onerror = e => { if (one.heard || alone) return; e.preventDefault(); alone = true; for (const id of open.keys()) here(id); };
    crew.push(one);
    return one;
  };
  return pin => new Promise(done => {
    const id = ++n;
    open.set(id, {pin, done});
    if (!alone) try {
      const free = crew.reduce((a, b) => b.todo < (a?.todo ?? 1e9) ? b : a, null), one = !free || free.todo && crew.length < CREW ? hire() : free;
      one.todo++;
      one.worker.postMessage({id, pin});
      return;
    } catch { alone = true; }
    here(id);
  });
}
