// Why "closest" means "at a right angle": the plane on its path, the direction to you, and what is left of its speed
// in that direction. An invented plane, flying straight and level.
import {stage, C, text, line, arrow, plane, pin} from '../lib/stage.js';
import {readout, h} from '../lib/ui.js';
import {clamp, SOUND} from '../lib/physics.js';

const SPEED = 100, FAR = 3000, REACH = 4300;                  // m/s, m to the side, m of path shown either way

export default function mount(root) {
  let along = -2400;                                           // where the plane is, m past the closest point
  const box = h('div');
  root.append(box);
  const label = 'A plane on a straight path and the direction to the microphone. When the two are at a right angle, the plane is at its closest.';
  const s = stage(box, {ratio: 2, narrow: root.clientWidth < 440 ? 1.58 : 1.88, draw, label});
  let k = 1, y0 = 0;

  function draw(g, w, h) {
    k = Math.min(w / (2 * REACH), (h - 104) / FAR);
    y0 = 68;
    const X = m => w / 2 + m * k, my = y0 + FAR * k, px = X(along), n = Math.hypot(along, FAR);
    line(g, [[0, y0], [w, y0]], {color: C.know, width: 1.5, alpha: .55});
    line(g, [[X(0), y0], [X(0), my]], {color: C.you, width: 1.5, dash: [3, 5], alpha: .8});
    line(g, [[X(0) - 11, y0], [X(0) - 11, y0 + 11], [X(0), y0 + 11]], {color: C.you, width: 1.5});
    if (Math.abs(along) > 60) line(g, [[px, y0], [X(0), y0]], {color: C.you, width: 7, alpha: .55});       // how far there is still to go
    line(g, [[px, y0], [X(0), my]], {color: C.you, width: 2.5});
    const arm = Math.min(74, w * .16), side = along < 0 ? -1 : 1;
    arrow(g, px, y0, px + arm, y0, {color: C.know, width: 2.5, head: 10});
    text(g, 'u', Math.min(px + arm + 8, w - 16), y0 - 8, {size: 15, bold: true, halo: C.bg});
    const a = Math.atan2(FAR, -along), r = 40;                 // the angle between the flight and the way to you
    g.save();
    g.strokeStyle = C.ink; g.lineWidth = 1.5;
    g.beginPath(); g.arc(px, y0, r, 0, a); g.stroke();
    g.restore();
    text(g, `${(a * 180 / Math.PI).toFixed(0)}°`, px + Math.cos(a / 2) * (r + 9), y0 + Math.sin(a / 2) * (r + 9) + 5, {bold: true, halo: C.bg});
    plane(g, px, y0, Math.PI / 2, {size: 38});
    pin(g, X(0), my, {});
    text(g, 'you, at x', X(0) - 18 * side, my - 10, {color: C.you, bold: true, align: side < 0 ? 'left' : 'right', halo: C.bg});
    const words = Math.abs(along) < 60 ? 'level with you' : `${(Math.abs(along) / 1000).toFixed(1)} km ${along < 0 ? 'still to go' : 'too far on'}`;
    text(g, words, clamp((px + X(0)) / 2, 80, w - 80), y0 - 32, {color: C.you, bold: true, align: 'center', halo: C.bg});
    text(g, `R = ${(n / 1000).toFixed(1)} km`, (px + X(0)) / 2 + 14 * side, (y0 + my) / 2 + 16, {color: C.you, bold: true, align: side < 0 ? 'right' : 'left', halo: C.bg});
    text(g, 'Drag the plane', 14, h - 14, {size: 12, color: C.soft});
  }
  const growing = readout('The distance is', 'you'), note = readout('Its sound arrives with', 'hear');
  root.append(h('div', {class: 'readouts'}, growing, note));
  const show = () => {
    const rate = SPEED * along / Math.hypot(along, FAR), pitch = 1 / (1 + rate / SOUND);
    growing.set(Math.abs(rate) < .5 ? 'standing still' : `${rate < 0 ? 'shrinking' : 'growing'} by ${Math.abs(rate).toFixed(0)} m/s`, `of the plane’s ${SPEED} m/s`);
    if (Math.abs(pitch - 1) < .002) note.set('its own note', 'exactly at the right angle');
    else note.set(`${pitch.toFixed(2)} times its own note`, along < 0 ? 'higher while it is coming' : 'lower once it has passed');
  };
  s.handle({
    at: () => [s.w / 2 + along * k, y0], label: 'The plane on its path', hint: true, size: 56,
    value: () => `${(Math.abs(along) / 1000).toFixed(1)} km ${along < 0 ? 'before' : 'past'} the closest point, the distance is ${growing.querySelector('b').textContent}`,
    move: x => { along = clamp((x - s.w / 2) / k, -REACH * .93, REACH * .62); if (Math.abs(along) < 70) along = 0; show(); },
    nudge: (dx, dy, big) => { along = clamp(along + (dx || -dy) * (big ? 1000 : 100), -REACH * .93, REACH * .62); show(); },
  });
  show();
}
