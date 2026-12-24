// One pass, four numbers. Left: pitch against time. Right: the same moment seen from above.
import {stage, calm, C, text, line, dot, plane, pin, axes, arrow} from '../lib/stage.js';
import {row, slider, choice, button, tries, readout, says, tells, h, pausing} from '../lib/ui.js';
import {SOUND, pass, limits, slope, fitPass, clamp, mix, ease, median} from '../lib/physics.js';
import {glide, listen} from '../lib/sound.js';
import {json} from '../lib/data.js';

// The four numbers: speed, closest distance, the plane's own note, and the moment it is heard closest (0 on the axis).
const BASE = {v: 100, d: 2500, f0: 120, mid: 0};              // the invented plane
const START = {v: 80, d: 3000, f0: 112, mid: 8};              // where the fit of a real plane begins
const SPEED = 6, FASTER = 12;                                 // how much faster than life the picture runs, and the sound
// With a real plane: what is wrong with the pink line, and what would help. First if the number is too small, then if too large.
const ADVICE = {
  v: [['The blue points fall further', 'more speed'], ['The blue points fall less far', 'less speed']],
  d: [['The pink line falls too steeply', 'further away'], ['The pink line falls too gently', 'closer']],
  f0: [['The pink line lies too low', 'a higher own note'], ['The pink line lies too high', 'a lower own note']],
  mid: [['The pink line comes too early', 'a later moment'], ['The pink line comes too late', 'an earlier moment']],
};

const flight = q => ({v: q.v, d: q.d, f0: q.f0, tc: q.mid - q.d / SOUND});       // the plane itself is closest before: its sound needs that long
const curve = (q, [a, b], n = 240) => Array.from({length: n + 1}, (_, i) => { const x = mix(a, b, i / n); return [x, pass(x, flight(q)).f]; });
const miss = (pts, q) => median(pts.map(([t, f]) => Math.abs(f - pass(t, flight(q)).f)));
const fall = q => { const [hi, lo] = limits(q); return hi - lo; };
// Numbers with their units, never parted at the end of a line.
const far = m => `${(m / 1000).toFixed(1)}\u00a0km`, fast = v => `${v.toFixed(0)}\u00a0m/s`, hz = f => `${f.toFixed(0)}\u00a0Hz`;

