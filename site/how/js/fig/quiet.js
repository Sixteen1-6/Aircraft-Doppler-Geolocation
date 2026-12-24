// Planes nobody heard. For a place on the list: a plane that flew by there, the line it would have drawn, and beside it
// what was recorded at that moment. The plane's own note isn't known, so its line is tried at all of them.
import {stage, C, text, line, dot, plane, pin, axes, colour, lut, calm} from '../lib/stage.js';
import {row, choice, button, says, tells, h, pausing} from '../lib/ui.js';
import {hear, at, nearest, clock, clamp, mix, ease, km, SOUND} from '../lib/physics.js';
import {json, picture} from '../lib/data.js';

const LOW = 64, HIGH = 150, FIRST = 110;                      // the notes tried, Hz, and the one a new plane starts with
const SIDE = 60, HALF = 75, SPEED = 10;                       // seconds read, and seconds shown, on each side; times life
const PITCH = [60, 180], FULL = .8, HEARD = [.31, .77];       // Hz shown; where the scale of brightness ends; what planes that were heard reach
const PLACES = [['Long Island', 0], ['Near Boston', 3], ['South Florida', 1]];                                 // and their numbers in quiet.json
const ORDER = ['Pilatus PC-12', 'King Air 350', 'Piper PA-30', 'Cessna Caravan'];                              // planes 1 to 3, and the fourth
const KIND = {'Cirrus SR22T': 'A small plane', 'Dash 8': 'An airliner with propellers', 'Robinson R22': 'A small helicopter', 'Robinson R44': 'A small helicopter'};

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
  const hour = colour(sky.px, sky.w, sky.h), across = t => t / 3600 * sky.w, down = f => (sky.f[1] - f) / (sky.f[1] - sky.f[0]) * sky.h;      // pixels of the picture
  const level = dB => 255 * clamp((dB - sky.db[0]) / (sky.db[1] - sky.db[0]), 0, 1) ** sky.gamma;

  const heard = ORDER.map(type => q.true.find(p => p.type === type && p.heard === 'heard'));
  heard[3].t = 783;                                            // the second that the rest of the page names, 13:03
  const places = [...PLACES.map(([name, i]) => ({name, reach: 4300, planes: [q.examples[i].plane]})),
    {name: 'The real microphone', reach: 10800, real: true, planes: [...heard, ...q.true.filter(p => p.heard !== 'heard')]}];
  for (const p of places.flatMap(x => x.planes)) prepare(p);
  const second = heard[1];
  for (const p of places.flatMap(x => x.planes)) p.loud = heard.includes(p) ? loudness(p) : loudness(second) - 20 * Math.log10(p.d / second.d);

  function prepare(p) {                                       // the line it draws here, and how bright the recording is along it at every note
    p.track = finer(p.track);
    p.curve = hear(p.track, [0, 0, 0]);
    p.near = nearest(p.track, [0, 0, 0]).at;
    p.over = Math.hypot(p.near[0], p.near[1]) < .3 * p.d;                                      // overhead, more or less
    const r = p.track.map(v => Math.hypot(v[1], v[2], v[3])), g = Array.from({length: 2 * SIDE + 1}, (_, i) => at(p.curve, p.t - SIDE + i));
    p.far = {t: p.track.map((v, i) => v[0] + r[i] / SOUND), g: r};                             // how far away it was when the sound heard at t left it
    p.low = Math.max(LOW, Math.ceil(PITCH[0] / Math.min(...g)));                               // so that the whole line lies in the picture
    p.high = Math.min(HIGH, Math.floor(sky.f[1] / Math.max(...g)));
    p.bright = [];
    for (let f0 = p.low; f0 <= p.high; f0++) {
      p.bright.push(g.reduce((sum, u, i) => sum + sky.px[Math.floor(down(f0 * u)) * sky.w + Math.floor(across(p.t - SIDE + i))], 0) / g.length / 255);
    }
    p.best = p.low + p.bright.indexOf(Math.max(...p.bright));
  }
  function share(p, f) { return p.bright[clamp(Math.round(f), p.low, p.high) - p.low]; }
  function loudness(p) {                                      // dB at the closest point that make a drawn line as bright as the real one
    let low = -20, high = 40;
    for (let k = 0; k < 24; k++) {
      const mid = (low + high) / 2;
      let sum = 0;
      for (let i = -SIDE; i <= SIDE; i++) sum += level(mid - 20 * Math.log10(at(p.far, p.t + i) / p.d));
      if (sum / (2 * SIDE + 1) / 255 < share(p, p.best)) low = mid; else high = mid;
    }
    return low;
  }

  let spot = places[0], one = spot.planes[0], note = FIRST, film = 0, wait = 0, begun = 0, R = null;          // film: seconds into the search for the note, 0 when it is over

  const known = t => t >= one.curve.t[0] && t <= one.curve.t.at(-1);                         // is there flight data for that moment?

  // The same moment with the plane's line drawn in, in the same colours.
  const wide = Math.ceil(across(2 * HALF)) + 2, fake = document.createElement('canvas'), rail = document.createElement('canvas'), ramp = new Uint32Array(lut().buffer);
  fake.width = wide; fake.height = sky.h;
  const pen = fake.getContext('2d'), image = pen.createImageData(wide, sky.h), out = new Uint32Array(image.data.buffer);
  function drawIn() {
    const from = Math.floor(across(one.t - HALF)), when = x => (from + x) * 3600 / sky.w, mid = x => down(note * at(one.curve, when(x))) - .5;
    for (let x = 0; x < wide; x++) {
      const dB = known(when(x + .5)) ? one.loud - 20 * Math.log10(at(one.far, when(x + .5)) / one.d) : -99, [a, b] = [mid(x), mid(x + 1)].sort((a, b) => a - b);
      for (let y = 0; y < sky.h; y++) out[y * wide + x] = ramp[Math.round(Math.max(sky.px[y * sky.w + from + x], level(dB - 1.3 * Math.max(0, a - y, y - b) ** 2)))];
    }
    pen.putImageData(image, 0, 0);
  }

  const box = h('div');
  root.append(box);
  const s = stage(box, {ratio: 2.1, narrow: .69, auto: true, draw, label: ''});

  function draw(g, w, hh, t, dt) {
    const small = w < 560, tight = w < 960, M = small ? {w, h: hh * .33} : {w: w * (tight ? .3 : .34), h: hh};
    const x = small ? 32 : M.w + (tight ? 42 : 54), gap = small ? 14 : tight ? 18 : 28, W = (w - x - gap - (small ? 12 : tight ? 16 : 26)) / 2;
    const cut = small || W < 268, top = small ? M.h + 50 : cut ? 62 : 46, foot = small ? 92 : 112;
    if (film) {                                               // sliding through the notes, and back to the best one
      film += dt;
      const u = film - wait, all = (one.high - one.low) / 22;
      note = u < 0 ? note : u < all ? one.low + 22 * u : mix(one.high, one.best, ease(clamp(u - all, 0, 1)));
      if (u > all + 1) film = 0;
      drawIn();
    }
    const now = one.t - 90 + ((t - begun) * SPEED + 45) % 180;
    sheet(g, M, now, small);
    const A = {x, y: top, w: W, h: hh - top - foot}, B = {...A, x: x + W + gap};
    sound(g, A, now, true, small, cut); sound(g, B, now, false, small, cut);
    const y = A.y + A.h + 24, plane2 = W < 200 ? ['as loud as plane 2', 'would be from there.'] : ['as loud as plane 2 would be from there.'];
    ['The line is drawn in,', ...one.heard === 'heard' ? ['as loud as it was heard.'] : plane2].forEach((words, i) =>
      text(g, words, A.x, y + 16 + 17 * i, {size: 12, color: C.soft}));
    gauge(g, {x: B.x, y, w: B.w}, small);
  }

  function sheet(g, M, now, small) {                          // from above
    const k = (small ? M.h / 2 - 8 : Math.min(M.w, M.h) / 2 - 8) / spot.reach, cx = M.w * (small ? .7 : .5), cy = M.h / 2;
    const X = a => cx + a * k, Y = b => cy - b * k, limit = spot.real ? 3000 : q.limit[one.kind];
    g.save();
    g.beginPath(); g.rect(0, 0, M.w, M.h); g.clip();
    g.fillStyle = C.sea; g.fillRect(0, 0, M.w, M.h);
    g.beginPath(); g.arc(cx, cy, limit * k, 0, 7);
    g.fillStyle = '#ff6aa914'; g.fill();
    g.setLineDash([5, 5]); g.strokeStyle = C.you; g.lineWidth = 1.2; g.stroke(); g.setLineDash([]);
    for (const p of spot.planes) line(g, p.track.map(v => [v[1], v[2]]), {X, Y, color: C.know, width: p === one ? 1.8 : 1, alpha: p === one ? .8 : .25});
    line(g, [[cx, cy], [X(one.near[0]), Y(one.near[1])]], {color: C.you, width: 2, dash: [4, 5]});
    text(g, km(limit, limit % 1000 ? 1 : 0), cx, cy + limit * k - 7, {size: 12, color: C.you, align: 'center', halo: C.sea});
    pin(g, cx, cy, {size: small ? .85 : 1});
    const i = Math.max(1, one.track.findIndex(v => v[0] >= now)), a = one.track[i - 1], b = one.track[i], u = clamp((now - a[0]) / (b[0] - a[0]), 0, 1);
    plane(g, X(mix(a[1], b[1], u)), Y(mix(a[2], b[2], u)), Math.atan2(b[1] - a[1], b[2] - a[2]), {size: small ? 28 : 36});
    [spot.name, one.type || 'Unknown type', `${km(one.d)} ${one.over ? 'up' : 'away'}`].forEach((words, j) =>
      text(g, words, small ? 12 : 18, (small ? 24 : 32) + (small ? 17 : 19) * j, {size: small ? 12 : 14, ...j ? {color: C.soft} : {bold: true}, halo: C.sea}));
    g.restore();
  }

  function sound(g, L, now, mine, small, cut) {               // left the line that should be there, right the recording
    const title = mine ? ['What this plane', 'would have drawn'] : cut ? ['What was', 'recorded'] : ['What was recorded'], size = small ? 12 : 14;
    const rows = cut ? title : [title.join(' ')];
    rows.forEach((words, i) => text(g, words, L.x, L.y - 9 - (size + 4) * (rows.length - 1 - i), {size, bold: true, color: mine ? C.you : C.hear}));
    const from = across(one.t - HALF), y0 = down(PITCH[1]), tall = down(PITCH[0]) - y0;
    g.imageSmoothingEnabled = true;
    g.drawImage(mine ? fake : hour, mine ? from - Math.floor(from) : from, y0, across(2 * HALF), tall, L.x, L.y, L.w, L.h);
    const tr = [one.t - HALF, one.t + HALF], {X, Y, F} = axes(g, {...L, tr, fr: PITCH, ys: mine ? [80, 100, 120, 140, 160] : [], xs: [one.t], fx: clock, grid: false});
    if (mine) text(g, 'Hz', L.x - 7, L.y + 10, {size: 12, color: C.soft, align: 'right'});
    const pts = [];
    for (let i = 0; i <= 160; i++) { const x = mix(...tr, i / 160); if (known(x)) pts.push([X(x) - L.x, Y(note * at(one.curve, x)) - L.y]); }
    rails(g, pts, L, small ? 10 : 14);
    if (mine) { if (known(now) && now < tr[1]) dot(g, X(now), Y(note * at(one.curve, now)), 5, C.you, C.ink); return; }
    const a = X(one.t), b = Y(note);                          // what the hand takes hold of
    dot(g, a, b, 5.5, C.you, C.ink);
    g.fillStyle = C.ink;
    for (const up of [-1, 1]) { g.beginPath(); g.moveTo(a, b + 19 * up); g.lineTo(a - 5, b + 12 * up); g.lineTo(a + 5, b + 12 * up); g.fill(); }
    R = {X, Y, F};
  }

  function rails(g, pts, L, d) {                              // two rails to look between, so that nothing hides what is there
    const k = Math.min(2, devicePixelRatio || 1), W = Math.round(L.w * k), H = Math.round(L.h * k), r = rail.getContext('2d');
    if (rail.width !== W || rail.height !== H) { rail.width = W; rail.height = H; }
    r.setTransform(k, 0, 0, k, 0, 0);
    r.clearRect(0, 0, L.w, L.h);
    line(r, pts, {color: C.you, width: d + 3});
    r.globalCompositeOperation = 'destination-out';
    line(r, pts, {color: '#000', width: d});
    r.globalCompositeOperation = 'source-over';
    g.drawImage(rail, L.x, L.y, L.w, L.h);
  }

  function gauge(g, B, small) {                               // how bright the recording is between the rails
    const v = share(one, note), X = u => B.x + clamp(u / FULL, 0, 1) * B.w, y = B.y + (small ? 26 : 34), high = small ? 9 : 12, end = !film && Math.round(note) === one.best;
    const long = text(g, `${Math.round(v * 100)} %`, B.x, B.y + (small ? 18 : 24), {size: small ? 20 : 28, head: true, color: C.you});
    text(g, end ? 'bright at best' : `bright at ${Math.round(note)} Hz`, B.x + long + 8, B.y + (small ? 17 : 23), {size: small ? 12 : 14});
    g.fillStyle = '#ffffff1c'; g.fillRect(B.x, y, B.w, high);
    g.fillStyle = '#ffffff30'; g.fillRect(X(HEARD[0]), y, X(HEARD[1]) - X(HEARD[0]), high);
    g.fillStyle = C.you; g.fillRect(B.x, y, X(v) - B.x, high);
    text(g, 'planes we heard', (X(HEARD[0]) + X(HEARD[1])) / 2, y + high + 7, {size: 12, color: C.soft, align: 'center', base: 'top'});
  }

  // ---- controls
  const where = choice({label: 'Stand at', value: '0', options: places.map((p, i) => [String(i), p.name]), change: i => stand(+i)});
  const next = button(`Next of ${places.at(-1).planes.length} planes`, () => look(spot.planes[(spot.planes.indexOf(one) + 1) % spot.planes.length]));
  const again = button('Try every note', () => search(0)), say = says();
  root.append(tells(say), row(where, next, again, pausing(s)), h('figcaption', {}, 'Nobody knows how high a plane hums, so its line is tried at every note. '
    + '100 % would be white from end to end. The planes that we did hear reach 31 to 77 %. Drag the pink rails to try a note yourself.'));
  const grip = s.handle({
    at: () => R ? [R.X(one.t), R.Y(note)] : [0, 0], label: 'Note to try', cursor: 'ns-resize', hint: true,
    value: () => `${Math.round(note)} hertz: the line is ${Math.round(share(one, note) * 100)} percent bright`,
    move: (x, y) => hand(R.F(y)), nudge: (dx, dy, big) => hand(note + (dx - dy) * (big ? 10 : 1)),
  });
  function hand(f) { film = 0; note = clamp(f, one.low, one.high); drawIn(); }

  function search(hold) {
    film = 1e-6; wait = hold;
    if (calm.matches || !s.playing) { film = 0; note = one.best; }
    drawIn();
    s.redraw();
  }
  function look(p) { one = p; begun = s.playing ? s.t : s.t - 2.5; note = p.heard === 'heard' ? p.low : FIRST; words(); search(p.heard === 'heard' ? 0 : 2); }
  function stand(i) { spot = places[i]; next.hidden = spot.planes.length < 2; look(spot.planes[0]); }

  function words() {
    const n = heard.indexOf(one), passed = `passed ${km(one.d)} from here`;
    const what = KIND[one.type] ? `${KIND[one.type]}, a ${one.type},` : one.type ? `Another ${one.type}` : 'An aircraft of unknown type';
    say.set(!spot.real ? `${what} ${one.over ? `flew over here, ${km(one.d)} up` : passed}, and there is no trace of its line. So the recording was very likely not made here.`
      : n === 3 ? `A fourth plane, a ${one.type}, ${passed}. Nobody told the program about it, and still its line is in the recording.`
        : n >= 0 ? `Plane ${n + 1}, the ${one.type}, ${passed}, and there is its line, just where the flight data puts it.`
          : `${what} ${passed} and left no clear line. It stayed outside the circle of 3 km, so it doesn’t count.`);
    s.say(`Left, ${spot.name} from above. Then two pictures of the sound around ${clock(one.t)}: the line this plane would have drawn, `
      + `and what was recorded. ${say.textContent}`);
  }
  stand(0);
}
