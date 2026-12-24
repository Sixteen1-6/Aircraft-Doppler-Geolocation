// What one silent plane is worth: two places that were equally likely, before and after. All numbers here are invented.
import {stage, C, text, plane} from '../lib/stage.js';
import {row, slider, says, tells, h} from '../lib/ui.js';

export default function mount(root) {
  const now = {heard: 95, n: 1}, shown = {a: .5, b: .5};
  const share = () => { const a = (1 - now.heard / 100) ** now.n; return a / (1 + a); };

  const box = h('div');
  root.append(box);
  const s = stage(box, {ratio: 4.3, narrow: 1.45, draw, label: ''});
  function draw(g, w, hh) {
    const small = w < 560, x = 20, wide = w - 40, top = small ? 62 : 70, each = (hh - top - 12) / 2, thick = Math.min(40, each - 40), a = share();
    shown.a += (a - shown.a) * .18; shown.b = 1 - shown.a;
    text(g, `Of 20 planes that close, ${Math.round(now.heard / 5)} ${now.heard > 5 ? 'are' : 'is'} heard`, x, 26, {size: 13, color: C.soft});
    const step = Math.min(27, wide / 20);
    for (let i = 0; i < 20; i++) plane(g, x + step * (i + .5), 47, 0, {size: step * .82, color: i < Math.round(now.heard / 5) ? C.hear : '#ffffff26', edge: null});
    const passed = ['no plane passed', 'one plane passed, nobody heard it'][now.n] || `${now.n} planes passed, nobody heard them`;
    [[shown.a, `Place A: ${passed}`], [shown.b, 'Place B: no plane passed']].forEach(([v, words], i) => {
      const y = top + i * each;
      text(g, words, x, y + 18, {size: small ? 13 : 14});
      g.fillStyle = '#ffffff14'; g.fillRect(x, y + 28, wide - 64, thick);
      g.fillStyle = C.you; g.fillRect(x, y + 28, Math.max(2, (wide - 64) * v), thick);
      text(g, `${v < .01 ? (v * 100).toFixed(1) : (v * 100).toFixed(0)} %`, x + wide, y + 28 + thick / 2, {align: 'right', base: 'middle', bold: true, size: 15});
    });
    if (Math.abs(a - shown.a) > .0005) s.redraw();
  }
  const heard = slider({label: 'Planes that close are heard', min: 5, max: 95, step: 5, value: now.heard, write: v => `${v} of 100`, kind: 'hear',
    change: v => { now.heard = v; show(); }});
  const n = slider({label: 'Unheard planes at A', min: 0, max: 3, step: 1, value: 1, change: v => { now.n = v; show(); }, kind: 'know'});
  heard.style.flexBasis = n.style.flexBasis = '260px';         // under each other on a phone
  const say = says();
  root.append(tells(say), row(heard, n), h('figcaption', {}, 'Both places started equal, 50 to 50. The numbers are invented and round.'));
  function show() {
    const times = 1 / (1 - now.heard / 100) ** now.n, words = times < 10 ? times.toFixed(1).replace('.0', '') : Math.round(times).toLocaleString('en-GB');
    say.set(times < 1.01 ? 'Place A is as likely as place B.'
      : `Place A is now ${words} times less likely than place B.${times < 2 ? ' Where silence is normal, it says next to nothing.' : ''}`);
    s.say(`Place A has ${(share() * 100).toFixed(1)} percent of the chance, place B the rest.`);
    s.redraw();
  }
  show();
}
