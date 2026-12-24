// Puts the pictures in when they come near the screen, and runs the page's frame: contents, progress, formulas.
import {clamp} from './lib/physics.js';
import {hold as tone} from './lib/sound.js';
import {calm, watch} from './lib/stage.js';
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
for (const el of document.querySelectorAll('.fig[data-fig]')) {                                // a scene earlier: scrolling runs right into it
  const eye = watch(el, el.closest('.scene') ? 1500 : 900, near => { if (near) { eye.disconnect(); fill(el); } });
}

// ---- all the maths, open or closed (one switch at the top, on phones one in the contents)
const more = [...document.querySelectorAll('.more:not(.prog)')], switches = [...document.querySelectorAll('.allmaths')];
for (const box of switches) box.addEventListener('change', () => {
  const page = document.documentElement, top = chaps.find(c => c.getBoundingClientRect().bottom > 90) || page, y = top.getBoundingClientRect().top;
  for (const b of switches) b.checked = box.checked;
  page.classList.add('atonce');                                                                // no slow folds here: the reader stays where they were
  for (const d of more) d.open = box.checked;
  scrollBy({top: top.getBoundingClientRect().top - y, behavior: 'instant'});
  page.classList.remove('atonce');
});

// ---- the reader's flight log: its stamps, and the counter beside "Contents". The page does without it, if it must.
import('./stamps.js').catch(e => console.error(e));

