// The story that runs through five chapters: how many places are left. It is the same night map every time. When it comes into
// view it plays once what the chapter has done to the places, and the number beside it runs along.
import {stage, watch, calm} from '../lib/stage.js';
import {button, h} from '../lib/ui.js';
import {json} from '../lib/data.js';
import {country, night, sizes} from './night.js';
import {rain, pops, bars, blinks} from './left-acts.js';
import {dive} from './left-dive.js';

// Each act gives: long, its length in seconds; label, what it shows, for people who can't see it; count(t), the number at the
// time t, and words(t), what it counts; draw(g, V, t).
const ACTS = {country: rain, quiet: pops, score: bars, luck: blinks, exact: dive};

export default async function mount(root) {
  const [us, data] = await Promise.all([json('us.json'), json('spots.json')]), land = country(us);
  const act = await ACTS[root.dataset.step]({...data, land}), words = root.querySelector('figcaption'), line = words.querySelector('.count');
  const [number, what] = line.children, last = line.textContent, box = h('div');
  line.replaceChildren(h('span', {class: 'sr'}, last), h('span', {'aria-hidden': 'true'}, number, ' ', what));      // read aloud is only the last number
  root.prepend(box);
  let age = calm.matches ? act.long : 0, V = null;
  addEventListener('beforeprint', () => { age = act.long; });
  const s = stage(box, {ratio: 'auto', narrow: 'auto', label: act.label, draw(g, w, hh, t, dt) {
    if (V?.w !== w || V.h !== hh) V = layout(w, hh);
    age = Math.min(act.long, age + dt);
    act.draw(g, V, age);
    write(number, act.count(age)); write(what, act.words?.(age) ?? 'places left');
    if (s.playing && age === act.long) s.pause();
  }});
  watch(box, 1200, near => { if (!near) V = null; });         // far away it gives its pictures back
  if (calm.matches) return;
  const go = () => { eye.disconnect(); age = 0; s.play(); };
  const eye = watch(box, -Math.round(innerHeight * .3), on => { if (on) go(); });
  words.append(button('Play again', go));
  s.tap(go);

  // The map stands in the part of the panel that the words leave free: at their left on a laptop, above them on a phone.
  // at: x, y, x, y … of all places; made: what the acts keep as long as the panel has this size (see kept in night.js).
  function layout(w, hh) {
    const free = words.offsetLeft > 40 ? words.offsetLeft : w, small = w < 560, side = small ? 10 : 24;
    const k = Math.min((free - 2 * side) / 975, (hh - (small ? 34 : 56)) / 610), x0 = (free - 975 * k) / 2, y0 = (hh - 610 * k) / 2 + 4;
    const at = Float32Array.from(data.spots.flatMap(([x, y]) => [x0 + k * x, y0 + k * y]));
    return {w, h: hh, free, small, k, x0, y0, at, ...sizes(k), sheet: night(w, hh, land, {k, x0, y0}), made: new Map()};
  }
}

function write(el, words) { if (el.textContent !== words) el.textContent = words; }
