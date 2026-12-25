// Twenty practice recordings of three hours, side by side like the lanes of a pool. The marks at their heads move on with the time. At the
// four lengths that the program was asked about, the places it found get their pin. Which plane passes when, and in which lane, is made up.
// The totals are the measured ones: docs/ACCURACY.md, "How long should a recording be?".
import {stage, C, calm, text, line, dot, pin, plane} from '../lib/stage.js';
import {row, button, choice, says, tells, readout, h} from '../lib/ui.js';
import {random, clamp} from '../lib/physics.js';

const STOPS = [                                               // minutes, places found of the 20, planes near by in all 20 together
  {to: 40, name: ['40 min', 'utes'], found: 3, near: 32, words: 'After 40 minutes it has found 3 of the 20 places. Too few planes have come near the others by now.'},
  {to: 60, name: ['1 h', 'our'], found: 7, near: 46, words: 'After an hour it is 7, more than twice as many.'},
  {to: 120, name: ['2 h', 'ours'], found: 11, near: 90, words: 'After two hours it is 11, nearly four times as many as after 40 minutes.'},
  {to: 180, name: ['3 h', 'ours'], found: 12, near: 131, words: 'After three hours it is 12. Each of these had three planes near by or more, the other 8 had two at most. Where hardly any small plane flies, waiting helps little.'},
];
const LANES = [                                               // planes in each lane by then: made up, but they add up to the numbers above
  [5, 7, 12, 16], [4, 6, 11, 15], [4, 5, 10, 14], [2, 4, 9, 13], [2, 4, 8, 12], [2, 3, 7, 10], [2, 3, 6, 9], [2, 2, 6, 8], [1, 2, 5, 7], [1, 1, 4, 6],
  [1, 1, 3, 5], [0, 1, 1, 4], [1, 2, 2, 2], [1, 1, 2, 2], [1, 1, 1, 2], [1, 1, 1, 2], [1, 1, 1, 2], [1, 1, 1, 1], [0, 0, 0, 1], [0, 0, 0, 0],
];
const LAST = STOPS[STOPS.length - 1].to, SPEED = 34, BACK = 160, POP = .35, APART = .06;                             // minutes a second, on and back; seconds
const rnd = random(12);
const flown = LANES.map(sums => sums.flatMap((n, k) => {      // when they pass, in minutes, and where their nose points
  const from = k ? STOPS[k - 1].to : 0, more = n - (k ? sums[k - 1] : 0), wide = (STOPS[k].to - from) / more;
  return Array.from({length: more}, (_, i) => ({t: from + wide * (i + rnd.between(.2, .8)), turn: rnd.pick([1, -1]) * rnd.between(.7, 2.2)}));
}));

/** The sound of all lanes in one long picture: louder where a plane passes. */
function tape(w, r) {
  const cv = document.createElement('canvas'), g = cv.getContext('2d'), k = Math.min(2, devicePixelRatio || 1), noise = random(5);
  cv.width = Math.round(w * k); cv.height = Math.round(r * flown.length * k);
  g.scale(k, k);
  g.fillStyle = C.hear;
  flown.forEach((planes, i) => {
    for (let x = 1; x < w - 2; x += 4) {
      const t = x / w * LAST, near = planes.reduce((a, p) => Math.max(a, Math.exp(-(((t - p.t) / 2.2) ** 2))), 0);
      const a = r * (.08 + .16 * noise() + .18 * near);
      g.globalAlpha = .4 + .45 * near;
      g.fillRect(x, r * (i + .5) - a, 2, 2 * a);
    }
  });
  return cv;
}

