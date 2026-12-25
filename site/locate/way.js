// The way of a recording, from the button to the answer: what is done, what is happening now, what comes next. Every
// step here is reported by the program that does it. Where nobody can know how much is left, the page doesn't pretend to.
import {h} from '../how/js/lib/ui.js';

const STEPS = [
  ['lock', 'Lock it on your device'],
  ['send', 'Send it'],
  ['line', 'Wait for its turn'],
  ['computer', 'Get a computer on GitHub'],
  ['hum', 'Read the hum of the power lines'],
  ['birds', 'Ask which birds are singing'],
  ['listen', 'Listen for planes'],
  ['flights', 'Load every flight of that day'],
  ['search', 'Try every spot in the lower 48 states'],
  ['answer', 'Write and lock the answer'],
];
const CLUES = ['hum', 'birds'];                               // steps that are there only if the visitor ticked them
// The search's own steps (flyby/run.py), each under the one that shows it. With the hum it searches up to three times:
// "search", "search 2", "search 3".
const PART_OF = {hum: 'hum', birds: 'birds', listen: 'listen', lines: 'listen', flights: 'flights', luck: 'search', search: 'search', report: 'answer'};
const partOf = name => PART_OF[name?.split(' ')[0]];
/** What comes after a step that has ended, while the search hasn't named the next one yet. */
function next(last, clues) {
  const order = Object.keys(PART_OF).filter(name => !CLUES.includes(name) || clues.includes(name)), i = order.indexOf(last?.split(' ')[0]);
  return order[i] === 'search' ? 'search' : partOf(order[i + 1]) ?? 'answer';
}
const SAYS = ['hum', 'birds', 'lines', 'flights', 'search'];  // the ones whose result says something to a visitor

const MB = n => (n / 1e6).toFixed(1);
const hour = t => new Date(t).toLocaleTimeString('en-US', {hour: 'numeric', minute: '2-digit'});
export const lasted = s => s < 60 ? `${Math.round(s)} s` : `${Math.floor(s / 60)} min ${String(Math.round(s % 60)).padStart(2, '0')} s`;

/** Where it stands. own: what this page itself is doing with it, {doing: 'lock' | 'send', sent, size, stuck}, or null.
 *  said: what the mailbox says (post.js), or null. told: the search's own words, {done: [[step, words, seconds]], now,
 *  clues: the ones that were ticked, part: [records of power grids that are there, all of them]}, or null.
 *  ticked: the clues, as far as this browser remembers them. here: this computer searches itself.
 *  Returns {title, words, now: the step, clues, part: how much of it is done if that is known, notes: {step: text},
 *  took: {step: seconds}, since: seconds in this step, or null}. */
