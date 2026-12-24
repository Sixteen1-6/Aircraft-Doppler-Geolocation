// The line once more: pointing at a piece lights up its sentence, and the other way round. What a symbol means stands
// right under the formula, because a card beside it would cover the rest of the piece. On a phone the formula stays in
// view while the sentences pass below it, and each one lights up its piece.
import {pieces} from './oneline.js';
import {says} from '../lib/ui.js';
import {SYMBOLS} from '../symbols.js';

const HINT = 'Point at or tap a piece of the line.';

export default function mount(root) {
  const line = root.querySelector('.line'), rows = [...root.querySelectorAll('.pieces li')], say = says(HINT);
  line.append(say);
  for (const a of root.querySelectorAll('.pieces a')) a.textContent = document.querySelector(`${a.hash} h2`)?.textContent || a.textContent;       // called what the chapter is called
  const tell = (words, key) => {
    say.set(words);
    for (const e of line.querySelectorAll('[data-s]')) e.classList.toggle('lit', e.dataset.s === key);
  };
  pieces(root, () => tell(HINT));

  const point = e => {
    const key = e.target.closest('.line [data-s]')?.dataset.s, piece = e.target.closest('.line [data-piece]')?.dataset.piece;
    if (key) tell(SYMBOLS[key].join('. '), key);
    else if (piece) tell(rows.find(r => r.dataset.piece === piece).querySelector('b').textContent);
    e.stopPropagation();                                       // before it gets to main.js, which would show the card
  };
  root.addEventListener('pointerover', e => { if (e.pointerType === 'mouse') point(e); });
  root.addEventListener('click', point);

  const phone = matchMedia('(max-width: 700px)');
  const eye = new IntersectionObserver(all => { for (const e of all) if (e.isIntersecting && phone.matches) e.target.click(); }, {root: document, rootMargin: '-55% 0px -44% 0px'});
  for (const r of rows) eye.observe(r);
}
