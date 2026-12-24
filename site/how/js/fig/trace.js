// A contest on the real recording: who follows the falling line more closely, you or the computer? The plane's real
// flight is the judge. A line is one pitch for every column of the picture between the two marks.
import {stage, C, calm, text, line, dot, axes, colour} from '../lib/stage.js';
import {row, button, choice, tries, readout, says, tells, h, live} from '../lib/ui.js';
import {hear, at, fitPass, clamp, mix, ease, clock} from '../lib/physics.js';
import {ridge} from '../lib/dsp.js';
import {json, picture} from '../lib/data.js';
import {stamp} from '../stamps.js';

// For each plane: what is shown (seconds around its closest moment, hertz) and the stretch to follow.
const SHOW = [
  {words: '1, clear', name: 'Pilatus PC-12', t: [-92, 96], f: [72, 196], run: [-76, 62]},
  {words: '2, harder', name: 'King Air 350', t: [-75, 65], f: [92, 196], run: [-44, 40]},
  {words: '3, turning', name: 'Piper Twin Comanche', t: [-40, 40], f: [62, 106], run: [-16, 24], turning: true},
];
// What the computer's line may do from one column (0.4 s) to the next, in rows of 0.24 Hz: fall by up to 16, rise by 1.
// Every row of change costs it 1.6 dB of brightness.
const RULES = {drop: 16, rise: 1, cost: 1.6, gain: v => Math.min(30, v)};
const hz = x => `${x < 10 ? x.toFixed(1) : x.toFixed(0)} Hz`;

/** How many digits the number of all allowed lines has: the same walk through the picture, adding up instead of choosing. */
function digits(rows, n) {
  let ways = new Float64Array(rows).fill(1), tens = 0;
  for (let i = 1; i < n; i++) {
    const next = new Float64Array(rows);
    for (let j = 0; j < rows; j++) for (let k = Math.max(0, j - RULES.rise); k <= Math.min(rows - 1, j + RULES.drop); k++) next[j] += ways[k];
    const e = Math.floor(Math.log10(Math.max(...next)));
    ways = next.map(x => x / 10 ** e); tens += e;
  }
  return Math.floor(tens + Math.log10(ways.reduce((a, b) => a + b))) + 1;
}

/** One plane's picture and everything that is measured in it. Column k of the stretch is at time T(k). */
async function read(i) {
  const [ax, {planes}] = await Promise.all([picture(`crop${i + 1}-clean.webp`), json('planes.json')]), p = planes[i], q = SHOW[i];
  const dt = (ax.t[1] - ax.t[0]) / ax.w, df = (ax.f[1] - ax.f[0]) / ax.h;
  const S = {nt: ax.w, nf: ax.h, t0: ax.t[0] + dt / 2, dt, f0: ax.f[0] + df / 2, df, v: new Float32Array(ax.w * ax.h)}, grey = new Uint8Array(ax.w * ax.h);
  for (let x = 0; x < ax.w; x++) for (let y = 0; y < ax.h; y++) {
    const dB = ax.px[y * ax.w + x] / ax.per_db;
    S.v[x * ax.h + ax.h - 1 - y] = dB;
    grey[y * ax.w + x] = 255 * clamp((dB - 1.5) / 12.5, 0, 1) ** .8;
  }
  const from = Math.round((p.closest + q.run[0] - S.t0) / dt), n = Math.round((p.closest + q.run[1] - S.t0) / dt) - from;
  const lo = Math.max(0, Math.round((q.f[0] - S.f0) / df)), hi = Math.min(ax.h, Math.round((q.f[1] - S.f0) / df));
  const T = k => S.t0 + (from + k) * dt, ears = hear(p.track, [0, 0, 5]);
  const flight = Float32Array.from({length: n}, (_, k) => p.f0 * at(ears, T(k)));
  const brightest = Float32Array.from({length: n}, (_, k) => {
    let top = lo;
    for (let j = lo; j < hi; j++) if (S.v[(from + k) * S.nf + j] > S.v[(from + k) * S.nf + top]) top = j;
    return S.f0 + top * df;
  });
  const on = brightest.reduce((sum, f, k) => sum + (Math.abs(f - flight[k]) < 2), 0) / n;                 // the share of them on the plane's line
  const best = to => Float32Array.from(ridge(S, {...RULES, from, to: from + to, lo, hi}).path, j => S.f0 + j * df);     // the best line up to column to
  const t0 = performance.now(), machine = best(n), ms = performance.now() - t0;
  return {i, p, q, ax, S, n, T, flight, brightest, on, best, machine, ms, digits: digits(hi - lo, n),
    picture: colour(grey, ax.w, ax.h), tr: q.t.map(t => p.closest + t), mine: new Float32Array(n).fill(NaN)};
}
const drawn = v => v.reduce((s, f) => s + (f === f), 0) / v.length;                             // the share of a line that is there
/** How far a line is off the flight's, on average, where it has been drawn. */
const miss = (d, v) => { let s = 0, m = 0; v.forEach((f, k) => { if (f === f) { s += Math.abs(f - d.flight[k]); m++; } }); return m ? s / m : NaN; };

