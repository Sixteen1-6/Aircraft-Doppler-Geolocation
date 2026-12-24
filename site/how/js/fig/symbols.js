// Every symbol used in the page's formulas, with its meaning from ../symbols.js. How it looks, and the chapter that
// explains it, are read off the page itself: the first formula that uses it. The chapter "again" repeats what others explain.
import {h} from '../lib/ui.js';
import {SYMBOLS, glyph} from '../symbols.js';

export default function mount(root) {
  const list = h('dl', {class: 'symbols'});
  for (const [key, [name, words]] of Object.entries(SYMBOLS)) {
    const at = `math [data-s="${key}"]`, first = document.querySelector(`.chap:not(#again, #words) ${at}`) || document.querySelector(`#again ${at}`);
    if (!first) continue;
    const home = first.closest('.chap'), link = h('a', {href: `#${home.id}`, 'aria-label': `Show me: ${home.querySelector('h2').textContent}`}, 'Show me');
    list.append(h('div', {}, h('dt', {}, glyph(first)), h('dd', {}, h('b', {}, name), ` ${words} `, link)));
  }
  root.append(list);
}
