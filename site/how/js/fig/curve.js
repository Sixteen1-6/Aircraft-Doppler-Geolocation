// One pass, four numbers. Left: pitch against time. Right: the same moment seen from above.
import {stage, calm, C, text, line, dot, plane, pin, axes, arrow, ticks} from '../lib/stage.js';
import {row, slider, choice, button, tries, readout, h, live, pausing} from '../lib/ui.js';
import {pass, limits, slope, fitPass, clamp, mix, ease, median} from '../lib/physics.js';
import {glide, listen} from '../lib/sound.js';
import {json} from '../lib/data.js';

export default async function mount(root) {
  const {planes} = await json('planes.json');
  const now = {v: 100, d: 2500, f0: 120, tc: 0}, invented = {...now};
  let real = null, tween = 0;

  // The two real curves, with the time counted from their middle.
  const heard = planes.slice(0, 2).map((p, i) => {
    const pts = p.heard.map(([t, f]) => [t - p.closest, f]), fit = fitPass(pts, {v: 110, d: 4000, f0: median(pts.map(q => q[1])), tc: -10});
    return {...p, pts, fit, name: `Plane ${i + 1}, a ${p.name}`};
  });

  const box = h('div');
  root.classList.add('hold');                                 // on a phone the picture stays in view above the sliders
  root.append(box);
  const s = stage(box, {ratio: 2.05, narrow: .74, auto: true, draw, label: 'Left, the pitch of a passing plane against time. Right, the plane and the microphone from above.'});
  const span = () => real ? [real.pts[0][0] - 4, real.pts.at(-1)[0] + 4] : [-60, 60];
  const SPEED = 6;                                            // the picture runs six times faster than life

  function draw(g, w, h, t) {
    const small = w < 560, L = {x: 46, y: 34, w: small ? w - 62 : w * .58 - 46, h: small ? h * .52 - 60 : h - 82};
    const M = small ? {x: 0, y: h * .54, w, h: h * .46} : {x: w * .62, y: 0, w: w * .38, h};
    const tr = span(), fr = real ? [Math.min(...real.pts.map(p => p[1])) - 9, Math.max(...real.pts.map(p => p[1])) + 9] : [55, Math.max(230, limits(now)[0] + 14)];
    if (!real) { const u = 24 / L.h; fr[0] = Math.min(55, (limits(now)[1] - u * fr[1]) / (1 - u)); }        // room for words under the lowest pitch
    const {X, Y} = axes(g, {...L, tr, fr, yName: 'Pitch, Hz', fx: x => `${x > 0 ? '+' : x < 0 ? '−' : ''}${Math.abs(x)} s`, xs: ticks(tr[0], tr[1], small ? 3 : Math.min(7, L.w / 75)).filter(x => x > tr[0] + 6 && x < tr[1] - 6)});
    const curve = [];
    for (let i = 0; i <= 240; i++) { const x = mix(tr[0], tr[1], i / 240); curve.push([x, pass(x, now).f]); }
    const at = calm.matches ? now.tc + 9 : tr[0] + (t * SPEED) % (tr[1] - tr[0]), here = pass(at, now);             // standing still: a moment in the fall

    if (!real) {                                              // the two ends and the own note
      const [hi, lo] = limits(now);
      for (const [f, words, up] of [[hi, `long before: ${hi.toFixed(0)} Hz`, true], [lo, `long after: ${lo.toFixed(0)} Hz`, false]]) {
        const y = clamp(Y(f), L.y, L.y + L.h);
        line(g, [[L.x, y], [L.x + L.w, y]], {color: C.hear, width: 1, dash: [3, 5]});
        text(g, words, up ? L.x + L.w - 4 : L.x + 8, up ? y - 7 : y + 17, {color: C.hear, align: up ? 'right' : 'left', halo: C.bg});
      }
    } else for (const [a, f] of real.pts) dot(g, X(a), Y(f), 2.3, C.hear);
    g.save();
    g.beginPath(); g.rect(L.x, L.y, L.w, L.h); g.clip();
    line(g, curve, {X, Y, color: C.you, width: 3});
    g.restore();
    dot(g, X(at), clamp(Y(here.f), L.y, L.y + L.h), 6, C.you, C.ink);

    // from above: 1 km is the same length whatever the sliders say
    g.save();
    g.beginPath(); g.rect(M.x, M.y, M.w, M.h); g.clip();
    g.fillStyle = C.sea; g.fillRect(M.x, M.y, M.w, M.h);
    const k = Math.min(M.w / 13000, (M.h - 104) / 8200), cx = M.x + M.w / 2;
    const my = M.y + Math.min(M.h - 26, (M.h + 80 + 9000 * k) / 2), py = my - now.d * k, each = 2000 * k < 40 ? 4 : 2;
    g.strokeStyle = C.faint; g.lineWidth = 1;
    for (let r = 2; r <= 10; r += 2) { g.beginPath(); g.arc(cx, my, r * 1000 * k, 0, 7); g.stroke(); }
    for (let r = each; r < 9; r += each) {
      const a = r * 1000 * k;
      if (a > 84 && a < M.w / 2 - 20) text(g, `${r} km`, cx + a, my + 17, {size: 12, color: C.soft, align: 'center', halo: C.sea});       // beside the words under the pin
    }
    const px = cx + (at - now.tc) * now.v * k, sx = cx + (here.sent - now.tc) * now.v * k;
    line(g, [[M.x, py], [M.x + M.w, py]], {color: C.know, width: 1.5, alpha: .55});
    line(g, [[cx, my], [cx, py]], {color: C.you, width: 2, dash: [5, 5]});
    line(g, [[cx, my], [sx, py]], {color: C.hear, width: 2});
    plane(g, sx, py, Math.PI / 2, {size: 26, alpha: .35});
    plane(g, px, py, Math.PI / 2, {size: 34});
    const dx = clamp(now.v * k * 14, 22, 90);
    if (px + 24 + dx < M.x + M.w) arrow(g, px + 22, py, px + 22 + dx, py, {color: C.know});
    pin(g, cx, my, {});
    text(g, `closest: ${(now.d / 1000).toFixed(1)} km`, cx, my + 17, {color: C.you, bold: true, align: 'center', halo: C.sea});
    if (here.sent > at - 60 && sx > M.x + 20 && sx < M.x + M.w - 20) text(g, `you hear it from here, ${(at - here.sent).toFixed(0)} s late`, clamp(sx, M.x + 112, M.x + M.w - 112), Math.min(py - 24, my - 46), {size: 12, color: C.hear, align: 'center', halo: C.sea});
    g.restore();
    if (!small) { g.fillStyle = C.bg; g.fillRect(M.x - 2, 0, 2, h); }
    text(g, 'From above', M.x + 14, M.y + 24, {color: C.soft});
  }

  // ---- controls
  const v = slider({label: 'Speed', min: 40, max: 200, step: 1, value: now.v, write: x => `${x} m/s`, change: x => set({v: x}), kind: 'know'});
  const d = slider({label: 'Closest distance', min: 300, max: 9000, step: 50, value: now.d, write: x => `${(x / 1000).toFixed(1)} km`, change: x => set({d: x}), kind: 'you'});
  const f0 = slider({label: 'The plane’s own note', min: 80, max: 150, step: .5, value: now.f0, write: x => `${x.toFixed(0)} Hz`, change: x => set({f0: x}), kind: 'hear'});
  const tc = slider({label: 'Moment it is closest', min: -40, max: 20, step: .5, value: 0, write: x => `${x > 0 ? '+' : x < 0 ? '−' : ''}${Math.abs(x).toFixed(0)} s`, change: x => set({tc: x}), kind: 'you'});
  const total = readout('The whole fall', 'hear'), steep = readout('Steepest part', 'hear'), off = readout('Off the points by', 'you');
  const fit = button('Let the computer fit it', () => to(real.fit), {main: true});
  const which = choice({label: 'Which plane', value: '-1', options: [['-1', 'An invented one'], ['0', 'Real: plane 1'], ['1', 'Real: plane 2']], change: i => pick(+i)});
  const hear = listen('Hear it', () => {
    const [a, b] = span(), pts = [];
    for (let i = 0; i <= 120; i++) { const x = mix(a, b, i / 120), p = pass(x, now); pts.push([i / 120 * (b - a) / 12, 2 * p.f, clamp(1500 / p.r, .12, 1) ** .5]); }
    glide(pts);
  });
  const ideas = tries([
    ['Same speed, twice the distance', () => { pick(-1); to({...now, d: Math.min(9000, now.d * 2)}); }],
    ['Same distance, half the speed', () => { pick(-1); to({...now, v: Math.max(40, now.v / 2)}); }],
    ['Fit a real plane yourself', () => pick(0)],
  ]);
  const note = h('figcaption', {'aria-live': 'polite'}), tell = words => { if (note.textContent !== words) note.textContent = words; };
  root.append(row(which, hear, pausing(s), fit), row(v, d, f0, tc), h('div', {class: 'readouts'}, total, steep, off), ideas, note);

  function set(change) {
    cancelAnimationFrame(tween);
    Object.assign(now, change);
    if (!real) Object.assign(invented, now);
    show();
  }
  function to(goal, ms = 900) {                                // slide the numbers over, so the eye can follow
    cancelAnimationFrame(tween);
    const from = {...now}, t0 = performance.now();
    const step = t => {
      const u = ease(clamp((t - t0) / ms, 0, 1));
      for (const k of ['v', 'd', 'f0', 'tc']) now[k] = mix(from[k], goal[k], u);
      if (!real) Object.assign(invented, now);
      show();
      if (u < 1) tween = requestAnimationFrame(step);
    };
    tween = requestAnimationFrame(step);
  }
  function pick(i) {
    which.value = String(i);
    const was = real;
    real = heard[i] || null;
    if (real && was !== real) Object.assign(now, {v: 95, d: 3000, f0: 118, tc: 0});
    if (!real && was) Object.assign(now, invented);
    show();
  }
  function show() {
    v.value = now.v; d.value = now.d; f0.value = now.f0; tc.value = now.tc;
    tc.hidden = fit.hidden = off.hidden = !real;
    total.hidden = steep.hidden = !!real;
    const [hi, lo] = limits(now);
    total.set(`${(hi - lo).toFixed(0)} Hz`, 'set by the speed');
    steep.set(`${(-slope(now)).toFixed(1)} Hz a second`, 'the closer, the steeper');
    if (real) {
      const miss = Math.sqrt(median(real.pts.map(([t, f]) => (f - pass(t, now).f) ** 2)));
      off.set(`${miss.toFixed(1)} Hz`, miss < .8 ? 'That fits.' : miss < 3 ? 'Close.' : 'Keep going.');
      const near = Math.abs(now.v / real.fit.v - 1) < .04 && Math.abs(now.d / real.fit.d - 1) < .08;
      tell(near
        ? `The curve alone says ${now.v.toFixed(0)} m/s and ${(now.d / 1000).toFixed(1)} km. The flight data for ${real.name}, says ${real.speed.toFixed(0)} m/s and ${(real.d / 1000).toFixed(1)} km.${real === heard[1] ? ' The distance is a little off because this plane was slowing down and coming down, and the line drawn here is for steady flight.' : ''}`
        : `Blue: the pitch measured in the recording as ${real.name}, flew by. Pink: what your four numbers predict.`);
    } else tell('An invented plane, flying straight and level. The picture runs six times faster than life, and “Hear it” plays the note twelve times faster and an octave higher.');
    s.say(`Left, the pitch of a passing plane against time. It falls from ${hi.toFixed(0)} to ${lo.toFixed(0)} hertz, by up to ${(-slope(now)).toFixed(1)} hertz a second. Right, the plane and the microphone from above.`);
    live(root, {speed: `${now.v.toFixed(0)} m/s`, distance: `${(now.d / 1000).toFixed(1)} km`});
    s.redraw();
  }
  show();
}