export default function mount(root) {
  let now = 0, goal = 0, asked = -1, since = 0, size = '', at = null, begun = false;                              // minutes on tape; stops; seconds
  const host = h('div');
  root.append(host);
  addEventListener('beforeprint', () => { begun = true; goal = asked = STOPS.length - 1; now = LAST; since = -1e9; show(); });      // on paper the tapes have run to their end
  const s = stage(host, {ratio: 2.3, narrow: .68, draw, label: ''});

  function draw(g, w, H, t, dt) {
    if (size !== `${w} ${H}`) {
      size = `${w} ${H}`;
      const small = w < 560, m = small ? 10 : 28, top = small ? 64 : 84, r = (H - top - (small ? 10 : 20)) / LANES.length;
      const x0 = m, x1 = w - m - r * 1.05;
      at = {small, m, top, r, x0, x1, X: a => x0 + (x1 - x0) * a / LAST, tape: tape(x1 - x0, r)};
    }
    const {small, m, top, r, x0, x1, X} = at, end = STOPS[goal].to;
    if (s.playing) {
      now = now < end ? Math.min(end, now + SPEED * dt) : Math.max(end, now - BACK * dt);
      const k = STOPS.findLastIndex(b => b.to <= now + 1e-6);
      if (k !== asked) { if (k > asked) since = t; asked = k; show(); }
    }
    const x = X(now), low = top + r * LANES.length, found = asked < 0 ? 0 : STOPS[asked].found, had = asked < 1 ? 0 : STOPS[asked - 1].found;
    const pop = i => i < had ? 1 : clamp((t - since - (i - had) * APART) / POP, 0, 1);

    // the scale: when it was asked, and how many places it had found by then
    text(g, 'after', m, small ? 22 : 30, {size: small ? 12 : 14, color: C.soft});
    text(g, 'found', m, small ? 47 : 63, {size: small ? 12 : 14, color: C.soft});
    STOPS.forEach((b, k) => {
      const a = X(b.to);
      text(g, b.name[0], a, small ? 22 : 30, {size: small ? 12 : 14, color: k <= asked ? C.ink : C.soft, align: 'center'});
      line(g, [[a, top - 5], [a, low]], {color: C.line, width: 1, dash: [3, 4]});
      if (k > asked) return;
      const big = k < asked ? 1 : clamp((t - since) / POP, 0, 1);
      g.save(); g.globalAlpha *= big; text(g, String(b.found), a, small ? 50 : 67, {size: small ? 22 : 32, head: true, color: C.you, align: 'center'}); g.restore();
    });

    // the lanes, and the sound that is on tape so far
    g.fillStyle = C.lift;
    for (let i = 0; i < LANES.length; i++) { g.globalAlpha = i < found ? .4 + .35 * pop(i) : .4; g.beginPath(); g.roundRect(x0, top + r * i + 1.5, w - 2 * m, r - 3, 4); g.fill(); }
    g.globalAlpha = 1;
    if (x > x0 + 1) g.drawImage(at.tape, 0, 0, at.tape.width * (x - x0) / (x1 - x0), at.tape.height, x0, top, x - x0, r * LANES.length);

    // the planes, and at the head of each lane its mark
    flown.forEach((planes, i) => {
      const y = top + r * (i + .5);
      for (const p of planes) {
        const age = (now - p.t) / SPEED;                      // seconds since it passed
        plane(g, X(p.t), y, p.turn, {size: r * .74 * (age >= 0 ? 1 + .7 * Math.exp(-6 * age) : 1), alpha: age >= 0 ? 1 : .2});
      }
      const v = i < found ? pop(i) : 0, u = r / 35, a = x + r * .55;
      dot(g, a, y, r * .5, C.bg);
      if (v < 1) { g.save(); g.globalAlpha *= .8 * (1 - v); dot(g, a, y, r * .24, null, C.soft); g.restore(); }
      if (v > 0) pin(g, a, y + 18 * u, {size: u * Math.min(1, v * 1.6) * (1 + .6 * Math.sin(Math.PI * v))});
    });
    if (s.playing && now === end && t - since > POP + APART * LANES.length) s.pause();
  }

  const say = says(), places = readout('Places found', 'you'), near = readout('Planes near by', 'know'), wrong = readout('Wrong places');
  const pick = choice({label: 'How long it records', value: '0', options: STOPS.map(({name: [a, b]}, k) => [String(k), [a, h('i', {}, b)]]), change: k => to(+k)});
  const next = button('Keep recording', () => { if (goal === STOPS.length - 1) { now = 0; asked = -1; } to((goal + 1) % STOPS.length); }, {main: true});
  root.append(tells(say, places, near, wrong), row(next, pick),
    h('figcaption', {}, 'A ring turns into a pin when the program has found the place. The totals are measured. Which plane passes when, and in which lane, is made up.'));

  function to(k) {
    goal = k; begun = true;
    pick.value = String(k);
    next.textContent = k === STOPS.length - 1 ? 'Start again' : 'Keep recording';
    if (calm.matches) { now = STOPS[k].to; asked = k; since = -1e9; show(); s.redraw(); } else s.play();
  }
  function show() {
    const {name, found, near: n, words} = STOPS[Math.max(0, asked)], each = String(Math.round(n / 2) / 10);
    say.set(words);
    places.set(`${found} of 20`, `after ${name.join('')}`);
    near.set(each, 'on average');
    wrong.set('0', '');
    s.say(`20 recordings, each after ${name.join('')}: ${found} places found, none of them wrong. On average ${each} planes had come near.`);
  }
  s.tap(x => {                                                // to the length nearest to the finger
    const off = STOPS.map(b => Math.abs(at.X(b.to) - x));
    to(off.indexOf(Math.min(...off)));
  });
  show();
  if (calm.matches) to(0);
  else new IntersectionObserver((all, me) => { if (all.some(e => e.isIntersecting)) { me.disconnect(); if (!begun) to(0); } }, {threshold: .45}).observe(host);
}
