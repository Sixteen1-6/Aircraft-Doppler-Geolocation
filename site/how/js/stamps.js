// The reader's flight log: a stamp for each thing done by hand. stamp('lock') puts one in, shows it for a moment at the lower edge of
// the window, and remembers it on this device. The log itself is the chapter "log" (fig/log.js), the drawings are in fig/log-ink.js.
import {calm} from './lib/stage.js';
import {h} from './lib/ui.js';

/** name: [what the stamp is called, what to do for it, where on the page]. */
export const STAMPS = {
  note: ['First note', 'Listen to a plane.', 'wave'],
  lines: ['Sharp eyes', 'Find five falling lines by yourself.', 'hour'],
  trace: ['Beat the computer', 'Follow the line more closely than the computer does.', 'trace'],
  places: ['Could be here', 'Stand where one flight fits.', 'line'],
  lock: ['Lock open', 'Open the lock by hand.', 'cross'],
  vote: ['All agree', 'Find the place where five planes agree.', 'country'],
  judge: ['Straight and level', 'Get all five strips straight.', 'score'],
  hum: ['Right on time', 'Slide the hum to where it fits.', 'hum'],
  found: ['Found you', 'Hide, and let the page find you.', 'play'],
  away: ['Got away', 'Hide where the page can’t find you.', 'play'],
};
export const ALL = Object.keys(STAMPS).length;
const KEY = 'how.log', sleep = ms => new Promise(r => { setTimeout(r, ms); });

const read = () => { try { return JSON.parse(localStorage.getItem(KEY) || '[]').filter(n => STAMPS[n]); } catch { return []; } };
export const log = {
  list: read(),                                                    // the names, in the order they were earned
  fresh: new Set(),                                                // earned in this visit, and not seen in the log yet
  tell: new Set(),                                                 // functions to call after a change
  set(list) {
    log.list = list;
    try { localStorage.setItem(KEY, JSON.stringify(list)); } catch { /* in a frame it may not: then the log lasts as long as the page */ }
    for (const f of log.tell) f();
  },
  /** Whether the browser lets the page remember anything. */
  keeps() { try { return !!localStorage; } catch { return false; } },
};

/** Puts a stamp into the log, unless it is there. It is shown when the reader's hand rests, and not before `wait` milliseconds. */
const queue = [];                                                  // the stamps that wait to be shown, and the one that is
export function stamp(name, wait = 0) {
  if (log.list.includes(name)) return;
  queue.push({name, n: log.list.length + 1, from: performance.now() + wait});
  log.fresh.add(name);
  log.set([...log.list, name]);
  if (queue.length === 1) work();
}
async function work() {
  while (queue.length) {
    try { await slip(queue[0]); } catch (e) { console.error(e); }  // without its drawing it is in the log all the same
    queue.shift();
    count();
  }
}

/** For a movement made by hand: byHand('lock', () => open, move) does what move does, and gives the stamp when that made it open,
 *  and it still is half a second later. So nothing is given for passing through, nor for what a button has done. */
export const byHand = (name, holds, move) => async (...a) => {
  const before = holds();
  await move(...a);
  if (!before && holds()) setTimeout(() => { if (holds()) stamp(name); }, 500);
};
// The first one is for any sound on the page, once it has been heard for a moment.
document.addEventListener('click', e => {
  const b = e.target.closest?.('.listen');
  if (b) setTimeout(() => { if (b.classList.contains('on')) stamp('note'); }, 900);
});

// ---- the reader's hand: on what it is, and when it last did something
const hand = {at: 0, down: false, on: null, x: 0, y: 0};
/** What is in use, as a box in the window: the control, or on a large picture the place under the finger. */
function inUse() {
  const r = hand.on?.closest?.('button, input, a, label, summary, .pull')?.getBoundingClientRect();
  return r?.width && r.height < 120 ? r : {left: hand.x - 60, right: hand.x + 60, top: hand.y - 60, bottom: hand.y + 60};
}
const covers = el => { const a = el.getBoundingClientRect(), b = inUse(); return a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom; };
let shown = null;                                                  // the slip on the screen: {el, leave}
const feel = e => {
  if (shown?.el.contains(e.target) || (e.type === 'pointermove' && !hand.down)) return;
  if (e.type === 'pointerdown') hand.down = true;
  if (/up|cancel/.test(e.type)) hand.down = false;
  if (e.type !== 'pointermove') hand.on = e.target;
  if (e.type.startsWith('pointer')) { hand.x = e.clientX; hand.y = e.clientY; }
  hand.at = performance.now();
  if (shown && covers(shown.el)) shown.leave();
};
for (const kind of ['pointerdown', 'pointermove', 'pointerup', 'pointercancel', 'keydown', 'focusin', 'input']) addEventListener(kind, feel, {capture: true, passive: true});

