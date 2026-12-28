// How surely one hears a plane, everywhere in the sky above. The sky is cut open from side to side: the plane flies into the picture and is
// drawn at the moment when it is closest. The brighter the sky, the surer a plane there is heard. The chances are the program's own.
import {stage, C, text, line, dot, pin, calm} from '../lib/stage.js';
import {row, slider, readout, says, tells, tries, h} from '../lib/ui.js';
import {clamp, ease, mix, km, random} from '../lib/physics.js';
import {odds, chanceOf, silence, FARTHEST} from '../lib/flyby.js';

const LOW = 30, HIGH = 8300, WIDEST = 8600;                   // m: how low a plane still counts, how far up and to the side it can be put
const MOST = silence(odds(1000, 1000, 100));                  // points: what a silent plane costs at most
const CELL = 5;                                               // px: the glow is worked out for squares this wide
const EDGE = '#2f629f';                                       // behind words on the glow
const HOUSE = [[0, 0], [0, -.54], [.8, -.95], [1.6, -.54], [1.6, 0]];                  // its outline, in heights
// Planes one has met: how far to the side (m), how high (m), how fast (m/s). All but the third are on the bills above.
const MET = {quiet: [4400, 3280, 126], low: [-7218, 872, 96], over: [400, 1500, 75], copter: [6212, 326, 74, true]};

