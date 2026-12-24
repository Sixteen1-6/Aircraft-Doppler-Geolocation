// Chapter "play": everything the page says while it searches, and about what it found.
import {h} from '../lib/ui.js';
import {BAR, QUIET} from './play-find.js';
import {LONG} from './play-view.js';

const num = n => n.toLocaleString('en-GB'), many = (n, one, more = `${one}s`) => `${num(n)} ${n === 1 ? one : more}`;
export const metres = m => m < 1000 ? `${Math.round(m)}\u00a0m` : `${(m / 1000).toFixed(m < 1e4 ? 1 : 0)}\u00a0km`;

/** The steps beside the map: name, what it is about, and the chapter that explains it. */
export const STEPS = [
  ['Record', 'What does this spot hear in 20 minutes?', 'picture', 'How sound becomes a picture'],
  ['Trace', 'Follow every line that falls.', 'trace', 'How a curve is traced'],
  ['Cross', 'Try every plane of the log at every place, with one start time for all curves.', 'cross', 'Why two planes leave one spot'],
  ['Climb', 'Go from the best square to the exact spot.', 'score', 'How the recording judges'],
  ['Doubt', 'Search again with the curves at wrong moments. How well does luck do?', 'luck', 'Could it be luck?'],
];

/** What the page says during each phase, and the step it belongs to. */
export const NOW = {
  record: [0, 'Recording 20 minutes.', 'Every plane that comes near leaves a falling line in the picture below the map.'],
  clean: [1, 'The pin is gone.', 'From now on the page has the sound and the flight log, and nothing else.'],
  trace: [1, 'Which lines fall?', 'Each falling curve is one plane passing by. The fainter lines above are multiples of the same notes.'],
  cross: [2, 'Where would they all fit?', 'A square stays lit while planes of the log could have made these curves there.'],
  meet: [2, 'Here the lines cross.', 'Each plane allows two lines of places. One spot lies on a line of every plane.'],
  climb: [3, 'Climbing to the exact spot.', 'Blue is what was heard. Pink is what these planes would sound like at the place on the map.'],
  doubt: [4, 'Could this be luck?', 'The same search 24 times more, with the curves at wrong moments. Whatever it finds now is luck.'],
};

/** What came out of step i, or nothing if the search didn't get that far. */
export function outcome({sky, start, curves, found, spot, best, lucky}, i, met) {
  if (i === 0 && curves) {
    const n = sky.filter(({track}) => track[0][0] < start + LONG && track.at(-1)[0] > start).length;
    return `${many(n, 'plane was', 'planes were')} in the air. Only the close ones leave a line.`;
  }
  if (i === 1 && curves) {
    const n = curves.length;
    return n ? `${many(n, 'falling curve')}, ${n > 1 ? 'each ' : ''}with a speed, a distance and a moment.` : 'Nothing that falls.';
  }
  if (i === 2 && found) {
    if (found.left.length === 1) return `${num(found.left[0].squares)} places fit ${curves.length === 1 ? 'the one curve' : 'one curve, and none fits two'}.`;
    const odd = curves.map((_, j) => j + 1).filter(j => !found.left.some(l => l.curve === j - 1));
    const but = odd.length === 0 ? '' : odd.length === 1 ? ` Curve ${odd[0]} fits no plane there.` : ` Curves ${odd.join(' and ')} fit no plane there.`;
    return `Places left after each curve: ${found.left.map(l => num(l.squares)).join(', ')}.${but}`;
  }
  if (i === 3 && met) return `${many(spot.way.length - 1, 'step')} up to the spot where heard and predicted lines agree best.`;
  if (i === 4 && met && best !== undefined) return `Luck got ${Math.max(...lucky).toFixed(0)} points at most in 24 searches. This place has ${best.toFixed(0)}.`;
  return null;
}

/** The answer in a few words, and what to make of it. clock turns a second of the log into a time of day. */
export function answer({verdict, error, spot, pin, start, curves, found, rivals, chance}, clock) {
  const n = curves.length, best = found?.answers[0], away = a => Math.hypot(a.x - pin.x, a.y - pin.y);
  if (verdict === 'Located' && error < 1000) {
    const late = Math.abs(spot.start - start), close = late < .1 ? 'a tenth of a second' : `${late.toFixed(1)}\u00a0s`;
    return [`Located, ${metres(error)} from the pin.`, `It also says that the recording began at ${clock(spot.start)}. That is right to ${close}.`];
  }
  if (verdict === 'Located') {
    return [`Located, but wrong: ${metres(error)} from the pin.`, 'Luck beat the test this time. It is rare, but it is why an answer is a lead and not a proof.'];
  }
  if (verdict === 'Ambiguous') {
    const rank = rivals.findIndex(a => away(a) < 1500);
    const why = best.pairs.length < 3 ? 'Its best place rests on two curves, and luck can do that too.'
      : chance > BAR.luck ? 'Its best place is hardly better than luck.' : 'Two places fit almost equally well.';
    const real = rank === 0 ? `The best one was right, ${metres(away(best))} from the pin, but it could not be sure.`
      : rank > 0 ? 'The real one is on its list, but not first.' : 'The real one is not among them, so it did well not to be sure.';
    return ['Ambiguous.', `${why} ${real}`];
  }
  return ['Not located.', n === 0 ? 'No plane came close enough to leave a clear curve. Record again, or move the pin.'
    : n === 1 ? 'Only one curve was clear enough. One plane leaves a line of places, not a spot.'
      : `No place fits the ${n} curves better than luck would. So the page gives no answer instead of a guess.`];
}

export const tallied = ({tries, found, unsure, wrong}) =>
  `Your tries: ${[`${found} of ${tries} found`, unsure && `${unsure} not sure`, wrong && `${wrong} wrong`].filter(Boolean).join(', ')}.`;

/** The table in "one click deeper": what every curve was worth in this search. */
export function pointsTable({curves, found, best, lucky}) {
  const {pairs, silent, score} = found.answers[0];
  const line = (a, b, c) => h('tr', {}, h('th', {scope: 'row'}, a), h('td', {}, b), h('td', {}, c));
  return h('table', {}, h('thead', {}, h('tr', {}, ...['Your last search', 'As good by luck', 'Points'].map(x => h('th', {scope: 'col'}, x)))), h('tbody', {},
    ...curves.map((_, j) => {
      const p = pairs.find(q => q[0] === j);
      return line(`Curve ${j + 1}`, p ? `1 in ${num(+Math.exp(p[2]).toPrecision(2))}` : 'no plane fits', p ? p[2].toFixed(1) : '0');
    }),
    line('Planes nobody heard', many(silent.length, 'plane'), silent.length ? `−${(silent.length * QUIET.cost).toFixed(1)}` : '0'),
    line('Points of this place', '', score.toFixed(1)),
    best !== undefined && line('Best of the 24 searches with wrong moments', '', Math.max(...lucky).toFixed(1))));
}
