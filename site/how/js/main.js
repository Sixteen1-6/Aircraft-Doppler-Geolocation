// Puts the pictures in when they come near the screen, and runs the page's frame: contents, progress, formulas.
import {clamp} from './lib/physics.js';
import {watch} from './lib/stage.js';
import {button, h} from './lib/ui.js';
import {SYMBOLS, glyph} from './symbols.js';

const $ = id => document.getElementById(id), chaps = [...document.querySelectorAll('.chap')];

// ---- pictures: <figure class="fig" data-fig="name"> is filled by fig/name.js when it is about to be seen. The line
// "Loading the picture…" in it keeps the place free, and style.css hides it as soon as there is something else.
async function fill(el) {
  const first = [...el.children];
  try {
    const {default: mount} = await import(`./fig/${el.dataset.fig}.js`);
    await mount(el);
    el.querySelector(':scope > .wait')?.remove();
    el.dataset.ready = '';
  } catch (e) {
    console.error(e);
    const again = button('Try again', () => { el.replaceChildren(...first); fill(el); });
    el.replaceChildren(...first.filter(k => !k.matches('.wait')), h('p', {class: 'lost'}, 'This picture could not load.', again));
  }
}
for (const el of document.querySelectorAll('.fig[data-fig]')) {
  const eye = watch(el, 900, near => { if (near) { eye.disconnect(); fill(el); } });
}

// ---- all the maths, open or closed (one switch at the top, on phones one in the contents)
const more = [...document.querySelectorAll('.more:not(.prog)')], switches = [...document.querySelectorAll('.allmaths')];
for (const box of switches) box.addEventListener('change', () => {
  const top = chaps.find(c => c.getBoundingClientRect().bottom > 90), y = top?.getBoundingClientRect().top;
  for (const b of switches) b.checked = box.checked;
  for (const d of more) d.open = box.checked;
  if (top) scrollBy({top: top.getBoundingClientRect().top - y, behavior: 'instant'});         // stay where the reader was
});

// ---- contents
const menu = $('menu');
$('open')?.addEventListener('click', () => menu.showModal());
menu?.addEventListener('click', e => { if (e.target === menu || e.target.closest('a, button')) menu.close(); });

// ---- a small card above or below something on the page: what a symbol means, or which chapter a point of the curve is
const card = h('div', {id: 'sym', role: 'status', hidden: true});
document.body.append(card);
let lit = [], bye = 0;
const dark = () => { for (const e of lit) e.classList.remove('lit'); lit = []; card.hidden = true; };
const leave = () => { clearTimeout(bye); bye = setTimeout(dark, 200); };                       // time to move onto the card, for people who enlarge the screen
card.addEventListener('pointerenter', () => clearTimeout(bye));
card.addEventListener('pointerleave', leave);
const show = (el, ...words) => {
  const top = !!el.closest('header'), [x, y] = top ? [0, 0] : [scrollX, scrollY];             // the header stays when the page moves
  clearTimeout(bye);
  card.style.position = top ? 'fixed' : '';
  card.setAttribute('aria-live', top ? 'off' : 'polite');                                      // links up there say their own name
  card.replaceChildren(...words);
  card.hidden = false;
  const r = el.getBoundingClientRect(), w = card.offsetWidth, tall = card.offsetHeight;
  const f = matchMedia('(hover: none)').matches && el.closest('.eq')?.getBoundingClientRect() || r;       // a finger: clear of the whole formula
  card.style.left = `${x + clamp(r.left + r.width / 2 - w / 2, 10, document.documentElement.clientWidth - w - 10)}px`;
  card.style.top = `${y + (f.top > tall + 70 ? f.top - tall - 9 : f.bottom + 9)}px`;
};

