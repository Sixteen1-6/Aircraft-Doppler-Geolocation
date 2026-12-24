// Whoever looks in more places finds more accidents. A crowd throws coins, and everyone with tails sits down. The luckiest one's
// row of heads is the longer the more people take part: about 3.3 more for ten times as many. The places of a search are such a crowd.
import {stage, calm, C, text, line, dot} from '../lib/stage.js';
import {row, button, choice, tries, says, tells, h} from '../lib/ui.js';
import {clamp, mix, random} from '../lib/physics.js';

const SIZES = [10, 100, 1000, 10000, 100000], EYE = 14, GAP = 1.2, TALL = 1.75;        // m: the balcony we look from, from one to the next, a person
const UP = .6, SIT = .35, MOST = 25, SMALL = 9;              // s: a coin's flight, and sitting down; heads at the top of the chart; px: figures below are only dots
const COATS = [[255, 255, 255], [208, 224, 248], [160, 192, 236]], DOWN = [38, 82, 138], AIR = [84, 128, 186], DARK = [6, 26, 56], NIGHT = '#061a38';
const num = v => v.toLocaleString('en-GB'), mean = v => v.reduce((a, b) => a + b, 0) / v.length;
const heads = n => n === 1 ? '1 head' : `${n} heads in a row`, after = n => `after ${n} throw${n === 1 ? '' : 's'}`;

