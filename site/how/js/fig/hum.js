// When was this recorded? The hum of one real hour is a strip of paper, the pitch of the power grid through that day is the
// roll it was torn from. Slide the strip along the roll until it fits. Above, the strip enlarged; below it the whole day,
// and how well the strip fits at every start that was tried. The page works all of it out here.
import {stage, watch, calm, C, text, line, dot, colour} from '../lib/stage.js';
import {row, choice, button, tries, tells, says, readout, h} from '../lib/ui.js';
import {clamp, ease, mix, random} from '../lib/physics.js';
import {glide, listen, stop as hush} from '../lib/sound.js';
import {json} from '../lib/data.js';
import {america, joined} from '../lib/maps.js';
import {byHand} from '../stamps.js';
import {DAY, HOUR, NEED, load, pitch, search, turned} from './hum-match.js';

const LAST = DAY - HOUR, SHOWN = 57;                          // the last start there can be; thousandths of a hertz drawn either way
const FIRST = [6.1, 9.2];                                     // the strip slides from here to there once, by itself, in hours
const NAMES = {east: 'Eastern', west: 'Western', texas: 'Texas'}, PLACE = {east: 'the East', west: 'the West', texas: 'Texas'};
const GLOW = Uint8ClampedArray.from({length: 1024}, (_, i) => [128, 187, 255, 255 * clamp(((i >> 2) - 66) / 120, 0, 1) ** 1.15][i & 3]);
const SPOTS = {east: [702, 315], west: [168, 235], texas: [450, 454]};      // where their names stand on the map
const SOFT = {size: 12, color: C.soft};
const SECS = 12, BUZZ = [1, .55, .8, .4, .5, .3, .25, .2];     // how long the hour sounds; a transformer buzzes at 120 Hz and its multiples
const TORN = Array.from({length: 80}, (r => () => r.between(-1, 1))(random(8)));

const time = (s, short = false) => new Date(Math.round(s) * 1000).toISOString().slice(11, short ? 16 : 19);
const words = n => n.toLocaleString('en-GB');

