// Two planes, each with a small error in its moment and its distance. How big and how long is the spot that is left?
// The ellipse comes from the least squares the text derives, and a cloud of made-up answers checks it.
import {stage, calm, C, text, line, dot, plane, pin} from '../lib/stage.js';
import {row, slider, choice, tries, says, tells, readout, h} from '../lib/ui.js';
import {clamp, random, solve, nearest, ease, mix} from '../lib/physics.js';
import {view, coast, scale} from '../lib/maps.js';
import {json} from '../lib/data.js';
import {pitch} from './springs.js';

const DEG = Math.PI / 180, IN = Math.sqrt(-2 * Math.log(.05));   // an ellipse this many errors wide holds 19 answers of 20
const RING = 4600;                                            // m: how far away the invented planes pass

/** The spot two planes leave. Each measurement is one row: how it changes with the place (east, north) and with the
 *  start of the recording, divided by its usual error. The sum of the rows' squares is the matrix M of the text, and
 *  its inverse V holds the ellipse. dice: four random numbers for every made-up answer.
 *  planes: [{heading, v, at: [east, north] of the closest point, tilt: distance on the map / distance}, …] */
export function spotOf(planes, time, far, open, dice = []) {
  const rows = planes.flatMap(p => {
    const out = Math.hypot(...p.at), [n, m] = p.at.map(x => x / out * p.tilt / far);
    return [[Math.sin(p.heading) / p.v / time, Math.cos(p.heading) / p.v / time, open ? -1 / time : 0], [n, m, 0]];
  });
  const least = [1e-10, 1e-10, open ? 1e-6 : 1], I = [0, 1, 2];  // so that the sum can be solved when both planes say the same
  const M = I.map(i => I.map(j => rows.reduce((s, q) => s + q[i] * q[j], i === j ? least[i] : 0)));
  const V = I.map(i => solve(M, I.map(j => +(i === j))));
  const cloud = dice.map(z => {
    const e = I.map(i => rows.reduce((s, q, k) => s + q[i] * z[k], 0));
    return [0, 1].map(i => V[i][0] * e[0] + V[i][1] * e[1] + V[i][2] * e[2]);
  });
  const [a, b, c] = [V[0][0], V[0][1], V[1][1]], mid = (a + c) / 2, off = Math.hypot((a - c) / 2, b);
  return {long: IN * Math.sqrt(mid + off), wide: IN * Math.sqrt(Math.max(0, mid - off)), turn: Math.atan2(2 * b, a - c) / 2, cloud, start: Math.sqrt(V[2][2])};
}

/** The angle at which the lines of two planes cross, in degrees. */
export function crossing([a, b]) {
  const t = Math.abs(a.heading - b.heading) / DEG % 180;
  return Math.min(t, 180 - t);
}

