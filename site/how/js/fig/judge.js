// The recording as judge. Drag the microphone: the lines the two planes would draw there are laid over the real picture
// of the sound, and how bright it is under them is the score. The strip below each picture is the same picture,
// shifted column by column so that the expected line lies level.
import {stage, calm, C, text, line, dot, plane, pin, colour, lut} from '../lib/stage.js';
import {row, button, tries, says, tells, h} from '../lib/ui.js';
import {nearest, where, at, clamp, clock, ease, mix, km} from '../lib/physics.js';
import {json} from '../lib/data.js';
import {view, coast, scale} from '../lib/maps.js';
import {byHand} from '../stamps.js';
import {judge, climb, glass} from './judge-score.js';

const BOX = [-21000, -18500, 17500, 18500], MIC = 5, HALF = 75, OFF = 14;     // map, m; height, m; seconds and Hz shown
const FOLD = .37;                                             // the map's share of a phone's screen
const RANDOM = 5, START = [-9000, 6500];                      // what random places get, dB; where the reader begins
const CROSSING = [-211, 425], SENT = [2138, 3066];            // where the program's two lines cross; when the planes were beside it, s
const GO = 'Start where the two lines crossed, then climb', BEAT = 300;           // ms for one round of the climb

export default async function mount(root) {
  const data = await json('planes.json'), planes = data.planes.slice(0, 2), score = await judge(planes);
  const best = score.top;
  const mic = {x: START[0], y: START[1]}, trail = new Map();
  let now = score(mic.x, mic.y), was = now.total, feel = '', V = null;
  let state = 'free', trip = 0, busy = false, walk = null, cross = 0;          // what goes on; the climber; how much of the two lines is drawn

  const bright = lut([[0, 10, 40, 80], [.2, 20, 66, 124], [.45, 92, 158, 236], [.7, 200, 226, 255], [1, 255, 255, 255]]);
  const parts = planes.map((p, k) => {
    const ax = score.pictures[k], strip = document.createElement('canvas'), rail = document.createElement('canvas');
    strip.width = 300; strip.height = 57;
    return {p, ax, strip, rail, sky: colour(ax.px, ax.w, ax.h, bright), image: strip.getContext('2d').createImageData(300, 57)};
  });

  const box = h('div');
  root.append(box);
  const s = stage(box, {ratio: 1.86, narrow: .6, draw, label: ''});

  function level(k) {                                         // the picture straightened along the line of plane k
    const {ax, image, strip} = parts[k], {f0, curve, late} = now.each[k], mid = planes[k].closest;
    for (let i = 0; i < 300; i++) {
      const t = mid - HALF + i / 299 * 2 * HALF, f = f0 * at(curve, t - late), x = Math.floor((t - ax.t[0]) / (ax.t[1] - ax.t[0]) * ax.w);
      for (let j = 0; j < 57; j++) {
        const y = Math.floor((ax.f[1] - f - OFF + j / 56 * 2 * OFF) / (ax.f[1] - ax.f[0]) * ax.h), v = y < 0 || y >= ax.h ? 0 : ax.px[y * ax.w + x];
        image.data.set(bright.subarray(v * 4, v * 4 + 4), (j * 300 + i) * 4);
      }
    }
    strip.getContext('2d').putImageData(image, 0, 0);
  }

  function draw(g, w, hh) {
    const small = w < 560, M = small ? {w, h: hh * FOLD} : {w: w * .47, h: hh};
    map(g, M, small);
    const R = small ? {x: 14, y: M.h + 12, w: w - 28, h: hh - M.h - 82} : {x: M.w + 26, y: 18, w: w - M.w - 50, h: hh - 128};
    [0, 1].forEach(k => ear(g, k, {x: R.x, y: R.y + k * (R.h / 2 + 3), w: R.w, h: R.h / 2 - 5}, small));
    meter(g, {x: R.x, y: hh - (small ? 64 : 96), w: R.w, h: small ? 54 : 84}, small);
  }

  function map(g, M, small) {
    V = {...view(BOX, M.w, M.h), w: M.w, h: M.h};
    g.save();
    g.beginPath(); g.rect(0, 0, M.w, M.h); g.clip();
    coast(g, data.land, V, M.w, M.h);
    for (const [, [x, y, v]] of trail) {                      // where you have been, brighter where it fitted better
      const u = clamp((v - RANDOM) / (best - RANDOM), 0, 1);
      g.globalAlpha = .1 + .75 * u;
      dot(g, V.X(x), V.Y(y), Math.max(5, 420 * V.k), C.you);
    }
    g.globalAlpha = 1;
    planes.forEach((p, k) => {
      line(g, p.track.map(v => [v[1], v[2]]), {X: V.X, Y: V.Y, color: C.know, width: 1.5, alpha: .7});
      const near = nearest(p.track, [mic.x, mic.y, MIC]);
      line(g, [[V.X(mic.x), V.Y(mic.y)], [V.X(near.at[0]), V.Y(near.at[1])]], {color: C.you, width: 1.5, dash: [4, 5]});
      plane(g, V.X(near.at[0]), V.Y(near.at[1]), near.heading, {size: small ? 24 : 32});
      const inside = p.track.filter(v => V.X(v[1]) > 10 && V.X(v[1]) < M.w - 10 && V.Y(v[2]) > 30 && V.Y(v[2]) < M.h - 40), q = inside[k ? 0 : inside.length - 1];
      text(g, `Plane ${k + 1}`, k ? V.X(q[1]) + 14 : M.w - 10, V.Y(q[2]) + (k ? 4 : -14), {bold: true, align: k ? 'left' : 'right', halo: C.sea});
    });
    lines(g, V.X, V.Y);
    if (state === 'shown') dot(g, V.X(0), V.Y(0), 7, null, C.ink);
    pin(g, V.X(mic.x), V.Y(mic.y), {size: small ? 1 : 1.25});
    if (walk) glass(g, walk, V, M, small ? 50 : 88, (X, Y) => lines(g, X, Y), cross ? [0, 0] : undefined);
    scale(g, V, 5000, 14, M.h - 14);
    g.restore();
  }

  function lines(g, X, Y) {                                   // the places beside each plane, as in the chapter where they cross
    if (cross) planes.forEach((p, k) => {
      const [x, y] = where(p.track, SENT[k]), long = Math.hypot(CROSSING[0] - x, CROSSING[1] - y), u = cross * (long + 4500) / long;
      line(g, [[x, y], [mix(x, CROSSING[0], u), mix(y, CROSSING[1], u)]], {X, Y, color: C.you, width: 2});
    });
  }

  function ear(g, k, B, small) {
    const {p, ax, sky, strip, rail} = parts[k], e = now.each[k], head = small ? 17 : 24, low = small ? 38 : Math.min(58, B.h * .24), high = B.h - head - low - 4;
    const t0 = p.closest - HALF, t1 = p.closest + HALF, f1 = k ? 178 : 190, f0 = k ? 92 : 76;
    const X = t => B.x + (t - t0) / (t1 - t0) * B.w, Y = f => B.y + head + (f1 - f) / (f1 - f0) * high;
    text(g, `Plane ${k + 1} at ${clock(Math.round(p.closest))}`, B.x, B.y + head - 7, {size: small ? 12 : 14, bold: true});
    text(g, `${e.s.toFixed(1)} dB along the line`, B.x + B.w, B.y + head - 7, {size: small ? 12 : 14, align: 'right', color: C.soft});
    const sx = (t0 - ax.t[0]) / (ax.t[1] - ax.t[0]) * ax.w, sy = (ax.f[1] - f1) / (ax.f[1] - ax.f[0]) * ax.h;
    g.drawImage(sky, sx, sy, 2 * HALF / (ax.t[1] - ax.t[0]) * ax.w, (f1 - f0) / (ax.f[1] - ax.f[0]) * ax.h, B.x, B.y + head, B.w, high);

    const dpr = Math.min(2, devicePixelRatio || 1), W = Math.round(B.w * dpr), H = Math.round(high * dpr);
    if (rail.width !== W || rail.height !== H) { rail.width = W; rail.height = H; }
    const r = rail.getContext('2d');                          // two rails, so the line in the picture stays visible between them
    r.setTransform(dpr, 0, 0, dpr, 0, 0);
    r.clearRect(0, 0, B.w, high);
    const pts = [];
    for (let i = 0; i <= 150; i++) { const t = mix(t0, t1, i / 150); pts.push([X(t) - B.x, Y(e.f0 * at(e.curve, t - e.late)) - B.y - head]); }
    line(r, pts, {color: C.you, width: small ? 12 : 15});
    r.globalCompositeOperation = 'destination-out';
    line(r, pts, {color: '#000', width: small ? 9 : 11.5});
    r.globalCompositeOperation = 'source-over';
    g.drawImage(rail, B.x, B.y + head, B.w, high);

    const y = B.y + head + high + 4, mid = y + low / 2, gap = low * 2.6 / OFF / 2;
    g.imageSmoothingEnabled = true;
    g.drawImage(strip, B.x, y, B.w, low);
    for (const d of [-gap, gap]) line(g, [[B.x, mid + d], [B.x + B.w, mid + d]], {color: C.you, width: 1});
    if (!small) text(g, 'the same, straightened', B.x + 6, y + low - 6, {size: 12, color: C.soft, halo: C.bg});
  }

  function meter(g, B, small) {
    const top = 30, X = v => B.x + clamp(v / top, 0, 1) * B.w, y = B.y + (small ? 24 : 42), high = small ? 9 : 13;
    text(g, `${now.total.toFixed(1)} dB`, B.x, B.y + (small ? 16 : 28), {size: small ? 21 : 34, head: true, color: C.you});
    text(g, feel, B.x + (small ? 86 : 138), B.y + (small ? 15 : 27), {size: small ? 13 : 17, bold: true});
    g.fillStyle = '#ffffff1c'; g.fillRect(B.x, y, B.w, high);
    g.fillStyle = C.you; g.fillRect(B.x, y, X(now.total) - B.x, high);
    const [any, real] = B.w < 440 ? ['random places', 'real microphone'] : [`random places get about ${RANDOM}`, `the real microphone gets ${best.toFixed(1)}`];
    for (const [v, words, align] of [[RANDOM, any, 'center'], [best, real, 'right']]) {
      g.fillStyle = C.ink; g.fillRect(X(v) - 1, y - 4, 2, high + 8);
      text(g, words, X(v), y + high + 8, {size: 12, color: C.soft, align, base: 'top'});
    }
  }

  // ---- moving
  function put(x, y, detail = 'quick', passing = false) {
    const [west, south, east, north] = V ? [V.E(16), V.N(V.h - 8), V.E(V.w - 16), V.N(46)] : BOX;             // the pin stays on the map
    mic.x = clamp(x, west, east); mic.y = clamp(y, south, north);
    now = score(mic.x, mic.y, detail);
    level(0); level(1);
    const key = `${Math.round(mic.x / 450)},${Math.round(mic.y / 450)}`, old = trail.get(key);
    if (!passing && !(old?.[2] >= now.total)) trail.set(key, [mic.x, mic.y, now.total]);
    if (now.total > was + .35) { feel = 'Warmer.'; was = now.total; } else if (now.total < was - .35) { feel = 'Colder.'; was = now.total; }
    if (now.total > best - 1.2) feel = 'That is it.';
    s.redraw();
  }
  const show = () => { if (s.w < 560) box.scrollIntoView({block: 'nearest'}); };             // on a phone some buttons are far below the picture
  const away = () => { const d = Math.hypot(mic.x, mic.y); return d < 1000 ? `${Math.max(10, Math.round(d / 10) * 10)} m` : km(d); };
  function words() {
    const [a, b] = now.each.map((e, k) => e.s / score.best[k]);
    const both = a > .85 && b > .85, nearly = a > .5 && b > .5, one = a > .7, two = b > .7;
    say.set(state === 'cross' ? 'The search starts where the two pink lines cross. From there it always goes to the best of the eight places around.'
      : state === 'climb' ? 'It looks at the eight places around, goes to the best one, and looks again.'
        : state === 'stuck' ? `Stuck on a small hill, ${away()} from the right place. Every step leads down. So the search starts only where two planes fit.`
          : both ? `Both strips hold a straight, bright bar. ${state === 'shown' ? 'This is where the recording was made.' : `You are ${away()} from the real microphone.`}`
            : nearly ? 'Both lines nearly lie on the bright curves. The right place is close.'
              : one ? 'The first strip is bright and level, the second is not. Plane 1 fits here, plane 2 doesn’t.'
                : two ? 'The second strip is bright and level, the first is not. Plane 2 fits here, plane 1 doesn’t.'
                  : 'Neither line lies on the bright curves yet. Move the microphone until both strips turn into a straight, bright bar.');
    grip.el.setAttribute('aria-valuetext', `${now.total.toFixed(1)} decibels`);
    s.say(`Map with a microphone you can move, and the recording around both planes. Score ${now.total.toFixed(1)} decibels. ${say.textContent}`);
  }

  function free() { trip++; busy = false; walk = null; state = 'free'; cross = 0; go.textContent = GO; }                 // whatever was going on ends
  /** Calls f with 0 to 1 for so many milliseconds. False if the reader did something else meanwhile. */
  const over = (ms, f = () => {}) => new Promise(done => {
    const mine = trip, t0 = performance.now();
    const step = t => {
      if (mine !== trip) { done(false); return; }
      const u = calm.matches ? 1 : clamp((t - t0) / ms, 0, 1);
      f(u);
      s.redraw();
      if (u < 1) requestAnimationFrame(step); else done(true);
    };
    requestAnimationFrame(step);
  });
  const glide = (x, y) => {
    const from = {...mic};
    return over(900, u => put(mix(from.x, x, ease(u)), mix(from.y, y, ease(u)), u < 1 ? 'quick' : 'fine', u < 1));
  };
  async function stand(x, y, then = 'free') { free(); show(); if (await glide(x, y)) { state = then; words(); } }
  async function up(how) {                                    // 'cross': from the crossing of the two lines; 'climb': from where the pin stands
    free(); show();
    busy = true; state = how; go.textContent = 'Stop';
    words();
    if (how === 'cross' && !(await over(900, u => { cross = u; }) && await glide(...CROSSING) && await over(400))) return;
    const w = walk = climb(score, mic.x, mic.y);
    while (!w.done) {
      w.next();
      put(w.x, w.y, 'fine');
      if (!await over(BEAT)) return;
    }
    busy = false; state = w.made ? 'free' : 'stuck'; go.textContent = GO;
    if (state === 'stuck') feel = 'Stuck.';
    words();
    s.redraw();
  }
  const hand = f => byHand('judge', () => now.each.every((e, k) => e.s / score.best[k] > .85), f);
  const grip = s.handle({
    at: () => V ? [V.X(mic.x), V.Y(mic.y) - 26] : [0, 0], label: 'Microphone', hint: true, size: 56,
    value: () => `${now.total.toFixed(1)} decibels`,
    move: hand((x, y) => { free(); put(V.E(x), V.N(y + 26)); words(); }),
    nudge: hand((dx, dy, big) => { free(); const m = big ? 1500 : 150; put(mic.x + dx * m, mic.y - dy * m, 'fine'); words(); }),
  });
  s.tap(hand(async (x, y) => { if (x < (s.w < 560 ? s.w : s.w * .47) && (s.w >= 560 || y < s.h * FOLD)) await stand(V.E(x), V.N(y)); }));

  const go = button(GO, () => { if (busy) { free(); words(); s.redraw(); } else up('cross'); }, {main: true}), say = says();
  root.append(tells(say), row(go, button('Show the real microphone', () => stand(0, 0, 'shown'))), tries([
    ['Climb from where you stand', () => up('climb')],
    ['Stand where only plane 1 fits', () => stand(2300, -3975)],
    ['Stand where only plane 2 fits', () => stand(-5800, 3600)],
  ]), h('figcaption', {}, 'When none of the eight places is better, the climb goes on with smaller steps, down to 25 metres. The round glass enlarges the map, '
    + 'and its ring is the real microphone.'));
  put(mic.x, mic.y, 'fine');
  feel = '';
  words();
}