export default function mount(root) {
  let [x, up, speed] = MET.quiet, rotor = false, way = null, L = null, lit = 0;
  const box = h('div'), glow = document.createElement('canvas');
  root.append(box);
  const s = stage(box, {ratio: 2.06, narrow: .87, draw, label: ''});

  function layout(w, hh) {
    const small = w < 560, two = w < 760, foot = two ? 108 : 96, left = small ? 1450 : WIDEST, ground = hh - foot, k = Math.min(w / (left + WIDEST), (ground - 12) / FARTHEST);
    const x0 = small ? left * k : w / 2;
    return {w, h: hh, small, two, k, ground, x0, X: a => x0 + a * k, Y: b => ground - b * k, trees: wood(w, small)};
  }
  function wood(w, small) {                                   // trees and houses along the horizon: [px to the right, px high, kind]
    const dice = random(7), out = [];
    for (let a = -4; a < w; a += 7 + 26 * dice() ** 2) out.push([a, (small ? 6 : 8) + (small ? 7 : 10) * dice(), dice() < .16 ? 'house' : 'tree']);
    return out;
  }

  /** The sky above the place, brighter where a silent plane costs more. */
  function shine() {
    const {k, x0, ground, w} = L, cols = Math.ceil(w / CELL), rows = Math.ceil(ground / CELL);
    glow.width = cols; glow.height = rows;
    const g = glow.getContext('2d'), im = g.createImageData(cols, rows);
    for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) {
      const a = ((i + .5) * CELL - x0) / k, b = (ground - (j + .5) * CELL) / k, far = Math.hypot(a, b), at = 4 * (j * cols + i);
      im.data[at] = 112; im.data[at + 1] = 174; im.data[at + 2] = 252;
      im.data[at + 3] = 172 * silence(odds(far, b, speed)) / MOST;
    }
    g.putImageData(im, 0, 0);
    lit = speed;
  }
  /** The line in the sky on which this share of all planes is heard: [[m to the side, m up], …] from the left to the right. */
  function even(share) {
    const o = Math.log(share / (1 - share)), pts = [];
    for (let a = 179; a >= 1; a--) {
      const e = a * Math.PI / 180, r = 3000 * Math.exp((-.2 - o + 2.4 * Math.max(-2.3, Math.log(Math.sin(e) / .2)) + 3 * Math.log(speed / 55)) / 3);
      pts.push([r * Math.cos(e), r * Math.sin(e)]);
    }
    return pts;
  }

  function draw(g, w, hh, t, dt) {
    if (L?.w !== w || L.h !== hh) { L = layout(w, hh); lit = 0; }
    if (way) travel(dt);
    if (lit !== speed) shine();
    sky(g);
    passing(g);
    land(g);
    price(g);
    hundred(g);
  }
  function travel(dt) {
    way.t = Math.min(1, way.t + dt / .8);
    [x, up, speed] = way.a.map((v, i) => mix(v, way.b[i], ease(way.t)));
    fast.value = Math.round(speed);
    words();
    if (way.t === 1) { way = null; s.pause(); }
  }

  function sky(g) {
    const {w, ground, X, Y, k} = L;
    g.save();
    g.beginPath(); g.arc(X(0), Y(0), FARTHEST * k, Math.PI, 0); g.closePath(); g.clip();
    g.imageSmoothingEnabled = true; g.imageSmoothingQuality = 'high';
    g.drawImage(glow, 0, 0, glow.width * CELL, glow.height * CELL);
    g.strokeStyle = C.ink; g.lineWidth = 1;
    for (const r of [2000, 4000, 6000]) { g.globalAlpha = .13; g.beginPath(); g.arc(X(0), Y(0), r * k, Math.PI, 0); g.stroke(); }
    g.globalAlpha = 1;
    for (const share of [.9, .5]) line(g, even(share), {X, Y, color: C.ink, width: 1.4, alpha: .75});
    g.restore();
    const rim = Array.from({length: 91}, (_, i) => [-FARTHEST * Math.cos(i * Math.PI / 90), FARTHEST * Math.sin(i * Math.PI / 90)]);
    line(g, rim, {X, Y, color: C.soft, width: 1.2, alpha: .6});
    named(g, .9, '9 in 10 heard');
    named(g, .5, '1 in 2');
  }
  /** Words on one of those lines, like the heights on a map: on the side where the plane isn't, as far out as they fit under the dome. */
  function named(g, share, words) {
    const {X, Y, k, small} = L, side = !small && x > 0 ? -1 : 1, half = 3.3 * words.length;      // px
    const fits = ([a, b]) => {
      const clear = Math.abs(X(a) - X(x)) > half + 32 || Math.abs(Y(b) - Y(up) + 10) > 42;      // of the plane and its price
      return a * side > 0 && b > 600 && clear && Math.hypot(X(a) + side * (half + 6) - X(0), Y(b) - 8 - Y(0)) < FARTHEST * k;
    };
    const [spot] = even(share).filter(fits).sort((a, b) => Math.abs(b[0]) - Math.abs(a[0]));
    if (spot) text(g, words, X(spot[0]), Y(spot[1]) + 4, {size: 12.5, align: 'center', halo: C.bg});
  }

  /** The plane, how far away it is, and how high above the horizon one has to look. */
  function passing(g) {
    const {X, Y, small} = L, a = X(x), b = Y(up), x0 = X(0), y0 = Y(0) - (small ? 19 : 24), far = Math.hypot(x, up);
    line(g, [[x0, y0], [a, b]], {width: 1.6, dash: [1, 5]});
    const steep = Math.abs(a - x0) < 80, side = a < x0 ? -1 : 1, align = !steep ? 'center' : side < 0 ? 'right' : 'left';
    text(g, km(far, 1), mix(x0, a, .5) + (steep ? 12 * side : 0), mix(y0, b, .5) + (steep ? 5 : -9), {size: small ? 13 : 14, bold: true, align, halo: EDGE});
    (rotor ? copter : craft)(g, a, b, small ? 46 : 70);
  }
  function price(g) {
    const {X, Y, small, w} = L, tw = small ? 38 : 48, th = small ? 19 : 23, off = small ? 15 : 22, b = Y(up), {cost} = now();
    const a = clamp(X(x), tw / 2 + 4, w - tw / 2 - 4), y = b - off - th < 4 ? b + off - 4 : b - off - th;
    g.fillStyle = C.you;
    g.beginPath(); g.roundRect(a - tw / 2, y, tw, th, 4); g.fill();
    text(g, cost < .05 ? '0.0' : `−${cost.toFixed(1)}`, a, y + th / 2 + 1, {size: small ? 13 : 15, bold: true, color: C.deep, align: 'center', base: 'middle'});
  }

  function land(g) {
    const {w, h: hh, ground, X, Y, small, trees} = L;
    g.fillStyle = C.deep;
    g.fillRect(0, ground, w, hh - ground);
    g.fillStyle = '#0d2c57';
    for (const [a, high, kind] of trees) {
      g.beginPath();
      if (kind === 'house') for (const [p, q] of HOUSE) g.lineTo(a + p * high, ground + q * high);
      else g.ellipse(a, ground - high * .45, high * .42, high * .62, 0, 0, 7);
      g.fill();
    }
    line(g, [[0, ground], [w, ground]], {color: C.coast, width: 1.2, alpha: .7});
    for (const r of small ? [2, 4, 6, 8] : [-8, -6, -4, -2, 2, 4, 6, 8]) {
      text(g, Math.abs(r) === 8 ? '8 km' : Math.abs(r), X(1000 * r), ground + 17, {size: 12, color: C.soft, align: 'center'});
    }
    pin(g, X(0), Y(0), {size: small ? .8 : 1});
  }

  /** A hundred planes that pass like this one. The blue ones are heard, the empty ones aren't. */
  function hundred(g) {
    const {w, ground, small, two} = L, n = Math.round(100 * now().chance);
    const across = two ? 50 : 100, gap = Math.min(10.6, (w - 22) / across), left = (w - gap * (across - 1)) / 2, r = Math.min(3.6, .38 * gap);
    text(g, `Of 100 planes ${w < 310 ? 'like this' : 'that pass like this'}, ${n} ${n === 1 ? 'is' : 'are'} heard`, w / 2, ground + (small ? 46 : 48), {size: small ? 13 : 15, align: 'center'});
    for (let i = 0; i < 100; i++) {
      const a = left + i % across * gap, b = ground + (two ? 65 : 70) + Math.floor(i / across) * 13;
      if (i < n) dot(g, a, b, r, C.hear);
      else { g.strokeStyle = C.you; g.lineWidth = 1.3; g.beginPath(); g.arc(a, b, r - .5, 0, 7); g.stroke(); }
    }
  }

  // ---- controls and words
  const say = says(), high = readout('Above the horizon'), loss = readout('If nobody hears it', 'you');
  const fast = slider({
    label: 'Its speed', min: 30, max: 200, step: 1, value: speed, write: v => `${Math.round(v)} m/s, ${Math.round(v * 3.6)} km/h`,
    change: v => { way = null; speed = v; words(); s.redraw(); },
  });
  s.handle({
    at: () => L ? [L.X(x), L.Y(up)] : [0, 0], hint: true, size: 64, label: 'The plane', value: () => say.textContent,
    move: (a, b) => { way = null; x = clamp((a - L.x0) / L.k, -WIDEST, WIDEST); up = clamp((L.ground - b) / L.k, LOW, HIGH); words(); },
  });
  const go = name => () => {
    const [side, high, v, turning = false] = MET[name], to = [L?.small ? Math.abs(side) : side, high, v];
    rotor = turning;
    way = {t: calm.matches ? 1 : 0, a: [x, up, speed], b: to};
    if (calm.matches) { [x, up, speed] = to; way = null; fast.value = speed; words(); s.redraw(); } else s.play();
  };
  root.classList.add('hold');
  root.append(tells(say, high, loss), row(fast),
    tries([['A PC-12 off Rhode Island', go('quiet')], ['The King Air at the microphone', go('low')],
      ['Right over your head', go('over')], ['A helicopter low over New York', go('copter')]]),
    h('figcaption', {}, 'The plane flies into the picture, and it is drawn at the moment when it is closest to you. Trees and houses are not to scale.'));

  function now() {
    const far = Math.hypot(x, up), o = odds(far, up, speed), counts = far <= FARTHEST;
    return {far, chance: chanceOf(o), cost: counts ? silence(o) : 0, counts, angle: Math.asin(up / far) * 180 / Math.PI};
  }
  function words() {
    const {chance, cost, counts, angle} = now();
    high.set(`${Math.round(angle)}°`);
    loss.set(cost < .05 ? '0.0 points' : `−${cost.toFixed(1)} points`);
    say.set(!counts ? 'More than 8 km away. Out here the program counts no plane, whether it is heard or not.'
      : chance > .965 ? 'You can hardly miss a plane like this. Still, a few always go unheard, so no silent plane costs more than 3.5 points.'
      : chance > .8 ? 'You would hear most planes that pass like this. If one leaves no line, that speaks against the place.'
      : chance > .3 ? 'A plane like this is often heard and often missed. Its silence costs something, but not much.'
      : angle < 15 ? 'So low over the horizon, trees, houses and the ground swallow the sound. One hardly expects to hear this plane, so its silence costs little.'
      : 'Too far for a plane this slow. Slow planes have small engines. Its silence costs little.');
    s.say(`The sky above you, brighter where planes are heard more often. The plane is ${km(now().far, 1)} away. ${say.textContent}`);
  }
  words();
}