export default async function mount(root) {
  const kept = [], best = [];
  const get = async i => kept[i] ||= await read(i);
  let d = await get(1), step = 0, sweep = 0, show = 0, dots = false, soFar = null, B = null, tip = null, anchor = null, headline = ['', C.ink];
  // step: 0 you draw, 1 the computer follows (sweep: how far it is), 2 the flight's own line is laid over (show). dots: the brightest points are shown

  const box = h('div');
  root.append(box);
  const s = stage(box, {ratio: 2, narrow: .8, draw, label: ''});

  // ---- the pencil: its point is at column k and pitch f
  const home = () => { tip = {k: 0, f: d.flight[0]}; anchor = {...tip}; };
  home();
  const away = () => dots || step === 1 && sweep < 1 || step === 2 && (show < 1 || !drawn(d.mine));      // out of the way while there is something to look at
  const put = (k, f, from = tip) => {                          // the point goes there in a straight line from the last place
    k = clamp(Math.round(k), 0, d.n - 1); f = clamp(f, ...d.q.f);
    for (let j = Math.min(from.k, k); j <= Math.max(from.k, k); j++) d.mine[j] = j === k ? f : mix(from.f, f, (j - from.k) / (k - from.k));
    tip = {k, f};
    if (dots) { dots = false; say(); }
    changed();
  };
  const col = x => (B.T(x) - d.T(0)) / d.S.dt, HOLD = matchMedia('(pointer: coarse)').matches ? 34 : 20;     // the hand is this far right of and above the point
  const grip = s.handle({
    size: 56, hint: true, cursor: 'crosshair', label: 'Pencil. The arrow keys draw: right goes on, up and down change the pitch, left goes back.',
    value: () => `${clock(d.T(tip.k))}, ${tip.f.toFixed(0)} hertz`,
    at: () => B ? [B.X(d.T(tip.k)) + HOLD, B.Y(tip.f) - HOLD] : [0, 0],
    move: (x, y) => put(col(x - HOLD), B.F(y + HOLD)),
    nudge: (dx, dy, big) => {
      if (dx > 0) { anchor = {...tip}; put(tip.k + (big ? 12 : 4), tip.f); }
      else if (dx < 0) { const k = Math.max(0, tip.k - (big ? 12 : 4)); tip = {k, f: d.mine[k] === d.mine[k] ? d.mine[k] : tip.f}; anchor = {...tip}; }
      else put(tip.k, tip.f - dy * (big ? 3 : .6), anchor);
    },
  });
  let start = null;
  s.scrub((x, y, phase) => {
    if (phase === 'start') start = [x, y];                    // draws only once it goes sideways, so a swipe up the page leaves no mark
    else if (phase === 'move' && (!start || Math.abs(x - start[0]) > 6)) {
      if (start) { const f = clamp(B.F(start[1]), ...d.q.f), k = clamp(Math.round(col(start[0])), 0, d.n - 1); tip = {k, f}; start = null; }
      put(col(x), B.F(y));
    }
  });
  s.canvas.style.cursor = 'crosshair';

  // ---- the picture
  const trail = (g, v, color, upto = v.length, width = 2.5) => {
    const pts = [];
    for (let k = 0; k < upto; k++) pts.push([d.T(k), v[k]]);
    line(g, pts, {X: B.X, Y: B.Y, color: C.deep, width: width + 4, alpha: .75});
    line(g, pts, {X: B.X, Y: B.Y, color, width});
  };
  function draw(g, w, hh, t, dt) {
    const small = w < 560, P = {x: small ? 38 : 48, y: 30, w: w - (small ? 50 : 66), h: hh - 66}, {ax, q, tr, n} = d;
    move(dt);
    const sx = (tr[0] - ax.t[0]) / (ax.t[1] - ax.t[0]) * ax.w, sw = (tr[1] - tr[0]) / (ax.t[1] - ax.t[0]) * ax.w;
    const sy = (ax.f[1] - q.f[1]) / (ax.f[1] - ax.f[0]) * ax.h, sh = (q.f[1] - q.f[0]) / (ax.f[1] - ax.f[0]) * ax.h;
    g.imageSmoothingEnabled = true; g.imageSmoothingQuality = 'high';
    g.drawImage(d.picture, sx, sy, sw, sh, P.x, P.y, P.w, P.h);
    const every = (tr[1] - tr[0]) / (small ? 3 : 6) > 25 ? 30 : 15, xs = [];
    for (let x = Math.ceil(tr[0] / every) * every; x < tr[1]; x += every) if (x > tr[0] + 3 && x < tr[1] - 3) xs.push(x);
    B = axes(g, {...P, tr, fr: q.f, xs, fx: clock, yName: 'Pitch, Hz', grid: false});

    text(g, small ? headline[0].split(':')[0] : headline[0], P.x + P.w, 20, {align: 'right', bold: true, size: small ? 14 : 16, color: headline[1]});

    const a = B.X(d.T(0)), b = B.X(d.T(n - 1));
    g.fillStyle = '#071e3fb0';                                // outside the marks nothing counts
    g.fillRect(P.x + 1, P.y, a - P.x - 1, P.h); g.fillRect(b, P.y, P.x + P.w - b, P.h);
    if (step || dots) { g.fillStyle = '#0a285066'; g.fillRect(a, P.y, b - a, P.h); }
    if (dots) {
      line(g, Array.from(d.brightest, (f, k) => [d.T(k), f]), {X: B.X, Y: B.Y, color: C.hear, width: 1, alpha: .6});
      const r = small ? 2 : 2.6;                               // first all the dark rims, so that none lies on its neighbour
      for (const [size, c] of [[r + 1.2, C.deep], [r, C.hear]]) d.brightest.forEach((f, k) => dot(g, B.X(d.T(k)), B.Y(f), size, c));
    }
    for (const [x, words, side] of [[a, 'from here', 'left'], [b, 'to here', 'right']]) {
      line(g, [[x, P.y], [x, P.y + P.h]], {width: 1.5, dash: [5, 5]});
      text(g, words, x + (side === 'left' ? 7 : -7), P.y + P.h - 10, {size: 13, align: side, halo: C.deep});
    }
    const front = Math.round(ease(show) * n), left = small ? .5 : .63;
    const O = step === 2 && show >= 1 && {x: P.x + P.w * left, y: P.y + 10, w: P.w * (1 - left) - 10, h: Math.max(100, P.h * (small ? .24 : .3))};       // the small panel
    if (step === 2) trail(g, d.flight, C.know, front, 2);
    if (step) trail(g, step === 1 && soFar ? soFar : d.machine, C.hear);
    if (step === 1 && sweep < 1) { const x = B.X(d.T(soFar?.length || 0)); line(g, [[x, P.y], [x, P.y + P.h]], {color: C.hear, width: 2}); }
    trail(g, d.mine, C.you);
    if (step) {                                               // names beside the lines
      const name = (words, v, u, color, other) => {           // on the side of the line where the other one isn't, nor the small panel
        const k = Math.floor(u * (n - 1)), x = B.X(d.T(k)), y = B.Y(v[k]), wide = 20 + 7 * words.length;
        const above = !(other[k] > v[k] || O && x + wide > O.x && y < O.y + O.h + 26) || x - wide < a;
        if (v[k] !== v[k]) return;
        text(g, words, x + (above ? 12 : -12), y + (above ? -12 : 22), {color, bold: true, halo: C.deep, size: small ? 13 : 14, align: above ? 'left' : 'right'});
      };
      name('you', d.mine, small ? .3 : .14, C.you, d.machine);
      if (step === 2 || sweep >= 1) name(small ? 'computer' : 'the computer', d.machine, small ? .45 : .36, C.hear, d.mine);
      if (step === 2 && show >= 1) name(small ? 'flight' : 'the flight', d.flight, .6, C.know, d.mine);
    }
    if (O) offPanel(g, O, small);
    if (!away()) pencil(g, B.X(d.T(tip.k)), B.Y(tip.f), HOLD);
  }
  /** The distance from the flight's line, enlarged: the straight white line is the flight. */
  function offPanel(g, p, small) {
    const Y = e => p.y + p.h / 2 + 12 - clamp(e, -5, 5) / 5 * (p.h / 2 - 24), X = k => p.x + 34 + k / (d.n - 1) * (p.w - 44);
    g.fillStyle = '#071e3fee';
    g.beginPath(); g.roundRect(p.x, p.y, p.w, p.h, 6); g.fill();
    for (const [e, words] of [[-5, '−5'], [0, '0'], [5, '+5']]) {
      line(g, [[p.x + 34, Y(e)], [p.x + p.w - 10, Y(e)]], {width: e ? 1 : 2, color: e ? C.line : C.know});
      text(g, words, p.x + 28, Y(e), {size: 12, color: C.soft, align: 'right', base: 'middle'});
    }
    text(g, small ? 'Hertz off the flight' : 'How many hertz off the flight’s line', p.x + 10, p.y + 17, {size: 12, color: C.soft});
    for (const [v, c] of [[d.machine, C.hear], [d.mine, C.you]]) line(g, Array.from(v, (f, k) => [X(k), Y(f - d.flight[k])]), {color: c, width: 2});
  }

  // ---- what happens when
  function move(dt) {
    if (step === 1 && sweep < 1) {
      sweep = Math.min(1, sweep + dt / 3.2);
      const to = Math.max(2, Math.round(sweep * d.n));
      if (sweep >= 1) { soFar = d.machine; s.pause(); say(); }
      else if (!soFar || to - soFar.length >= 5) soFar = d.best(to);                      // the best line up to here: it may change its mind
    } else if (step === 2 && show < 1 && (show = Math.min(1, show + dt / 1.6)) >= 1) { s.pause(); say(); }
  }
  const main = button('', () => {
    dots = false;
    if (step === 0) { step = 1; sweep = calm.matches ? 1 : 0; soFar = calm.matches ? d.machine : null; }
    else if (step === 1) {
      step = 2; sweep = 1; show = calm.matches ? 1 : 0;
      if (drawn(d.mine) > .9) {
        const mine = miss(d, d.mine);
        best[d.i] = Math.min(best[d.i] ?? Infinity, mine);
        if (mine < miss(d, d.machine) - .05) stamp('trace', 2200);          // once the flight has been drawn
      }
    } else { pick((d.i + 1) % 3); return; }
    say();
    if (!calm.matches) s.play();
    s.redraw();
  }, {main: true});
  const again = button('Start again', () => { reset(); say(); });
  const which = choice({label: 'Which plane', value: '1', options: SHOW.map((q, i) => [String(i), q.words]), change: i => pick(+i)});
  const you = readout('Your line', 'you'), machine = readout('The computer’s line', 'hear'), real = readout('The real flight', 'know'), tale = says();
  root.append(tells(tale, you, machine, real), row(main, again, which), tries([
    ['Let the computer go first', () => { reset(); main.click(); }],
    ['Trust only the brightest points', () => { dots = !dots; say(); s.redraw(); }],
    ['Follow the one that turns', () => pick(2)],
  ]), h('figcaption', {}, 'Bright means loud. The computer’s line may fall by up to 10 hertz a second and creep up a little, but it may not jump. '
    + 'The white line comes from the plane’s real flight. Only its height was measured in the recording, because no flight data holds a plane’s own note.'));

  async function pick(i) {
    which.value = String(i);
    d = await get(i);
    reset();
    say();
  }
  function reset() {
    s.pause();
    step = 0; sweep = show = 0; soFar = null; dots = false;
    d.mine.fill(NaN);
    home();
    s.redraw();
  }
  let done = false;
  function changed() {                                        // the line has changed: tell only when it matters
    const now = drawn(d.mine) > .95;
    if (now !== done || step === 2) { done = now; say(); }
  }
  /** Speed and distance, if the line were a plane flying straight past. */
  function flown(v) {
    const pts = Array.from(v, (f, k) => [d.T(k) - d.p.closest, f]).filter(([, f]) => f === f);
    if (d.q.turning || pts.length < d.n * .9) return 'on average';
    const fit = fitPass(pts, {v: 110, d: 4000, f0: (pts[0][1] + pts.at(-1)[1]) / 2, tc: -12});
    return fit.rms > 6 || fit.v > 250 || fit.v < 25 ? 'no plane flies like that' : `reads as ${fit.v.toFixed(0)}\u00a0m/s, ${(fit.d / 1000).toFixed(1)}\u00a0km\u00a0away`;
  }
  /** The headline in the picture, its colour, and the answer under it, for every state of play. */
  function story(part, a, b) {
    if (dots) return ['The brightest points alone', C.hear, `The brightest point of every moment: ${Math.round(100 * d.on)}\u00a0% of them lie on the plane’s line. `
      + `The rest are noise, a boat or a pump, and nothing holds them together.${step === 2 ? ` On average they are ${hz(miss(d, d.brightest))} off.` : ''}`];
    if (step === 0 && part > .95) return ['Your line is complete', C.you, 'Your line is complete. Draw over it to correct it, or let the computer try the same stretch.'];
    if (step === 0) return ['Draw along the falling line', C.you, `This is the real recording while plane ${d.i + 1} flew by, a ${d.q.name}. ${
      best[d.i] ? `Your best line so far was ${hz(best[d.i])} off.` : 'Drag the pencil along the falling line, or draw anywhere between the marks.'}`];
    if (sweep < 1) return ['Looking for the brightest path', C.hear, 'The computer keeps the line that has gathered the most brightness so far. Watch it change its mind.'];
    if (step === 1) return [part ? 'Who is closer?' : 'How close is it?', C.ink, `That is the line with the most brightness in total. ${
      part ? 'The plane’s real flight can tell who is closer.' : 'You can still draw yours before the plane’s real flight is shown.'}`];
    if (show < 1) return ['The real flight', C.know, 'The white line comes from the plane’s real flight.'];
    const hump = d.q.turning ? ' The hump at the start is real: this plane was turning.' : '';
    if (!part) return [`The computer is ${hz(b)} off`, C.ink,
      `The computer’s line lies close to the white one, the real flight. Press “Start again” and try to do better.${hump}`];
    const won = a < b - .05 ? 'You win' : a < b + .4 ? 'A draw' : 'The computer wins', some = part < .9 ? `, on the ${Math.round(part * 100)}\u00a0% that you drew` : '';
    return [`${won}: you ${hz(a)} off, the computer ${hz(b)}`, C.ink, `${won}${some}. ${won === 'A draw' ? 'Both lines lie about equally close to the white one, the real flight.'
      : `${won === 'You win' ? 'Your' : 'Its'} line lies closer to the white one, the real flight.`}${hump}`];
  }
  function say() {
    const part = drawn(d.mine), a = miss(d, d.mine), b = miss(d, d.machine), over = step === 2 && show >= 1;
    main.textContent = step === 0 ? 'Now the computer' : step === 1 ? 'Show the real flight' : `Next: plane ${SHOW[(d.i + 1) % 3].words}`;
    you.hidden = !(over && part);
    machine.hidden = real.hidden = !over;
    if (part) you.set(`${hz(a)} off`, flown(d.mine));
    if (over) machine.set(`${hz(b)} off`, flown(d.machine));
    real.set(`${d.p.speed.toFixed(0)} m/s, ${(d.p.d / 1000).toFixed(1)} km`, d.q.turning ? 'and turning as it passed' : `a ${d.q.name}`);
    const [head, color, words] = story(part, a, b), ms = Math.max(1, Math.round(d.ms));
    headline = [head, color];
    grip.el.style.visibility = away() ? 'hidden' : '';
    tale.set(words);
    live(root, {ms: ms > 1 ? `${ms} thousandths of a second` : 'a thousandth of a second', moments: d.n, digits: d.digits, plane: `plane ${d.i + 1}`});
    s.say(`The sound of plane ${d.i + 1} as a picture: pitch against time, from ${clock(d.tr[0])} to ${clock(d.tr[1])}. `
      + `A line falls from ${d.flight[0].toFixed(0)} to ${d.flight[d.n - 1].toFixed(0)} hertz.`);
  }
  say();
  s.redraw();
}

/** A pencil with its point at x, y, leaning to the right; the hand holds it at hold pixels right of and above the point. */
function pencil(g, x, y, hold) {
  const long = hold * 2.3;
  g.save();
  g.translate(x, y); g.rotate(Math.PI / 4);
  g.lineJoin = 'round'; g.lineWidth = 2; g.strokeStyle = C.deep;
  g.beginPath(); g.moveTo(0, 0); g.lineTo(-6, -13); g.lineTo(-6, -long); g.lineTo(6, -long); g.lineTo(6, -13); g.closePath();
  g.stroke(); g.fillStyle = C.you; g.fill();
  g.beginPath(); g.moveTo(0, 0); g.lineTo(-6, -13); g.lineTo(6, -13); g.closePath(); g.fillStyle = C.ink; g.fill();
  g.beginPath(); g.moveTo(0, 0); g.lineTo(-2.3, -5); g.lineTo(2.3, -5); g.closePath(); g.fillStyle = C.deep; g.fill();
  g.fillStyle = '#ffffff66'; g.fillRect(-2, -long, 4, long - 13);
  g.restore();
}
