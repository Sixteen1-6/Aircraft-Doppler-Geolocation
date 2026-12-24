// Chapter "play": hide a microphone, and watch the page find it from the sound and the flight log. This file keeps the
// state, the clock and the controls. The search is play-solve.js, started by play-job.js.
import {stage, calm, colour} from '../lib/stage.js';
import {row, choice, button, h, pausing} from '../lib/ui.js';
import {clamp, random} from '../lib/physics.js';
import {listen, play, stop} from '../lib/sound.js';
import {json} from '../lib/data.js';
import {stamp} from '../stamps.js';
import {makeSky, WORLD} from './play-world.js';
import {begin, cancel} from './play-job.js';
import {LONG, layout, crossing, isMet, isFound, isOver} from './play-view.js';
import {drawMap, hillPicture} from './play-map.js';
import {drawStrip, drawLuck} from './play-strip.js';
import {STEPS, NOW, metres, outcome, answer, tallied, pointsTable} from './play-words.js';

const RUSH = 24;                                             // the recording is played this many times faster

export default async function mount(root) {
  const {land} = await json('planes.json'), chance = random(20);
  const world = {seed: 3, perHour: 75, hours: 6}, tally = {tries: 0, found: 0, unsure: 0, wrong: 0};
  let run = {land, sky: [], pin: {x: 9000, y: 3500}, idle: 0};                                // everything about the current search
  let hiss = 1, skip = false, tune = null, again = null;     // again: the step that is being shown once more
  let hidden = false;                                        // whether the reader has put the microphone somewhere

  // ---- what there is to see and to press
  const say = h('p', {class: 'say', 'aria-live': 'polite'}), fine = h('p', {class: 'fine'}), score = h('p', {class: 'tally'});
  const talk = h('div', {class: 'talk'}, say, fine), box = h('div', {class: 'sky'}), chart = h('div', {class: 'chart'});
  const main = button('Record', press, {main: true});
  const hear = listen('Hear it', () => {
    const from = performance.now();
    run.playing = () => (performance.now() - from) / 1000 * RUSH / LONG;
    play(tune, WORLD.rate * RUSH, {volume: .4, done: () => { run.playing = null; s.redraw(); }});
  });
  const whole = button('Whole map', () => {
    run.wide = !run.wide;
    whole.textContent = run.wide ? 'Back to the pin' : 'Whole map';
    if (calm.matches) run.out = +run.wide;
    s.redraw();
  });
  const steps = STEPS.map(([name, about, to, link], i) => {
    const said = h('span', {}, about), more = h('button', {type: 'button', 'aria-label': `Show ${name} again`, onclick: () => replay(i)}, 'Again');
    return {about, said, more, li: h('li', {}, h('b', {}, name), more, h('p', {}, said, ' ', h('a', {href: `#${to}`}, link)), i === 4 && chart)};
  });
  root.append(
    h('div', {class: 'left'}, box, h('div', {class: 'harder'}, h('p', {}, 'Make it harder'), row(
      choice({label: 'Hiss', value: '1', options: [['1', 'normal'], ['2.2', 'loud']], change: v => { hiss = +v; reset(); }}),
      choice({label: 'Planes in the sky', value: '75', options: [['75', 'many'], ['35', 'few']], change: v => { world.perHour = +v; sky(); }}),
      choice({label: 'Recorded some time within', value: '6', options: [['1', 'an hour'], ['6', '6 hours'], ['24', 'a day']], change: v => { world.hours = +v; sky(); }}))),
    h('figcaption', {}, 'The coast is the one around Long Island Sound. The planes and the sound are invented.')),
    h('div', {class: 'right'}, talk, h('div', {class: 'go'}, main, button('Another sky', () => { world.seed++; sky(); }), hear, whole, score),
      h('ol', {class: 'road'}, ...steps.map(k => k.li))));

  const s = stage(box, {ratio: 1.14, narrow: .86, auto: true, draw});
  const luck = stage(chart, {ratio: 2.7, narrow: 2.7, label: 'How well the best places fit by luck, and how well this one does, on one scale.', draw(g, w, high) {
    if (run.best !== undefined) drawLuck(g, {x: 0, y: 6, w, h: high - 12}, run, 1);
  }});
  const grip = s.handle({
    label: 'Microphone', hint: true, size: 56,
    at: () => run.view ? [run.view.X(run.pin.x), run.view.Y(run.pin.y) - 18] : [0, 0],
    value: () => `${metres(Math.abs(run.pin.x))} ${run.pin.x < 0 ? 'west' : 'east'}, ${metres(Math.abs(run.pin.y))} ${run.pin.y < 0 ? 'south' : 'north'} of the middle`,
    move: (x, y) => put(x, y + 18),
  });
  whole.after(pausing(s));
  s.tap((x, y) => { if (run.phase === 'idle' && y < layout(s.w, s.h).map.h) put(x, y); });
  function put(x, y) {
    const {map} = layout(s.w, s.h), [w, , e] = WORLD.box, {X, E, N} = run.view;                // all of the pin on the map, and the map ends where the sky does
    hidden = true;
    run.pin = {x: E(clamp(x, Math.max(0, X(w)) + 14, Math.min(map.w, X(e)) - 14)), y: N(clamp(y, 40, map.h - 14))};
  }
  function draw(g, w, high, t, dt) {
    const l = layout(w, high);
    tick(dt);
    drawMap(g, run, l.map, l.small);
    drawStrip(g, run, l.strip, w, high, l.small);
    grip.el.hidden = run.phase !== 'idle';
  }

  // ---- the clock: each phase lasts so long, and goes on only when the work for the next one is done
  const LAST = {record: 2.3, clean: .9, trace: 1.2, meet: 1.5, climb: 1.9, doubt: 1.8, reveal: 1.2};
  const last = () => LAST[run.phase] ?? crossing(run.found.left.length);
  const PARTS = [['record'], ['clean', 'trace'], ['cross', 'meet'], ['climb'], ['doubt']];     // of each step in the list
  const NEXT = {                                             // [what has to be there, what comes then]
    record: () => [run.picture && run.front > .999, 'clean'], clean: () => [run.curves, 'trace'],
    trace: () => [run.found || run.verdict, run.curves.length ? 'cross' : 'reveal'],
    cross: () => [run.spot !== undefined && (isMet(run) || run.verdict), isMet(run) ? 'meet' : 'reveal'],
    meet: () => [true, 'climb'], climb: () => [run.verdict, 'doubt'], doubt: () => [true, 'reveal'], reveal: () => [true, 'done'],
  };
  function tick(dt) {
    if (run.phase === 'idle') { run.idle = (run.idle + dt * 45) % (world.hours * 3600); return; }
    if (run.phase === 'done') { run.out = clamp(run.out + (run.wide ? dt : -dt) * 1.4, 0, 1); return; }
    run.t += dt * (again !== null ? 1 : tally.tries ? 1.7 : 1.3);                              // faster once the reader knows the steps
    run.u = clamp(run.t / last(), 0, 1);
    if (run.phase === 'record') run.front = Math.min(run.u, run.front + (run.raw ? dt * 1.4 : 0));
    const [there, then] = NEXT[run.phase]();
    if (run.u >= 1 && there && !skip && (again === null || PARTS[again].includes(then))) enter(then);
  }
  function enter(phase) {
    if (phase === 'done' || phase === 'idle') again = null;
    Object.assign(run, {phase, t: 0, u: phase === 'done' ? 1 : 0, front: 0, still: null});
    if (phase === 'done') count();
    tell();
    s.redraw();
  }
  /** Shows one step of the finished search once more, and stops at its end. */
  function replay(i) {
    again = i; skip = false;
    if (!calm.matches) s.play();
    enter(PARTS[i][0]);
    if (calm.matches) { enter(PARTS[i].at(i === 1 || isMet(run) ? -1 : 0)); run.t = last(); run.front = 1; }
    talk.scrollIntoView({block: 'nearest', behavior: calm.matches ? 'auto' : 'smooth'});
  }

  // ---- one search
  function press() {
    if (!calm.matches) s.play();
    if (run.phase === 'idle') go();
    else if (run.phase === 'done') reset();
    else if (again !== null) enter('done');
    else hurry();
  }
  function go() {
    const latest = world.hours * 3600 - LONG;
    run.start = chance.between(300, latest - 300);
    enter('record');
    if (calm.matches) hurry();
    begin({world: {...world}, pin: [run.pin.x, run.pin.y], start: run.start, hiss, seed: Math.floor(chance() * 1e6), range: [0, latest]}, take);
  }
  function hurry() {
    skip = true;
    if (run.verdict) { enter('done'); return; }
    main.disabled = true;
    say.textContent = 'Working…';
    fine.textContent = '';
  }
  /** Takes what the search sends, step by step. */
  function take({step, ...m}) {
    if (step === 'picture') Object.assign(run, m, {raw: tint(m.picture.raw, m.picture), clean: tint(m.picture.clean, m.picture)});
    if (step === 'curves') run.curves = m.curves;
    if (step === 'found') Object.assign(run, {found: m, fields: []});
    if (step === 'climbed') Object.assign(run, m, {hill: m.spot && hillPicture(m.spot)});
    if (step === 'judged') {
      Object.assign(run, m, {error: run.spot ? Math.hypot(run.spot.x - run.pin.x, run.spot.y - run.pin.y) : null});
      run.miss = run.spot && metres(run.error);
      run.rivals = m.answers.filter(a => a.pairs.length > 1 && a.score > m.best - 6).slice(0, 6);
      if (skip) enter('done');
    }
    if (step === 'sound') { tune = m.sound; hear.disabled = false; }
    s.redraw(); luck.redraw();
  }
  const tint = (levels, {w, h: high}) => colour(levels, w, high);
  function reset() {
    cancel();
    if (run.playing) stop();
    skip = false; tune = null; hear.disabled = true;
    run = {land, sky: run.sky, pin: run.pin, idle: run.idle, out: 0};
    enter('idle');
    luck.redraw();
  }
  function sky() { run.sky = makeSky(world); run.idle = 4000 % (world.hours * 3600); reset(); }
  function count() {
    if (run.counted) return;
    run.counted = true;
    tally.tries++;
    tally[!isFound(run) ? 'unsure' : run.error < 1000 ? 'found' : 'wrong']++;
    score.textContent = tallied(tally);
    if (hidden) stamp(isFound(run) && run.error < 1000 ? 'found' : 'away', 900);
    if (run.found?.answers[0]?.pairs.length) root.closest('.chap')?.querySelector('.sheet')?.replaceChildren(pointsTable(run));
  }

  // ---- words
  /** Seconds of the log as a time of the invented day. A log of a few hours begins at nine. */
  const clock = t => {
    const at = t + (world.hours === 24 ? 0 : 9 * 3600);
    return [at / 3600, at / 60 % 60, at % 60].map(x => String(Math.floor(x)).padStart(2, '0')).join(':');
  };
  function words() {
    const {phase, sky: {length: n}} = run;
    if (phase === 'done') return answer(run, clock);
    if (phase === 'reveal') return [`${run.verdict}.`, 'And this is where the microphone really was.'];
    if (phase !== 'idle') return NOW[phase].slice(1);
    const time = world.hours === 1 ? 'an hour' : `${world.hours} hours`;
    return ['Put the microphone anywhere, then press Record.', `${n.toLocaleString('en-GB')} planes cross this sky in ${time}. Drag the pin, or tap the map.`];
  }
  function tell() {
    const {phase} = run, over = isOver(run), at = over ? 5 : NOW[phase]?.[0] ?? -1, resting = phase === 'done' || again !== null;
    main.textContent = phase === 'idle' ? 'Record' : phase === 'done' ? 'Hide it again' : again !== null ? 'To the answer' : 'Skip to the end';
    main.disabled = false;
    whole.disabled = phase !== 'done' || !isFound(run);
    whole.textContent = 'Whole map';
    chart.hidden = !(over || again !== null) || run.best === undefined;
    steps.forEach(({about, said, more, li}, i) => {          // a step that is done says what came out, and can be seen again
      const result = (at > i || again !== null) && outcome(run, i, isMet(run));
      said.textContent = result || about;
      more.hidden = !result || !resting;
      li.classList.toggle('now', i === at);
      li.classList.toggle('past', Boolean(result));
    });
    [say.textContent, fine.textContent] = words();
    s.say(phase === 'idle' ? 'A map with planes and a microphone you can move, and below it an empty picture for the sound.' : `${say.textContent} ${fine.textContent}`);
  }
  sky();
}