/** A plane from in front, wings size wide. */
function craft(g, x, y, size) {
  const r = size / 2, shape = pts => { g.beginPath(); for (const [a, b] of pts) g.lineTo(a * r, b * r); g.closePath(); g.stroke(); g.fill(); };
  g.save();
  g.translate(x, y);
  g.fillStyle = C.know; g.strokeStyle = C.bg; g.lineWidth = 1.5; g.lineJoin = 'round';
  shape([[-.05, -.1], [-.02, -.52], [.02, -.52], [.05, -.1]]);                       // the tail
  shape([[-.36, -.2], [.36, -.2], [.36, -.15], [-.36, -.15]]);
  shape([[-1, -.14], [0, .02], [1, -.14], [1, -.08], [0, .15], [-1, -.08]]);
  for (const a of [-.36, .36]) { g.beginPath(); g.arc(a * r, .03 * r, .095 * r, 0, 7); g.stroke(); g.fill(); }
  g.beginPath(); g.arc(0, 0, .18 * r, 0, 7); g.stroke(); g.fill();
  g.restore();
}
/** A helicopter from in front, rotor size wide. */
function copter(g, x, y, size) {
  const r = size / 2;
  g.save();
  g.translate(x, y);
  g.strokeStyle = g.fillStyle = C.know; g.lineWidth = Math.max(1.6, r * .06); g.lineCap = 'round';
  g.beginPath(); g.moveTo(-r, -.34 * r); g.lineTo(r, -.34 * r); g.moveTo(0, -.34 * r); g.lineTo(0, 0);
  for (const a of [-1, 1]) { g.moveTo(a * .1 * r, .2 * r); g.lineTo(a * .24 * r, .42 * r); g.moveTo(a * .16 * r, .42 * r); g.lineTo(a * .32 * r, .42 * r); }
  g.stroke();
  g.beginPath(); g.ellipse(0, .06 * r, .2 * r, .24 * r, 0, 0, 7); g.fill();
  g.restore();
}
