// The scene before the part "The planes". The title is a window: inside its letters one real day of flights passes over
// the United States, outside them the same map is nearly dark. Scrolling runs the day, from the evening before to the
// moment our recording starts. Then the window opens, and the reader goes through it.
import {scene, HEAD} from '../lib/scene.js';
import {C, pin, watch} from '../lib/stage.js';
import {json, flights} from '../lib/data.js';
import {joined} from '../lib/maps.js';
import {at, clamp, mix} from '../lib/physics.js';
import {newYork} from './day.js';
import {pack, routes, lights} from './scene-lights.js';
import {title, tally} from './scene-type.js';

const W = 975, H = 610, HOME = [876.8, 210.2];               // the map of us.json, and Oyster Bay on it
const SEA = '#05152d', LAND = '#081f40', LINE = '#d6e8ff';
const NIGHT = [24, 72, 150], DAY = [74, 144, 230], OPEN = [24, 72, 146];     // the land through the window, and when it is open
const smooth = (a, b, x) => { const u = clamp((x - a) / (b - a), 0, 1); return u * u * (3 - 2 * u); };
const sheet = (w, h) => Object.assign(document.createElement('canvas'), {width: w, height: h});

/** Hours after midnight UTC. It starts at 8:15 pm in New York, runs fast through the night and slows down towards 4:17 pm. */
const hours = u => .25 + 33.07 * u - 13.03 * u * u;

/** Where the sun sets or rises: the place x on the middle line of the map, how much the line leans, and the side with
 *  daylight. Taken from the sun's real height on that day, good to a few minutes. */
const horizon = h => h < 5 ? {x: 680 - 265 * h, lean: -.045 - .16 * h, side: -1} : {x: 780 - 260 * (h - 11), lean: .27 - .155 * (h - 11), side: 1};

