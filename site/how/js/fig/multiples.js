// One plane, several lines: plane 1 between 18 and 600 Hz, with a ladder whose rungs are the multiples of one note.
import {stage, calm, C, text, line, dot, axes, colour} from '../lib/stage.js';
import {row, toggle, h} from '../lib/ui.js';
import {at, clamp, clock} from '../lib/physics.js';
import {glide, listen} from '../lib/sound.js';
import {json, picture} from '../lib/data.js';

export default async function mount(root) {
  const [{planes: [plane]}, pic] = await Promise.all([json('planes.json'), picture('wide.webp')]), look = colour(pic.px, pic.w, pic.h);
  const heard = plane.heard, near4 = i => heard.slice(Math.max(0, i - 4), i + 5), mean = v => v.reduce((a, b) => a + b) / v.length;
  const lowest = {t: heard.map((_, i) => mean(near4(i).map(p => p[0]))), g: heard.map((_, i) => mean(near4(i).map(p => p[1])))}, note = t => at(lowest, t);      // as measured, smoothed
  const START = 2064, END = 2200;                             // after that the line is too faint to trust
  let t = 2140, f = note(2140), whole = false, ride = 0, B = null;

  /** How bright the picture is around a time and a pitch: the brightest row within some hertz, over a few columns (dB). */
  const bright = (s, p, near) => {
    let sum = 0;
    for (let i = -3; i <= 3; i++) { let best = 0; for (let j = -near; j <= near; j++) best = Math.max(best, pic.dB(s + i * .4, p + j)); sum += best; }
    return sum / 7;
  };
  const rungs = () => [1, 2, 3, 4].filter(k => k * f < 590).map(k => ({p: k * f, on: bright(t, k * f, 2 + k) > 5 + .2 * k}));      // 19 of 20 random places are darker

  const box = h('div');
  root.append(box);
  const s = stage(box, {ratio: 1.3, narrow: .95, draw, label: 'Plane 1 up to 600 hertz: three lines that fall together, at one, two and three times the same note.'});
  function draw(g, w, hh) {
    const small = w < 560, P = {x: 42, y: 34, w: w - 58, h: hh - 70};
    g.imageSmoothingQuality = 'high';
    g.drawImage(look, P.x, P.y, P.w, P.h);
    B = axes(g, {...P, tr: pic.t, fr: pic.f, ys: [100, 200, 300, 400, 500, 600], xs: [2040, 2100, 2160, 2220], fx: clock, yName: 'Pitch, Hz', grid: false});
    const all = rungs(), x = B.X(t), side = x + 118 > P.x + P.w ? -1 : 1, words = [x, x + side * 80].sort((a, b) => a - b);
    if (whole) {                                              // brightens the dark around the lines and leaves the lines white
      const pts = Array.from({length: (END - START) / 2 + 1}, (_, i) => [START + 2 * i, note(START + 2 * i)]);
      g.save();
      g.beginPath(); g.rect(P.x, P.y, P.w, P.h); g.clip();
      g.globalCompositeOperation = 'lighter';
      for (let k = 1; k <= 4; k++) line(g, pts, {X: B.X, Y: v => B.Y(k * v), width: small ? 11 : 15, color: '#1d4a86'});
      g.restore();
      const end = B.X(END) + 12, free = y => words[0] > end + 30 || words[1] < end || all.every(r => Math.abs(B.Y(r.p) - y) > 16);
      for (let k = 1; k <= 4; k++) if (free(B.Y(k * note(END)))) text(g, `${k} ×`, end, B.Y(k * note(END)), {bold: true, base: 'middle', halo: C.bg});
    }
    line(g, [[x, B.Y(all[0].p)], [x, B.Y(all.at(-1).p)]], {width: 1.5, alpha: .7});
    all.forEach(({p, on}, i) => {
      line(g, [[x - 11, B.Y(p)], [x + 11, B.Y(p)]], {width: 1.5, alpha: .7});
      dot(g, x, B.Y(p), i ? 6 : 8, on ? C.ink : C.bg, C.ink);
      const sum = i ? `${i + 1} × ${f.toFixed(0)}` : `${f.toFixed(0)} Hz`;
      text(g, sum, x + side * 18, B.Y(p), {base: 'middle', align: side > 0 ? 'left' : 'right', bold: on, size: small ? 12 : 13, halo: C.bg});
    });
  }
  s.handle({
    at: () => B ? [B.X(t), B.Y(f)] : [0, 0], label: 'The lowest rung of the ladder', hint: true, value: () => `${f.toFixed(0)} hertz at ${clock(t)}`,
    move: (x, y) => { ride++; t = clamp(B.T(x), pic.t[0] + 3, pic.t[1] - 3); f = clamp(B.F(y), 60, 200); tell(); },
    nudge: (dx, dy, big) => { ride++; t = clamp(t + dx * (big ? 10 : 2), pic.t[0] + 3, pic.t[1] - 3); f = clamp(f - dy * (big ? 10 : 1), 60, 200); tell(); },
  });
  const say = h('figcaption', {'aria-live': 'polite'});
  function tell() {
    const on = rungs().filter(r => r.on).length, near = Math.abs(f - note(t)) < 2.5;
    const now = near && on > 1 ? `${['', '', 'Two', 'Three', 'All four'][on]} rungs sit on bright lines at once. That is no accident: this is the note of plane 1 at this moment.`
      : near ? 'The lowest rung is on the plane’s line. At this moment the higher ones are too faint to see.'
        : on ? 'Something bright lies at one rung, but not at the others. One line alone could be anything.'
          : 'Nothing bright at any rung. Bring the ladder back to the line, and they light up together.';
    if (say.textContent !== now) say.textContent = now;
  }
  const play = timbre => () => {                               // the measured fall, sixteen times faster and an octave up, and the ladder rides along
    const pts = [], mine = ++ride, t0 = performance.now() + 60;
    for (let q = START; q <= END; q += 2) pts.push([(q - START) / 16, 2 * note(q), .35 + .65 * Math.exp(-(((q - plane.closest) / 45) ** 2))]);
    glide(pts, {timbre, done: () => { if (ride === mine) { ride++; tell(); } }});
    if (calm.matches) return;
    say.textContent = 'The ladder rides along with the sound. All four rungs come down together.';
    const go = now => { if (ride !== mine) return; t = clamp(START + (now - t0) * .016, START, END); f = note(t); s.redraw(); if (t < END) requestAnimationFrame(go); else tell(); };
    requestAnimationFrame(go);
  };
  root.append(row(listen('Hear the lowest line alone', play('pure')), listen('Hear all of them', play('propeller')),
    toggle({label: 'Show where the lines run', change: v => { whole = v; s.redraw(); }})), say,
  h('figcaption', {}, 'The curve is the real one of plane 1, played sixteen times faster and an octave higher. The tone itself is made up.'));
  tell();
}
