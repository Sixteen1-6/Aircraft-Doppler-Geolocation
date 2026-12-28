// Could it be luck? The places that are left as lights over the country at night, each as high as its points, and water that the reader
// raises until only one stands out. Lined up by height, the wrong ones show by themselves how seldom luck gets any higher.
import {stage, watch, calm, C, FONT, HEAD, text, line, dot, pin, tip} from '../lib/stage.js';
import {row, button, tries, says, tells, h} from '../lib/ui.js';
import {clamp, mix, ease, random} from '../lib/physics.js';
import {json} from '../lib/data.js';
import {joined} from '../lib/maps.js';

const TOP = 45, DEEP = .8;                                    // points: the top of the scale; how much farther away the northern border is
const LEFT = 3.1, RIGHT = -6.1;                              // the scale of the row, from 1,260 places to one in 1.3 million recordings
const MOVE = 2.6, RING = .9;                                 // s: to line up, and how long a ring on the water lasts
const TENS = [1000, 100, 10, 1, .1, .01, .001, 1e-4, 1e-5, 1e-6], SURE = .02;
const NIGHT = '#061a38';

const num = v => v.toLocaleString('en-GB');
/** In how many recordings luck gets somewhere, if e wrong places are to be expected there on average: [1, '90'] for 1 in 90. */
export const often = e => {
  if (e > .25) return [Math.round(-10 * Math.expm1(-e)), '10'];      // two or three may turn up in the same recording, and none in the next
  const n = 1 / e;
  return [1, num(n < 9.5 ? Math.round(n) : +n.toPrecision(n < 1e4 ? 2 : 3))];
};

