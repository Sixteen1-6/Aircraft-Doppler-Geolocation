// How a plane's line sinks into the noise with distance. Left: the four planes we heard, and what they would be at other
// distances. Right: an invented picture of a line that loud.
import {stage, C, FONT, text, line, dot, plane, axes, colour} from '../lib/stage.js';
import {row, choice, readout, says, tells, h} from '../lib/ui.js';
import {pass, random, clamp, km} from '../lib/physics.js';
import {json} from '../lib/data.js';

// How far each line stood above the background, dB: the mean along it from a minute before to a minute after.
const HEARD = [['Plane 1', 6110, 15], ['Plane 2', 3640, 10.7], ['Plane 3', 8200, 6.5], ['The Caravan', 8410, 7]];
const NEAR = 500, FAR = 32000, LOST = 3, W = 160, H = 100;

export default async function mount(root) {
  const quiet = await json('quiet.json'), limit = quiet.limit.propeller, missed = quiet.examples.map(e => e.plane.d);
  const r = random(11), noise = Float32Array.from({length: W * H}, () => -Math.log(1 - r()) / Math.LN2), px = new Uint8Array(W * H);
  let who = 1, d = 3000, picture = null, P = null;

  const loud = (i, at) => HEARD[i][2] - 20 * Math.log10(at / HEARD[i][1]);
  const paint = () => {                                       // the invented picture: noise plus one line of that loudness
    const top = 10 ** (loud(who, d) / 10), f = [], a = [];
    for (let x = 0; x < W; x++) { const p = pass((x / (W - 1) - .5) * 150 + d / 343, {v: 100, d, f0: 120}); f.push((200 - p.f) / 140 * H); a.push(top * (d / p.r) ** 2); }
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const power = noise[y * W + x] + a[x] * Math.exp(-(((y - f[x]) / 1.1) ** 2) / 2);
      px[y * W + x] = 255 * clamp(Math.log10(power) * 10 / 24, 0, 1);
    }
    picture = colour(px, W, H);
  };

  const box = h('div');
  root.append(box);
  const s = stage(box, {ratio: 2.15, narrow: .8, draw, label: ''});
  function draw(g, w, hh) {
    const small = w < 560, L = small ? {x: 40, y: 34, w: w - 56, h: hh * .56 - 74} : {x: 54, y: 40, w: w * .56 - 54, h: hh - 92};
    const lx = Math.log10(NEAR), hx = Math.log10(FAR);
    P = axes(g, {...L, tr: [lx, hx], fr: [-4, 40], xs: [500, 1000, 2000, 4000, 8000, 16000, 32000].filter((_, i) => !small || i % 2).map(Math.log10), ys: [0, 10, 20, 30, 40],
      fx: v => `${+(10 ** v / 1000).toFixed(1)} km`, yName: 'How far the line stands above the noise, dB'});
    g.fillStyle = '#ffffff12'; g.fillRect(L.x, P.Y(LOST), L.w, L.y + L.h - P.Y(LOST));

    line(g, [[P.X(Math.log10(limit)), L.y], [P.X(Math.log10(limit)), L.y + L.h]], {color: C.you, width: 1.5, dash: [5, 5]});
    text(g, km(limit, 0), P.X(Math.log10(limit)) + 6, L.y + 12, {size: 12, color: C.you});
    text(g, 'lost in the noise', P.X(Math.log10(limit)) + 9, P.Y(-3), {size: 12, color: C.soft});
    g.save(); g.beginPath(); g.rect(L.x, L.y, L.w, L.h); g.clip();
    HEARD.forEach((_, i) => line(g, [[lx, loud(i, NEAR)], [hx, loud(i, FAR)]], {X: P.X, Y: P.Y, color: C.hear, ...i === who ? {width: 2.5} : {width: 1, alpha: .45}}));
    g.restore();
    HEARD.forEach(([name, at, dB], i) => {
      dot(g, P.X(Math.log10(at)), P.Y(dB), i === who ? 5 : 3.5, C.hear, C.bg);
      if (small && i !== who) return;
      g.font = `400 12px ${FONT}`;
      const words = `${name}, heard`, x = Math.min(P.X(Math.log10(at)) + 11, w - 8 - g.measureText(words).width);
      text(g, words, x, P.Y(dB) + [-7, -7, 3, -12][i], {size: 12, color: C.hear, halo: C.bg});           // the last two stand close together
    });
    for (const m of missed) dot(g, P.X(Math.log10(m)), P.Y(-1), 4, null, C.ink);
    text(g, 'passed, not heard', P.X(Math.log10(Math.min(...missed))) + (small ? -4 : 8), P.Y(-1) - 10, {size: 12});
    plane(g, P.X(Math.log10(d)), P.Y(clamp(loud(who, d), -4, 40)), Math.PI / 2, {size: 32});

    const Q = small ? {x: 40, y: hh * .56 + 26, w: w - 56, h: hh * .44 - 44} : {x: w * .56 + 36, y: 40, w: w * .44 - 60, h: hh - 92};
    if (picture) { g.imageSmoothingEnabled = true; g.drawImage(picture, Q.x, Q.y, Q.w, Q.h); }
    text(g, `Invented picture: a plane ${km(d)} away`, Q.x, Q.y - 9, {size: 12, color: C.soft});
  }
  const which = choice({label: 'A plane as loud as', value: '1', options: [['0', 'Plane 1'], ['1', 'Plane 2, the quietest'], ['2', 'Plane 3'], ['3', 'The Caravan']],
    change: v => { who = +v; show(); }});
  const say = says(), level = readout('Above the noise by', 'hear');
  root.append(tells(say, level), row(which), h('figcaption', {}, 'Drag the plane to another distance. Even plane 2, the quietest of the four, would stand '
    + `${loud(1, limit).toFixed(0)} dB above the noise at ${km(limit, 0)}. The six rings are planes that passed places on our list, and nobody heard them.`));
  function show() {
    const dB = loud(who, d), name = HEARD[who][0].replace(/^[PT]/, a => a.toLowerCase());
    paint();
    level.set(`${dB.toFixed(0)} dB`);
    say.set(`From ${km(d)} away, ${name} would be ${dB > 12 ? 'impossible to miss' : dB > 6 ? 'easy to see' : dB > LOST ? 'hard to see' : 'lost in the noise'}.`);
    s.say(`How far a plane’s line stands above the noise, against its distance. ${say.textContent}`);
    s.redraw();
  }
  s.handle({
    at: () => P ? [P.X(Math.log10(d)), P.Y(clamp(loud(who, d), -4, 40))] : [0, 0], label: 'Distance of the plane', hint: true, value: () => km(d),
    move: x => { d = clamp(10 ** P.T(x), NEAR, FAR); show(); },
  });
  show();
}
