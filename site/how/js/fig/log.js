// "Your flight log": the open book with ten places for stamps. What is still free says what to do, and leads there.
import {watch, calm} from '../lib/stage.js';
import {h, button, row} from '../lib/ui.js';
import {STAMPS, ALL, log, press} from '../stamps.js';
import {ink, place} from './log-ink.js';

const LEAVES = [['note', 'four', 'trace', 'places', 'lock'], ['judge', 'luck', 'hum', 'found', 'away']];      // the third of a page is a wide one
const TURN = {note: -7, four: 4, trace: -3, places: 3, lock: -5, judge: 5, luck: -8, hum: 2, found: 6, away: -4};       // nobody stamps quite straight
const REMARKS = ['Nothing yet. Any sound button will do for a start.', 'One in, nine to go.', 'Two in, eight to go.', 'Three in, seven to go.', 'Four in, six to go.',
  'Halfway there.', 'Four to go.', 'Three to go.', 'Two to go.', 'One to go.', 'If anyone asks where you were on 8\u00a0September 2026, you have the stamps to prove it.'];

export default function mount(root) {
  const field = (name, value) => h('div', {}, h('dt', {}, name), h('dd', {}, value));
  const sum = h('span'), remarks = h('span'), cells = {};
  const cell = name => cells[name] = h('li', {style: `--turn: ${TURN[name]}deg`, 'data-stamp': name});
  const leaf = (names, head, foot) => h('div', {class: 'leaf'}, h('dl', {}, ...head), h('ul', {role: 'list'}, ...names.map(cell)), h('dl', {}, ...foot));
  const book = h('div', {class: 'book'},
    leaf(LEAVES[0], [field('Pilot', 'You'), field('Aircraft', 'None needed')], [field('Stamps', sum)]),
    leaf(LEAVES[1], [field('Place', 'Oyster Bay'), field('Date', '8 Sep 2026')], [field('Remarks', remarks)]));

  const hour = document.querySelector('.hour-head h3');            // the hour is the second picture of its chapter: its hint leads to the words above it
  if (hour) hour.id ||= 'hour';

  let old = null;
  const again = button('Start a new log', () => {
    const back = old;
    old = back ? null : log.list;
    log.fresh.clear();
    log.set(back ? [...new Set([...back, ...log.list])] : []);
  });
  const kept = log.keeps() ? 'This browser remembers your log. Nobody else gets to see it.'
    : 'Here the browser doesn’t let the page remember anything, so the log ends when you leave.';

  const free = root.closest('.chap')?.querySelector('.free'), drawn = {};
  let turn = Promise.resolve();
  function show() {
    const n = log.list.length;
    for (const [name, li] of Object.entries(cells)) {
      const has = log.list.includes(name), [title, hint, where] = STAMPS[name];
      if (drawn[name] === has) continue;
      drawn[name] = has;
      const soon = has && log.fresh.has(name) && !calm.matches;
      li.classList.toggle('has', has);
      li.replaceChildren(h('a', {href: `#${where}`, 'aria-label': has ? `${title}: you have this stamp. Go to its chapter.` : null},
        place(name), has ? h('div', {class: `print${soon ? ' soon' : ''}`}, ink(name)) : h('span', {}, hint)));
      if (soon) land(li, name);
    }
    sum.textContent = `${n} of ${ALL}`;
    remarks.textContent = REMARKS[n];
    if (free) free.hidden = n === ALL;
    again.hidden = !n && !old;
    again.textContent = old ? 'Take the old log back' : 'Start a new log';
  }
  /** A stamp that is new in this visit comes down when its place in the book is first seen; several come down one by one. */
  function land(li, name) {
    const eye = watch(li, -60, near => {
      if (!near) return;
      eye.disconnect();
      if (!log.fresh.delete(name)) return;
      const print = li.querySelector('.print');
      turn = turn.then(() => { print.classList.remove('soon'); return press(print, name, 60); });
    });
  }
  log.tell.add(show);
  show();
  root.replaceChildren(h('div', {class: 'cover'}, book), row(again, h('p', {class: 'small'}, kept)));
}