// ---- the page can hum while the reader scrolls (scroll-hum.js): a switch in the first chapter, and the same one in the contents
const hums = [...document.querySelectorAll('.humming')];
for (const box of hums) box.addEventListener('change', async () => {
  for (const b of hums) b.checked = box.checked;
  if (box.checked) tone().stop();                                                              // an iPhone lets the first sound start only inside the tap itself
  try {
    const {default: hum} = await import('./scroll-hum.js');
    hum(box.checked);
  } catch (e) { console.error(e); for (const b of hums) b.checked = false; }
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

// ---- the way through the page is itself a falling curve, and a small plane flies along it. A wide window has it in the
// header, with a point for every chapter: one stop of the Tab key, and the arrow keys go from point to point. In a narrow
// one it is the header's lower edge (#edge in shell.html), with nothing on it to tap.
const path = $('path'), edge = $('edge');
if (path && edge && chaps.length) {
  const make = (tag, attrs, ...kids) => {
    const el = document.createElementNS('http://www.w3.org/2000/svg', tag);
    for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
    el.append(...kids);
    return el;
  };
  const S = u => .5 + .5 * Math.tanh((u - .5) * 6.5), legs = chaps.length + 1;                // the fall; equal steps for the opening and every chapter
  const plane = () => make('path', {d: 'M0 -13L2.4 -8L2.4 -4L14 0L14 3L2.2 2L1.6 8L6 11L6 13L0 12L-6 13L-6 11L-1.6 8L-2.2 2L-14 3L-14 0L-2.4 -4L-2.4 -8Z'});

  // wide
  const W = 520, X = u => 8 + u * (W - 16), Y = u => 7 + 30 * S(u), wide = (W - 16) / legs, at = i => (i + 1.5) / legs;
  const line = make('path', {class: 'way', d: `M${Array.from({length: 105}, (_, i) => `${X(i / 104).toFixed(1)} ${Y(i / 104).toFixed(1)}`).join('L')}`});
  const pink = line.cloneNode(), behind = make('rect', {height: 44}), mark = plane();
  mark.setAttribute('class', 'plane');
  const links = chaps.map((c, i) => {
    const name = c.querySelector('h2').textContent;
    const a = make('a', {href: `#${c.id}`, 'aria-label': name}, make('rect', {x: X(at(i)) - wide / 2, y: 0, width: wide, height: 44, fill: 'transparent'}),
      make('circle', {cx: X(at(i)), cy: Y(at(i)), r: 4.5}));
    for (const on of ['pointerenter', 'focus']) a.addEventListener(on, () => show(a, name));
    a.addEventListener('pointerleave', leave);
    a.addEventListener('blur', dark);
    return a;
  });
  path.setAttribute('viewBox', `0 0 ${W} 44`);
  path.append(line, make('clipPath', {id: 'behind'}, behind), make('g', {class: 'flown', 'clip-path': 'url(#behind)'}, pink), ...links, mark);
  const stop = i => links.forEach((a, j) => a.setAttribute('tabindex', i === j ? 0 : -1));
  path.addEventListener('keydown', e => {
    const i = links.indexOf(e.target), to = {ArrowLeft: i - 1, ArrowUp: i - 1, ArrowRight: i + 1, ArrowDown: i + 1, Home: 0, End: links.length - 1}[e.key];
    if (!links[to] || e.altKey || e.ctrlKey || e.metaKey) return;
    e.preventDefault();
    stop(to);
    links[to].focus();
  });

  // narrow: a second copy of the edge in pink, in a box that ends at the plane. Only whole boxes move, so nothing has to be painted again.
  const copy = h('div', {}, edge.firstElementChild.cloneNode(true)), flown = h('div', {class: 'flown'}, copy);
  const small = make('svg', {class: 'plane', viewBox: '-16 -16 32 32'}, plane());
  edge.append(flown, small);

  // Over a night section the header is night too, and so is the bar of the browser above it: the picture fills the window.
  const top = path.closest('header'), tint = h('meta', {name: 'theme-color'}), NIGHT = 'rgb(5, 21, 45)';
  const nightly = [...document.querySelectorAll('main > section')].filter(s => getComputedStyle(s).backgroundColor === NIGHT);
  document.head.append(tint);

  let marks, ends, nights, night = null, size, u = 0, was = null, last = 0, queued = 0;
  const go = () => { queued ||= requestAnimationFrame(frame); };
  const measure = () => {
    const boxes = chaps.map(c => c.getBoundingClientRect());
    marks = [0, ...boxes.map(b => b.top + scrollY), document.documentElement.scrollHeight];
    ends = boxes.map(b => b.bottom + scrollY);
    nights = nightly.map(s => s.getBoundingClientRect()).map(b => [b.top + scrollY, b.bottom + scrollY]);
    size = edge.getBoundingClientRect().width;                                                 // 0 in a wide window
    go();
  };
  function frame(now) {
    const foot = Math.max(0, scrollY) + (size ? 46 : 58), over = nights.some(([a, b]) => a <= foot && b > foot);      // right under the header
    if (over !== night) {
      night = over;
      top.classList.toggle('night', night);
      tint.content = night ? NIGHT : getComputedStyle(document.body).backgroundColor;
    }
    const H = innerHeight, rest = Math.max(0, marks.at(-1) - H - scrollY), dt = last ? Math.min(.05, (now - last) / 1000) : .016;
    const y = scrollY + Math.max(clamp(scrollY, 0, H * .4), H - rest);                         // what is read: 40 % down the window, but the first line at the start and the last at the end
    let n = 0;
    while (n < legs - 1 && marks[n + 1] <= y) n++;
    const to = (n + clamp((y - marks[n]) / (marks[n + 1] - marks[n]), 0, 1)) / legs;
    u = calm.matches || Math.abs(to - u) < 3e-4 ? to : u + (to - u) * (1 - Math.exp(-9 * dt));      // after a jump the plane flies there
    if (size) {
      const x = 12 + u * (size - 24), y = x => 45 + 10 * S(x / size);
      flown.style.transform = `translateX(${x - size}px)`;
      copy.style.transform = `translateX(${size - x}px)`;
      small.style.transform = `translate(${x}px, ${y(x)}px) rotate(${90 + Math.atan((y(x + 5) - y(x - 5)) / 10) * 180 / Math.PI}deg)`;
    } else {
      behind.setAttribute('width', X(u));
      mark.setAttribute('transform', `translate(${X(u)} ${Y(u)}) rotate(${90 + Math.atan((Y(u + .01) - Y(u - .01)) / (X(.02) - X(0))) * 180 / Math.PI}) scale(.8)`);
      links.forEach((a, i) => a.classList.toggle('flown', at(i) <= u));
      const here = y < ends[n - 1] ? n - 1 : -1;                                               // -1: between two chapters
      if (here !== was) {
        was = here;
        links.forEach((a, i) => { if (i === here) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current'); });
        if (!path.contains(document.activeElement)) stop(Math.max(0, n - 1));
      }
    }
    last = u === to ? 0 : now;                                                                 // arrived: no more frames until something moves
    queued = last && requestAnimationFrame(frame);
  }
  measure();
  addEventListener('scroll', go, {passive: true});
  addEventListener('resize', measure);
  new ResizeObserver(measure).observe($('main'));
}

// ---- the reader's place: while the page changes its height, one thing stays where it is in the window. That is the chapter
// a link led to, until the reader scrolls on; and what they were looking at when the window gets wider or narrower, or
// is zoomed. After a reload, or on the way back, the browser returns to the old place by itself.
let goal = null, eyes = null, at = 0, wide = innerWidth, rest = 0, settled = 0;
const off = () => { const r = goal.el.getBoundingClientRect(); return r.top + r.height * goal.part - goal.line; };
const land = () => { scrollBy({top: off(), behavior: 'instant'}); at = scrollY; };
const under = el => parseFloat(getComputedStyle(el).scrollMarginTop);                            // where a link puts el: style.css says how far under the top
const hold = (el, part = 0, line = under(el)) => { goal = {el, part, line}; land(); };
const spots = [.4, .44, .36].flatMap(v => [.5, .25, .75].map(u => [u, v]));                      // several, as a gap between two columns shows nothing
const look = () => {
  eyes = null;
  for (const [u, v] of scrollY > 10 ? spots : []) {
    const y = innerHeight * v, seen = document.elementFromPoint(innerWidth * u, y);
    const el = seen?.closest('.scene') || seen?.closest('main :is(.fig, p, li, h2, h3, h4, .eq, summary)');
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
const aim = () => $(location.hash.slice(1));
/** A link into a fold opens it. True if something was closed. */
const unfold = el => {
  const shut = [];
  for (let d = el?.closest('details'); d; d = d.parentElement.closest('details')) if (!d.open) shut.push(d);
  for (const d of shut) d.open = true;
  return shut.length > 0;
};
addEventListener('hashchange', () => {
  const el = aim();
  if (el && (unfold(el) || Math.abs(el.getBoundingClientRect().top - under(el)) < 5)) hold(el); else goal = null;
});
document.addEventListener('click', e => {                                                      // the same link once more changes no address
  const el = e.target.closest?.('a[href^="#"]')?.hash === location.hash && aim();
  if (el && unfold(el)) hold(el);
});
new ResizeObserver(() => { if (goal) land(); }).observe($('main'));
if (location.hash && !/reload|back/.test(performance.getEntriesByType('navigation')[0]?.type)) {
  const el = aim();
  if (el) { unfold(el); hold(el); }
}