export function stand(own, said, told, {here = false, ticked = []} = {}) {
  const at = {clues: told?.clues ?? ticked, notes: {}, took: {}, part: null, since: null}, step = name => { at.now = name; };
  if (own) {
    step(own.doing);
    if (own.doing === 'lock') { at.part = own.part ?? null; at.notes.lock = own.part === undefined ? '' : 'It cuts out the pieces for the birds first.'; }
    at.title = own.doing === 'lock' ? 'Locking your recording' : 'Sending your recording';
    at.words = own.stuck ? 'There is no connection at the moment. It goes on by itself as soon as there is one.' : 'Please keep this page open until it has been sent.';
    if (own.doing === 'send') { at.part = own.sent / own.size; at.notes.send = `${MB(own.sent)} of ${MB(own.size)} MB`; }
    return at;
  }
  const close = 'You can close this page and come back with your private link.';
  if (said.state === 'waiting') {
    step('line');
    at.title = 'It is in line';
    at.words = close;
    const ahead = said.ahead ? `${said.ahead} ahead of yours. ` : '';
    at.notes.line = said.opens ? `${ahead}Today\u2019s searches are used up. Yours starts by itself ${new Date(said.opens).toLocaleDateString('en-US', {weekday: 'long'})} at ${hour(said.opens)}, your time.`
      : said.trouble ? 'GitHub can\u2019t be reached at the moment. It is tried again every few minutes.' : ahead || 'It starts at once.';
  } else if (said.state === 'done') {
    step('answer');
    at.title = 'Your answer is ready';
    at.words = 'It opens here in a moment.';
  } else if (said.state === 'starting' || !told) {
    step(here ? at.clues[0] ?? 'listen' : 'computer');
    at.title = 'Your search is starting';
    at.words = close;
    at.notes.computer = said.state === 'starting' ? 'A fresh computer starts for your recording.' : 'It has your recording and gets the program ready.';
  } else {
    for (const [name, words, seconds] of told.done) {
      const s = partOf(name);
      if (!s) continue;
      at.took[s] = (at.took[s] ?? 0) + seconds;
      if (SAYS.includes(name.split(' ')[0])) at.notes[s] = `${words.split(';')[0].replace(/\.$/, '')}.`;
    }
    step(partOf(told.now) ?? next(told.done.at(-1)?.[0], at.clues));
    if (/^search \d/.test(told.now)) at.notes.search = 'It searches again with other clues, to compare.';
    if (told.part) {                                           // the comparing that follows counts as one more part
      const [n, all] = told.part;
      at.part = n / (all + 1);
      at.notes.hum = n < all ? `The pitch of each power grid on that day is put together from public sensors: ${n} of ${all} are done.` : 'Your recording is compared with all of that day.';
    }
    at.title = 'Searching';
    at.words = `The answer opens here by itself. ${close}`;
  }
  at.since = said.seconds;
  return at;
}

/** Shows it in host. Returns {show(stand), forget()}. */
export function way(host, here = false) {
  const every = STEPS.filter(([name]) => !here || name !== 'computer').map(([name, words]) => {
    const note = h('small'), time = h('span', {class: 'took'});
    return {name, note, time, li: h('li', {}, h('b', {}, words), time, note), bit: h('i', {})};
  });
  const plane = h('span', {class: 'plane', 'aria-hidden': 'true'});
  const bar = h('div', {class: 'bar', role: 'progressbar', 'aria-label': 'Steps done', 'aria-valuemin': 0});
  const count = h('p', {class: 'small count'}), list = h('ol');
  host.replaceChildren(bar, count, list);
  let since = null, rows = [];
  setInterval(() => { if (since) since.span.textContent = lasted((performance.now() - since.from) / 1000); }, 1000);
  return {
    show(at) {
      const shown = every.filter(r => !CLUES.includes(r.name) || at.clues.includes(r.name));
      if (shown.length !== rows.length || shown.some((r, i) => r !== rows[i])) {
        rows = shown;
        bar.replaceChildren(...rows.map(r => r.bit), plane);
        bar.setAttribute('aria-valuemax', rows.length);
        list.replaceChildren(...rows.map(r => r.li));
      }
      const now = rows.findIndex(r => r.name === at.now);
      rows.forEach((r, i) => {
        r.li.className = r.bit.className = i < now ? 'done' : i === now ? 'now' : '';
        if (i === now) r.li.setAttribute('aria-current', 'step'); else r.li.removeAttribute('aria-current');
        const note = at.notes[r.name] ?? '';
        if (r.note.textContent !== note) r.note.textContent = note;
        r.time.textContent = i < now && at.took[r.name] !== undefined ? lasted(at.took[r.name]) : '';
        r.bit.classList.toggle('known', i === now && at.part !== null);
        r.bit.style.setProperty('--part', i === now && at.part !== null ? at.part : 0);
      });
      plane.style.left = `${(now + (at.part ?? .5)) / rows.length * 100}%`;
      bar.setAttribute('aria-valuenow', now);
      count.textContent = `Step ${now + 1} of ${rows.length}`;
      const from = at.since === null ? null : performance.now() - at.since * 1000;
      // news within a step, such as one more power grid, doesn't start its time again
      since = from === null ? null : {span: rows[now].time, from: since?.span === rows[now].time ? Math.min(since.from, from) : from};
      if (since) since.span.textContent = lasted((performance.now() - since.from) / 1000);
    },
    /** Another recording may come next. */
    forget() { since = null; },
  };
}
