// The recording as judge. Drag the microphone: the lines the two planes would draw there are laid over the real picture
// of the sound, and how bright it is under them is the score. The strip below each picture is the same picture,
// shifted column by column so that the expected line lies level.
import {stage, C, text, line, dot, plane, pin, colour, lut} from '../lib/stage.js';
import {row, button, tries, h} from '../lib/ui.js';
import {nearest, at, clamp, clock, ease, mix, km} from '../lib/physics.js';
import {json} from '../lib/data.js';
import {view, coast, scale} from '../lib/maps.js';
import {judge, climb} from './judge-score.js';

const BOX = [-21000, -18500, 17500, 18500], MIC = 5, HALF = 75, OFF = 14;     // map, m; height, m; seconds and Hz shown
const FOLD = .37;                                             // the map's share of a phone's screen
const RANDOM = 5, START = [-9000, 6500], CROSSING = [-211, 425];              // what random places get, dB; the crossing step 2 found

export default async function mount(root) {
  const data = await json('planes.json'), planes = data.planes.slice(0, 2), score = await judge(planes);
  const best = score(0, 0).total;
  const mic = {x: START[0], y: START[1]}, trail = new Map();
  let now = score(mic.x, mic.y), was = now.total, feel = '', walk = null, V = null, state = 'free', trip = 0;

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
    if (walk) for (const [x, y] of walk.around) { g.strokeStyle = C.ink; g.lineWidth = 1; g.strokeRect(V.X(x) - 3, V.Y(y) - 3, 6, 6); }
    if (state === 'shown') { dot(g, V.X(0), V.Y(0), 7, null, C.ink); }
    pin(g, V.X(mic.x), V.Y(mic.y), {size: small ? 1 : 1.25});
    scale(g, V, 5000, 14, M.h - 14);
    g.restore();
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
  function put(x, y, detail = 'quick') {
    const [west, south, east, north] = V ? [V.E(16), V.N(V.h - 8), V.E(V.w - 16), V.N(46)] : BOX;             // the pin stays on the map
    mic.x = clamp(x, west, east); mic.y = clamp(y, south, north);
    now = score(mic.x, mic.y, detail);
    level(0); level(1);
    const key = `${Math.round(mic.x / 450)},${Math.round(mic.y / 450)}`, old = trail.get(key);
    if (!old || old[2] < now.total) trail.set(key, [mic.x, mic.y, now.total]);
    if (now.total > was + .35) { feel = 'Warmer.'; was = now.total; } else if (now.total < was - .35) { feel = 'Colder.'; was = now.total; }
    if (now.total > best - 1.2) feel = 'That is it.';
    s.redraw();
  }
  const show = () => { if (s.w < 560) box.scrollIntoView({block: 'nearest'}); };             // on a phone some buttons are far below the picture
  const away = () => Math.hypot(mic.x, mic.y);
  function words() {
    const [a, b] = now.each.map((e, k) => e.s / score.best[k]);
    const both = a > .85 && b > .85, one = a > .7 && b < .6, two = b > .7 && a < .6;
    const what = state === 'stuck' ? `Stuck at ${now.total.toFixed(1)} dB: a step in any direction makes it worse. This is a small hill far from the big one, `
      + `${km(away())} from the real microphone. That is why the search starts only where two planes fit.`
      : both ? `Both strips hold a straight, bright bar. ${state === 'shown' ? 'This is where the recording was made.'
        : `You are ${away() < 1000 ? `${Math.max(10, Math.round(away() / 10) * 10)} m` : km(away())} from the real microphone.`}`
        : one ? 'The first strip is bright and level, the second is not. Plane 1 fits here, plane 2 doesn’t.'
          : two ? 'The second strip is bright and level, the first is not. Plane 2 fits here, plane 1 doesn’t.'
            : 'Neither line lies on the bright curves yet. Move the microphone so that both strips turn into a straight bright bar.';
    if (say.textContent !== what) say.textContent = what;
    grip.el.setAttribute('aria-valuetext', `${now.total.toFixed(1)} decibels`);
    s.say(`Map with a microphone you can move, and the recording around both planes. Score ${now.total.toFixed(1)} decibels. ${say.textContent}`);
  }
  function stop() { walk = null; go.textContent = 'Let the program climb'; }
  function glide(x, y, done = () => {}) {                     // move there so the eye can follow
    stop(); state = 'free'; show();
    const from = {...mic}, t0 = performance.now(), mine = ++trip;
    const step = t => {
      if (mine !== trip) return;
      const u = ease(clamp((t - t0) / 900, 0, 1));
      put(mix(from.x, x, u), mix(from.y, y, u), u < 1 ? 'quick' : 'fine');
      if (u < 1) requestAnimationFrame(step); else { done(); words(); s.redraw(); }
    };
    requestAnimationFrame(step);
  }
  function climbing() {
    trip++;
    if (walk) { stop(); words(); s.redraw(); return; }
    state = 'free'; show();
    const w = walk = climb(score, mic.x, mic.y);
    go.textContent = 'Stop';
    let last = 0;
    const step = t => {
      if (walk !== w) return;
      if (t - last > 130) {
        last = t;
        w.next();
        put(w.x, w.y, 'fine');
        if (w.done) { state = w.total < 15 ? 'stuck' : 'free'; if (state === 'stuck') feel = 'Stuck.'; stop(); words(); s.redraw(); return; }
      }
      requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }
  const grip = s.handle({
    at: () => V ? [V.X(mic.x), V.Y(mic.y) - 26] : [0, 0], label: 'Microphone', hint: true, size: 56,
    value: () => `${now.total.toFixed(1)} decibels`,
    move: (x, y) => { trip++; stop(); state = 'free'; put(V.E(x), V.N(y + 26)); words(); },
    nudge: (dx, dy, big) => { trip++; stop(); state = 'free'; const m = big ? 1500 : 150; put(mic.x + dx * m, mic.y - dy * m, 'fine'); words(); },
  });
  s.tap((x, y) => { if (x < (s.w < 560 ? s.w : s.w * .47) && (s.w >= 560 || y < s.h * FOLD)) glide(V.E(x), V.N(y)); });

  const go = button('Let the program climb', climbing, {main: true});
  const say = h('figcaption', {'aria-live': 'polite'});
  root.append(row(go, button('Show the real microphone', () => glide(0, 0, () => { state = 'shown'; }))), tries([
    ['Start where the two lines crossed, then climb', () => glide(...CROSSING, climbing)],
    ['Stand where only plane 1 fits', () => glide(2300, -3975)],
    ['Stand where only plane 2 fits', () => glide(-5800, 3600)],
  ]), say);
  put(mic.x, mic.y, 'fine');
  feel = '';
  words();
}
