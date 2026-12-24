// The score of every place around, as a map and as a landscape, and climbers that look for the top step by step.
import {stage, watch, calm, C, text, line, dot, pin, colour, lut} from '../lib/stage.js';
import {row, button, choice, says, tells, h} from '../lib/ui.js';
import {clamp, random, km} from '../lib/physics.js';
import {json} from '../lib/data.js';
import {view, scale} from '../lib/maps.js';
import {judge, climb, glass} from './judge-score.js';

const BOX = [-18000, -14000, 18000, 14000], NX = 90, NY = 70, CROWD = 40;                 // the map, m; places tried; climbers sent out at once
const PINK = lut([[0, 10, 40, 80], [.18, 40, 48, 100], [.5, 170, 70, 128], [.8, 255, 106, 169], [1, 255, 226, 238]]);
const LABEL = 'A map of the score, and the same map as a landscape: one sharp peak at the real microphone and a second hill 4.4 kilometres from it.';
const VIEWS = ['Plane 1 alone makes a long ridge. All the places on it fit about equally well.', 'Plane 2 alone makes two peaks, one on each side of its path.',
  'One sharp peak stands at the right place. The lower hills beside it fit only one of the two planes.'];

export default async function mount(root) {
  const data = await json('planes.json'), planes = data.planes.slice(0, 2), score = await judge(planes);
  const grid = [0, 1, 2].map(() => new Float32Array(NX * NY)), r = random(8);              // plane 1, plane 2, both
  const E = i => BOX[0] + (i + .5) / NX * (BOX[2] - BOX[0]), N = j => BOX[3] - (j + .5) / NY * (BOX[3] - BOX[1]);
  let which = 2, heat = null, relief = null, V = null, M = null, near = false, next = 0, painted = 0, since = 0, walkers = [];

  const order = [], seen = new Uint8Array(NX * NY);            // coarse places first, so the map is there at once and gets sharper
  for (const k of [6, 3, 1]) for (let j = 0; j < NY; j += k) for (let i = 0; i < NX; i += k) if (!seen[j * NX + i]) { seen[j * NX + i] = 1; order.push([i, j, k]); }

  const box = h('div');
  root.append(box);
  const s = stage(box, {ratio: 1.95, narrow: .74, draw, label: LABEL});
  watch(box, 0, on => { near = on; if (on) s.redraw(); });                               // it works only while somebody can see it

  const low = () => which === 2 ? 4 : 2, high = () => which === 2 ? score.top - 1 : score.best[which] + .6;
  const up = v => (v - low()) / (high() - low());              // a score as a height, 0 to 1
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

  function fill() {                                            // a few milliseconds of the map at a time, also before anybody sees it
    const t0 = performance.now();
    while (next < order.length && performance.now() - t0 < 6) {
      const [i, j, k] = order[next++], v = score(E(i + (k - 1) / 2), N(j + (k - 1) / 2), 'rough'), all = [v.each[0].s, v.each[1].s, v.total];
      for (let b = j; b < Math.min(NY, j + k); b++) for (let a = i; a < Math.min(NX, i + k); a++) all.forEach((x, n) => { grid[n][b * NX + a] = x; });
    }
    if (next - painted > 600 || next === order.length) { painted = next; paint(); s.redraw(); }
    if (next < order.length) setTimeout(fill, near ? 0 : 30);
  }
  function walk() {                                            // every climber makes a round now and then, a single one more slowly
    const t0 = performance.now(), due = 1 + 8 * (t0 - since) / (walkers.length > 1 ? 140 : 300), busy = () => walkers.some(x => !x.done);
    if (!near || !busy()) return;
    for (const x of walkers) if (!x.done && (x.tried < due || calm.matches) && performance.now() - t0 < 11) x.next();
    if (busy()) s.redraw(); else words();
  }

  function draw(g, w, hh) {
    const small = w < 560, Q = small ? {x: 0, y: hh * .52, w, h: hh * .48} : {x: w * .52, y: 0, w: w * .48, h: hh}, one = walkers.length === 1 ? walkers[0] : null;
    walk();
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
      if (!one && x.done) dot(g, V.X(x.x), V.Y(x.y), 4.5, x.made ? C.you : C.bg, C.ink);
    }
    dot(g, V.X(0), V.Y(0), 8, null, C.ink);
    if (one) {
      pin(g, V.X(one.x), V.Y(one.y));
      glass(g, one, V, M, small ? 56 : 82, (X, Y, k) => { sheet(g, X(BOX[0]), Y(BOX[3]), k); g.fillStyle = '#0a285066'; g.fillRect(0, 0, M.w, M.h); });
    } else text(g, 'Tap anywhere to start a climb', 14, 26, {size: small ? 12 : 13, halo: C.bg});
    scale(g, V, 5000, 14, M.h - 14);
    g.restore();

    if (relief?.at !== `${Q.w}x${Q.h}`) relief = land(Q.w, Q.h);
    g.drawImage(relief, Q.x, Q.y, Q.w, Q.h);
    const P = place(Q.w, Q.h), on = ([a, b]) => {
      const i = clamp((a - BOX[0]) / (BOX[2] - BOX[0]) * NX - .5, 0, NX - 1), j = clamp((BOX[3] - b) / (BOX[3] - BOX[1]) * NY - .5, 0, NY - 1);
      const [X, Y] = P(i, j, up(grid[which][Math.round(j) * NX + Math.round(i)]));
      return [Q.x + X, Q.y + Y];
    };
    if (one) line(g, one.path.map(on));
    for (const x of walkers) dot(g, ...on([x.x, x.y]), one ? 6.5 : 4, one || x.made ? C.you : C.ink, one ? C.ink : null);
    text(g, 'The same, seen as a landscape', Q.x + (small ? 14 : 22), Q.y + 26, {size: small ? 12 : 13});
  }

  const sheet = (g, x, y, k) => { g.imageSmoothingEnabled = true; g.drawImage(heat, x, y, (BOX[2] - BOX[0]) * k, (BOX[3] - BOX[1]) * k); };

  // ---- controls
  const say = says(), what = choice({label: 'Count', value: '2', options: [['0', 'Plane 1'], ['1', 'Plane 2'], ['2', 'Both planes']],
    change: v => { which = +v; walkers = []; paint(); words(); s.redraw(); }});
  const somewhere = () => [r.between(BOX[0], BOX[2]) * .95, r.between(BOX[1], BOX[3]) * .95];
  root.append(tells(say), row(button(`Send out ${CROWD} climbers`, () => send(Array.from({length: CROWD}, somewhere)), {main: true}), what),
    h('figcaption', {}, 'Colour and height both show the score. The ring is the real microphone.'));
  s.tap((x, y) => { if (x < M.w && y < M.h) send([[V.E(x), V.N(y)]]); });
  function send(from) {
    walkers = from.map(([x, y]) => climb(score, x, y, {detail: from.length > 1 ? 'rough' : 'fine'}));
    since = performance.now();
    if (which !== 2) { what.value = '2'; which = 2; paint(); }
    say.set(from.length > 1 ? `${CROWD} climbers start at random places, and each goes uphill.` : 'It goes to the best of the eight places around, again and again.');
    s.redraw();
  }
  function words() {
    const won = walkers.filter(w => w.made).length, [x] = walkers, d = x ? Math.hypot(x.x, x.y) : 0, away = d < 1000 ? `${Math.max(10, Math.round(d / 10) * 10)} m` : km(d);
    say.set(!x ? VIEWS[which]
      : walkers.length > 1 ? `${won || 'None'} of the ${CROWD} climbers reached the top. ${won ? 'The others' : 'They'} are stuck on small hills, where every step leads down.`
        : `This climb tried ${x.tried} places and ${x.made ? 'reached the top' : 'got stuck on a small hill'}, ${away} from the real microphone.`);
    s.say(`${LABEL} ${say.textContent}`);
  }
  paint();
  words();
  fill();
}