export default async function mount(root) {
  const [data, {answer}] = await Promise.all([json('planes.json'), json('places.json')]);
  const real = data.planes.slice(0, 2).map((p, i) => {
    const n = nearest(p.track, [0, 0, 5]), at = n.at.slice(0, 2);
    return {name: `plane ${i + 1}`, heading: n.heading, v: n.speed, at, tilt: Math.hypot(...at) / n.d, path: p.track.map(q => [q[1], q[2]])};
  });
  const invented = (name, bearing) => {
    const b = bearing * DEG, at = [RING * Math.sin(b), RING * Math.cos(b)], u = [Math.cos(b), -Math.sin(b)];
    return {name, heading: b + Math.PI / 2, v: 100, at, tilt: 1, path: [-4, 4].map(k => at.map((x, i) => x + k * 5000 * u[i]))};
  };
  const now = {real: false, bearing: 90, time: .5, far: 300, start: 'known'};
  const pair = () => now.real ? real : [invented('plane A', 0), invented('plane B', now.bearing)];
  const r = random(5), dice = Array.from({length: 400}, () => [r.normal(), r.normal(), r.normal(), r.normal()]);
  let spot = null, tween = 0, map = null;

  const box = h('div');
  root.classList.add('hold');
  root.append(box);
  const s = stage(box, {ratio: 1.95, narrow: .84, draw});

  function draw(g, w, hh) {
    const small = w < 560, cut = small ? hh * .43 : w * .42;
    inside(g, 0, 0, small ? w : cut, small ? cut : hh, above, small);
    if (small) inside(g, 0, cut + 2, w, hh - cut - 2, near, small);
    else inside(g, cut + 2, 0, w - cut - 2, hh, near, small);
  }
  function inside(g, x, y, w, hh, f, small) {
    g.save();
    g.beginPath(); g.rect(x, y, w, hh); g.clip(); g.translate(x, y);
    f(g, w, hh, small);
    g.restore();
  }

  // the whole scene: both flights, and the line of places each one leaves
  function above(g, w, hh, small) {
    const two = pair(), {X, Y, k} = map = view(small ? [-12400, -7150, 5600, 7500] : [-6400, -6400, 6400, 6400], w, hh, {cover: false});
    if (now.real) coast(g, data.land, map, w, hh);
    else {
      g.fillStyle = C.sea; g.fillRect(0, 0, w, hh);
      g.setLineDash([2, 6]); g.strokeStyle = C.line; g.lineWidth = 1.5;
      g.beginPath(); g.arc(X(0), Y(0), RING * k, 0, 7); g.stroke(); g.setLineDash([]);
    }
    for (const p of two) {
      line(g, p.path, {X, Y, width: 1.5, alpha: .6});
      line(g, [p.at, p.at.map(x => -.9 * x)], {X, Y, color: C.you, width: 2, dash: [6, 5]});
    }
    for (const p of two) plane(g, X(p.at[0]), Y(p.at[1]), p.heading, {size: small ? 26 : 34});
    const [a, b] = two.map(p => [X(p.at[0]), Y(p.at[1])]), close = Math.hypot(a[0] - b[0], a[1] - b[1]) < 70;
    [a, b].forEach(([x, y], i) => {                           // names next to each other when the planes are
      const side = close ? ((a[0] <= b[0]) === (i === 0) ? -1 : 1) : 0, [dx, dy] = beside(i, two[i].at[1] < -200, side, small);
      text(g, two[i].name, clamp(x + dx, 32, w - 32), y + dy, {align: 'center', bold: true, halo: now.real ? C.land : C.sea});
    });
    pin(g, X(0), Y(0), {size: small ? .8 : 1, color: now.real ? C.know : C.you});
    const at = `at ${crossing(two).toFixed(0)}°`, say = small ? ['the lines cross', at] : [`the lines cross ${at}`];
    say.forEach((t, i) => text(g, t, 14, hh - 14 - 18 * (say.length - 1 - i), {color: C.you, bold: true, halo: C.sea}));
    text(g, 'From above', 14, 24, {color: C.soft, halo: C.sea});
  }

  // where a plane's name goes: clear of the other name, and of the ring round the plane that can be dragged
  function beside(i, south, side, small) {
    if (side) return [side * 44, small ? -20 : -26];
    if (i === 1 && !now.real) return !south ? [0, -31] : small ? [52, 20] : [0, 41];
    return [0, south ? (small ? 25 : 34) : small ? -18 : -24];
  }

  // the last few hundred metres: the soft bands, the made-up answers and the ellipse around 19 of 20 of them
  function near(g, w, hh, small) {
    const [c, d] = [Math.cos(spot.turn), Math.sin(spot.turn)], high = Math.hypot(spot.long * d, spot.wide * c), broad = Math.hypot(spot.long * c, spot.wide * d);
    const half = Math.max(640, 1.16 * high, 1.16 * broad * hh / w);     // the whole ellipse fits, whichever way it lies
    const v = view([-half * w / hh, -half, half * w / hh, half], w, hh), x0 = v.X(0), y0 = v.Y(0);
    g.fillStyle = C.bg; g.fillRect(0, 0, w, hh);
    g.globalCompositeOperation = 'lighter';
    for (const b of bands()) soft(g, x0, y0, v.k, b);
    g.globalCompositeOperation = 'source-over';
    for (const [x, y] of spot.cloud) dot(g, v.X(x), v.Y(y), small ? 1.3 : 1.8, '#ffd3e5');
    g.strokeStyle = C.you; g.lineWidth = 2.5;
    g.beginPath(); g.ellipse(x0, y0, spot.long * v.k, spot.wide * v.k, -spot.turn, 0, 7); g.stroke();
    pin(g, x0, y0, {size: now.real ? .75 : small ? .8 : 1, color: now.real ? C.know : C.you});
    if (now.real) {
      const [x, y] = [v.X(answer.east), v.Y(answer.north)];
      dot(g, x, y, small ? 4 : 6, C.you, C.ink);
      text(g, 'the program’s answer', x - 12, y + 16, {bold: true, align: 'right', halo: C.bg});
      if (!small) text(g, `with all five planes, ${answer.off} m off`, x - 12, y + 34, {align: 'right', halo: C.bg});
      text(g, 'the microphone', x0 + 14, y0 - 18, {bold: true, halo: C.bg});
    }
    text(g, w < 450 ? 'Close-up' : 'Close-up around the microphone', 14, 24, {color: C.soft, halo: C.bg});
    const words = w < 600 ? ['dots: made-up answers'] : ['each dot: one made-up answer,', '19 of 20 land inside the line'];
    words.forEach((t, i) => text(g, t, w - 14, 24 + 17 * i, {size: 12, color: C.soft, align: 'right', halo: C.bg}));
    const bar = [200, 500, 1000, 5000, 10000][[900, 2600, 9000, 26000].filter(m => half >= m).length];
    if (half < 900) pitch(g, 16, hh - 16, v.k);
    else scale(g, v, bar, 16, hh - 16, bar < 1000 ? `${bar} m` : `${bar / 1000} km`);
  }

  // What each measurement leaves open: turned by t (from east, anticlockwise), a is the usual error that way, b across it.
  function bands() {
    const two = pair(), b = Math.max(6000, spot.long);
    if (now.start === 'known') return two.map(p => ({t: Math.PI / 2 - p.heading, a: p.v * now.time, b: now.far / p.tilt, light: .42}));
    const [e, n] = [Math.sin, Math.cos].map(f => f(two[0].heading) / two[0].v - f(two[1].heading) / two[1].v);
    const gap = {t: Math.atan2(n, e), a: Math.min(20000, Math.SQRT2 * now.time / Math.max(1e-9, Math.hypot(e, n))), b, light: .42};
    return [gap, ...two.map(p => ({t: Math.atan2(p.at[1], p.at[0]), a: now.far / p.tilt, b, light: .11}))];
  }
  function soft(g, x, y, k, {t, a, b, light}) {
    g.save();
    g.translate(x, y); g.rotate(-t); g.scale(a * k * 3, b * k * 3);
    const f = g.createRadialGradient(0, 0, 0, 0, 0, 1);
    for (let i = 0; i <= 6; i++) f.addColorStop(i / 6, `rgba(255, 106, 169, ${(light * Math.exp(-4.5 * (i / 6) ** 2) * (i < 6)).toFixed(3)})`);
    g.fillStyle = f;
    g.beginPath(); g.arc(0, 0, 1, 0, 7); g.fill();
    g.restore();
  }

  // ---- controls
  const start = choice({label: 'The start of the recording', value: 'known', options: [['known', 'is known'], ['open', 'has to be found too']], change: v => set({start: v})});
  const time = slider({label: 'Error in the moment', min: .1, max: 2.5, step: .1, value: now.time, write: v => `${v.toFixed(1)} s`, change: v => set({time: v}), kind: 'hear'});
  const far = slider({label: 'Error in the distance', min: 50, max: 1500, step: 50, value: now.far, write: v => `${v} m`, change: v => set({far: v}), kind: 'hear'});
  const say = says(), size = readout('The spot', 'you'), move = readout('A line is off by', 'hear'), found = readout('The start is off by', 'you');
  root.append(tells(say, size, move, found), row(start, time, far), tries([
    ['Cross at a right angle', () => go()],
    ['Nearly side by side', () => go({bearing: 10})],
    ['A sloppy clock', () => go({time: 2})],
    ['Planes 1 and 2 at Oyster Bay', () => go({real: true, start: 'open'})],
  ]), h('figcaption', {}, 'How large the errors are is our assumption. Each dot is worked out from its own random errors. '
    + 'The pink line comes from the formulas below, which say that it holds 19 of 20 dots.'));

  const grip = s.handle({
    at: () => map && !now.real ? invented('', now.bearing).at.map((x, i) => (i ? map.Y : map.X)(x)) : [0, 0],
    label: 'Plane B: move it around the microphone', hint: true,
    value: () => `the lines cross at ${crossing(pair()).toFixed(0)} degrees`,
    move: (x, y) => set({bearing: Math.atan2(map.E(x), map.N(y)) / DEG}), nudge: (dx, dy, big) => set({bearing: now.bearing + (dx || dy) * (big ? 15 : 2)}),
  });
  function set(change) {
    cancelAnimationFrame(tween);
    Object.assign(now, change);
    show();
  }
  function go({real = false, start = 'known', ...change} = {}) {      // sets every control: the numbers slide to their places, and plane B flies round
    const from = {...now, bearing: now.real ? 90 : (now.bearing % 360 + 360) % 360}, to = {bearing: 90, time: .5, far: 300, ...change}, t0 = performance.now();
    const step = t => {
      const u = calm.matches ? 1 : ease(clamp((t - t0) / 900, 0, 1));
      for (const k in to) now[k] = mix(from[k], to[k], u);
      show();
      if (u < 1) tween = requestAnimationFrame(step);
    };
    set({real, start});
    tween = requestAnimationFrame(step);
  }

  const round = x => (Math.round(x / 10) * 10).toLocaleString('en-GB');
  function words(th) {                                        // goes by the spot that is drawn, not by the angle alone
    const two = pair(), off = (two[0].v + two[1].v) / 2 * now.time, open = now.start !== 'known', deg = th.toFixed(0);
    if (open && !now.real) return now.far < off ? 'Here the distances are so sharp that they find the place almost alone.'
      : 'Now only the time between the planes is sharp. It leaves one band, and the distances must say where along it.';
    if (th > 60) return 2 * spot.long < 500 ? 'The lines cross well, so the errors stay small in every direction.'
      : `The lines cross well, so the spot stays round. But each line can be ${off.toFixed(0)} m off, so it is large.`;
    if (spot.long < 1.5 * spot.wide) return `The lines cross at only ${deg} degrees, but the distances are as sharp as the lines here, and keep the spot nearly round.`;
    if (now.far < off) return 'Here the distances are sharper than the lines, so the spot is long the other way, along the flights.';
    if (now.real) {
      const more = open ? 'The other three cut it short.' : 'Not knowing the start makes it even longer.';
      return `The real lines cross at only ${deg} degrees, so these two planes leave a needle. ${more}`;
    }
    return th > 25 ? 'The flatter the crossing, the longer the spot.' : 'Two planes that fly almost the same way say almost the same thing, so the spot becomes a long needle.';
  }
  function show() {
    const two = pair(), th = crossing(two), open = now.start !== 'known', all = f => [...new Set(two.map(p => f(p).toFixed(0)))].join(' and ');
    spot = spotOf(two, now.time, now.far, open, dice);
    start.value = now.start; time.value = now.time; far.value = now.far;
    grip.el.hidden = now.real;
    size.set(`${round(2 * spot.long)} by ${round(2 * spot.wide)} m`, 'holds 19 answers of 20');
    move.set(`${all(p => p.v * now.time)} m`, `${now.time.toFixed(1)} s ${now.real ? 'of flight' : `at ${all(p => p.v)} m/s`}`);
    found.set(`${spot.start.toFixed(1)} s`, 'a typical error');
    move.hidden = open; found.hidden = !open;
    say.set(words(th));
    s.say(`Two lines cross at ${th.toFixed(0)} degrees. 19 answers of 20 fall in a spot ${round(2 * spot.long)} by ${round(2 * spot.wide)} metres.`);
    s.redraw();
  }
  show();
}