// ---- the slip: a corner of the log that comes up for four seconds, and gets its stamp
const said = h('p', {class: 'sr', role: 'status'});
document.body.prepend(said);
async function slip({name, n, from}) {
  const {ink} = await import('./fig/log-ink.js'), late = from + 5000, now = () => performance.now();
  while (now() < from || (now() < late && (hand.down || now() - hand.at < 350))) await sleep(100);
  if (!log.list.includes(name)) return;                            // a new log has been started meanwhile
  const title = STAMPS[name][0], print = h('div', {class: 'print'}, ink(name)), more = ` Stamp ${n} of ${ALL} in your flight log.`;
  const paper = h('div', {class: 'paper'}, print, h('p', {}, h('b', {}, `${title}.`), more));
  const el = h('div', {id: 'slip', 'aria-hidden': 'true', onclick: () => { shown?.leave(); document.getElementById('stamps')?.click(); }}, paper);
  document.body.append(el);
  el.className = ['low', 'low left', 'top'].find(k => { el.className = k; return !covers(el); }) || 'low';
  const gone = new Promise(leave => { shown = {el, leave}; }), away = [{transform: 'none'}, {transform: `translateY(${el.matches('.top') ? '-' : ''}115%)`}];
  said.textContent = `${title}.${more}`;
  if (!calm.matches) {
    el.animate([away[1], away[0]], {duration: 240, easing: 'cubic-bezier(.2, .8, .3, 1)'});
    await press(print, name, 160);
    paper.animate([{transform: 'none'}, {transform: 'translateY(4px) rotate(.8deg)', offset: .25},
      {transform: 'translateY(-1px) rotate(-.3deg)', offset: .6}, {transform: 'none'}], 200);
  }
  queue[0].hit = true;
  count();
  el.classList.add('hit');                                         // the words appear, and from now on the slip is a way to the log
  await Promise.race([sleep(4000), gone]);
  shown = null;
  if (!calm.matches) await el.animate(away, {duration: 220, easing: 'ease-in', fill: 'forwards'}).finished;
  el.remove();
  await sleep(250);
}

/** A stamp comes down on its print as if by hand, stays for a moment and goes away again. Returns when it hits the paper. */
export async function press(print, name, wait = 0) {
  const {block} = await import('./fig/log-ink.js'), tool = block(name), down = 300, all = down + 60 + 240, near = 1 + 75 / print.offsetHeight;
  print.append(tool);
  print.firstChild.animate([{opacity: 0}, {opacity: 0}], wait + down);
  tool.animate([
    {transform: `translate(36px, -50px) rotate(11deg) scale(${near})`, opacity: 0, easing: 'cubic-bezier(.5, 0, .9, .6)'},
    {opacity: 1, offset: .2},
    {transform: 'none', opacity: 1, offset: down / all},
    {transform: 'none', opacity: 1, offset: (down + 60) / all, easing: 'ease-in'},
    {transform: `translate(24px, -40px) rotate(-5deg) scale(${near})`, opacity: 0},
  ], {duration: all, delay: wait, fill: 'both'}).finished.then(() => tool.remove());
  await sleep(wait + down);
}

// ---- the counter beside "Contents": a dial with a mark for every stamp that has been shown. It leads to the log.
const dial = h('a', {id: 'stamps', class: 'btn', href: '#log'});
let last = 0;
function count() {
  const n = log.list.filter(name => !queue.some(q => q.name === name && !q.hit)).length;
  if (n === last) return;
  if (!n) dial.remove();
  else if (!dial.isConnected) document.getElementById('open')?.before(dial);
  const marks = Array.from({length: ALL}, (_, i) => `<path d="M0 -18V-14" transform="rotate(${360 / ALL * (i + .5)})" class="${i < n ? 'on' : ''}"/>`);
  dial.innerHTML = `<svg viewBox="-22 -22 44 44" aria-hidden="true">${marks.join('')}</svg>${n}`;
  dial.setAttribute('aria-label', `Your flight log: ${n} of ${ALL} stamps`);
  if (n === last + 1 && !calm.matches) dial.animate([{transform: 'none'}, {transform: 'scale(1.15)'}, {transform: 'none'}], 260);
  last = n;
}
count();
log.tell.add(count);
