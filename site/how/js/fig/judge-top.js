// The program's scores for its 25 best places in the whole country: all nearly the same.
import {stage, C, text, tip} from '../lib/stage.js';
import {h} from '../lib/ui.js';
import {clamp} from '../lib/physics.js';
import {json} from '../lib/data.js';

export default async function mount(root) {
  const {top} = await json('spots.json'), real = top.findIndex(p => p.km < 1), count = top.length;
  const away = p => p.km < 1 ? `${Math.round(p.km * 1000)} m` : `${p.km.toLocaleString('en-GB')} km`;
  let on = -1, x0 = 16, step = 1;

  const box = h('div');
  root.append(box);
  const s = stage(box, {ratio: 3.1, narrow: 1.15, draw, label: `The program's ${count} best places by sound, all between ${top[count - 1].score} and ${top[0].score} decibels. `
    + `The best one is ${away(top[0])} from the real microphone. The real place is number ${real + 1}, with ${top[real].score} decibels.`});

  function draw(g, w, hh) {
    step = (w - 2 * x0) / count;
    const small = step < 37, y0 = hh - (small ? 34 : 56), tall = y0 - (w < 560 ? 88 : 84), size = w < 560 ? 12 : 14;          // small: no room for kilometres
    const X = i => x0 + (i + .5) * step, Y = v => y0 - v / top[0].score * tall;
    top.forEach((p, i) => {
      g.fillStyle = i === real ? C.you : i === on ? C.ink : C.youDim;
      g.globalAlpha = i === real || i === on ? 1 : .8;
      g.fillRect(X(i) - step * .38, Y(p.score), step * .76, y0 - Y(p.score));
      g.globalAlpha = 1;
      const far = p.km < 1 ? p.km.toFixed(1) : p.km.toLocaleString('en-GB');
      if (!small) text(g, far, X(i), y0 + 18, {size: 12, align: 'center', ...i === real ? {color: C.you, bold: true} : {color: C.soft}});
    });
    const y = Y(top[0].score);
    const best = [`Best by sound: ${top[0].score.toFixed(2)} dB,`, `${away(top[0])} from the microphone`], cut = w < 350;
    (cut ? best : [best.join(' ')]).forEach((words, i) => text(g, words, x0, y - (cut ? 54 - 16 * i : 38), {size}));
    g.fillStyle = C.ink; g.fillRect(X(0) - .5, y - 30, 1, 26);
    text(g, `The real place: ${top[real].score.toFixed(2)} dB`, X(real) - step * .38, y - 12, {size, color: C.you, bold: true});
    if (small) {
      text(g, '1st', X(0) - step / 2, y0 + 18, {size: 12, color: C.soft});
      text(g, `${count}th`, X(count - 1) + step / 2, y0 + 18, {size: 12, color: C.soft, align: 'right'});
    } else text(g, 'Kilometres from the real microphone', x0, y0 + 40, {size: 12, color: C.soft});
    if (on >= 0) tip(g, `Number ${on + 1}: ${top[on].score.toFixed(2)} dB\n${away(top[on])} from the real microphone`, X(on), y0 - tall * .5, {w});
  }
  const point = x => { on = x === null ? -1 : clamp(Math.floor((x - x0) / step), 0, count - 1); };
  s.hover(point); s.tap(point);                               // a tap leaves the words standing when the finger is lifted
}
