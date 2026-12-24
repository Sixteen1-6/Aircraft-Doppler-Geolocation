// The large words and the large number of a scene.
import {HEAD} from '../lib/scene.js';
import {C, text} from '../lib/stage.js';
import {clamp} from '../lib/physics.js';

/** Where the words of a title stand: in one line as wide as the window, and in a tall window one below the other.
 *  Returns the size of the letters and for each word {word, x, y, width}. */
export function title(g, words, w, h) {
  const tall = w < .8 * h, line = words.join(' ');
  g.font = `600 100px ${HEAD}`;
  const wide = s => g.measureText(s).width / 100, size = Math.min(.9 * w / Math.max(...(tall ? words : [line]).map(wide)), h * (tall ? .3 : .42));
  const left = tall ? w * .05 : (w - wide(line) * size) / 2;
  return {size, words: words.map((word, i) => ({
    word, width: wide(word) * size,
    x: tall ? left : left + (wide(line) - wide(words.slice(i).join(' '))) * size,
    y: tall ? h * .47 + (.88 * i - .13) * size : h * .5 + .3 * size,
  }))};
}

const corner = (w, h) => {
  const tall = w < .8 * h, big = tall ? 54 : clamp(h * .1, 34, 84), small = tall ? 15 : clamp(big * .22, 13, 18), top = h * (tall ? .062 : .08);
  return {big, small, x: tall ? w * .05 : Math.max(w * .05, w / 2 - 620), top, base: top + big * .93, low: top + big * .93 + small * 1.75};
};
/** A number that runs along in the corner. what: the words under it. over: a line above it. */
export function tally(g, w, h, number, what, {over = '', color = C.ink} = {}) {
  const {big, small, x, top, base, low} = corner(w, h);
  if (over) text(g, over, x, top, {size: small, color: C.soft});
  text(g, number, x - 2, base, {size: big, head: true, color});
  text(g, what, x, low, {size: small, color: C.soft});
}
/** Down to which height it reaches. */
tally.low = (w, h) => corner(w, h).low;
