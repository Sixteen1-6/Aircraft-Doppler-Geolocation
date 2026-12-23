// Planes nobody heard. For a place on the list: who else flew by there, the line that plane would have drawn, and what
// the recording holds along it. The plane's own note isn't known, so the line is slid through all of them.
import {stage, C, text, line, dot, plane, pin, axes, colour, calm} from '../lib/stage.js';
import {row, choice, button, slider, h} from '../lib/ui.js';
import {hear, at, clock, clamp, mix} from '../lib/physics.js';
import {json, picture} from '../lib/data.js';

const NAMES = ['Long Island', 'South Florida', 'Del Rio, Texas', 'Near Boston', 'Near Atlanta', 'Cocoa, Florida'];
const LOW = 64, HIGH = 150, SIDE = 60, SPEED = 10;            // propeller notes, Hz; seconds read on each side; times life

// The file has a position every 8 s. In between the plane follows a smooth curve through them.
function finer(track, parts = 8) {
  const out = [];
  for (let i = 0; i < track.length - 1; i++) {
    const a = track[Math.max(0, i - 1)], b = track[i], c = track[i + 1], d = track[Math.min(track.length - 1, i + 2)], T = c[0] - b[0];
    for (let j = 0; j < parts; j++) {
      const u = j / parts, w = [2 * u ** 3 - 3 * u * u + 1, u ** 3 - 2 * u * u + u, 3 * u * u - 2 * u ** 3, u ** 3 - u * u];
      out.push([b[0] + u * T, ...[1, 2, 3].map(k => w[0] * b[k] + w[1] * T * (c[k] - a[k]) / (c[0] - a[0]) + w[2] * c[k] + w[3] * T * (d[k] - b[k]) / (d[0] - b[0]))]);
    }
  }
  return [...out, track.at(-1)];
}