export default function mount(root) {
  const r = random(29669), marks = SIZES.map(() => []), queue = [];
  let size = 2, crowd = null, G = null, k = 0, clock = -1;   // k: the throws so far, all heads for those who stand; clock: s into the next one, or -1
  let shown = null, next = null, job = null, end = 0;        // the crowd as painted: after k throws, and ahead of time after one more

  const box = h('div');
  root.classList.add('hold');
  root.append(box);
  const s = stage(box, {ratio: 2.35, narrow: .72, draw});

  function layout(w, hh) {
    const small = w < 560, cw = small ? w : Math.round(w * (w < 900 ? .5 : .63)), ch = small ? Math.round(hh * .57) : hh, sky = ch * (small ? .36 : .3), f = cw * .86;
    return {w, h: hh, small, cw, ch, sky, f, near: f * EYE / (ch - sky - (small ? 8 : 16)),
      at: j => { const k = f / crowd.z[j]; return [cw / 2 + k * crowd.x[j], sky + k * EYE, k * TALL]; }};                 // px: x, y of the feet, height
  }

  // ---- the crowd: in rows from the front to the horizon, as wide as the picture
  function gather(n) {
    const pick = random(2);
    crowd = {n, x: new Float32Array(n), z: new Float32Array(n), coat: Uint8Array.from({length: n}, () => pick() * 3), runs: new Uint8Array(n), left: [n], rows: []};
    seat();
    k = 0; clock = -1; shown = next = null;
    paint();
  }
  function seat() {
    const {n, x, z, rows} = crowd, shift = random(4);
    rows.length = 0;
    for (let i = 0, d = G.near; i < n; d += GAP) {
      const to = Math.min(n, i + Math.floor(G.cw / G.f * d / GAP) - 1), mid = (i + to - 1) / 2;
      rows.push([d, i, to]);
      for (; i < to; i++) { x[i] = (i - mid + shift.between(-.28, .28)) * GAP; z[i] = d + shift.between(-.3, .3); }
    }
  }
  function toss() {                                          // how many heads each of them throws before the first tails
    const {runs, left, n} = crowd;
    do {
      left.length = 1; left[0] = n;
      for (let i = 0; i < n; i++) { runs[i] = Math.min(60, -Math.log2(1 - r())); for (let a = 1; a <= runs[i]; a++) left[a] = (left[a] || 0) + 1; }
    } while (!left[1]);
  }
  const paint = () => { job = brush(shown ? k + 1 : k); };
  function* brush(k) {                                       // the crowd after k throws, the farthest first; it takes breaks, so that nothing stutters
    const {cw, ch, sky, f, near} = G, {n, x, z, coat, runs, rows} = crowd, q = Math.min(2, devicePixelRatio || 1);
    const cv = h('canvas', {width: Math.round(cw * q), height: Math.round(ch * q)}), g = cv.getContext('2d'), W = cv.width;
    let i = rows.length - 1;
    if (f * TALL / rows[i][0] < SMALL) {
      const im = g.createImageData(W, Math.ceil((sky + EYE / TALL * SMALL + 3) * q)), px = new Uint32Array(im.data.buffer);
      for (; i >= 0 && f * TALL / rows[i][0] < SMALL; i--) {
        const [d, from, to] = rows[i], shades = [...COATS, DOWN].map(v => pack(far(v, d))), tall = f * TALL / d * q, wide = Math.max(1, Math.round(tall * .34));
        const edge = pack(DARK.map((c, m) => mix(far(DOWN, d)[m], c, tall / q / SMALL)));       // the farther, the paler the lines between them
        for (let j = from; j < to; j++) {
          const up = runs[j] >= k, color = shades[up ? coat[j] : 3];
          const foot = Math.round((sky + f * EYE / z[j]) * q), a = Math.max(0, Math.round((cw / 2 + f * x[j] / z[j]) * q - wide / 2));
          for (let b = foot - Math.ceil(tall * (up ? 1 : .45)); b < foot; b++) { px[b * W + a] = edge; px.fill(color, b * W + a + 1, b * W + Math.min(W, a + 1 + wide)); }
        }
        if (performance.now() > end) yield;
      }
      g.putImageData(im, 0, 0);
    }
    g.scale(q, q);
    g.strokeStyle = NIGHT;
    for (; i >= 0; i--) {
      const [d, from, to] = rows[i];
      g.lineWidth = Math.min(1.4, f * TALL / d * .06);
      for (let c = 3; c >= 0; c--) {
        g.beginPath();
        for (let j = from; j < to; j++) if ((runs[j] >= k ? coat[j] : 3) === c) person(g, ...G.at(j), c < 3);
        g.fillStyle = `rgb(${far([...COATS, DOWN][c], d).join()})`;
        g.stroke(); g.fill();
      }
      if (performance.now() > end) yield;
    }
    return cv;
  }
  function work() {
    if (!job) return;
    end = performance.now() + 7;
    const {done, value} = job.next();
    if (done) { job = null; if (shown) next = value; else { shown = value; if (clock >= 0) paint(); } }
    s.redraw();
  }

  // ---- the game
  function start() {
    toss();
    k = 0; clock = 0; shown = next = null;
    if (calm.matches) { k = crowd.left.length - 1; finish(); } else s.play();
    paint();
    words();
  }
  function finish() {
    clock = -1;
    marks[size].push(k);
    s.pause();
    words();
  }
  function step(dt) {
    if (!shown) return;
    clock += dt * (k < 3 ? 1 : 1.6);
    if (!next) clock = Math.min(clock, UP);                  // a slow machine is still painting
    if (clock < UP + SIT) return;
    shown = next; next = null; k++; clock = 0;
    if (crowd.left[k + 1]) paint(); else finish();
    words();
  }

  function draw(g, w, hh, t, dt) {
    if (G?.w !== w || G.h !== hh) { G = layout(w, hh); if (crowd) { seat(); shown = next = null; clock = Math.min(clock, 0); paint(); } else gather(SIZES[size]); }
    work();
    if (clock >= 0) step(dt);
    if (queue.length) { for (const [i, v] of queue.splice(0, calm.matches ? 100 : 2)) marks[i].push(v); if (!queue.length) { if (clock < 0) s.pause(); words(); } }
    square(g);
    const u = clamp((clock - UP) / SIT, 0, 1);
    for (const [cv, alpha] of [[shown, next ? 1 - u : 1], [next, u]]) if (cv && alpha) { g.globalAlpha = alpha; g.drawImage(cv, 0, 0, G.cw, G.ch); }
    g.globalAlpha = 1;
    if (clock >= 0 && clock < UP) coins(g, clock / UP);
    if (clock < 0 && k) winners(g);
    title(g);
    chart(g);
  }
  function square(g) {                                       // a wide square at night, houses far behind it
    const {cw, ch, sky, f} = G, up = g.createLinearGradient(0, 0, 0, sky), floor = g.createLinearGradient(0, sky, 0, ch), side = random(8);
    up.addColorStop(0, '#04122a'); up.addColorStop(1, '#174377'); floor.addColorStop(0, '#0f3565'); floor.addColorStop(1, '#0b2850');
    g.fillStyle = up; g.fillRect(0, 0, cw, sky); g.fillStyle = floor; g.fillRect(0, sky, cw, ch - sky);
    for (let x = -4; x < cw;) { const wide = side.between(9, 34), tall = side.between(4, 17); g.fillStyle = '#0a2750'; g.fillRect(x, sky - tall, wide, tall + 1); x += wide; }
    g.strokeStyle = '#ffffff10'; g.lineWidth = 1; g.beginPath();
    for (let d = 24; d < 240; d *= 1.16) { g.moveTo(0, sky + f * EYE / d); g.lineTo(cw, sky + f * EYE / d); }
    for (let a = -9; a <= 9; a++) { g.moveTo(cw / 2 + a * 5, sky); g.lineTo(cw / 2 + a * cw * .16, ch); }
    g.stroke();
  }
  function coins(g, u) {                                     // above the heads of all who still stand
    g.fillStyle = C.ink; g.beginPath();
    for (let j = 0, n = Math.min(crowd.n, G.small ? 500 : 1300); j < n; j++) {
      if (crowd.runs[j] < k) continue;
      const [x, y, tall] = G.at(j), v = clamp(u * 1.3 - j * .618 % 1 * .3, 0, 1), a = Math.max(1.1, tall * .075), up = y - tall * (1.08 + 4 * v * (1 - v));
      g.moveTo(x + a, up); g.ellipse(x, up, a, a * (.2 + .8 * Math.abs(Math.cos(v * 16))), 0, 0, 7);
    }
    g.fill();
  }
  function winners(g) {                                      // a light on those who stood longest
    const all = [];
    for (let j = 0; j < crowd.n && all.length < 5; j++) if (crowd.runs[j] >= k) all.push(G.at(j));
    for (const [x, y, tall] of all) {
      const wide = Math.max(9, tall * .5), from = Math.max(G.small ? 62 : 88, y - 190), beam = g.createLinearGradient(0, from, 0, y);
      beam.addColorStop(0, '#ffffff00'); beam.addColorStop(1, '#ffffff70');
      g.beginPath(); g.moveTo(x - 3, from); g.lineTo(x + 3, from); g.lineTo(x + wide, y); g.ellipse(x, y, wide, wide * .3, 0, 0, Math.PI); g.closePath();
      g.fillStyle = beam; g.fill();
      if (tall < SMALL) dot(g, x, y - tall / 2, 2.4, C.ink); else { g.beginPath(); person(g, x, y, tall, true); g.fillStyle = C.ink; g.fill(); }
    }
  }
  function title(g) {
    const {small} = G, x = small ? 14 : 26, y = small ? 36 : 52, over = clock < 0 && k, n = crowd.left[k];
    const [big, more] = over ? [heads(k), n === 1 ? `by the luckiest of ${num(crowd.n)} people` : `by ${n} of ${num(crowd.n)} people`]
      : clock < 0 ? [`${num(crowd.n)} people`, 'each of them has a coin'] : [`${num(n)} standing`, k ? after(k) : 'everyone throws'];
    text(g, big, x, y, {size: small ? 26 : 38, head: true, halo: NIGHT});
    text(g, more, x + 1, y + (small ? 19 : 25), {size: small ? 12.5 : 15, color: C.soft, halo: NIGHT});
  }

  // ---- the longest rows, crowd by crowd
  function chart(g) {
    const {w, h: hh, small, cw, ch} = G, x0 = small ? 38 : cw + 62, x1 = w - (small ? 8 : 22), y0 = hh - (small ? 42 : 60), y1 = small ? ch + 34 : 62;
    const X = i => x0 + (i + .5) * (x1 - x0) / 5, Y = v => y0 - v / MOST * (y0 - y1), averages = marks.map((v, i) => [X(i), Y(v.length ? mean(v) : NaN)]);
    g.fillStyle = '#082247'; if (small) g.fillRect(0, ch, w, hh - ch); else g.fillRect(cw, 0, w - cw, hh);
    text(g, 'longest row of heads', small ? 14 : cw + 24, small ? ch + 21 : 38, {size: small ? 12.5 : 14});
    for (let v = 0; v <= 20; v += 5) {
      line(g, [[x0, Y(v)], [x1, Y(v)]], {color: C.faint, width: 1});
      text(g, v, x0 - 8, Y(v), {size: 12, color: C.soft, align: 'right', base: 'middle'});
    }
    g.fillStyle = '#ffffff10'; g.fillRect(x0 + size * (x1 - x0) / 5, y1, (x1 - x0) / 5, y0 - y1);
    SIZES.forEach((n, i) => text(g, num(n), X(i), y0 + 17, {size: 12, align: 'center', bold: i === size}));
    text(g, 'people in the crowd', (x0 + x1) / 2, y0 + (small ? 34 : 38), {size: 12, color: C.soft, align: 'center'});
    marks.forEach((list, i) => {                             // equal ones side by side
      const seen = {}, step = Math.min(small ? 4.2 : 6, (x1 - x0) / 5 / Math.max(1, ...Object.values(list.reduce((o, v) => { o[v] = (o[v] || 0) + 1; return o; }, {}))));
      for (const v of list) { const m = seen[v] = (seen[v] || 0) + 1; dot(g, X(i) + (m % 2 ? -1 : 1) * (m >> 1) * step, Y(v), small ? 2 : 2.8, '#9dc0f0'); }
    });
    if (marks.every(v => v.length > 4)) {
      line(g, averages, {width: 2.5});
      [`${steep().toFixed(1)} more heads for`, 'ten times as many people'].forEach((v, i) => text(g, v, x1 - 8, Y(6.2) + 17 * i, {size: 12.5, align: 'right', halo: '#082247'}));
    }
    if (k) dot(g, X(size), Y(k), small ? 4.5 : 6, C.ink, clock < 0 ? C.hear : null);
    G.pick = (x, y) => (small ? y > ch : x > cw) && x > x0 && clamp(Math.floor((x - x0) / (x1 - x0) * 5), 0, 4);
  }
  const steep = () => (mean(marks[4]) - mean(marks[0])) / 4;

  // ---- controls
  const say = says(), people = choice({label: 'People in the crowd', value: '2', options: SIZES.map((n, i) => [String(i), num(n)]), change: v => pick(+v)});
  const pick = i => { size = i; people.value = i; gather(SIZES[i]); words(); s.redraw(); };
  root.append(tells(say), row(button('Everyone throws', start, {main: true}), people), tries([
    ['Ten people', () => { pick(0); start(); }],
    ['A hundred thousand people', () => { pick(4); start(); }],
    ['Twenty crowds of every size', () => {
      for (let i = 0; i < 100; i++) queue.push([i % 5, Math.floor(-Math.log2(-Math.expm1(Math.log(1 - r()) / SIZES[i % 5])))]);
      if (calm.matches) s.redraw(); else s.play();
    }],
  ]));
  s.tap((x, y) => { const i = G.pick(x, y); if (i === false) start(); else pick(i); });
  function words() {
    const n = num(SIZES[size]), stand = crowd?.left[k];
    say.set(clock >= 0 ? `Everyone throws. Whoever gets tails sits down${k ? `, and ${after(k)} ${num(stand)} of ${n} still stand${stand === 1 ? 's' : ''}` : ''}.`
      : marks.every(v => v.length > 4) ? `On average the luckiest of ten people gets ${mean(marks[0]).toFixed(1)} heads in a row, `
        + `the luckiest of 100,000 gets ${mean(marks[4]).toFixed(1)}. Nobody had any skill.`
        : k ? `The luckiest of ${n} people got ${heads(k)}. That took no skill, only a crowd.`
          : `${n} people have a coin each. Everyone throws, and whoever gets tails sits down.`);
    s.say(`A square at night with a crowd of ${n} people who throw coins. ${say.textContent}`);
  }
  words();
}

const far = (v, d) => v.map((c, i) => Math.round(mix(c, AIR[i], clamp(d / 900, 0, .55))));                                 // paler with the distance
const pack = ([a, b, c]) => (255 << 24 | c << 16 | b << 8 | a) >>> 0;
function person(g, x, y, tall, up) {
  const wide = tall * (up ? .17 : .2), body = tall * (up ? .78 : .34), head = tall * .115;
  g.roundRect(x - wide, y - body, 2 * wide, body, wide * .8);
  g.moveTo(x + head, y - body - head * .6); g.arc(x, y - body - head * .6, head, 0, 7);
}