export default async function mount(root) {
  const [data, us] = await Promise.all([load(), json('us.json')]), {lines, known, areas} = data;
  const strips = {right: data.strip, turned: turned(data.strip)};
  const glow = Object.fromEntries(Object.entries(strips).map(([k, q]) => [k, colour(q.px, q.w, q.h, GLOW)]));
  const kept = new Map();                                     // what is known about a grid and a side of the strip: all fits, and which were tried
  let grid = 'east', side = 'right', start = FIRST[1] * HOUR, slide = 0, running = 0, sound = 0, busy = false, B = null, day = null, land = null;

  function now(g = grid, turn = side) {
    const key = `${g} ${turn}`;
    if (!kept.has(key)) { const r = search(strips[turn], lines[g]); kept.set(key, {...r, tried: new Uint8Array(r.fit.length), all: false}); }
    return kept.get(key);
  }
  const fits = () => now().lead >= NEED;                       // does any start on this line stand out?

  root.classList.add('hold');
  const box = h('div');
  root.append(box);
  const s = stage(box, {ratio: 2.1, narrow: .69, draw, label: ''});

  // ---- the drawing
  function plan(w, hh) {
    const small = w < 560, map = w > 980 ? 276 : 0, left = small ? 42 : 58, right = w - (small ? 10 : 22), top = small ? 32 : 36;
    const free = hh - top - (small ? 104 : 106), M = {x: left, y: top, w: right - left - map, h: free * .56};
    const D = {x: left, y: M.y + M.h + 52, w: right - left, h: free * .2};
    const F = {x: left, y: D.y + D.h + 14, w: D.w, h: free * .24}, W = M.w * (small ? .82 : .74);
    return {small, map, w, hh, M, D, F, W, side: (M.w - W) / 2, X: t => D.x + t / DAY * D.w, T: x => (x - D.x) / D.w * DAY};
  }
  const strip = () => B.M.x + B.side + slide;                  // the left edge of the enlarged strip: the start

  function draw(g, w, hh) {
    if (B?.w !== w || B.hh !== hh) { B = plan(w, hh); day = null; land = null; }
    enlarged(g);
    whole(g);
    scores(g);
    thread(g);
    if (B.map) country(g);
  }

  /** The torn edge of the strip, down or up along x. */
  function edge(g, x, y0, y1, first) {
    const n = Math.max(4, Math.round(Math.abs(y1 - y0) / 7));
    for (let i = 0; i <= n; i++) g.lineTo(x + (i && i < n ? 2.6 * TORN[(i + first) % TORN.length] : 0), y0 + (y1 - y0) * i / n);
  }
  function enlarged(g) {
    const {M, W, small} = B, x0 = strip(), per = HOUR / W, T = x => start + (x - x0) * per, X = t => x0 + (t - start) / per;
    const Y = m => M.y + M.h / 2 - m / SHOWN * M.h / 2;
    g.fillStyle = C.sea; g.fillRect(M.x, M.y, M.w, M.h);
    for (const m of [-50, 0, 50]) {
      line(g, [[M.x, Y(m)], [M.x + M.w, Y(m)]], {color: C.faint, width: 1});
      text(g, (60 + m / 1000).toFixed(2), M.x - (small ? 5 : 8), Y(m), {...SOFT, align: 'right', base: 'middle'});
    }
    text(g, 'Hz', M.x - (small ? 5 : 8), M.y - 9, {...SOFT, align: 'right'});
    g.save();
    g.beginPath(); g.rect(M.x, M.y - 30, M.w, M.h + 60); g.clip();
    const gap = small ? 1200 : 600;
    for (let t = Math.ceil(Math.max(0, T(M.x)) / gap) * gap; t <= Math.min(DAY, T(M.x + M.w)); t += gap) {
      g.fillStyle = C.line; g.fillRect(X(t), M.y + M.h - 6, 1, 6);
      const x = X(t), free = x > M.x + 18 && x < M.x + M.w - 18 && Math.abs(x - x0) > 26;       // not at the rim, and not under the knob
      if (free) text(g, time(t, true), x, M.y + M.h + 7, {...SOFT, align: 'center', base: 'top'});
    }
    g.save();                                                 // the strip: darker paper, with the hum on it
    g.beginPath();
    edge(g, x0, M.y, M.y + M.h, 0); edge(g, x0 + W, M.y + M.h, M.y, 37);
    g.closePath();
    g.fillStyle = C.deep; g.fill();
    g.clip();
    g.imageSmoothingEnabled = true;
    const {w: n, h: high, reach} = strips[side], a = 12 / HOUR * W, tall = (2 * reach + 1) / 2 / SHOWN * M.h;
    g.drawImage(glow[side], 0, 0, n, high, x0 + a, M.y + M.h / 2 - tall / 2, n * 8 / HOUR * W, tall);
    g.restore();
    g.lineJoin = 'round';
    for (const [x, y0, y1, first] of [[x0, M.y, M.y + M.h, 0], [x0 + W, M.y + M.h, M.y, 37]]) {
      g.beginPath(); edge(g, x, y0, y1, first);
      g.strokeStyle = C.you; g.lineWidth = first ? 1.5 : 2.5; g.stroke();
    }
    const pts = [];                                           // the roll: the line of the grid runs on, on both sides of the strip
    for (let i = Math.floor(Math.max(0, T(M.x)) / 8) - 1; i * 8 < T(M.x + M.w) + 8; i++) pts.push([X(i * 8), Y(pitch(lines[grid], i * 8))]);
    const fast = busy ? .22 : 1;
    g.save();
    g.beginPath(); g.rect(M.x, M.y, M.w, M.h); g.clip();
    line(g, pts, {color: C.deep, width: 5, alpha: .75 * fast});
    line(g, pts, {color: C.know, width: small ? 1.6 : 2, alpha: .5 * fast});
    g.beginPath(); g.rect(x0, M.y, W, M.h); g.clip();
    line(g, pts, {color: C.know, width: small ? 1.6 : 2, alpha: fast});
    g.restore();
    g.restore();
    if (sound && !calm.matches) {                             // a point runs along with the sound
      const t = start + clamp((performance.now() - sound) / 1000 / SECS, 0, 1) * HOUR, m = pitch(lines[grid], t);
      if (Number.isFinite(m)) dot(g, X(t), Y(m), 6.5, C.know, C.deep);
    }
    const blue = small ? 'the recording' : `the hum in the recording${side === 'right' ? '' : ', turned around'}`;
    text(g, blue, x0 + 10, M.y + M.h - 10, {size: 12, bold: true, color: C.hear, halo: C.deep});
    text(g, `${small ? '' : 'the pitch of '}the ${NAMES[grid]} grid`, M.x + M.w, M.y - 12, {size: 12, bold: true, align: 'right'});
    text(g, time(start), x0, M.y - 12, {size: small ? 15 : 17, bold: true, color: C.you});
  }

  /** The day's line, drawn once for every size and grid: its middle, and how far it swings within a pixel. */
  function roll() {
    const {D} = B, k = Math.min(2, devicePixelRatio || 1), cv = document.createElement('canvas'), g = cv.getContext('2d');
    cv.width = Math.round(D.w * k); cv.height = Math.round(D.h * k);
    g.scale(k, k);
    const n = Math.round(D.w), Y = m => D.h / 2 - m / SHOWN * D.h / 2, low = [], high = [], mid = [];
    for (let x = 0; x < n; x++) {
      const v = [];
      for (let i = Math.floor(x / n * DAY / 8); i <= (x + 1) / n * DAY / 8; i++) { const m = pitch(lines[grid], i * 8); if (Number.isFinite(m)) v.push(m); }
      const ok = v.length > 0;
      low.push([x, ok ? Y(Math.min(...v)) + .4 : NaN]); high.push([x, ok ? Y(Math.max(...v)) - .4 : NaN]);
      mid.push([x, ok ? Y(v.reduce((a, b) => a + b, 0) / v.length) : NaN]);
    }
    g.globalAlpha = .45; g.fillStyle = C.know;
    for (let x = 0; x < n; x++) if (low[x][1] > high[x][1]) g.fillRect(x, high[x][1], 1, low[x][1] - high[x][1]);
    g.globalAlpha = 1;
    line(g, mid, {color: C.know, width: 1.3});
    return {cv, grid};
  }
  function whole(g) {
    const {D, F, X, small} = B, a = X(start), b = X(start + HOUR);
    g.fillStyle = C.sea; g.fillRect(D.x, D.y, D.w, D.h);
    line(g, [[D.x, D.y + D.h / 2], [D.x + D.w, D.y + D.h / 2]], {color: C.faint, width: 1});
    g.fillStyle = C.deep; g.fillRect(a, D.y, b - a, D.h);
    const {w: n, h: high, reach} = strips[side], tall = (2 * reach + 1) / 2 / SHOWN * D.h;
    g.save();
    g.beginPath(); g.rect(a, D.y, b - a, D.h); g.clip();
    g.drawImage(glow[side], 0, 0, n, high, a, D.y + D.h / 2 - tall / 2, b - a, tall);
    g.restore();
    const late = start > DAY / 2;                             // then the words stand on the left, clear of the thread
    text(g, small ? 'the whole day' : 'the whole day, 8 September 2026', late ? D.x : D.x + D.w, D.y - 7, {...SOFT, align: late ? 'left' : 'right'});
    if (day?.grid !== grid) day = roll();
    g.drawImage(day.cv, D.x, D.y, D.w, D.h);
    g.strokeStyle = C.you; g.lineWidth = 1.5; g.strokeRect(a, D.y, b - a, D.h);
    for (let hour = 0; hour <= 24; hour += D.w < 760 ? 6 : 3) {
      const x = X(hour * HOUR), side = hour ? hour === 24 ? 'right' : 'center' : 'left';
      g.fillStyle = C.faint; g.fillRect(x, D.y, 1, F.y + F.h - D.y);
      text(g, `${hour}:00${hour === 24 && !small ? ' UTC' : ''}`, x, F.y + F.h + 8, {...SOFT, align: side, base: 'top'});
    }
  }

  /** How well the strip fits, for the starts that were tried: the best one of each pixel. */
  function scores(g) {
    const {F, X, small} = B, r = now(), top = 15.5, low = -4.8, Y = v => F.y + F.h - (v - low) / (top - low) * F.h, n = Math.round(F.w), tops = new Float32Array(n + 1).fill(NaN);
    r.fit.forEach((v, i) => { if (r.tried[i]) { const x = Math.round(i * 8 / DAY * n); if (!(tops[x] > v)) tops[x] = v; } });
    line(g, [[F.x, Y(0)], [F.x + F.w, Y(0)]], {color: C.faint, width: 1});
    const late = r.best.s > DAY * .6;                          // then its words stand on the left
    if (r.all) {
      line(g, [[F.x, Y(r.luck.fit)], [F.x + F.w, Y(r.luck.fit)]], {color: C.soft, width: 1, dash: [3, 5]});
      const x = late ? F.x + (F.h < 84 ? 130 : 6) : F.x + F.w - 4;
      text(g, small ? 'luck' : 'as far as luck gets', x, Y(r.luck.fit) - 6, {...SOFT, align: late ? 'left' : 'right', halo: C.bg});
    }
    line(g, Array.from(tops, (v, i) => [F.x + i, Y(v)]), {color: C.you, width: 1.4});
    text(g, 'How well it fits', F.x + 6, F.y + 13, {...SOFT, halo: C.bg});
    if (r.all) {
      const x = X(r.best.s), high = Y(r.best.fit), look = {size: small ? 13 : 14, bold: true, color: C.you, align: late ? 'right' : 'left', halo: C.bg};
      if (fits()) text(g, `${small ? '' : 'Fits at '}${time(r.best.s)}`, x + (late ? -11 : 11), high + 9, look);
      else dot(g, x, high, 4, C.bg, C.you);
    }
    B.dot = [X(start), Y(r.at(start))];
  }

  /** The start of the recording is one pink thread through all three pictures. */
  function thread(g) {
    const {M, D, X, W} = B, a = X(start), b = X(start + HOUR), x0 = strip(), y0 = M.y + M.h, y1 = D.y;
    g.save();
    g.globalAlpha = .09; g.fillStyle = C.you;
    g.beginPath(); g.moveTo(x0, y0 + 24); g.lineTo(x0 + W, y0 + 24); g.lineTo(b, y1); g.lineTo(a, y1); g.closePath(); g.fill();
    g.restore();
    line(g, [[x0 + W, y0 + 24], [b, y1]], {color: C.you, width: 1, alpha: .5});
    line(g, [[x0, y0], [x0, y0 + 24], [a, y1], B.dot], {color: C.you, width: 2});
    for (const [x, y] of grips()) dot(g, x, y, 7, C.you, C.ink);
    dot(g, ...B.dot, 4.5, C.you, C.ink);
  }
  const grips = () => B ? [[strip(), B.M.y + B.M.h + 24], [B.X(start), B.D.y + B.D.h + 7]] : [[0, 0], [0, 0]];

  /** The three grids on the map, with the best fit found on each. */
  function country(g) {
    const {M, map, w} = B, W = map - 24, H = W * 610 / 975, x = w - 18 - W, y = M.y + (M.h - H) / 2 - 12;
    land ||= {us: america(us, W, H), all: new Path2D(joined(us.outline)), ...Object.fromEntries(Object.entries(areas).map(([k, d]) => [k, new Path2D(d)]))};
    const {k} = land.us, shade = name => { g.fillStyle = name === grid ? '#3d679f' : C.land; g.fill(land[name]); };
    B.country = {x, y, k};
    g.save();
    g.translate(x, y);
    g.save();
    g.scale(k, k);
    g.clip(land.all);
    g.fillStyle = C.sea; g.fillRect(0, 0, 975, 610);
    shade('west'); shade('east');
    g.fillStyle = C.sea; g.fill(land.state);
    shade('texas');
    g.restore();
    land.us.draw(g, {fill: null, alpha: .7});
    let any = false;
    for (const [name, [a, b]] of Object.entries(SPOTS)) {
      const on = name === grid, r = kept.get(`${name} ${side}`), known = r?.all;
      any ||= known;
      text(g, NAMES[name], a * k, b * k, {size: 12, bold: on, color: on ? C.ink : C.soft, align: 'center'});
      if (known) text(g, r.best.fit.toFixed(1), a * k, b * k + 18, {size: 15, bold: true, color: C.you, align: 'center'});
    }
    text(g, any ? 'The best fit on each grid' : 'Three grids, three lines', W / 2, H + 22, {...SOFT, align: 'center'});
    g.restore();
  }

  // ---- moving the strip
  const stop = () => { cancelAnimationFrame(running); running = 0; busy = false; if (sound) hush(); };
  function put(t) {
    const r = now(), was = start;
    start = clamp(t, 0, LAST);
    begins.set(time(start), 'UTC');
    fit.set(r.at(start).toFixed(1).replace('-', '−'), r.all ? `luck gets up to ${r.luck.fit.toFixed(1)}` : 'by luck: −2 to 2');
    r.tried.fill(1, Math.round(Math.min(was, start) / 8), Math.round(Math.max(was, start) / 8) + 1);        // everything it slid over
    s.redraw();
  }
  function run(ms, f, end = () => {}) {
    stop();
    if (calm.matches) { f(1); end(); s.redraw(); return; }
    const t0 = performance.now(), step = t => {
      const u = clamp((t - t0) / ms, 0, 1);
      running = u < 1 ? requestAnimationFrame(step) : 0;
      f(u);
      s.redraw();
      if (u === 1) end();
    };
    running = requestAnimationFrame(step);
  }
  const go = (t, ms = 1100, end = tell) => { const a = start, b = slide; run(ms, u => { slide = b * (1 - ease(u)); put(mix(a, t, ease(u))); }, end); };

  function every() {                                          // tries all starts of the day, then slides into the best one
    const r = now(), end = () => { r.all = true; r.tried.fill(1); };
    slide = 0;
    if (calm.matches) { end(); put(r.best.s); tell(); return; }
    r.all = false;
    r.tried.fill(0);
    start = 0;
    run(3600, u => { busy = true; put(u * LAST); }, () => {
      busy = false;
      end();
      start = clamp(r.best.s + (r.best.s > LAST / 2 ? -1 : 1) * 900, 0, LAST);
      go(r.best.s, 1700);
    });
    say.set('Trying every start of the day, 8 seconds apart…');
  }

  /** The pixel of the day that is pointed at holds ten starts or more: the one of them that fits best. */
  function within(x) {
    const r = now(), half = DAY / B.D.w / 2, t = clamp(B.T(x), 0, LAST);
    let best = Math.round(t / 8);
    for (let i = Math.ceil((t - half) / 8); i <= (t + half) / 8; i++) if (r.fit[i] > r.fit[best]) best = i;
    return best * 8 === Math.round(r.best.s / 8) * 8 ? r.best.s : best * 8;
  }

  // ---- in words
  function tell() {
    const r = now(), f = r.at(start), off = start - r.best.s, near = fits() && Math.abs(off) <= 60, at = `${time(r.best.s)} UTC`;
    let what = f > 2 ? 'A few bumps agree here. That happens at many places, by luck.' : 'The white line misses the glow. This is not when it was recorded.';
    if (near && Math.abs(off) < 5) what = r.all ? `One start stands out from all ${words(r.fit.length)}: ${at}. The planes say ${time(known)}.`
      : `It fits. The white line lies in the glow from end to end. So the hour began at ${at}.`;
    else if (near) what = `Nearly. The bumps are the same, but the strip lies ${Math.abs(Math.round(off))} seconds too `
      + (off < 0 ? 'early. Push it to the right.' : 'late. Push it to the left.');
    else if (r.all && Math.abs(off) < 1) {
      if (side === 'turned') what = 'Turned around, the strip fits nowhere. The same pitches are on it, but in the wrong order.';
      else what = r.lead > 1 ? `No answer. The best start leads the next one by ${r.lead.toFixed(1)}. Luck does that now and then, so ${NEED} is asked for.`
        : `No start stands out. The best one fits no better than the next, although the hum is clear. So it isn’t from ${PLACE[grid]}.`;
    }
    say.set(what);
    name(what);
  }
  const name = (what = '') => s.say(`The hum of one recorded hour, laid on the pitch of the ${NAMES[grid]} grid on 8 September 2026. `
    + `The strip begins at ${time(start)} UTC. Fit ${now().at(start).toFixed(1)}. ${what}`);

  // ---- hands
  const hand = f => byHand('hum', () => fits() && Math.abs(start - now().best.s) < 5, f);
  const lay = hand(x => { stop(); slide = 0; put(within(x)); tell(); }), by = hand(seconds => { stop(); slide = 0; put(start + seconds); tell(); });
  s.handle({
    at: () => grips()[1], label: 'Start of the recording, on the whole day', hint: true, cursor: 'ew-resize', value: () => `${time(start)}, fit ${now().at(start).toFixed(1)}`,
    move: lay, nudge: (dx, dy, big) => by((dx || -dy) * (big ? HOUR : 300)),
  });
  const close = s.handle({
    at: () => grips()[0], label: 'Start of the recording, enlarged', cursor: 'ew-resize', value: () => `${time(start)}, fit ${now().at(start).toFixed(1)}`,
    move: x => pull(x - strip()), nudge: (dx, dy, big) => by((dx || -dy) * (big ? 60 : 4)),
  });
  /** Moves the strip by dx pixels along the enlarged line. At the rim the line comes along. */
  const pull = hand(dx => {
    stop();
    const was = start;
    put(start + dx * HOUR / B.W);
    slide = clamp(slide + (start - was) * B.W / HOUR, -B.side, B.side);
    tell();
  });
  const settle = () => { if (slide) { const b = slide; run(350, u => { slide = b * (1 - ease(u)); }); } };
  for (const end of ['pointerup', 'pointercancel']) close.el.addEventListener(end, settle);
  /** Which grid is pointed at on the map. */
  function region(x, y) {
    if (!B?.map || x < B.country.x || y > B.D.y - 24) return null;
    const u = (x - B.country.x) / B.country.k, v = (y - B.country.y) / B.country.k;
    return v > 400 && u > 330 && u < 530 ? 'texas' : u < 330 ? 'west' : 'east';
  }
  s.canvas.addEventListener('pointermove', e => { s.canvas.style.cursor = region(e.offsetX, e.offsetY) ? 'pointer' : 'ew-resize'; });
  let held = null;
  s.scrub((x, y, phase) => {
    if (phase === 'start') {
      const to = region(x, y), a = B.X(start), b = B.X(start + HOUR), on = x > a - 8 && x < b + 8;
      if (to) other(to);
      // the strip itself comes along; elsewhere on the day the strip's middle goes to the pointer, on the curve its start
      held = to ? null : {x, y, close: y < B.D.y - 14, off: y > B.F.y ? 0 : on ? a - x : (a - b) / 2, still: true, moves: false};
    }
    if (!held || phase === 'start') return;
    if (phase === 'move') {
      const dx = Math.abs(x - held.x), dy = Math.abs(y - held.y);
      held.still &&= dx < 4 && dy < 4;
      held.moves ||= dx >= 4 && dx > dy;                       // not yet for a finger that only scrolls the page
      if (!held.moves) return;
      if (held.close) { pull(x - held.x); held.x = x; } else lay(x + held.off);
    } else {
      if (held.close) settle(); else if (held.still) lay(held.x + held.off);
      held = null;
    }
  });

  // ---- controls
  const say = says('Drag the strip along the day, or let the page try every start.'), begins = readout('The strip begins at', 'you'), fit = readout('How well it fits', 'you');
  const options = Object.entries(NAMES).map(([k, name]) => [k, [name, h('i', {}, ' grid')]]);          // phones leave “grid” out
  const which = choice({label: 'Line of the grid', hidden: true, value: grid, options, change: v => other(v)});
  const best = () => { if (now().all) go(now().best.s); else every(); };
  function pick(g, turn, then) {                              // another line, or the strip turned around
    stop();
    grid = which.value = g; side = turn;
    around.textContent = side === 'right' ? 'Turn the strip around' : 'Turn the strip back';
    put(start);
    then();
  }
  const other = g => pick(g, side, now().all ? best : tell);  // after a search the next grid is searched as well
  const more = tries([
    ['Put it one minute off', () => pick('east', 'right', () => go(now().best.s + 60, 900))],
    ['Turn the strip around', () => pick(grid, side === 'right' ? 'turned' : 'right', best)],
  ]), around = more.lastChild;
  const hear = listen('Hear the hum', () => {                 // the white line in the strip, with its wander a hundred times larger
    const n = 360, curve = Array.from({length: n + 1}, (_, k) => {
      const m = pitch(lines[grid], start + k / n * HOUR);
      return Number.isFinite(m) ? [k / n * SECS, 120 + .2 * m] : [k / n * SECS, 120, 0];
    });
    stop();
    glide(curve, {timbre: BUZZ, done: () => { sound = 0; s.redraw(); }});
    sound = performance.now() + 60;
    const follow = () => { if (sound && !calm.matches) { s.redraw(); requestAnimationFrame(follow); } };
    follow();
  });
  root.append(tells(say, begins, fit), row(button('Try every start', every, {main: true}), which, hear), more,
    h('figcaption', {}, 'The strip and the three lines are real, and your browser works out every fit by itself. Times are UTC, four hours ahead of New York that day. ',
      'The sound is made from the white line: an hour in 12 seconds, with its wander a hundred times larger.'));

  start = FIRST[0] * HOUR;
  put(start);
  name();
  const eye = watch(box, -.4 * innerHeight, near => {          // once the picture is in the middle of the window, and nobody has touched it
    if (near) eye.disconnect();
    if (near && start === FIRST[0] * HOUR) go(FIRST[1] * HOUR, 2600, name);
  });
}