// ---- formulas: point at a symbol, or tap it, to read what it means; the same symbol lights up all over the chapter
const light = el => {
  dark();
  const key = el.dataset.s, [name, words] = SYMBOLS[key] || [];
  if (!name) return;
  lit = [...(el.closest('.chap') || document).querySelectorAll(`[data-s="${key}"]`)];
  for (const e of lit) e.classList.add('lit');
  show(el, h('b', {}, name), words);
};
const symbol = e => e.target.closest?.('main [data-s]');
document.addEventListener('pointerover', e => { if (e.pointerType === 'mouse' && symbol(e)) light(symbol(e)); });
document.addEventListener('pointerout', e => { if (e.pointerType === 'mouse' && symbol(e)) leave(); });
document.addEventListener('click', e => { if (symbol(e)) light(symbol(e)); });
document.addEventListener('pointerdown', e => { if (!symbol(e)) dark(); });                    // an iPhone sends no click for plain text
document.addEventListener('keydown', e => { if (e.key === 'Escape') dark(); });
// With the Tab key a whole formula is reached at once, and the card names all of its symbols.
for (const eq of document.querySelectorAll('.eq')) {
  const found = new Map();
  for (const e of eq.querySelectorAll('[data-s]')) if (SYMBOLS[e.dataset.s] && !found.has(e.dataset.s)) found.set(e.dataset.s, e);
  if (!found.size) continue;
  eq.tabIndex = 0;
  eq.setAttribute('role', 'group');
  eq.setAttribute('aria-label', 'Formula');
  eq.addEventListener('blur', dark);
  eq.addEventListener('focus', () => {
    if (eq.matches(':focus-visible')) show(eq, h('dl', {}, [...found].flatMap(([key, e]) => [h('dt', {}, glyph(e)), h('dd', {}, SYMBOLS[key][0])])));
  });
}

// ---- the way through the page is itself a falling curve, with a point for every chapter. It is one stop of the Tab key;
// the arrow keys go from point to point.
const path = $('path');
const fall = u => 7 + 30 * (.5 + .5 * Math.tanh((u - .5) * 6.5));
if (path && chaps.length) {
  const W = 520, X = u => 8 + u * (W - 16), wide = (W - 16) / chaps.length;
  const make = (tag, attrs, ...kids) => {
    const el = document.createElementNS('http://www.w3.org/2000/svg', tag);
    for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
    el.append(...kids);
    return el;
  };
  const d = `M${Array.from({length: 105}, (_, i) => `${X(i / 104).toFixed(1)} ${fall(i / 104).toFixed(1)}`).join('L')}`;
  const done = make('path', {d, pathLength: 1000, fill: 'none', stroke: 'var(--you)', 'stroke-width': 2.5, 'stroke-dasharray': '0 1000'});
  const mark = make('path', {fill: 'var(--ink)', d: 'M0 -13L2.4 -8L2.4 -4L14 0L14 3L2.2 2L1.6 8L6 11L6 13L0 12L-6 13L-6 11L-1.6 8L-2.2 2L-14 3L-14 0L-2.4 -4L-2.4 -8Z'});
  const links = chaps.map((c, i) => {
    const u = (i + .5) / chaps.length, name = c.querySelector('h2').textContent;
    const a = make('a', {href: `#${c.id}`, 'aria-label': name}, make('rect', {x: X(u) - wide / 2, y: 0, width: wide, height: 44, fill: 'transparent'}),
      make('circle', {cx: X(u), cy: fall(u), r: 4.5}));
    for (const on of ['pointerenter', 'focus']) a.addEventListener(on, () => show(a, name));
    a.addEventListener('pointerleave', leave);
    a.addEventListener('blur', dark);
    return a;
  });
  path.setAttribute('viewBox', `0 0 ${W} 44`);
  path.append(make('path', {d, fill: 'none', stroke: 'var(--line)', 'stroke-width': 2}), done, ...links, mark);

  const stop = i => links.forEach((a, j) => a.setAttribute('tabindex', i === j ? 0 : -1));
  path.addEventListener('keydown', e => {
    const i = links.indexOf(e.target), to = {ArrowLeft: i - 1, ArrowUp: i - 1, ArrowRight: i + 1, ArrowDown: i + 1, Home: 0, End: links.length - 1}[e.key];
    if (!links[to] || e.altKey || e.ctrlKey || e.metaKey) return;
    e.preventDefault();
    stop(to);
    links[to].focus();
  });
  let queued = false, was = '';
  const move = () => {
    queued = false;
    if (!path.getBoundingClientRect().width) return;                                           // small windows don't show it
    const y = innerHeight * .4, boxes = chaps.map(c => c.getBoundingClientRect()), n = boxes.filter(b => b.top < y).length;
    const b = boxes[n - 1], k = b ? Math.min(1, (y - b.top) / b.height) : 0, u = Math.max(0, n - 1 + k) / chaps.length;
    const here = k < 1 ? n - 1 : -1, now = `${n} ${here}`;                                     // here: -1 between two chapters
    if (now !== was) {
      was = now;
      links.forEach((a, i) => {
        a.lastChild.setAttribute('fill', i < n ? 'var(--you)' : 'var(--line)');
        if (i === here) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current');
      });
      if (!path.contains(document.activeElement)) stop(Math.max(0, n - 1));
    }
    const e = 1e-3, a = Math.atan2(fall(u + e) - fall(u - e), X(u + e) - X(u - e));
    mark.setAttribute('transform', `translate(${X(u)} ${fall(u)}) rotate(${a * 180 / Math.PI + 90}) scale(.8)`);
    let len = 0, tot = 0;
    for (let i = 1; i < 105; i++) { const s = Math.hypot(X(1 / 104) - X(0), fall(i / 104) - fall((i - 1) / 104)); tot += s; if (i / 104 <= u) len += s; }
    done.setAttribute('stroke-dasharray', `${len / tot * 1000} 1000`);
  };
  addEventListener('scroll', () => { if (!queued) { queued = true; requestAnimationFrame(move); } }, {passive: true});
  addEventListener('resize', move);
  move();
}

