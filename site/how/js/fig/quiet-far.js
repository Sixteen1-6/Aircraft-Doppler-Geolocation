// How a plane's tone sinks towards the noise with distance. Left: the five planes we heard, and what each would be at other distances by the
// law of the growing bubble. Right: an invented picture of a line that strong.
import {stage, C, text, line, dot, plane, axes, colour} from '../lib/stage.js';
import {row, choice, readout, says, tells, h} from '../lib/ui.js';
import {pass, random, clamp, km} from '../lib/physics.js';
import {json} from '../lib/data.js';

// Planes 1 to 5: the line each drew, and how many times stronger than the noise at its pitch its clearest tone was, on average from half a
// minute before the closest moment to half a minute after it (measured for this page).
const LOUD = [[1, 164], [5, 88], [7, 25], [2, 38], [11, 4.6]];
const NEAR = 1000, FAR = 100000, LEAST = .3, TOP = 20000, W = 160, H = 100;

export default async function mount(root) {
  const {accounts} = await json('places.json');
  // [name, closest distance (m), height (m), times stronger than the noise there]
  const heard = LOUD.map(([k, times], i) => { const [, , at, up] = accounts[0].earns.find(e => e[0] === k); return [`Plane ${i + 1}`, at, up, times]; });
  const r = random(11), noise = Float32Array.from({length: W * H}, () => -Math.log(1 - r())), px = new Uint8Array(W * H);
  let who = 0, d = 12000, picture = null, P = null;

  const loud = (i, at) => heard[i][3] * (heard[i][1] / at) ** 2;
  const paint = () => {                                       // the invented picture: noise plus one line of that strength
    const top = loud(who, d), f = [], a = [];
    for (let x = 0; x < W; x++) { const p = pass((x / (W - 1) - .5) * 150 + d / 343, {v: 100, d, f0: 120}); f.push((200 - p.f) / 140 * H); a.push(top * (d / p.r) ** 2); }
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const power = noise[y * W + x] + a[x] * Math.exp(-(((y - f[x]) / 1.1) ** 2) / 2);
      px[y * W + x] = 255 * clamp(Math.log10(power / Math.LN2) * 10 / 24, 0, 1);
    }
    picture = colour(px, W, H);
  };

  const box = h('div');
  root.append(box);
  const s = stage(box, {ratio: 2.15, narrow: .8, draw, label: ''});
  function draw(g, w, hh) {
    const small = w < 560, L = small ? {x: 62, y: 34, w: w - 88, h: hh * .56 - 74} : {x: 74, y: 44, w: w * .56 - 74, h: hh - 96}, log = Math.log10;
    P = axes(g, {
      ...L, tr: [log(NEAR), log(FAR)], fr: [log(LEAST), log(TOP)], xs: (small ? [1, 10, 100] : [1, 2, 5, 10, 20, 50, 100]).map(v => log(1000 * v)),
      ys: [0, 1, 2, 3, 4], fx: v => `${Math.round(10 ** v / 1000)} km`, fy: v => `${(10 ** v).toLocaleString('en-GB')}×`, yName: 'How many times stronger than the noise',
    });
    g.fillStyle = '#00000038'; g.fillRect(L.x, P.Y(0), L.w, L.y + L.h - P.Y(0));
    text(g, 'drowned in the noise', L.x + 10, L.y + L.h - 9, {size: 12, color: C.soft});
    g.save(); g.beginPath(); g.rect(L.x, L.y, L.w, L.h); g.clip();
    heard.forEach((_, i) => {
      const ends = [NEAR, FAR].map(at => [log(at), log(loud(i, at))]);
      line(g, ends, {X: P.X, Y: P.Y, color: C.hear, ...i === who ? {width: 2.5} : {width: 1, alpha: .45}});
    });
    g.restore();
    heard.forEach(([name, at, , times], i) => {
      dot(g, P.X(log(at)), P.Y(log(times)), i === who ? 5.5 : 3.5, C.hear, C.bg);
      if (i === who) text(g, `${name}, as we heard it`, P.X(log(at)) + 12, P.Y(log(times)) - 8, {size: 12.5, color: C.hear, halo: C.bg});
    });
    plane(g, P.X(log(d)), P.Y(clamp(log(loud(who, d)), log(LEAST), 4.2)), Math.PI / 2, {size: small ? 28 : 34});

    const Q = small ? {x: 16, y: hh * .56 + 26, w: w - 32, h: hh * .44 - 42} : {x: w * .56 + 40, y: 44, w: w * .44 - 68, h: hh - 96};
    if (picture) { g.imageSmoothingEnabled = true; g.drawImage(picture, Q.x, Q.y, Q.w, Q.h); }
    text(g, 'Invented picture of a line this strong', Q.x, Q.y - 9, {size: 12, color: C.soft});
  }
  const which = choice({label: 'Whose sound?', value: '0', options: heard.map(([name], i) => [String(i), name]), change: v => { who = +v; show(); }});
  const say = says(), level = readout('Stronger than the noise', 'hear'), high = readout('Above the horizon');
  root.append(tells(say, level, high), row(which), h('figcaption', {}, 'Drag the plane to another distance. How strong the five planes were '
    + 'was measured for this page, on their clearest tone and in the minute round the closest moment.'));
  const write = v => v >= 100 ? (Math.round(v / 10) * 10).toLocaleString('en-GB') : v >= 9.95 ? String(Math.round(v)) : v.toFixed(1);
  function show() {
    const times = loud(who, d), name = heard[who][0].toLowerCase(), up = heard[who][2], angle = Math.asin(Math.min(1, up / d)) * 180 / Math.PI;
    paint();
    level.set(`${write(times)}×`);
    high.set(d < up ? 'overhead' : angle < 9.95 ? `${angle.toFixed(1)}°` : `${Math.round(angle)}°`);
    const look = times > 30 ? 'a bright line' : times > 6 ? 'easy to see' : times > 1.5 ? 'a faint line' : 'lost in the noise';
    say.set(`From ${km(d, d < 9950 ? 1 : 0)} away, ${name} would be ${look}, if nothing but distance counted.`
      + (d > 20000 && times > 1.5 ? ' In truth hardly anybody hears a plane that far away.' : ''));
    s.say(`How many times stronger than the noise a plane’s tone is, against its distance. ${say.textContent}`);
    s.redraw();
  }
  s.handle({
    at: () => P ? [P.X(Math.log10(d)), P.Y(clamp(Math.log10(loud(who, d)), Math.log10(LEAST), 4.2))] : [0, 0], hint: true,
    label: 'Distance of the plane', value: () => say.textContent,
    move: x => { d = clamp(10 ** P.T(x), NEAR, FAR); show(); },
  });
  show();
}