export default async function mount(root) {
  const {planes} = await json('planes.json'), now = {...BASE};
  // The two real curves. Their time counts from the moment the sound alone says the plane is heard closest.
  const heard = planes.slice(0, 2).map((p, i) => {
    const raw = p.heard.map(([t, f]) => [t - p.closest, f]), {v, d, f0, tc} = fitPass(raw, {v: 110, d: 4000, f0: median(raw.map(q => q[1])), tc: -10});
    const pts = raw.map(([t, f]) => [t - tc - d / SOUND, f]), hz = pts.map(q => q[1]), fit = {v, d, f0, mid: 0};
    return {...p, pts, fit, best: miss(pts, fit), fr: [Math.min(...hz) - 9, Math.max(...hz) + 9], name: `plane ${i + 1}, a ${p.name.replace('-', '-\u2060')}`};           // no line break in PC-12
  });
  let real = null, before = null, moved = '', fresh = true, last = 0, tween = 0, ride = null, off = 0, advice = null, A = null, B = null;

  const box = h('div');
  root.classList.add('hold');                                 // on a phone the picture stays in view above the sliders
  root.append(box);
  const s = stage(box, {ratio: 2.05, narrow: .74, auto: true, draw});
  const span = () => real ? [real.pts[0][0] - 4, real.pts.at(-1)[0] + 4] : [-60, 60];
  const fits = () => real && off < real.best + .4;

  function draw(g, w, hh, t) {
    const small = w < 560, L = {x: 46, y: 34, w: small ? w - 62 : w * .58 - 46, h: small ? hh * .52 - 60 : hh - 82};
    const M = small ? {x: 0, y: hh * .54, w, h: hh * .46} : {x: w * .62, y: 0, w: w * .38, h: hh};
    const tr = span(), [hi, lo] = limits(now), fr = real ? real.fr : [55, Math.max(230, hi + 14)];
    if (!real) { const u = 24 / L.h; fr[0] = Math.min(55, (lo - u * fr[1]) / (1 - u)); }        // room for words under the lowest pitch
    const step = [20, 30, 50].find(q => q * L.w / (tr[1] - tr[0]) > 74) || 100, xs = [-3, -2, -1, 0, 1, 2, 3].map(i => i * step);
    const {X, Y} = A = axes(g, {...L, tr, fr, yName: 'Pitch, Hz', fx: x => x ? `${x > 0 ? '+' : '−'}${Math.abs(x)} s` : 'heard closest', xs: xs.filter(x => x > tr[0] + 6 && x < tr[1] - 6)});
    const at = ride ? Math.min(tr[1], tr[0] + (performance.now() - ride) / 1000 * FASTER) : calm.matches ? 8 : tr[0] + (t * SPEED) % (tr[1] - tr[0]);
    const you = curve(now, tr), here = pass(at, flight(now));

    if (!real) {                                              // the two ends and the own note
      for (const [f, words, up] of [[hi, 'long before', true], [now.f0, 'its own note', true], [lo, 'long after', false]]) {
        const y = clamp(Y(f), L.y, L.y + L.h);
        line(g, [[L.x, y], [L.x + L.w, y]], {color: C.hear, width: 1, dash: [3, 5]});
        text(g, `${words}: ${hz(f)}`, up ? L.x + L.w - 4 : L.x + 8, y + (up ? -7 : 17), {color: C.hear, align: up ? 'right' : 'left', halo: C.bg});
      }
    } else for (const [a, f] of real.pts) dot(g, X(a), Y(f), 2.3, C.hear);
    g.save();
    g.beginPath(); g.rect(L.x, L.y, L.w, L.h); g.clip();
    if (before) line(g, curve(before, tr), {X, Y, color: C.you, width: 2, alpha: .45});
    line(g, you, {X, Y, color: C.you, width: 3});
    g.restore();
    if (before) {                                             // its name, where the two lines are furthest apart
      const old = curve(before, tr), gap = i => Y(you[i][1]) - Y(old[i][1]);
      let i = 48;
      for (let k = 48; k <= 192; k++) if (Math.abs(gap(k)) > Math.abs(gap(i))) i = k;
      const up = gap(i) > 0;
      if (Math.abs(gap(i)) > 18) text(g, 'before', X(old[i][0]) + (up ? 7 : -7), Y(old[i][1]) + (up ? -7 : 17), {size: 12, color: '#d57fa8', align: up ? 'left' : 'right', halo: C.bg});
    }
    if (real) dot(g, X(now.mid), Y(now.f0), 5, C.bg, C.you);
    dot(g, X(at), clamp(Y(here.f), L.y, L.y + L.h), 6, C.you, C.ink);
    if (real) {
      const x = L.x + L.w - 2, words = fits() ? 'That fits.' : [off < 2 ? 'Close.' : '', advice ? small ? `Try ${advice[1]}.` : `${advice[0]}: ${advice[1]}.` : ''].filter(Boolean).join(' ');
      text(g, `Off by ${off.toFixed(1)} Hz`, x, L.y + 2, {size: small ? 21 : 25, head: true, color: C.you, align: 'right', base: 'top', halo: C.bg});
      text(g, words, x, L.y + (small ? 29 : 36), {size: small ? 13 : 14, align: 'right', base: 'top', halo: C.bg});
    }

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
    B = {cx, my, k};
    const {tc} = flight(now), px = cx + (at - tc) * now.v * k, sx = cx + (here.sent - tc) * now.v * k;
    line(g, [[M.x, py], [M.x + M.w, py]], {color: C.know, width: 1.5, alpha: .55});
    line(g, [[cx, my], [cx, py]], {color: C.you, width: 2, dash: [5, 5]});
    dot(g, cx, py, 5, C.bg, C.you);
    line(g, [[cx, my], [sx, py]], {color: C.hear, width: 2});
    plane(g, sx, py, Math.PI / 2, {size: 26, alpha: .35});
    plane(g, px, py, Math.PI / 2, {size: 34});
    const dx = clamp(now.v * k * 14, 22, 90);
    if (px + 24 + dx < M.x + M.w) arrow(g, px + 22, py, px + 22 + dx, py, {color: C.know});
    pin(g, cx, my, {});
    text(g, `closest: ${far(now.d)}`, cx, my + 17, {color: C.you, bold: true, align: 'center', halo: C.sea});
    if (here.sent > at - 60 && sx > M.x + 20 && sx < M.x + M.w - 20) text(g, `you hear it from here, ${(at - here.sent).toFixed(0)} s late`, clamp(sx, M.x + 112, M.x + M.w - 112), Math.min(py - 24, my - 46), {size: 12, color: C.hear, align: 'center', halo: C.sea});
    g.restore();
    if (!small) { g.fillStyle = C.bg; g.fillRect(M.x - 2, 0, 2, hh); }
    text(g, 'From above', M.x + 14, M.y + 24, {color: C.soft});
  }

  // Two things can be taken by hand: the plane's path on the map, and with a real plane the pink line itself.
  const path = s.handle({
    at: () => B ? [B.cx, B.my - now.d * B.k] : [0, 0], label: 'Path of the plane', hint: true, cursor: 'ns-resize', value: () => `${far(now.d)} away`,
    move: (x, y) => set({d: clamp(Math.round((B.my - y) / B.k / 50) * 50, 300, 9000)}),
    nudge: (dx, dy, big) => set({d: clamp(now.d - (dy || -dx) * (big ? 500 : 50), 300, 9000)}),
  });
  const whole = s.handle({
    at: () => A ? [A.X(now.mid), A.Y(now.f0)] : [0, 0], label: 'The pink line', hint: true, value: () => `${now.f0.toFixed(0)} hertz, ${now.mid.toFixed(0)} seconds after the points`,
    move: (x, y) => set({f0: clamp(A.F(y), 80, 150), mid: A.T(x)}),
    nudge: (dx, dy, big) => set({f0: clamp(now.f0 - dy * (big ? 5 : .5), 80, 150), mid: now.mid + dx * (big ? 5 : .5)}),
  });

  // ---- controls
  const v = slider({label: 'Speed', min: 40, max: 200, step: 1, value: now.v, write: fast, change: x => set({v: x}), kind: 'know'});
  const d = slider({label: 'Closest distance', min: 300, max: 9000, step: 50, value: now.d, write: far, change: x => set({d: x}), kind: 'you'});
  const f0 = slider({label: 'The plane’s own note', min: 80, max: 150, step: .5, value: now.f0, write: hz, change: x => set({f0: x}), kind: 'hear'});
  const tc = slider({label: 'The plane is closest', min: -40, max: 0, step: .5, value: 0, write: x => x > -.5 ? 'as you hear it' : `${(-x).toFixed(0)} s before you hear it`,
    change: x => set({mid: x + now.d / SOUND}), kind: 'you'});
  const total = readout('The whole fall', 'hear'), steep = readout('Fall at its own note', 'hear'), say = says(), more = says();
  const fit = button('Let the computer fit it', () => to(real.fit), {main: true});
  const which = choice({label: 'Which plane', value: '-1', options: [['-1', 'An invented one'], ['0', 'Real: plane 1'], ['1', 'Real: plane 2']], change: i => pick(+i)});
  const hear = listen('Hear it', () => {
    const [a, b] = span(), pts = [], paused = !s.playing;
    for (let i = 0; i <= 120; i++) { const x = mix(a, b, i / 120), p = pass(x, flight(now)); pts.push([i / 120 * (b - a) / FASTER, 2 * p.f, clamp(1500 / p.r, .12, 1) ** .5]); }
    if (!calm.matches) { ride = performance.now() + 60; s.play(); }                              // the point runs along with the sound
    glide(pts, {done: () => { if (ride) { ride = null; s.t = 0; if (paused) s.pause(); } }});
  });
  const from = (k, x) => () => { pick(-1); before = {...BASE}; moved = k; to({...BASE, [k]: x}); };
  const knobs = row(v, d, f0, tc);
  knobs.classList.add('knobs');
  root.append(tells(say, total, steep, more), knobs, row(which, hear, pausing(s), fit), tries([
    ['Same speed, twice the distance', from('d', 2 * BASE.d)],
    ['Same distance, half the speed', from('v', BASE.v / 2)],
    ['Fit a real plane yourself', () => pick(0)],
  ]), h('figcaption', {}, 'The plane flies straight on at a steady speed. Distances count its height too. '
    + 'The picture runs 6 times faster than life, “Hear it” 12 times and an octave higher.'));
  for (const el of [v.input, d.input, f0.input, tc.input, path.el, whole.el]) {       // when something is taken up again, the curve so far stays as a faint line
    el.addEventListener('pointerdown', () => { fresh = true; });
    el.addEventListener('keydown', e => { if (!e.repeat && performance.now() - last > 1500) fresh = true; });
  }

  function set(change) {
    const [k] = Object.keys(change);
    cancelAnimationFrame(tween);
    if (!real && (fresh || k !== moved)) before = {...now};
    fresh = false; moved = k; last = performance.now();
    Object.assign(now, change);
    now.mid = clamp(now.mid, now.d / SOUND - 40, now.d / SOUND);                       // no plane is heard before it has been there
    show();
  }
  function to(goal) {                                         // slide the numbers over, so the eye can follow, and say at the end what that did
    cancelAnimationFrame(tween);
    const start = {...now}, t0 = performance.now();
    const step = t => {
      const u = calm.matches ? 1 : ease(clamp((t - t0) / 900, 0, 1));
      for (const k of Object.keys(goal)) now[k] = mix(start[k], goal[k], u);
      show(u === 1);
      if (u < 1) tween = requestAnimationFrame(step);
    };
    tween = requestAnimationFrame(step);
  }
  function pick(i) {
    cancelAnimationFrame(tween);
    which.value = String(i);
    real = heard[i] || null;
    before = null; fresh = true;
    Object.assign(now, real ? START : BASE);
    show();
  }
  /** Which of the four numbers would help most if it were right. Null when all are close to the best ones. */
  function help() {
    const {fit: q, pts} = real, near = {v: 3, d: .05 * q.d, f0: .4, mid: .8};
    const all = Object.keys(near).filter(k => Math.abs(now[k] - q[k]) > near[k]).map(k => [miss(pts, {...now, [k]: q[k]}), k]).sort((a, b) => a[0] - b[0]);
    return all.length ? ADVICE[all[0][1]][now[all[0][1]] > q[all[0][1]] ? 1 : 0] : null;
  }
  function show(words = true) {
    v.value = now.v; d.value = now.d; f0.value = now.f0; tc.value = now.mid - now.d / SOUND;
    root.classList.toggle('real', !!real);
    tc.hidden = fit.hidden = more.hidden = whole.el.hidden = !real;
    total.hidden = steep.hidden = !!real;
    total.set(hz(fall(now)), `${(100 * fall(now) / now.f0).toFixed(0)} % of its own note, set by the speed`);
    steep.set(`${(-slope(now)).toFixed(slope(now) > -.95 ? 2 : 1)}\u00a0Hz`, 'a second. The closer, the steeper');
    if (real) { off = miss(real.pts, now); advice = help(); }
    if (words) tell();
    s.redraw();
  }
  function tell() {
    const [hi, lo] = limits(now), pair = q => `${fast(q.v)} and ${far(q.d)}`;
    if (!real) say.set(before ? changed() : `This plane flies past at ${fast(now.v)}, ${far(now.d)} away. Its note falls by ${hz(fall(now))}, and most of the fall takes ${(2 * now.d / now.v).toFixed(0)} seconds.`);
    else if (!fits()) { say.set(`Blue: the pitch measured in the recording as ${real.name}, flew by. Pink: what your four numbers predict.`); more.set(''); }
    else {
      const near = Math.abs(now.v / real.fit.v - 1) < .04 && Math.abs(now.d / real.fit.d - 1) < .08;
      say.set(`The curve alone says ${pair(now)}. The flight data for ${real.name}, says ${pair({v: real.speed, d: real.d})}.`);
      more.set(!near ? `Other pairs of speed and distance fit nearly as well. The best one is ${pair(real.fit)}.`
        : real === heard[1] ? 'The distance is a little off because this plane was slowing down and descending. The pink line is for steady flight.'
          : `The plane itself was closest about ${(now.d / SOUND).toFixed(0)} seconds before you hear it closest. Its sound needed that long.`);
    }
    s.say(`Left, the pitch of a passing plane against time. ${real ? `Points measured in the recording, and a line that is off by ${off.toFixed(1)} hertz.`
      : `It falls from ${hi.toFixed(0)} to ${lo.toFixed(0)} hertz.`} Right, the plane and the microphone from above.`);
  }
  /** What the last change did to the invented plane's fall. Most of a fall takes 2 d / v seconds. */
  function changed() {
    const k = fall(now) / fall(before), n = now.d / now.v / (before.d / before.v);
    const long = `the fall takes ${Math.abs(n - 1) < .03 ? 'as long as before' : Math.abs(n - 2) < .06 ? 'twice as long' : Math.abs(n - .5) < .03 ? 'half as long'
      : n > 1 ? `${n.toFixed(1)} times as long` : `only ${(100 * n).toFixed(0)} % of the time`}`;
    if (moved === 'd') return `The note falls by the same ${hz(fall(now))}, but ${long}.`;
    if (moved === 'v') return `The note falls ${k > 1 ? 'further' : k > .44 && k < .53 ? 'only half as far' : 'less far'}, ${hz(fall(now))} in place of ${fall(before).toFixed(0)}, and ${long}.`;
    return `The whole curve moves ${now.f0 < before.f0 ? 'down' : 'up'}. The fall is still ${(100 * fall(now) / now.f0).toFixed(0)} % of the plane’s own note.`;
  }
  show();
}