// ---- the reader's place: while the page changes its height, one thing stays where it is in the window. That is the chapter
// a link led to, until the reader scrolls on; and what they were looking at when the window gets wider or narrower, or
// is zoomed. After a reload, or on the way back, the browser returns to the old place by itself.
let goal = null, eyes = null, at = 0, wide = innerWidth, rest = 0, settled = 0;
const off = () => { const r = goal.el.getBoundingClientRect(); return r.top + r.height * goal.part - goal.line; };
const land = () => { scrollBy({top: off(), behavior: 'instant'}); at = scrollY; };
const hold = (el, part = 0, line = 72) => { goal = {el, part, line}; land(); };                 // 72: scroll-margin-top in style.css
const spots = [.4, .44, .36].flatMap(v => [.5, .25, .75].map(u => [u, v]));                      // several, as a gap between two columns shows nothing
const look = () => {
  eyes = null;
  for (const [u, v] of scrollY > 10 ? spots : []) {
    const y = innerHeight * v, el = document.elementFromPoint(innerWidth * u, y)?.closest('main :is(.fig, p, li, h2, h3, h4, .eq, summary)');
    if (!el) continue;
    const r = el.getBoundingClientRect();
    eyes = {el, part: (y - r.top) / r.height, v};
    return;
  }
};
addEventListener('scroll', () => {
  if (goal && Math.abs(scrollY - at) > 2 && Math.abs(off()) > 2) goal = null;
  clearTimeout(rest);
  rest = setTimeout(look, 150);
}, {passive: true});
addEventListener('resize', () => {
  if (innerWidth === wide) return;
  wide = innerWidth;
  if (eyes) hold(eyes.el, eyes.part, innerHeight * eyes.v);
  clearTimeout(settled);
  settled = setTimeout(() => { goal = null; }, 1000);
});
addEventListener('hashchange', () => {
  const el = $(location.hash.slice(1));
  if (el && Math.abs(el.getBoundingClientRect().top - 72) < 5) hold(el); else goal = null;
});
new ResizeObserver(() => { if (goal) land(); }).observe($('main'));
if (location.hash && !/reload|back/.test(performance.getEntriesByType('navigation')[0]?.type)) {
  const el = $(location.hash.slice(1));
  if (el) hold(el);
}
