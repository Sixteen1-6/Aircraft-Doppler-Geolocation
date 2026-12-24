// Planes nobody heard. For a place on the list: who else flew by there, the line that plane would have drawn, and what
// the recording holds along it. The plane's own note isn't known, so the line is slid through all of them.
import {stage, C, text, line, dot, plane, pin, axes, colour, calm} from '../lib/stage.js';
import {row, choice, button, slider, h, pausing} from '../lib/ui.js';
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

  let spot = places[0], one = spot.planes[0], note = LOW, scan = 0, still = false, begun = 0;       // begun: when the plane set off, s of play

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
  const s = stage(box, {ratio: 2.02, narrow: .82, auto: true, draw, label: ''});

  function draw(g, w, hh, t, dt) {
    const small = w < 560, tight = w < 900, foot = small ? 78 : 104;
    const M = small ? {x: 0, y: 0, w, h: hh * .37} : {x: 0, y: 0, w: w * .37, h: hh - foot};
    const P = small ? {gap: 14, w: 54, rim: 12} : tight ? {gap: 22, w: 74, rim: 16} : {gap: 26, w: 104, rim: 58};         // the brightness of every note
    const x = small ? 42 : M.w + 58, y = small ? M.h + 34 : 44, L = {x, y, w: w - x - P.gap - P.w - P.rim, h: small ? hh - foot - y - 25 : M.h - 88};
    P.x = L.x + L.w + P.gap;
    const now = one.t - 90 + (still ? 70 : ((t - begun) * SPEED + 45) % 180);                    // still: a little before, so that the pin shows
    if (scan) {                                               // sliding through the notes
      note += dt * 22;
      if (note >= HIGH) { scan = 0; note = one.best[0]; words(); }
      pitch.value = note;
    }
    sheet(g, M, now, small);
    sound(g, L, P, now, w);
    strip(g, {x: small ? 12 : 20, y: hh - foot + (small ? 24 : 34), w: w - (small ? 24 : 40), h: small ? 24 : 48}, small, tight);
  }

  function sheet(g, M, now, small) {                          // from above
    const k = (small ? M.h / 2 - 8 : Math.min(M.w, M.h - 24) / 2) / spot.reach, cx = M.x + M.w * (small ? .7 : .5), cy = M.y + M.h / 2 + (small ? 0 : 12);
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
    }
    for (const p of [...spot.rest, ...spot.planes]) if (p !== one) line(g, p.track.map(v => [v[1], v[2]]), {X, Y, color: C.know, width: 1, alpha: .28});
    line(g, one.track.map(v => [v[1], v[2]]), {X, Y, color: C.know, width: 1.6, alpha: .75});
    const near = one.track.reduce((a, b) => Math.hypot(b[1], b[2], b[3]) < Math.hypot(a[1], a[2], a[3]) ? b : a);
    line(g, [[cx, cy], [X(near[1]), Y(near[2])]], {color: C.you, width: 2, dash: [4, 5]});
    for (const r of small ? [spot.real ? 3000 : limit] : rings) text(g, `${r / 1000} km`, cx, cy + r * k - 6, {size: 12, color: C.soft, align: 'center', halo: C.sea});
    pin(g, cx, cy, {size: small ? .85 : 1});
    const i = Math.max(1, one.track.findIndex(v => v[0] >= now)), a = one.track[i - 1], b = one.track[i], u = clamp((now - a[0]) / (b[0] - a[0]), 0, 1);
    plane(g, X(mix(a[1], b[1], u)), Y(mix(a[2], b[2], u)), Math.atan2(b[1] - a[1], b[2] - a[2]), {size: small ? 28 : 34});
    const cut = small ? '\n' : ' ', title = (spot.real ? 'The real microphone' : `A place on the list:${cut}${spot.name}`).split('\n');
    title.forEach((words, j) => text(g, words, M.x + 16, M.y + 26 + 18 * j, {bold: true, halo: C.sea}));
    `${one.type || 'Unknown type'},${cut}${(one.d / 1000).toFixed(1)} km away${cut}at ${clock(one.t)}`.split('\n')
      .forEach((words, j) => text(g, words, M.x + 16, M.y + 28 + 18 * (title.length + j), {color: C.soft, halo: C.sea}));
    g.restore();
  }

  function sound(g, L, P, now, w) {                           // the recording around that moment
    const small = w < 560, tr = [one.t - 100, one.t + 100], fr = sky.f;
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

    const B = v => P.x + clamp(v / .75, 0, 1) * P.w, done = one.bright.filter(([f]) => !scan || f <= note);
    g.fillStyle = '#ffffff10'; g.fillRect(B(.31), L.y, B(.77) - B(.31), L.h);
    line(g, [[P.x, L.y], [P.x, L.y + L.h]], {color: C.line, width: 1});
    line(g, done.map(([f, v]) => [B(v), Y(f)]), {color: C.hear, width: 2});
    line(g, [[P.x, Y(note)], [P.x + P.w, Y(note)]], {color: C.you, width: 1.5, dash: [3, 4]});
    const v = one.bright[clamp(Math.round(note) - LOW, 0, HIGH - LOW)][1];
    if (Number.isFinite(v)) {
      const room = B(v) + 38 < w;
      dot(g, B(v), Y(note), 4, C.you, C.ink);
      text(g, `${Math.round(v * 100)} %`, B(v) + (room ? 9 : -6), Y(note) - 8, {size: 12, align: room ? 'left' : 'right', halo: C.bg});
    }
    text(g, w < 900 ? 'Brightness' : 'Brightness along the line', P.x - (small ? 6 : 0), L.y - 9, {size: 12, color: C.soft});
    text(g, 'heard', (B(.31) + B(.77)) / 2, L.y + L.h + 7, {size: 12, color: C.soft, align: 'center', base: 'top'});
  }

  function rails(g, pts) {                                    // a line to look between, so it doesn't hide what is there
    for (const d of [-7, 7]) line(g, pts.map(([x, y], i) => {
      const a = pts[Math.max(0, i - 1)], b = pts[Math.min(pts.length - 1, i + 1)], n = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
      return [x - (b[1] - a[1]) / n * d, y + (b[0] - a[0]) / n * d];
    }), {color: C.you, width: 1.5});
  }

  function strip(g, B, small, tight) {                        // the whole hour
    const X = t => B.x + t / 3600 * B.w;
    g.drawImage(hour, B.x, B.y, B.w, B.h);
    g.fillStyle = '#0a285099'; g.fillRect(B.x, B.y, X(from) - B.x, B.h); g.fillRect(X(to), B.y, B.x + B.w - X(to), B.h);
    g.strokeStyle = C.line; g.strokeRect(X(from), B.y, X(to) - X(from), B.h);
    text(g, tight ? 'quiet' : 'quiet: no plane found here', (X(from) + X(to)) / 2, B.y - 8, {size: 12, align: 'center'});
    for (const [t, n, side] of [[1407.9, 3, 1], [2155.7, 1, 1], [3078.6, 2, -1]]) {
      text(g, `Plane ${n}`, X(t) + (small ? 12 * side : 0), B.y - 8, {size: 12, color: C.hear, align: !small ? 'center' : side > 0 ? 'right' : 'left'});
    }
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
  root.append(row(where, next), row(show, pitch, again, pausing(s, () => { still = false; })), say);

  function search() {
    note = LOW; scan = 1;
    if (calm.matches || !s.playing) { scan = 0; note = one.best[0]; still = true; }
    pitch.value = note;
    words();
    s.redraw();
  }
  function look(p) { one = p; begun = s.t; would.on = false; show.value = 'is'; search(); }
  function stand(i) { spot = places[i]; next.hidden = spot.planes.length < 2; look(spot.planes[0]); }

  function words() {
    const who = one.type ? `A ${one.type}` : 'An aircraft of unknown type', far = `${(one.d / 1000).toFixed(1)} km`, top = Math.round(one.best[1] * 100);
    const head = `${who} passed ${far} from here${spot.flights > 3 ? `, one of ${spot.flights} flights that came close` : ''}. Its sound would have arrived at ${clock(one.t)}. `;
    let tail;
    if (would.on) tail = 'The bright line is invented: it shows the shape this plane would have left. Compare it with what was recorded.';
    else if (scan) tail = 'Sliding its line through every note …';
    else if (one.heard === 'heard') tail = `And there it is: at ${one.best[0]} Hz the line lies on something bright, ${top} %.`;
    else if (spot.real) tail = `The brightest line we can find is ${top} %, so nothing is sure. It passed outside the 3 km, so it does not count either way.`;
    else tail = `The brightest line at any note is ${top} %, no more than noise. Planes that were heard reach 31 to 77 %. So the recording was not made here.`;
    if (say.textContent !== head + tail) say.textContent = head + tail;
    s.say(`Left, ${spot.name} from above. Right, the recording around ${clock(one.t)}. ${say.textContent}`);
  }
  stand(0);
}
