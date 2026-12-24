// The page hums while its reader scrolls. The sound stands still at the foot of the page and the reader moves, so the note
// is f = f₀ (1 + v/c), with v the speed of the scrolling. Real sound would be much too fast to notice a thumb: here it
// covers only C pixels a second. The strip under the switch shows the same waves as ticks. main.js loads this file when
// the switch is used for the first time.
import {hold} from './lib/sound.js';
import {C as INK, calm, stage} from './lib/stage.js';
import {clamp} from './lib/physics.js';

const OWN = 220, C = 3000, WAVES = 20, PACE = 110;                  // hertz; pixels a second; waves to a tick; pixels a second of the strip
const others = document.getElementsByClassName('listen on');        // buttons whose sound is playing (listen() in lib/sound.js)
let on = false, note = null, last = 0, y = 0, speed = 0, v = 0, loud = 0;

// ---- the strip: the last few seconds, new ticks come in at the right
const ticks = [];
let ran = 0, part = 0;                                             // how far the strip has run; how much of the next tick has arrived
const box = document.querySelector('.ticks'), strip = box && stage(box, {ratio: 'auto', narrow: 'auto', draw(g, w, h) {
  while (ticks.length && ran - ticks[0][0] > w) ticks.shift();
  while (!ticks.length || ran - ticks[0][0] < w) ticks.unshift([ticks.length ? ticks[0][0] - PACE * WAVES / OWN : ran, 0]);      // before the start: its own note, silent
  g.fillStyle = INK.hear;
  for (const [x, a] of ticks) { g.globalAlpha = .38 + .62 * a; g.fillRect(w - ran + x - 1.6, 0, 1.6, h); }
  g.globalAlpha = 1;
}});

function step(now) {
  if (!note) return;                                               // switched off, or another sound has begun
  const dt = last ? Math.max(.001, (now - last) / 1000) : .016, way = scrollY - y, k = 1 - Math.exp(-dt / .045);
  last = now; y += way;
  speed += ((Math.abs(way) > innerHeight ? 0 : way / dt) - speed) * k;      // a link jumps: nobody moved there
  v += (speed - v) * k;
  const f = OWN * (1 + clamp(v / C, -1 / 3, 1 / 2)), want = Math.min(1, Math.abs(v) / 500);         // at most a fifth up or down
  loud += (want - loud) * (1 - Math.exp(-dt / (want > loud ? .04 : .3)));
  note.set(f, loud);
  if (strip && !calm.matches) {
    ran += PACE * dt;
    part += f / WAVES * dt;
    while (part >= 1) { part--; ticks.push([ran - part * PACE * WAVES / f, loud]); }
    strip.redraw();
  }
  if (loud > .02 || want > .02) requestAnimationFrame(step); else note.stop();
}

function begin(first = 0) {
  if (note || others.length || document.hidden) return;            // it gives way to every other sound
  note = hold({volume: .17, done: () => { note = null; }});
  y = scrollY; last = speed = v = 0; loud = first;
  requestAnimationFrame(step);
}
addEventListener('scroll', () => { if (on) begin(); }, {passive: true});
document.addEventListener('visibilitychange', () => { if (document.hidden) note?.stop(); });

/** Switches it on or off. On: its own note is heard once, and fades. */
export default to => { on = to; if (on) begin(1); else note?.stop(); };
