// The score of every place around, as a map and as a landscape, and climbers that look for the top step by step.
import {stage, calm, C, text, line, dot, pin, colour, lut} from '../lib/stage.js';
import {row, button, choice, h} from '../lib/ui.js';
import {clamp, random, km} from '../lib/physics.js';
import {json} from '../lib/data.js';
import {view, scale} from '../lib/maps.js';
import {judge, climb} from './judge-score.js';

const BOX = [-18000, -14000, 18000, 14000], NX = 90, NY = 70, CROSSING = [-211, 425];     // the map, m; places tried; see judge.js
const BEAT = 420, CROWD = 40;                                 // ms between two rounds of a single climber; climbers sent out at once
const PINK = lut([[0, 10, 40, 80], [.18, 40, 48, 100], [.5, 170, 70, 128], [.8, 255, 106, 169], [1, 255, 226, 238]]);
const LABEL = 'A map of the score, and the same map as a landscape: one sharp peak at the real microphone and a second hill four and a half kilometres from it.';
const VIEWS = ['Plane 1 alone lights up a strip of places.', 'Plane 2 alone lights up two places, one on each side of its path.',
  'Only one place is bright for both. The ring marks the real microphone.'];

export default async function mount(root) {
  const data = await json('planes.json'), planes = data.planes.slice(0, 2), score = await judge(planes), top = score(0, 0).total;
  const grid = [0, 1, 2].map(() => new Float32Array(NX * NY)), r = random(5);              // plane 1, plane 2, both
  const E = i => BOX[0] + (i + .5) / NX * (BOX[2] - BOX[0]), N = j => BOX[3] - (j + .5) / NY * (BOX[3] - BOX[1]);
  let which = 2, heat = null, relief = null, V = null, M = null, next = 0, painted = 0, beat = 0, walkers = [];

  const order = [], seen = new Uint8Array(NX * NY);            // coarse places first, so the map is there at once and gets sharper
  for (const k of [6, 3, 1]) for (let j = 0; j < NY; j += k) for (let i = 0; i < NX; i += k) if (!seen[j * NX + i]) { seen[j * NX + i] = 1; order.push([i, j, k]); }

  const box = h('div');
  root.classList.add('hold');
  root.append(box);
  const s = stage(box, {ratio: 1.95, narrow: .74, draw, label: LABEL});

  const low = () => which === 2 ? 4 : 2, high = () => which === 2 ? top - 1 : score.best[which] + .6;
  const up = v => (v - low()) / (high() - low());              // a score as a height, 0 to 1
  const made = x => x.total > top - 2;                       // did this climber make it to the top?
  function paint() {                                           // both pictures of what is known so far
    const px = new Uint8Array(NX * NY);
    for (let i = 0; i < px.length; i++) px[i] = 255 * clamp(up(grid[which][i]), 0, 1) ** .8;
    heat = colour(px, NX, NY, PINK);
    relief = null;
  }
  const place = (w, hh) => (i, j, v) => {                      // a place on the landscape, seen from the south and above
    const y = j / (NY - 1), wide = w * (.72 + .24 * y);
    return [(w - wide) / 2 + i / (NX - 1) * wide, hh * (.42 + .53 * y) - clamp(v, 0, 1.1) * hh * .46];
  };
  function land(w, hh) {                                       // the rows of the map as lines, the nearest in front
    const k = Math.min(2, devicePixelRatio || 1), cv = document.createElement('canvas'), P = place(w, hh);
    cv.width = Math.round(w * k); cv.height = Math.round(hh * k);
    const g = cv.getContext('2d');
    g.scale(k, k);
    g.lineCap = 'round';
    g.lineWidth = 1.1;
    for (let j = 0; j < NY; j++) {
      const v = i => up(grid[which][j * NX + i]);
      g.beginPath();
      for (let i = 0; i < NX; i++) g.lineTo(...P(i, j, v(i)));
      const [x1, y1] = P(NX - 1, j, 0), [x0] = P(0, j, 0);
      g.lineTo(x1, y1 + 40); g.lineTo(x0, y1 + 40);
      g.fillStyle = C.bg;                                      // hides what lies behind
      g.fill();
      for (let i = 1; i < NX; i++) {
        const c = Math.round(255 * clamp(.25 + .75 * Math.max(v(i - 1), v(i)), 0, 1)) * 4;
        g.strokeStyle = `rgb(${PINK[c]} ${PINK[c + 1]} ${PINK[c + 2]})`;
        g.beginPath(); g.moveTo(...P(i - 1, j, v(i - 1))); g.lineTo(...P(i, j, v(i))); g.stroke();
      }
    }
    return Object.assign(cv, {at: `${w}x${hh}`});
  }

  function work() {                                            // a few milliseconds a frame: more of the map, or more steps
    const t0 = performance.now(), one = walkers.length === 1 ? walkers[0] : null, busy = () => walkers.some(x => !x.done), was = busy();
    if (one && !one.done) { if (calm.matches) while (!one.done) one.next(); else if (t0 - beat > BEAT) { beat = t0; one.next(); } }
    while (next < order.length && performance.now() - t0 < 9) {
      const [i, j, k] = order[next++], v = score(E(i + (k - 1) / 2), N(j + (k - 1) / 2), 'rough'), all = [v.each[0].s, v.each[1].s, v.total];
      for (let b = j; b < Math.min(NY, j + k); b++) for (let a = i; a < Math.min(NX, i + k); a++) all.forEach((x, n) => { grid[n][b * NX + a] = x; });
    }
    if (!one) while (busy() && performance.now() - t0 < 11) walkers.filter(x => !x.done).sort((a, b) => a.tried - b.tried)[0].next();
    if (next - painted > 500 || (next === order.length && painted < next)) { painted = next; paint(); }
    if (next < order.length || busy()) s.redraw();
    if (was && !busy()) words();
  }

  function draw(g, w, hh) {
    const small = w < 560, Q = small ? {x: 0, y: hh * .52, w, h: hh * .48} : {x: w * .52, y: 0, w: w * .48, h: hh}, one = walkers.length === 1 ? walkers[0] : null;
    work();
    M = small ? {w, h: hh * .52} : {w: w * .52, h: hh};
    V = view(BOX, M.w, M.h);
    g.save();
    g.beginPath(); g.rect(0, 0, M.w, M.h); g.clip();
    sheet(g, V.X(BOX[0]), V.Y(BOX[3]), V.k);
    g.globalAlpha = .5;
    for (const ring of data.land) line(g, [...ring, ring[0]], {X: V.X, Y: V.Y, color: C.coast, width: .8});
    g.globalAlpha = 1;
    planes.forEach((p, k) => { if (which === 2 || which === k) line(g, p.track.map(v => [v[1], v[2]]), {X: V.X, Y: V.Y, width: 1.2, alpha: .6}); });
    for (const x of walkers) {
      line(g, x.path, {X: V.X, Y: V.Y, width: one ? 2 : 1.2});
      dot(g, V.X(x.path[0][0]), V.Y(x.path[0][1]), one ? 3.5 : 2, C.ink);
      if (!one && x.done) dot(g, V.X(x.x), V.Y(x.y), 4.5, made(x) ? C.you : C.bg, C.ink);
    }
    dot(g, V.X(0), V.Y(0), 8, null, C.ink);
    if (one) { pin(g, V.X(one.x), V.Y(one.y)); lens(g, one, small ? 56 : 82); }
    scale(g, V, 5000, 14, M.h - 14);
    text(g, 'Tap anywhere to start a climb', 14, 26, {size: small ? 12 : 13, halo: C.bg});
    g.restore();

    if (relief?.at !== `${Q.w}x${Q.h}`) relief = land(Q.w, Q.h);
    g.drawImage(relief, Q.x, Q.y, Q.w, Q.h);
    const P = place(Q.w, Q.h), on = ([a, b]) => {
      const i = clamp((a - BOX[0]) / (BOX[2] - BOX[0]) * NX - .5, 0, NX - 1), j = clamp((BOX[3] - b) / (BOX[3] - BOX[1]) * NY - .5, 0, NY - 1);
      const [X, Y] = P(i, j, up(grid[which][Math.round(j) * NX + Math.round(i)]));
      return [Q.x + X, Q.y + Y];
    };
    if (one) line(g, one.path.map(on));
    for (const x of walkers) dot(g, ...on([x.x, x.y]), one ? 6.5 : 4, one || made(x) ? C.you : C.ink, one ? C.ink : null);
    text(g, 'The same, seen as a landscape', Q.x + (small ? 14 : 22), Q.y + 26, {size: small ? 12 : 13});
  }

  const sheet = (g, x, y, k) => { g.imageSmoothingEnabled = true; g.drawImage(heat, x, y, (BOX[2] - BOX[0]) * k, (BOX[3] - BOX[1]) * k); };
  function lens(g, w, r) {                                     // the climber's surroundings, 1.3 km across, with the eight places it just tried
    const k = r / 660, x = V.X(w.x), y = V.Y(w.y);
    const cx = M.w - r - 12, cy = Math.hypot(x - M.w + r, y - M.h + r) > r * 2 ? M.h - r - 12 : r + 12, d = Math.hypot(cx - x, cy - y);
    const X = e => cx + (e - w.x) * k, Y = n => cy - (n - w.y) * k, best = Math.max(...w.around.map(a => a[2])), least = Math.min(...w.around.map(a => a[2]));
    line(g, [[x, y], [cx + (x - cx) * r / d, cy + (y - cy) * r / d]], {width: 1, alpha: .6});
    g.save();
    g.beginPath(); g.arc(cx, cy, r, 0, 7); g.fillStyle = C.bg; g.fill(); g.clip();
    sheet(g, X(BOX[0]), Y(BOX[3]), k);
    g.fillStyle = '#0a285066'; g.fillRect(cx - r, cy - r, 2 * r, 2 * r);
    dot(g, X(0), Y(0), 9, null, C.ink);
    line(g, w.path, {X, Y});
    for (const [a, b, v] of w.around) { g.globalAlpha = .3 + .7 * (v - least) / (best - least || 1); dot(g, X(a), Y(b), v === best ? 5 : 3.5, C.ink); }
    g.globalAlpha = 1;
    dot(g, cx, cy, 5, C.you, C.ink);
    g.restore();
    dot(g, cx, cy, r, null, C.ink);
    text(g, w.done ? 'No better place' : `Steps of ${w.step} m`, cx, cy + (r > 60 ? r - 20 : r / 2), {size: 12, align: 'center', halo: C.bg});
  }

  // ---- controls
  const say = h('figcaption', {'aria-live': 'polite'});
  const what = choice({label: 'Count the brightness of', value: '2', options: [['0', 'Plane 1'], ['1', 'Plane 2'], ['2', 'Both']],
    change: v => { which = +v; walkers = []; paint(); words(); s.redraw(); }});
  const somewhere = () => [r.between(BOX[0], BOX[2]) * .95, r.between(BOX[1], BOX[3]) * .95];
  root.append(row(what, button('Start where the lines crossed', () => send([CROSSING]), {main: true}), button('Start somewhere else', () => {
    let p = somewhere();
    while (Math.hypot(...p) < 6000) p = somewhere();
    send([p]);
  }), button(`Send out ${CROWD} climbers`, () => send(Array.from({length: CROWD}, somewhere)))), say);
  s.tap((x, y) => { if (x < M.w && y < M.h) send([[V.E(x), V.N(y)]]); });
  function send(from) {
    walkers = from.map(([x, y]) => climb(score, x, y, {detail: from.length > 1 ? 'rough' : 'fine'}));
    beat = performance.now();
    if (which !== 2) { what.value = '2'; which = 2; paint(); }
    say.textContent = from.length > 1 ? `${CROWD} climbers, each going uphill from where it stands …`
      : 'It tries the eight places around, goes to the best one, and halves its step when none is better.';
    s.redraw();
  }
  function words() {
    if (walkers.length > 1) {
      const won = walkers.filter(made).length;
      say.textContent = (won ? `${won} of the ${CROWD} climbers reached the top. The others` : `None of the ${CROWD} climbers reached the top. They`)
        + ' are stuck on small hills, where every step leads down. So a search has to begin at promising places, and the places where two flights cross are the promising ones.';
    } else if (walkers.length) {
      const [x] = walkers, far = p => { const d = Math.hypot(...p); return d < 1000 ? `${Math.max(10, Math.round(d / 10) * 10)} m` : km(d); };
      say.textContent = `Started ${far(x.path[0])} from the real microphone, tried ${x.tried} places and ended at ${x.total.toFixed(1)} dB, ${far([x.x, x.y])} from it. `
        + (made(x) ? 'That is the top.' : 'That is a smaller hill, and every step from there leads down.');
    } else say.textContent = VIEWS[which];
    s.say(`${LABEL} ${say.textContent}`);
  }
  paint();
  words();
}
