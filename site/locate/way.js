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
// "search", "search 2", "search 3". The hum and the birds can be heard beside the steps from "listen" to "luck".
const PART_OF = {hum: 'hum', birds: 'birds', listen: 'listen', lines: 'listen', flights: 'flights', luck: 'flights', search: 'search', report: 'answer'};
const partOf = name => PART_OF[name.split(' ')[0]];
/** What comes when a step has ended and the search hasn't named the next one yet. */
function next(took, clues) {
  if ('answer' in took) return 'answer';
  return Object.values(PART_OF).find(s => !(s in took) && s !== 'answer' && (!CLUES.includes(s) || clues.includes(s))) ?? 'search';
}
const SAYS = ['hum', 'birds', 'lines', 'flights', 'search'];  // the ones whose result says something to a visitor

const MB = n => (n / 1e6).toFixed(1);
const hour = t => new Date(t).toLocaleTimeString('en-US', {hour: 'numeric', minute: '2-digit'});
export const lasted = s => s < 60 ? `${Math.round(s)} s` : `${Math.floor(s / 60)} min ${String(Math.round(s % 60)).padStart(2, '0')} s`;

/** Where it stands. own: what this page itself is doing with it, {doing: 'lock' | 'send', sent, size, stuck}, or null.
 *  said: what the mailbox says (post.js), or null. told: the search's own words, {done: [[step, words, seconds]],
 *  open: [[step, seconds in it]], clues: the ones that were ticked, part: [records of power grids that are there, all of
 *  them]}, or null.
 *  ticked: the clues, as far as this browser remembers them. here: this computer searches itself.
 *  Returns {title, words, now: [the steps that go on], clues, part: {step: how much of it is done}, notes: {step: text},
 *  took: {step: seconds}, since: {step: seconds in it}}: part and since only for those of which they are known. */
export function stand(own, said, told, {here = false, ticked = []} = {}) {
  const at = {clues: told?.clues ?? ticked, notes: {}, took: {}, part: {}, since: {}}, step = name => { at.now = [name]; };
  if (own) {
    step(own.doing);
    if (own.doing === 'lock') if (own.part !== undefined) { at.part.lock = own.part; at.notes.lock = 'It cuts out the pieces for the birds first.'; }
    at.title = own.doing === 'lock' ? 'Locking your recording' : 'Sending your recording';
    at.words = own.stuck ? 'There is no connection at the moment. It goes on by itself as soon as there is one.' : 'Please keep this page open until it has been sent.';
    if (own.doing === 'send') { at.part.send = own.sent / own.size; at.notes.send = `${MB(own.sent)} of ${MB(own.size)} MB`; }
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
    const open = (told.open ?? []).filter(([name]) => partOf(name));
    at.now = open.map(([name]) => partOf(name));
    for (const [name, seconds] of open) {
      at.since[partOf(name)] = (at.took[partOf(name)] ?? 0) + seconds;
      if (name === 'luck') at.notes.flights += ' Random planes of that day show what luck can do.';
      if (/^search \d/.test(name)) at.notes.search = 'It searches again with other clues, to compare.';
    }
    if (!open.length) step(next(at.took, at.clues));
    if (told.part) {                                           // the comparing that follows counts as one more part
      const [n, all] = told.part;
      at.part.hum = n / (all + 1);
      at.notes.hum = n < all ? `The pitch of each power grid on that day is put together from public sensors: ${n} of ${all} are done.` : 'Your recording is compared with all of that day.';
    }
    at.title = 'Searching';
    at.words = `The answer opens here by itself. ${close}`;
  }
  for (const s of at.now) at.since[s] = (at.since[s] ?? 0) + said.seconds;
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
  let since = new Map(), rows = [];                           // the steps that go on, and when they began
  const tick = () => since.forEach((from, r) => { r.time.textContent = lasted((performance.now() - from) / 1000); });
  setInterval(tick, 1000);
  return {
    show(at) {
      const shown = every.filter(r => !CLUES.includes(r.name) || at.clues.includes(r.name));
      if (shown.length !== rows.length || shown.some((r, i) => r !== rows[i])) {
        rows = shown;
        bar.replaceChildren(...rows.map(r => r.bit), plane);
        bar.setAttribute('aria-valuemax', rows.length);
        list.replaceChildren(...rows.map(r => r.li));
      }
      const open = rows.filter(r => at.now.includes(r.name)), first = rows.indexOf(open[0]), before = since;
      const over = rows.filter((r, i) => !open.includes(r) && (i < first || r.name in at.took)), ended = over.length;
      since = new Map();
      rows.forEach((r, i) => {
        const now = open.includes(r), done = over.includes(r);
        r.li.className = done ? 'done' : now ? 'now' : '';
        if (now) r.li.setAttribute('aria-current', 'step'); else r.li.removeAttribute('aria-current');
        const note = at.notes[r.name] ?? '';
        if (r.note.textContent !== note) r.note.textContent = note;
        r.time.textContent = done && r.name in at.took ? lasted(at.took[r.name]) : '';
        if (r.name in at.since) since.set(r, Math.min(before.get(r) ?? Infinity, performance.now() - at.since[r.name] * 1000));
        // the bar fills from the left, whichever steps end first
        const part = at.part[open[i - ended]?.name];
        r.bit.className = i < ended ? 'done' : i < ended + open.length ? 'now' : '';
        r.bit.classList.toggle('known', part !== undefined);
        r.bit.style.setProperty('--part', part ?? 0);
      });
      tick();
      plane.style.left = `${(ended + (at.part[open[0].name] ?? .5)) / rows.length * 100}%`;
      bar.setAttribute('aria-valuenow', ended);
      count.textContent = `${ended} of ${rows.length} steps done`;
    },
    /** Another recording may come next. */
    forget() { since = new Map(); },
  };
}
