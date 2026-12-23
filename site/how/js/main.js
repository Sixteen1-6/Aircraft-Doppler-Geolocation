// Puts the pictures in when they come near the screen, and runs the page's frame: contents, progress, formulas.
import {SYMBOLS} from './symbols.js';

const $ = id => document.getElementById(id), chaps = [...document.querySelectorAll('.chap')];

// ---- pictures: <figure class="fig" data-fig="name"> is filled by fig/name.js when it is about to be seen
const near = new IntersectionObserver(seen => {
  for (const {isIntersecting, target} of seen) if (isIntersecting) { near.unobserve(target); fill(target); }
}, {rootMargin: '900px 0px'});
async function fill(el) {
  try {
    const {default: mount} = await import(`./fig/${el.dataset.fig}.js`);
    el.querySelector('.wait')?.remove();
    await mount(el);
    el.dataset.ready = '';
  } catch (e) {
    console.error(e);
    const p = document.createElement('p');
    p.className = 'wait';
    p.textContent = `This picture could not load (${e.message}). Reload the page to try again.`;
    el.replaceChildren(p);
  }
}
for (const el of document.querySelectorAll('.fig[data-fig]')) near.observe(el);

// ---- all the maths, open or closed (one switch at the top, on phones one in the contents)
const more = [...document.querySelectorAll('.more')], switches = [...document.querySelectorAll('.allmaths')];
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

// ---- the way through the page is itself a falling curve
const path = $('path');
const fall = u => 7 + 30 * (.5 + .5 * Math.tanh((u - .5) * 6.5));
if (path && chaps.length) {
  const NS = 'http://www.w3.org/2000/svg', W = 520, X = u => 8 + u * (W - 16);
  path.setAttribute('viewBox', `0 0 ${W} 44`);
  const d = Array.from({length: 105}, (_, i) => `${X(i / 104).toFixed(1)} ${fall(i / 104).toFixed(1)}`).join('L');
  path.innerHTML = `<path d="M${d}" fill="none" stroke="var(--line)" stroke-width="2"/><path id="done" d="M${d}" pathLength="1000" fill="none" stroke="var(--you)" stroke-width="2.5" stroke-dasharray="0 1000"/>`;
  chaps.forEach((c, i) => {
    const u = (i + .5) / chaps.length, a = document.createElementNS(NS, 'a'), dot = document.createElementNS(NS, 'circle'), hit = document.createElementNS(NS, 'rect'), name = document.createElementNS(NS, 'title');
    a.setAttribute('href', `#${c.id}`);
    a.setAttribute('aria-label', c.querySelector('h2').textContent);
    dot.setAttribute('cx', X(u)); dot.setAttribute('cy', fall(u)); dot.setAttribute('r', 4.5);
    for (const [k, v] of Object.entries({x: X(u) - (W - 16) / chaps.length / 2, y: 0, width: (W - 16) / chaps.length, height: 44, fill: 'transparent'})) hit.setAttribute(k, v);
    name.textContent = c.querySelector('h2').textContent;
    a.append(name, hit, dot);
    path.append(a);
  });
  const mark = document.createElementNS(NS, 'path');
  mark.setAttribute('d', 'M0 -13L2.4 -8L2.4 -4L14 0L14 3L2.2 2L1.6 8L6 11L6 13L0 12L-6 13L-6 11L-1.6 8L-2.2 2L-14 3L-14 0L-2.4 -4L-2.4 -8Z');
  mark.setAttribute('fill', 'var(--ink)');
  path.append(mark);
  const dots = [...path.querySelectorAll('circle')], done = $('done');
  let queued = false;
  const move = () => {
    queued = false;
    const y = innerHeight * .4;
    let u = 0;
    chaps.forEach((c, i) => {
      const r = c.getBoundingClientRect(), k = Math.min(1, Math.max(0, (y - r.top) / r.height));
      if (r.top < y) u = (i + k) / chaps.length;
      dots[i].setAttribute('fill', r.top < y ? 'var(--you)' : 'var(--line)');
      dots[i].parentNode.toggleAttribute('aria-current', r.top < y && r.bottom >= y);
    });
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

// ---- formulas: point at a symbol, or tap it, to read what it means; the same symbol lights up all over the chapter
const card = document.createElement('div');
card.id = 'sym'; card.hidden = true; card.setAttribute('role', 'status');
document.body.append(card);
let lit = [];
const dark = () => { for (const e of lit) e.classList.remove('lit'); lit = []; card.hidden = true; };
const light = el => {
  dark();
  const key = el.dataset.s, [name, words] = SYMBOLS[key] || [];
  if (!name) return;
  lit = [...(el.closest('.chap') || document).querySelectorAll(`[data-s="${key}"]`)];
  for (const e of lit) e.classList.add('lit');
  const b = document.createElement('b');
  b.textContent = name;
  card.replaceChildren(b, words);
  card.hidden = false;
  const r = el.getBoundingClientRect(), w = card.offsetWidth, h = card.offsetHeight;
  card.style.left = `${scrollX + Math.min(innerWidth - w - 10, Math.max(10, r.left + r.width / 2 - w / 2))}px`;
  card.style.top = `${scrollY + (r.top > h + 70 ? r.top - h - 9 : r.bottom + 9)}px`;
};
document.addEventListener('pointerover', e => { const s = e.target.closest?.('[data-s]'); if (s && e.pointerType === 'mouse') light(s); });
document.addEventListener('pointerout', e => { if (e.pointerType === 'mouse' && e.target.closest?.('[data-s]')) dark(); });
document.addEventListener('click', e => { const s = e.target.closest?.('[data-s]'); if (s) light(s); else dark(); });
document.addEventListener('keydown', e => { if (e.key === 'Escape') dark(); });

// ---- a link to a chapter lands on it even while pictures above are still finding their size
if (location.hash) {
  const go = () => $(location.hash.slice(1))?.scrollIntoView({behavior: 'instant'});
  go();
  addEventListener('load', go);
}
