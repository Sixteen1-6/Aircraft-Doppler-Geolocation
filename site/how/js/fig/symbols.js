// Every symbol used in the page's formulas, with its meaning from ../symbols.js. How it looks, and the chapter that
// explains it, are read off the page itself: the first formula that uses it.
import {h} from '../lib/ui.js';
import {SYMBOLS} from '../symbols.js';

const MATH = 'http://www.w3.org/1998/Math/MathML';

export default function mount(root) {
  const list = h('dl', {class: 'symbols'});
  for (const [key, [name, words]] of Object.entries(SYMBOLS)) {
    const used = [...document.querySelectorAll(`.chap math [data-s="${key}"]`)].filter(el => el.closest('.chap').id !== 'words');
    if (!used.length) continue;
    const math = document.createElementNS(MATH, 'math'), home = used[0].closest('.chap');
    math.append(used[0].cloneNode(true));
    math.firstChild.classList.remove('lit');
    list.append(h('div', {}, h('dt', {}, math), h('dd', {}, h('b', {}, name), ` ${words} `, h('a', {href: `#${home.id}`}, home.querySelector('h2').textContent))));
  }
  root.append(list);
}