export default async function mount(root) {
  const [day, us, all] = await Promise.all([json('day.json'), json('us.json'), flights()]);
  const flown = pack(all), outline = new Path2D(joined(us.outline)), states = new Path2D(us.states);
  const air = {t: day.air.jet.map((_, i) => (i + .5) * day.air.step), g: day.air.jet.map((_, i) => day.kinds.reduce((n, k) => n + day.air[k][i], 0))};
  let M = null, past = 0, was = 0, late = 0, beat = 0;        // the maps; seconds the day has gone on by itself; the last u; the time a moment ago; frames

  // ---- what is drawn once for each size. In a tall window the map is wider than the window and moves east with the day.
  function prepare(w, h) {
    const real = Math.min(2, devicePixelRatio || 1), px = Math.min(real, Math.sqrt(5.2e6 / w / h)), tall = w < .8 * h;        // on very large screens less sharp
    const k = Math.max(w / W, h / H) * (tall ? 1.02 : 1.1) * px, cw = Math.round(w * px), ch = Math.round(h * px), spare = W * k - cw;
    const west = Math.round(spare * (tall ? .42 : 0)), east = Math.round(spare * (tall ? .92 : 1)), top = Math.round((H * k - ch) / 2);
    const m = {w, h, px, real, k, cw, ch, west, east, top, mw: east - west + cw, wall: sheet(cw, ch), lit: lights(flown, cw, ch, 1.15 * px)};
    // more night where words stand: t is a height, g how much
    const over = tally.low(w, h) / h, under = 1 - (root.nextElementSibling?.offsetHeight || h * .22) / h, clear = over + .14;
    m.veil = {t: [0, over - .02, clear, Math.max(clear, under - .16), Math.max(clear, under + .01), 1], g: [.95, .88, 0, 0, .88, .97]};
    m.dim = Float32Array.from({length: ch}, (_, y) => 1 - at(m.veil, y / ch));
    m.rows = [m.dim.findIndex(v => v > .1), m.dim.findLastIndex(v => v > .1)];
    paint(m);
    routes(flown, {scale: k, left: west, top, w: m.mw, h: ch}, () => M === m).then(ways => { if (ways) { paint(m, ways); s.redraw(); } });
    return m;
  }
  function paint(m, ways) {
    const map = (land, sea, coast, border, way, dark) => {
      const cv = sheet(m.mw, m.ch), g = cv.getContext('2d'), water = new Path2D();
      if (land) { g.fillStyle = land; g.fillRect(0, 0, m.mw, m.ch); }
      g.setTransform(m.k, 0, 0, m.k, -m.west, -m.top);
      water.rect(0, 0, W, H); water.addPath(outline);
      g.fillStyle = sea; g.fill(water, 'evenodd');
      g.strokeStyle = LINE; g.lineJoin = 'round';
      g.globalAlpha = border; g.lineWidth = .6 * m.px / m.k; g.stroke(states);
      g.globalAlpha = coast; g.lineWidth = 1.1 * m.px / m.k; g.stroke(outline);
      g.setTransform(1, 0, 0, 1, 0, 0);
      if (ways) { g.globalAlpha = way; g.drawImage(ways, 0, 0); }
      g.globalAlpha = 1;
      g.fillStyle = g.createLinearGradient(0, 0, 0, m.ch);
      m.veil.t.forEach((y, i) => g.fillStyle.addColorStop(y, `rgba(5, 21, 45, ${m.veil.g[i] * dark})`));
      g.fillRect(0, 0, m.mw, m.ch);
      return cv;
    };
    m.night = map(LAND, SEA, .24, .05, .13, .55);
    m.bright = map(null, 'rgba(9, 32, 70, .72)', .8, .2, .8, 1);
  }
  // The largest scene of the page: it gives its memory back while it is far away.
  const near = on => {
    if (on && !M && s.w) M = prepare(s.w, s.h);
    if (on || !M) return;
    for (const cv of [M.night, M.bright, M.wall, M.lit.canvas]) cv.width = 0;
    M = null;
  };

  // ---- the bright map: daylight on the land, the lines of all flights, and the planes. x, y, w, h: the part that is needed.
  function inside(g, [x, y, w, h], left, hour, open) {
    const {k, top, west, cw, ch} = M, sun = horizon(hour), dusk = 137 * k, a = sun.x * k - left, b = 300 * k - top;      // dusk: how wide it is, from day to night
    const light = [[0, 0], [cw, 0], [0, ch], [cw, ch]].map(([X, Y]) => clamp(.5 + (X - a - sun.lean * (Y - b)) / dusk * sun.side / 2, 0, 1));
    const land = u => `rgb(${NIGHT.map((c, i) => Math.round(mix(mix(c, DAY[i], smooth(0, 1, u)), OPEN[i], open)))})`;
    if (light.every(u => u === light[0])) g.fillStyle = land(light[0]);
    else {
      const r = dusk / (1 + sun.lean ** 2) * sun.side;
      g.fillStyle = g.createLinearGradient(a - r, b + r * sun.lean, a + r, b - r * sun.lean);
      for (let i = 0; i <= 6; i++) g.fillStyle.addColorStop(i / 6, land(i / 6));
    }
    g.fillRect(x, y, w, h);
    g.drawImage(M.bright, x + left - west, y, w, h, x, y, w, h);
    g.drawImage(M.lit.canvas, x + left - M.shift, y, w, h, x, y, w, h);
  }
  // ---- the wall of night in front of it, with the letters cut out. They grow from the stem of the l.
  function wall(T, left, stem, zoom) {
    const g = M.wall.getContext('2d'), k = M.px * zoom, letters = how => { for (const {word, x, y} of T.words) g[how](word, x, y); };
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.globalCompositeOperation = 'copy'; g.drawImage(M.night, M.west - left, 0);
    g.globalCompositeOperation = 'source-over';
    if (zoom < 2) { g.globalAlpha = .28 * (2 - zoom); g.drawImage(M.lit.canvas, M.shift - left, 0); }
    g.setTransform(k, 0, 0, k, (M.px - k) * stem[0], (M.px - k) * stem[1]);
    g.font = `600 ${T.size}px ${HEAD}`;
    if (zoom < 2) { g.globalAlpha = .55 * (2 - zoom); g.strokeStyle = LINE; g.lineWidth = 2 / zoom; g.lineJoin = 'round'; letters('strokeText'); }
    g.globalAlpha = 1;
    g.globalCompositeOperation = 'destination-out'; letters('fillText');
  }

  const label = 'The planes. Behind these letters a day of real flights passes over a map of the United States, from evening to the next afternoon.';
  const s = scene(root, {label, rest: .5, draw(g, w, h, u, t, dt) {
    if (!M || M.w !== w || M.h !== h) M = prepare(w, h);
    const {px, k, cw, ch} = M, T = title(g, ['The', 'planes'], w, h), left = Math.round(mix(M.west, M.east, u)), open = smooth(.6, .96, u);
    // Not everything in every frame: the planes in one, the wall in the next. While nobody scrolls, what is dim can wait longer.
    const first = !dt || M.shift === undefined, still = left === M.left && Math.abs(u - was) < 1e-4, turn = ++beat % (still ? 8 : 2);
    past = Math.min(1e4, past + dt * 90) * Math.exp(-Math.abs(u - was) * 9);         // a minute and a half each second, until the reader scrolls on
    was = u; M.left = left;
    const now = hours(u) * 3600 + past;
    late = dt ? late + (now - late) * Math.min(1, dt * 5) : now;        // fast scrolling makes long tails

    const box = open ? [0, 0, cw, ch] : around(T, px), all = first || open || turn === 0;
    if (first || turn % 2 === 0) {
      M.lit.draw(now, clamp(now - late, 840, 1800), clamp(late - now, 0, 1800), {scale: k, left, top: M.top}, M.dim, all ? M.rows : [box[1], box[1] + box[3]]);
      M.shift = left;
    }
    if (open < 1 && (first || turn === 1 || open && !still)) {
      const {x, y} = T.words[1], stem = [x + .73 * T.size, y - .36 * T.size];                  // behind the p, in the middle of the l
      wall(T, left, stem, (1.2 * Math.max(stem[0], w - stem[0]) / (.065 * T.size)) ** open);   // until the l is wider than the window
    }
    g.save();
    g.setTransform(M.real / px, 0, 0, M.real / px, 0, 0);
    inside(g, box, left, now / 3600, open);
    if (open < 1) g.drawImage(M.wall, 0, 0);
    g.restore();
    tally(g, w, h, (Math.round(at(air, now) / 10) * 10).toLocaleString('en-US'), 'aircraft in the air', {over: `New York, ${newYork(now)}`});
    const down = smooth(.88, 1, open);                     // the recording starts: this is where the microphone stood
    if (down) here(g, (HOME[0] * k - left) / px, (HOME[1] * k - M.top) / px, down, t);
  }});
  // The part of the window with the title in it, in pixels of the maps.
  function around(T, px) {
    const x = Math.max(0, Math.floor((T.words[0].x - 4) * px)), y = Math.max(0, Math.floor((T.words[0].y - .8 * T.size) * px));
    const right = Math.max(...T.words.map(a => a.x + a.width)) + 4, low = T.words[1].y + .3 * T.size;
    return [x, y, Math.min(M.cw, Math.ceil(right * px)) - x, Math.ceil(low * px) - y];
  }
  function here(g, x, y, down, t) {
    const u = t % 2.4 / 2.4;
    g.globalAlpha = down * (1 - u); g.strokeStyle = C.you; g.lineWidth = 1.6;
    g.beginPath(); g.ellipse(x, y, 4 + 26 * u, (4 + 26 * u) * .5, 0, 0, 7); g.stroke();
    g.globalAlpha = 1;
    pin(g, x, y - 40 * (1 - down) ** 2, {size: .95, alpha: down});
  }
  watch(s.host, 1500, near);
}
