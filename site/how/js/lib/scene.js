// A night scene between two parts of the page: it stands still in the window while the page moves on, and the reader's
// scrolling plays it like a film, forwards and backwards.
import {stage, calm, HEAD} from './stage.js';
import {clamp} from './physics.js';

export {calm, HEAD};

/** scene(root, {draw, label}): root is <figure class="fig" data-fig="scene-…"> in <section class="part scene">.
 *  draw(g, w, h, u, t, dt): u is how far the scene has been scrolled, 0 to 1, smoothed; t seconds since it came into view
 *  for the first time, for what moves by itself. With reduced motion u is always `rest` and t is 0.
 *  Returns the stage (see stage.js: hover, tap, handle, redraw …) with .u, and .title: where the big title goes. */
export function scene(root, {draw, label, rest = .8}) {
  const box = document.createElement('div'), home = root.closest('.scene');
  root.replaceChildren(box);
  let top = 0;                                                                                       // where the picture stands: right under the header
  const measure = () => { top = parseFloat(getComputedStyle(home).scrollMarginTop) || 0; };
  measure();
  addEventListener('resize', measure);
  const far = () => {
    const r = home.getBoundingClientRect(), way = r.height - innerHeight + top;
    return way > 0 ? clamp((top - r.top) / way, 0, 1) : clamp((innerHeight - r.top) / (innerHeight + r.height), 0, 1);
  };
  const s = stage(box, {label, ratio: 'auto', narrow: 'auto', auto: true, draw(g, w, h, t, dt) {
    const to = calm.matches ? rest : far();
    s.u = calm.matches || !dt ? to : s.u + (to - s.u) * Math.min(1, dt * 9);
    draw(g, w, h, s.u, calm.matches ? 0 : t, dt);
  }});
  s.u = calm.matches ? rest : far();
  /** The size at which words fill the width: {size, x, y} for a baseline text of the big title. */
  s.title = (g, words, w, h, share = .9) => {
    g.font = `600 100px ${HEAD}`;
    const size = Math.min(share * w / g.measureText(words).width * 100, h * .42);
    g.font = `600 ${size}px ${HEAD}`;
    return {size, width: g.measureText(words).width, x: (w - g.measureText(words).width) / 2, y: h * .5 + size * .35};
  };
  return s;
}