export default async function mount(root) {
  const [{places, accounts, tail}, us] = await Promise.all([json('places.json'), json('us.json')]);
  const points = Float32Array.from(places, p => p[2]), N = points.length, OURS = points[0], LAST = points[1];         // the best first
  const towns = new Map(accounts.map(a => [a.rank - 1, a]));
  const above = p => { let a = 0, b = N; while (a < b) { const m = a + b >> 1; if (points[m] > p) a = m + 1; else b = m; } return a; };
  // How many wrong places reach p points: counted as long as there are any, and then as the program reckons (by_luck in verdict.py).
  const luck = p => p < LAST ? above(p) - 1 : tail.k * (1 + (p - tail.floor) / tail.width) ** -tail.power;
  const height = n => tail.floor + tail.width * ((tail.k / n) ** (1 / tail.power) - 1);                                   // and the other way round
  const shapes = path => path.split('M').slice(1).map(p => p.replace('Z', '').split('L').map(q => q.split(' ').map(Number)));
  const land = shapes(joined(us.outline)), states = shapes(us.states), r = random(5);
  const glints = Array.from({length: 420}, () => [r.between(-.6, .6), r.between(-.02, 1) ** 1.6 * 2.6, r.between(7, 34), r() * 6.28, r.between(.5, 1.4)]);

  let level = 0, aims = [], lined = false, turn = 0, stir = 0, G = null, posed = null, touched = false, near = null;
  const X = new Float32Array(N), B = new Float32Array(N), K = new Float32Array(N), rings = [];                            // where each light stands: x, foot, pixels a point
  const top = i => B[i] - points[i] * K[i], wet = i => B[i] - level * K[i];                                               // px: its tip, and where it comes out of the water

  const box = h('div');
  root.append(box);
  const s = stage(box, {ratio: 2.05, narrow: .8, draw});

  // ---- where things are. The front of the picture is a pane of glass: there the scale holds, for the water and for the row
  function layout(w, hh) {
    const small = w < 560, roomy = w >= 900, L = small ? 38 : 60, base = hh - (small ? 46 : 54), u = (base - hh * (small ? .3 : .265)) / TOP;
    const size = y => 1 / (1 + DEEP * (640 - y) / 650);      // how large things look at the latitude y of the map
    const E = w * (small ? .51 : .27) / (1 - size(0)), eye = base - E;                                        // px: how high we look from, and where the horizon is
    const reach = Math.max(...land.flat().map(([x, y]) => Math.abs(x / 975 - .5) * size(y))), from = small ? L + 6 : L + 14, to = w - (small ? 8 : 34);
    const mid = (from + to) / 2, wide = (to - from) / 2 / reach, floor = (x, y) => { const k = size(y); return [mid + (x / 975 - .5) * wide * k, eye + E * k, k]; };
    const R = w - (small ? 48 : 92), at = n => L + (LEFT - Math.log10(n)) / (LEFT - RIGHT) * (R - L);
    return {w, h: hh, small, roomy, L, R, base, u, eye, E, mid, wide, at, Y: p => base - p * u, on: places.map(([x, y]) => floor(x, y)),
      row: places.map((_, i) => at(i || luck(OURS))), ...night(w, hh, floor, base)};
  }
  /** The country without its lights, and its borders alone, which can still be made out through the water. */
  function night(w, hh, floor, base) {
    const k = Math.min(2, devicePixelRatio || 1), coast = new Path2D(), inner = new Path2D();
    const trace = (path, points) => points.forEach((p, i) => { const [x, y] = floor(...p); if (i) path.lineTo(x, y); else path.moveTo(x, y); });
    for (const ring of land) { trace(coast, ring); coast.closePath(); }
    for (const way of states) trace(inner, way);
    const paint = draw => {
      const cv = document.createElement('canvas'), g = cv.getContext('2d');
      cv.width = Math.round(w * k); cv.height = Math.round(hh * k);
      g.scale(k, k);
      draw(g);
      g.strokeStyle = '#8fbcf2'; g.lineWidth = 1.2; g.stroke(coast);
      g.strokeStyle = '#ffffff'; g.globalAlpha = .22; g.lineWidth = .9; g.stroke(inner);
      return cv;
    };
    return {borders: paint(() => {}), ground: paint(g => {
      g.fillStyle = '#04122a'; g.fillRect(0, 0, w, hh);
      g.fillStyle = NIGHT; g.fillRect(0, 0, w, base);
      g.fillStyle = '#1a4a86'; g.fill(coast);
    })};
  }

  // ---- time: the water goes where it is sent, the lights go to their places in the row, and rings fade
  function step(dt) {
    const [aim] = aims;
    if (aim) {
      aim.from ??= level;
      aim.t = calm.matches ? aim.long : (aim.t || 0) + dt;
      raise(mix(aim.from, aim.to, ease(clamp(aim.t / aim.long, 0, 1))));
      if (aim.t >= aim.long) aims.shift();
    }
    turn = calm.matches ? +lined : clamp(turn + (lined ? dt : -dt * 1.6) / MOVE, 0, 1);
    stir = Math.max(0, stir - dt / 2.4);
    for (let i = rings.length - 1; i >= 0; i--) if ((rings[i][1] += dt / RING) > 1) rings.splice(i, 1);
    if (s.playing && !aims.length && turn === +lined && !stir && !rings.length) s.pause();
  }
  function raise(p) {                                        // who goes under, or comes up again, leaves a ring
    const a = above(level), b = above(p), from = Math.min(a, b), n = Math.max(a, b) - from, each = Math.max(1, n / 14);
    level = p;
    for (let k = 0; k < n && rings.length < 90; k += each) rings.push([from + Math.floor(k), 0]);
    if (n && !lined) stir = 1;
    words();
  }
  function pose() {
    if (posed === turn) return;
    posed = turn;
    for (let i = 0; i < N; i++) {                            // the many low ones first, then the tall ones one by one, ours last
      const late = i ? .42 * (1 - Math.log10(i) / 3) : .5, e = ease(clamp((turn - late) / .5, 0, 1)), [x, y, k] = G.on[i];
      X[i] = mix(x, G.row[i], e); B[i] = mix(y, G.base, e) - Math.sin(Math.PI * e) * G.h * .05; K[i] = mix(k, 1, e) * G.u;
    }
  }

  function draw(g, w, hh, t, dt) {
    if (G?.w !== w || G.h !== hh) { G = layout(w, hh); posed = null; }
    step(dt);
    pose();
    const n = above(level), front = G.Y(level), out = 1 - ease(clamp(turn / .5, 0, 1)), into = ease(clamp((turn - .4) / .4, 0, 1));
    const paint = (cv, alpha) => { if (alpha) { g.globalAlpha = alpha; g.drawImage(cv, 0, 0, w, hh); g.globalAlpha = 1; } };
    g.fillStyle = C.bg; g.fillRect(0, 0, w, hh);
    paint(G.ground, out);
    if (into) scales(g, into); else legend(g, out);
    drowned(g, n, into);
    water(g, t, front, out);
    paint(G.borders, .3 * out);
    if (out) mirror(g, n, out);
    lights(g, n);
    if (into) { drowned(g, n, into, .75 * into); follow(g, into); }
    names(g, n, out, into);
    levels(g, front);
    count(g, n, into);
    knob(g, front);
    if (near !== null) about(g);
  }

  // ---- the lights
  function stems(g, from, to, ends, color, alpha, width) {
    g.beginPath();
    for (let i = from; i < to; i++) { const [a, b] = ends(i); g.moveTo(X[i], a); g.lineTo(X[i], b); }
    g.strokeStyle = color; g.globalAlpha = alpha; g.lineWidth = width; g.stroke(); g.globalAlpha = 1;
  }
  const glow = document.createElement('canvas');
  glow.width = glow.height = 48;
  {
    const g = glow.getContext('2d'), soft = g.createRadialGradient(24, 24, 0, 24, 24, 24);
    for (const [at, color] of [[0, '#fff'], [.13, '#ffe3ef'], [.2, '#ff6aa9b0'], [.5, '#ff6aa930'], [1, '#ff6aa900']]) soft.addColorStop(at, color);
    g.fillStyle = soft; g.fillRect(0, 0, 48, 48);
  }
  /** What is under water: the feet of those that stand out, and all the others. In the row their tips shine through (bright). */
  function drowned(g, n, into, bright = 0) {
    if (!bright) stems(g, 0, N, i => [B[i], Math.max(top(i), wet(i))], C.you, mix(.24, .42, into), 1);
    g.fillStyle = bright ? '#ff9cc6' : C.you; g.globalAlpha = bright || .4;
    const a = bright ? 1.1 : .8;
    for (let i = Math.max(n, bright ? 40 : 1); i < N; i++) g.fillRect(X[i] - a, top(i) - a, 2 * a, 2 * a);
    if (bright) for (let i = Math.max(n, 1); i < 40; i++) dot(g, X[i], top(i), 2.2, '#ff9cc6');
    g.globalAlpha = 1;
  }
  function lights(g, n) {
    const size = (G.small ? 8 : 11) + (G.small ? 9 : 13) * (1 - Math.min(1, Math.log10(n) / 2.4));             // the fewer, the brighter
    stems(g, 0, n, i => [wet(i), top(i)], C.you, n > 60 ? .5 : .85, n > 60 ? 1 : 1.6);
    for (let i = n - 1; i >= 0; i--) { const d = size * (.5 + .5 * K[i] / G.u); g.drawImage(glow, X[i] - d, top(i) - d, 2 * d, 2 * d); }
  }

  // ---- the water: its surface seen from above, and in front the pane of glass
  function water(g, t, front, out) {
    const {w, base, eye, E, mid, wide, small} = G, wave = stir * (small ? 1.5 : 2.2), F = E - (base - front), edge = x => front + wave * Math.sin(x * .035 + t * 5);
    const body = g.createLinearGradient(0, front, 0, base);
    body.addColorStop(0, '#2460a366'); body.addColorStop(1, '#06224ab0');
    g.beginPath(); g.moveTo(0, base);
    for (let x = 0; x <= w + 8; x += 8) g.lineTo(x, edge(x));
    g.lineTo(w, base); g.closePath();
    g.fillStyle = body; g.fill();
    if (out) {
      const from = Math.max(0, eye), face = g.createLinearGradient(0, from, 0, front);
      face.addColorStop(0, '#0b2c59e8'); face.addColorStop(.7, '#164884c4'); face.addColorStop(1, '#2f74bda8');
      g.globalAlpha = out; g.fillStyle = face; g.fillRect(0, from, w, front - from);
      g.beginPath();
      for (const [x, z, long, phase, fast] of glints) {
        const k = 1 / (1 + DEEP * z), y = eye + F * k, a = mid + x * wide * 1.7 * k, half = long * k * Math.max(0, Math.sin(phase + t * fast));
        if (y > 0) { g.moveTo(a - half, y); g.lineTo(a + half, y); }
      }
      g.strokeStyle = '#a9ccf7'; g.globalAlpha = .36 * out; g.lineWidth = 1; g.stroke(); g.globalAlpha = 1;
    }
    g.beginPath();
    for (let x = 0; x <= w + 8; x += 8) { if (x) g.lineTo(x, edge(x)); else g.moveTo(x, edge(x)); }
    g.strokeStyle = '#d9e8ff'; g.lineWidth = 1.6; g.stroke();
  }
  /** On the surface: each light once more, upside down and broken up by the waves, a bright line where it comes out, and rings. */
  function mirror(g, n, alpha) {
    g.save(); g.setLineDash([3, 2.5]);
    stems(g, 0, n, i => [wet(i), Math.min(G.Y(level), wet(i) + (points[i] - level) * K[i] * .6)], '#ffb3d2', .32 * alpha, 1.4);
    g.restore();
    g.beginPath();
    for (let i = 0; i < n; i++) { const y = wet(i), a = 3.4 * K[i] / G.u; g.moveTo(X[i] - a, y); g.lineTo(X[i] + a, y); }
    g.strokeStyle = '#e4efff'; g.globalAlpha = .6 * alpha; g.lineWidth = 1; g.stroke(); g.globalAlpha = 1;
    if (alpha > .9) for (const [i, age] of rings) circle(g, X[i], wet(i), (G.small ? 10 : 16) * K[i] / G.u * (.2 + age), .75 * (1 - age));
  }
  function circle(g, x, y, rx, alpha) {
    g.beginPath(); g.ellipse(x, y, rx, rx * .36, 0, 0, 7);
    g.strokeStyle = C.ink; g.globalAlpha = alpha; g.lineWidth = 1.2; g.stroke(); g.globalAlpha = 1;
  }

  // ---- the row: a scale of tens below, and the line on which the tips lie
  function scales(g, alpha) {
    const {base, at, small, L, R} = G, y = base + 8, size = small ? 12 : 13;
    g.save(); g.globalAlpha = alpha;
    for (const n of TENS) {
      line(g, [[at(n), G.Y(TOP)], [at(n), base + 4]], {color: n === 1 ? '#ffffff55' : C.faint, width: 1});
      if (!small || ![100, 10, .1, .001, 1e-5].includes(n)) text(g, num(Math.round(n < 1 ? 1 / n : n)), at(n), y, {size, color: C.soft, align: 'center', base: 'top'});
    }
    const [here, else_] = small ? ['in our hour', 'one in so many recordings'] : ['so many wrong places in our recording', 'one wrong place in so many recordings'];
    text(g, here, mix(L, at(1), .5), y + 18, {size, color: C.soft, align: 'center', base: 'top'});
    text(g, else_, mix(at(1), R, .5), y + 18, {size, color: C.soft, align: 'center', base: 'top'});
    g.restore();
  }
  function follow(g, alpha) {
    const {at, Y, roomy} = G, way = [];
    for (let e = Math.log10(tail.k); e > RIGHT; e -= .1) way.push([at(10 ** e), Y(height(10 ** e))]);
    line(g, way.slice(0, Math.max(2, Math.round(way.length * clamp((turn - .72) / .28, 0, 1)))), {width: 1.8, dash: [7, 6], alpha: .9 * alpha});
    if (turn < 1) return;
    const x = at(Math.max(luck(level), 10 ** RIGHT)), y = Y(level), sure = height(SURE);
    if (roomy) {
      text(g, `${LAST.toFixed(1)}, the best wrong place`, at(1) - 6, Y(LAST) - 14, {align: 'right', halo: C.bg});
      dot(g, at(SURE), Y(sure), 3.5, C.ink);
      text(g, '1 in 50, enough for “located”', at(SURE) - 6, Y(sure) - 14, {align: 'right', halo: C.bg});
    }
    line(g, [[x, y], [x, G.base + 4]], {width: 1.2, alpha: .8});
    dot(g, x, y, 6, C.bg, C.ink);
  }

  // ---- words and numbers in the picture
  function legend(g, alpha) {
    g.globalAlpha = alpha;
    const words = G.small ? 'Each light is a place, as high as its points.' : `Each light is one of the ${num(N)} places, as high as its points.`;
    text(g, words, G.L, G.base + (G.small ? 28 : 33), {size: G.small ? 12 : 13, color: C.soft});
    g.globalAlpha = 1;
  }
  function levels(g, front) {
    const {L, Y, small} = G, x = L - 8;
    for (let p = 0; p <= 40; p += 10) if (Math.abs(p - level) > (small ? 2.6 : 2.2)) text(g, p, x, Y(p), {size: 12, color: C.soft, align: 'right', base: 'middle', halo: NIGHT});
    text(g, 'points', small ? 6 : 16, Y(TOP) - 6, {size: 12, color: C.soft, halo: NIGHT});
    text(g, level.toFixed(1), x, front, {size: small ? 12 : 13, bold: true, align: 'right', base: 'middle', halo: NIGHT});
  }
  function names(g, n, out, into) {                          // when only a few are left, it says where they are, and each shows its foot on the map
    const {small} = G, size = small ? 12 : 13;
    if (n > 4 && !into) return;
    if (out === 1) {
      stems(g, 0, n, i => [B[i], wet(i)], C.you, .6, 1.4);
      for (let i = 0; i < n; i++) circle(g, X[i], B[i], small ? 4 : 6, .8);
      for (let i = 1; i < n; i++) beside(g, `${points[i].toFixed(1)}, ${towns.get(i).km} km from ${towns.get(i).town}`, X[i], top(i) - 7, 9, {size, halo: NIGHT});
    }
    pin(g, X[0], top(0) - 1, {size: small ? .72 : .9});
    beside(g, `${OURS.toFixed(1)} Oyster Bay`, X[0], top(0) - 13, 14, {size: small ? 13 : 15, bold: true, halo: into ? C.bg : NIGHT}, small || into > .5);
  }
  /** Words at the right of something, or at its left if there is no room. */
  function beside(g, words, x, y, gap, look, left = false) {
    g.font = `${look.bold ? 700 : 400} ${look.size}px ${FONT}`;
    const turned = left || x + gap + g.measureText(words).width > G.w - 6;
    text(g, words, x + (turned ? -gap : gap), y, {...look, align: turned ? 'right' : 'left'});
  }
  function count(g, n, into) {
    const {L, base, small, roomy} = G, big = small ? 42 : roomy ? 68 : 48, x = L + (small ? 12 : 26), y = small ? 76 : mix(base - 44, roomy ? 112 : 84, into), e = luck(level);
    const [a, b] = often(e), words = into <= .5 ? [num(n), `place${n === 1 ? '' : 's'} above the water`]
      : e >= 1 ? [num(e), `wrong place${e > 1 ? 's are' : ' is'} this high`] : [`${a} in ${b}`, `recordings ${a > 1 ? 'have' : 'has'} a wrong place this high`];
    g.save();
    g.font = `600 ${big}px ${HEAD}`; g.textAlign = 'left'; g.textBaseline = 'alphabetic'; g.lineJoin = 'round';
    g.strokeStyle = NIGHT; g.lineWidth = 6; g.globalAlpha = .5; g.strokeText(words[0], x, y); g.globalAlpha = 1;
    g.fillStyle = C.ink; g.fillText(words[0], x, y);
    g.restore();
    text(g, words[1], x + 2, y + (small ? 19 : 24), {size: small ? 13 : 16, halo: NIGHT});
  }
  const grip = () => [G.w - (G.small ? 24 : 42), G.Y(level)];
  function knob(g) {
    const [x, y] = grip();
    dot(g, x, y, G.small ? 12 : 14, C.ink);
    for (const d of [-1, 1]) line(g, [[x - 4.5, y + d * 3.5], [x, y + d * 7.5], [x + 4.5, y + d * 3.5]], {color: '#10264a', width: 2});
  }
  function about(g) {
    const a = towns.get(near);
    dot(g, X[near], top(near), 6, null, C.ink);
    tip(g, `${points[near].toFixed(1)} points${a ? `\n${a.km ? `${a.km} km from ${a.town}` : a.town}` : ''}`, X[near], top(near), {w: G.w});
  }

  // ---- controls
  const say = says(), swap = button('Line them up by height', () => { aims = []; arrange(!lined); }, {main: true});
  s.handle({
    at: () => G ? grip() : [0, 0], label: 'The water', hint: true, cursor: 'ns-resize',
    value: () => `${level.toFixed(1)} points, ${above(level)} place${above(level) === 1 ? '' : 's'} above it`,
    move: (x, y) => by((G.base - y) / G.u), nudge: (dx, dy, big) => by(level + (dx || -dy) * (big ? 5 : .5)),
  });
  s.hover((x, y) => {                                        // point at a light to see where it is
    near = null;
    let best = 14 ** 2;
    if (x !== null && !aims.length && turn === +lined) for (let i = lined ? 0 : above(level) - 1; lined ? i < N : i >= 0; i += lined ? 1 : -1) {
      const d = (X[i] - x) ** 2 + (top(i) - y) ** 2;
      if (d < best) { best = d; near = i; }
    }
  });
  // In the row, sliding along it moves the water to the height of the line there. On the map a mouse can pull the water anywhere.
  let mouse = false, held = null;
  s.canvas.addEventListener('pointerdown', e => { mouse = e.pointerType === 'mouse'; });
  s.scrub((x, y, phase) => {
    if (phase === 'end') return;
    if (lined) {
      const n = 10 ** (LEFT - (x - G.L) / (G.R - G.L) * (LEFT - RIGHT));
      by(n >= 1 ? points[Math.min(N - 1, Math.round(n))] : height(n));
    } else if (mouse) {
      if (phase === 'start') held = [y, level];
      if (Math.abs(y - held[0]) > 3) by(held[1] + (held[0] - y) / G.u);
    }
  });
  root.append(tells(say), row(swap), tries([
    ['Raise it until one is left', () => { arrange(false); send([LAST + .6, 3.4]); }],
    ['Follow their line up to our place', () => { arrange(true); send([15.5, 1.6], [15.5, 1.2], [OURS, 7]); }],
  ]), h('figcaption', {}, 'These are the places that the real search kept, with their real points. Point at a light, or tap it, to see where it is.'));
  s.canvas.style.cursor = 'ns-resize';

  function by(p) { touched = true; aims = []; near = null; raise(lined && Math.abs(p - OURS) < .25 ? OURS : clamp(p, 0, 44)); s.play(); }
  function send(...way) { touched = true; near = null; aims = way.map(([to, long]) => ({to, long})); s.play(); }
  function arrange(on) {
    touched = true; near = null; lined = on;
    s.canvas.style.cursor = on ? 'ew-resize' : 'ns-resize';
    swap.textContent = on ? 'Back to the map' : 'Line them up by height';
    words();
    s.play();
  }
  function words() {
    const n = above(level), e = luck(level), more = Math.max(0, above(level + 3) - 1), at = `${level.toFixed(1)} points`, [a, b] = often(e);
    say.set(!lined ? n === N ? `${num(N)} places, each as high as its points. At most one of them is right. Raise the water.`
      : n > 1 ? `At ${at}, ${num(n)} places still stand out of the water. The other ${num(N - n)} have gone under.`
        : n ? `Only one is left. The last wrong place went under at ${LAST.toFixed(1)} points. Could luck get as high as ours? Line them up and see.`
          : `Now our place has gone under too. That takes ${OURS.toFixed(1)} points.`
      : e >= 1 ? `${num(e)} wrong place${e > 1 ? 's reach' : ' reaches'} ${at}. Three points higher there ${more > 1 ? `are ${num(more)}` : more ? 'is only one' : 'is none'}.`
        : Math.abs(level - OURS) < .06 ? `This is as high as our place. Luck gets there in ${a} of ${b} recordings.`
          : `No wrong place got this far here. Go on along their line: luck reaches ${at} in ${a} of ${b} recordings.`);
    s.say(`${lined ? `${num(N)} places in a row, sorted by height` : `${num(N)} places on a map of the United States, each as high as its points`}, and water at ${at}. ${say.textContent}`);
  }
  words();
  const eye = watch(box, -Math.round(innerHeight * .25), on => { if (!on) return; eye.disconnect(); if (!touched) { aims = [{to: 18.5, long: 2.6}]; s.play(); } });
}