export default async function mount(root) {
  const [q, sky] = await Promise.all([json('quiet.json'), picture('hour-clean.webp')]);
  const hour = colour(sky.px, sky.w, sky.h), [from, to] = q.quiet[0];
  const places = q.examples.map((e, i) => ({
    name: NAMES[i], km: e.km, reach: 4300, flights: e.flights,
    planes: [e.plane, ...e.others].filter(p => p.heard === 'unheard'), rest: e.others.filter(p => p.heard !== 'unheard'),
  }));
  const order = ['Cessna Caravan', 'Piper PA-30', 'Pilatus PC-12', 'King Air 350'], heard = q.true.filter(p => p.heard === 'heard');
  places.push({name: 'The real microphone', km: 0, reach: 10800, real: true, rest: [],
    planes: [...order.map(n => heard.find(p => p.type === n)), ...q.true.filter(p => p.heard !== 'heard')]});
  for (const p of places.flatMap(x => x.planes)) prepare(p);

  let spot = places[0], one = spot.planes[0], note = LOW, scan = 0, still = false;

  function prepare(p) {                                       // brightness along its line, for every own note
    p.track = finer(p.track);
    p.curve = hear(p.track, [0, 0, 0]);
    const g = Array.from({length: 2 * SIDE + 1}, (_, i) => at(p.curve, p.t - SIDE + i));
    p.bright = [];
    for (let f0 = LOW; f0 <= HIGH; f0++) {
      let sum = 0, n = 0;
      g.forEach((u, i) => {
        const x = Math.floor((p.t - SIDE + i) / 3600 * sky.w), y = Math.floor((sky.f[1] - f0 * u) / (sky.f[1] - sky.f[0]) * sky.h);
        if (y >= 0 && y < sky.h) { sum += sky.px[y * sky.w + x]; n++; }
      });
      p.bright.push([f0, n > SIDE ? sum / n / 255 : NaN]);
    }
    p.best = p.bright.reduce((a, b) => b[1] > a[1] ? b : a, [0, 0]);
  }

  const box = h('div');
  root.classList.add('hold');
  root.append(box);
  const s = stage(box, {ratio: 2.02, narrow: .66, auto: true, draw, label: ''});

  function draw(g, w, hh, t, dt) {
    const small = w < 560, foot = small ? 92 : 104;
    const M = small ? {x: 0, y: 0, w, h: hh * .4} : {x: 0, y: 0, w: w * .37, h: hh - foot};
    const L = small ? {x: 42, y: M.h + 38, w: w - 42 - 78, h: hh - foot - M.h - 76} : {x: M.w + 58, y: 44, w: w * .47 - 58, h: M.h - 88};
    const now = one.t - 90 + (still ? 90 : (t * SPEED) % 180);
    if (scan) {                                               // sliding through the notes
      note += dt * 22;
      if (note >= HIGH) { scan = 0; note = one.best[0]; words(); }
      pitch.value = note;
    }
    sheet(g, M, now, small);
    sound(g, L, now, small);
    strip(g, {x: small ? 12 : 20, y: hh - foot + 34, w: w - (small ? 24 : 40), h: foot - (small ? 50 : 56)}, small);
  }

  function sheet(g, M, now, small) {                          // from above
    const k = Math.min(M.w, M.h - 24) / 2 / spot.reach, cx = M.x + M.w / 2, cy = M.y + M.h / 2 + 12;
    const X = a => cx + a * k, Y = b => cy - b * k;
    g.save();
    g.beginPath(); g.rect(M.x, M.y, M.w, M.h); g.clip();
    g.fillStyle = C.sea; g.fillRect(M.x, M.y, M.w, M.h);
    const limit = q.limit[one.kind], rings = spot.real ? [3000, 6000, 9000] : [1000, 2000, limit];
    for (const r of rings) {
      g.beginPath(); g.arc(cx, cy, r * k, 0, 7);
      if (r === limit || spot.real && r === 3000) { g.fillStyle = '#ff6aa914'; g.fill(); g.setLineDash([5, 5]); g.strokeStyle = C.you; }
      else g.strokeStyle = C.faint;
      g.lineWidth = 1.2; g.stroke(); g.setLineDash([]);
      text(g, `${r / 1000} km`, cx, cy + r * k - 6, {size: 12, color: C.soft, align: 'center', halo: C.sea});
    }
    for (const p of [...spot.rest, ...spot.planes]) if (p !== one) line(g, p.track.map(v => [v[1], v[2]]), {X, Y, color: C.know, width: 1, alpha: .28});
    line(g, one.track.map(v => [v[1], v[2]]), {X, Y, color: C.know, width: 1.6, alpha: .75});
    const near = one.track.reduce((a, b) => Math.hypot(b[1], b[2], b[3]) < Math.hypot(a[1], a[2], a[3]) ? b : a);
    line(g, [[cx, cy], [X(near[1]), Y(near[2])]], {color: C.you, width: 2, dash: [4, 5]});
    pin(g, cx, cy, {size: small ? .85 : 1});
    const i = Math.max(1, one.track.findIndex(v => v[0] >= now)), a = one.track[i - 1], b = one.track[i], u = clamp((now - a[0]) / (b[0] - a[0]), 0, 1);
    plane(g, X(mix(a[1], b[1], u)), Y(mix(a[2], b[2], u)), Math.atan2(b[1] - a[1], b[2] - a[2]), {size: small ? 28 : 34});
    text(g, spot.real ? 'The real microphone' : `A place on the list: ${spot.name}`, M.x + 16, M.y + 26, {bold: true, halo: C.sea});
    text(g, `${one.type || 'Unknown type'}, ${(one.d / 1000).toFixed(1)} km away at ${clock(one.t)}`, M.x + 16, M.y + 46, {color: C.soft, halo: C.sea});
    g.restore();
  }

  function sound(g, L, now, small) {                          // the recording around that moment
    const tr = [one.t - 100, one.t + 100], fr = sky.f;
    g.save();
    g.imageSmoothingEnabled = true;
    const sx = tr[0] / 3600 * sky.w, sw = 200 / 3600 * sky.w;
    g.drawImage(hour, Math.max(0, sx), 0, sw + Math.min(0, sx), sky.h, L.x + Math.max(0, -sx) / sw * L.w, L.y, L.w * (1 + Math.min(0, sx) / sw), L.h);
    g.restore();
    const {X, Y} = axes(g, {...L, tr, fr, ys: small ? [80, 120, 160, 200] : [60, 80, 100, 120, 140, 160, 180, 200], xs: [-60, 0, 60].map(d => Math.round((one.t + d) / 10) * 10),
      fx: clock, yName: 'What the recording holds then, Hz', grid: false});
    const pts = [];
    for (let i = 0; i <= 160; i++) { const x = mix(tr[0], tr[1], i / 160); pts.push([x, note * at(one.curve, x)]); }
    g.save();
    g.beginPath(); g.rect(L.x, L.y, L.w, L.h); g.clip();
    if (would.on) for (const [width, alpha] of [[16, .1], [9, .22], [4.5, .85]]) line(g, pts, {X, Y, color: '#dcebff', width, alpha});
    rails(g, pts.map(([a, b]) => [X(a), Y(b)]));
    dot(g, X(now), Y(note * at(one.curve, now)), 5, C.you, C.ink);
    g.restore();

    const P = {x: L.x + L.w + (small ? 14 : 26), w: small ? 54 : 104};     // how bright, note by note
    const B = v => P.x + clamp(v / .75, 0, 1) * P.w, done = one.bright.filter(([f]) => !scan || f <= note);
    g.fillStyle = '#ffffff10'; g.fillRect(B(.29), L.y, B(.72) - B(.29), L.h);
    line(g, [[P.x, L.y], [P.x, L.y + L.h]], {color: C.line, width: 1});
    line(g, done.map(([f, v]) => [B(v), Y(f)]), {color: C.hear, width: 2});
    line(g, [[P.x, Y(note)], [P.x + P.w, Y(note)]], {color: C.you, width: 1.5, dash: [3, 4]});
    const v = one.bright[clamp(Math.round(note) - LOW, 0, HIGH - LOW)][1];
    if (Number.isFinite(v)) { dot(g, B(v), Y(note), 4, C.you, C.ink); text(g, `${Math.round(v * 100)} %`, B(v) + 9, Y(note) - 8, {size: 12, halo: C.bg}); }
    text(g, small ? 'Brightness' : 'Brightness along the line', P.x - (small ? 6 : 0), L.y - 9, {size: 12, color: C.soft});
    text(g, 'heard', (B(.29) + B(.72)) / 2, L.y + L.h + 7, {size: 12, color: C.soft, align: 'center', base: 'top'});
  }

  function rails(g, pts) {                                    // a line to look between, so it doesn't hide what is there
    for (const d of [-7, 7]) line(g, pts.map(([x, y], i) => {
      const a = pts[Math.max(0, i - 1)], b = pts[Math.min(pts.length - 1, i + 1)], n = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
      return [x - (b[1] - a[1]) / n * d, y + (b[0] - a[0]) / n * d];
    }), {color: C.you, width: 1.5});
  }

  function strip(g, B, small) {                               // the whole hour
    const X = t => B.x + t / 3600 * B.w;
    g.drawImage(hour, B.x, B.y, B.w, B.h);
    g.fillStyle = '#0a285099'; g.fillRect(B.x, B.y, X(from) - B.x, B.h); g.fillRect(X(to), B.y, B.x + B.w - X(to), B.h);
    g.strokeStyle = C.line; g.strokeRect(X(from), B.y, X(to) - X(from), B.h);
    text(g, small ? 'quiet' : 'quiet: no plane found here', (X(from) + X(to)) / 2, B.y - 8, {size: 12, align: 'center'});
    for (const [t, n] of [[1407.9, 3], [2155.7, 1], [3078.6, 2]]) text(g, small ? String(n) : `Plane ${n}`, X(t), B.y - 8, {size: 12, color: C.hear, align: 'center'});
    for (const m of small ? [0, 60] : [0, 10, 20, 30, 40, 50, 60]) {
      text(g, `${m} min`, X(m * 60), B.y + B.h + 5, {size: 12, color: C.soft, base: 'top', align: {0: 'left', 60: 'right'}[m] || 'center'});
    }
    g.strokeStyle = C.you; g.lineWidth = 2; g.strokeRect(X(one.t - 100), B.y - 2, X(200) - X(0), B.h + 4);
  }

  // ---- controls
  const where = choice({label: 'Stand at', value: '0', options: places.map((p, i) => [String(i), p.name]), change: i => stand(+i)});
  const next = button('Next plane', () => look(spot.planes[(spot.planes.indexOf(one) + 1) % spot.planes.length]));
  const pitch = slider({label: 'Its own note', min: LOW, max: HIGH, step: 1, value: note, write: v => `${v.toFixed(0)} Hz`, kind: 'you',
    change: v => { scan = 0; note = v; words(); s.redraw(); }});
  const again = button('Try every note', () => search());
  const would = {on: false}, show = choice({label: 'Show', value: 'is', options: [['is', 'What was recorded'], ['would', 'What this plane would have drawn']],
    change: v => { would.on = v === 'would'; words(); s.redraw(); }});
  const say = h('figcaption', {'aria-live': 'polite'});
  root.append(row(where, next), row(show, pitch, again), say);

  function search() {
    note = LOW; scan = 1;
    if (calm.matches || !s.playing) { scan = 0; note = one.best[0]; still = true; }
    pitch.value = note;
    words();
    s.redraw();
  }
  function look(p) { one = p; would.on = false; show.value = 'is'; search(); }
  function stand(i) { spot = places[i]; next.hidden = spot.planes.length < 2; look(spot.planes[0]); }

  function words() {
    const who = one.type ? `A ${one.type}` : 'An aircraft of unknown type', far = `${(one.d / 1000).toFixed(1)} km`, top = Math.round(one.best[1] * 100);
    const head = `${who} passed ${far} from here${spot.flights > 3 ? `, one of ${spot.flights} flights that came close` : ''}. Its sound would have arrived at ${clock(one.t)}. `;
    let tail;
    if (would.on) tail = 'The bright line is invented: it shows the shape this plane would have left. Compare it with what was recorded.';
    else if (scan) tail = 'Sliding its line through every note …';
    else if (one.heard === 'heard') tail = `And there it is: at ${one.best[0]} Hz the line lies on something bright, ${top} %.`;
    else if (spot.real) tail = `The brightest line we can find is ${top} %, so nothing is sure. It passed outside the 3 km, so it does not count either way.`;
    else tail = `The brightest line at any note is ${top} %, no more than noise. Planes that were heard reach 29 to 71 %. So the recording was not made here.`;
    say.textContent = head + tail;
    s.say(`Left, ${spot.name} from above. Right, the recording around ${clock(one.t)}. ${say.textContent}`);
  }
  stand(0);
}
