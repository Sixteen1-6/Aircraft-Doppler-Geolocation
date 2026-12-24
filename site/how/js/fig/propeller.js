// Where a propeller's note comes from: every blade that comes by pushes the air once. Shown sixty times slower than
// life, so the blades that pass in one second of the picture, times sixty, are the hertz.
import {stage, watch, C, text, line, dot} from '../lib/stage.js';
import {h, row, slider, choice, readout, pausing} from '../lib/ui.js';
import {TIMBRE, hold, listen} from '../lib/sound.js';
import {clamp} from '../lib/physics.js';

const SLOW = 60, PARTS = TIMBRE.propeller, SUM = PARTS.reduce((a, b) => a + b, 0);
// Settings that would give the measured notes (planes.json: 113.4, 126.2 and 84.2 Hz). The settings themselves are not known.
const FITS = {1: {blades: 4, turns: 1700}, 2: {blades: 5, turns: 1515}, 3: {blades: 2, turns: 2525}};
const push = u => PARTS.reduce((s, a, i) => s + a * Math.cos(2 * Math.PI * (i + 1) * u), 0) / SUM;      // one push each time u passes a whole number

export default function mount(root) {
  const now = {...FITS[1]}, note = () => now.blades * now.turns / 60;
  let turn = 0, tone = null;

  root.classList.add('hold');
  const box = h('div');
  root.append(box);
  const s = stage(box, {ratio: 1.5, narrow: .98, auto: true, draw});

  function draw(g, w, hh, t, dt) {
    const small = w < 460, H = hh * .53, r = Math.min(H * .4, w * .19), cx = r + (small ? 18 : 30), cy = H * .53, x0 = cx + r + 14;
    turn += dt * now.turns / 60 / SLOW;
    const passed = turn * now.blades, since = (passed % 1 + 1) % 1, wide = note() / SLOW;                 // blades a second, as shown

    // the propeller from the front; a blade that points right is just pushing
    line(g, [[cx + r + 4, cy], [w - 14, cy]], {color: C.line, width: 1});
    for (let b = 0; b < now.blades; b++) {
      g.save();
      g.translate(cx, cy); g.rotate((b / now.blades - turn) * 2 * Math.PI);
      g.beginPath(); g.moveTo(0, -3.5); g.bezierCurveTo(r * .3, -r * .14, r * .8, -r * .11, r, -r * .03);
      g.quadraticCurveTo(r * 1.02, r * .05, r * .92, r * .06); g.bezierCurveTo(r * .6, r * .07, r * .3, r * .05, 0, 3.5); g.closePath();
      g.fillStyle = C.know; g.fill();
      g.restore();
    }
    dot(g, cx, cy, r * .13, C.know, C.bg);
    g.save();
    g.globalAlpha = Math.max(0, 1 - since * 4);
    dot(g, cx + r + 5, cy, 6, C.hear);
    g.restore();

    // the push as it travels away: 120 pixels a second, whatever the note
    const pts = [], step = clamp(2 / wide, .4, 1.5);         // fine enough for every peak to reach its full height
    for (let x = x0; x <= w - 14; x += step) pts.push([x, cy - push(passed - (x - x0) / 120 * wide) * H * .34]);
    line(g, pts, {color: C.hear, width: 2.5});
    text(g, 'one push for each blade', w - 14, 22, {size: 12, color: C.hear, align: 'right'});

    // the notes inside it
    const L = {x: 16, w: w - 32, y: hh - 34, h: hh * .27}, top = 640, X = f => L.x + f / top * L.w;
    line(g, [[L.x, L.y], [L.x + L.w, L.y]], {color: C.line, width: 1});
    text(g, 'The notes inside it, Hz', L.x, L.y - L.h - 16, {size: 12, color: C.soft});
    let free = -99;
    PARTS.forEach((a, i) => {
      const f = note() * (i + 1), x = X(f);
      if (f > top) return;
      line(g, [[x, L.y], [x, L.y - L.h * a]], {color: C.hear, width: 5, alpha: i ? .62 : 1});
      if (x - free > 36 && x < w - 24) { text(g, f.toFixed(0), x, L.y + 8, {size: 12, color: i ? C.soft : C.hear, bold: !i, align: 'center', base: 'top'}); free = x; }
    });
    tone?.set(note());
  }

  const which = choice({label: 'Settings that would give the note of', value: '1', options: [['1', 'Plane 1'], ['2', 'Plane 2'], ['3', 'Plane 3']], change: i => set(FITS[i])});
  const blades = slider({label: 'Blades', min: 2, max: 6, step: 1, value: now.blades, kind: 'know', change: a => set({blades: a})});
  const turns = slider({label: 'Turns a minute', min: 1000, max: 2800, step: 5, value: now.turns, kind: 'know', write: a => a.toLocaleString('en-GB'), change: a => set({turns: a})});
  const hear = listen('Hear it', () => { tone = hold({done: () => { tone = null; }}); tone.set(note()); });
  const sum = readout('The note', 'hear');
  root.append(h('div', {class: 'readouts'}, sum), row(which, hear, pausing(s)), row(blades, turns));

  function set(change) {
    Object.assign(now, change);
    blades.value = now.blades; turns.value = now.turns;
    which.value = Object.keys(FITS).find(i => FITS[i].blades === now.blades && FITS[i].turns === now.turns) ?? '';
    sum.set(`${note().toFixed(0)} Hz`, `${now.blades} blades × ${now.turns.toLocaleString('en-GB')} turns ÷ 60 seconds`);
    s.say(`A propeller with ${now.blades} blades at ${now.turns} turns a minute pushes the air ${note().toFixed(0)} times a second.`);
    tone?.set(note());
    s.redraw();
  }
  set({});
  watch(box, 0, on => { if (!on) tone?.stop(); });
}
