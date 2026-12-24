// A whole day of flights over the US. Every light is a real aircraft. The picture draws one flight in six, the numbers count all.
import {stage, C, text, dot, calm} from '../lib/stage.js';
import {row, button, toggle, tries, says, tells, h} from '../lib/ui.js';
import {clamp, mix, ease} from '../lib/physics.js';
import {json, flights} from '../lib/data.js';
import {joined} from '../lib/maps.js';

const DAY = 86400, STEP = 240, W = 975, H = 610, EDGE = 45, RAD = Math.PI / 180, JET = 0, HELICOPTER = 2, UNKNOWN = 3;
const FROM = 73050, TO = 76650;                               // the hour of the recording, seconds after midnight UTC
const FAST = DAY / 84, SLOW = FAST / 4;                       // the day passes in 84 seconds

/** A time of day in New York (4 hours behind UTC in September). */
export const newYork = s => {
  const m = Math.floor(((s - 14400) % DAY + DAY) % DAY / 60), hour = Math.floor(m / 60);
  return `${hour % 12 || 12}:${String(m % 60).padStart(2, '0')} ${hour < 12 ? 'am' : 'pm'}`;
};

/** The sun's height above the horizon, seen from the ground under points of the map. Good to a hundredth of a degree. */
function sunlight(midnight, nx, ny) {
  const p0 = 29.5 * RAD, p1 = 45.5 * RAD, n = (Math.sin(p0) + Math.sin(p1)) / 2, c = Math.cos(p0) ** 2 + 2 * n * Math.sin(p0), r0 = Math.sqrt(c) / n;
  const ry = Math.sqrt(c - 2 * n * Math.sin(38.7 * RAD)) / n, x0 = ry * Math.sin(n * -.6 * RAD), y0 = r0 - ry * Math.cos(n * -.6 * RAD);
  const lon = new Float32Array(nx * ny), sin = new Float32Array(nx * ny), cos = new Float32Array(nx * ny);
  for (let i = 0; i < nx * ny; i++) {                         // the map's projection (Albers) backwards
    const x = ((i % nx + .5) / nx * W - 487.5) / 1300 + x0, y = r0 - (305 - (Math.floor(i / nx) + .5) / ny * H) / 1300 - y0;
    sin[i] = (c - (x * x + y * y) * n * n) / (2 * n);
    cos[i] = Math.sqrt(1 - sin[i] ** 2);
    lon[i] = Math.atan2(x, y) / n - 96 * RAD;
  }
  return (t, out) => {
    const d = midnight / 864e5 - 10957.5 + t / DAY, g = (357.528 + .9856003 * d) * RAD;                // days since 2000
    const l = (280.46 + .9856474 * d + 1.915 * Math.sin(g) + .02 * Math.sin(2 * g)) * RAD, tilt = 23.439 * RAD;
    const dec = Math.asin(Math.sin(tilt) * Math.sin(l)), noon = Math.atan2(Math.cos(tilt) * Math.sin(l), Math.cos(l)) - (18.697374558 + 24.06570982441908 * d) * 15 * RAD;
    for (let i = 0; i < out.length; i++) out[i] = sin[i] * Math.sin(dec) + cos[i] * Math.cos(dec) * Math.cos(lon[i] - noon);
    return out;
  };
}

export default async function mount(root) {
  const [day, us, all] = await Promise.all([json('day.json'), json('us.json'), flights()]);
  const {air, kinds} = day, slots = air.jet.length, shape = joined(us.outline);

  // which flights are in the air during each 4-minute step
  const active = Array.from({length: DAY / STEP}, () => []);
  all.forEach((f, i) => { for (let j = 0; j < f.n - 1; j++) active[f.first + j]?.push(i); });
  const count = (kind, t) => {                                // all aircraft of a kind in the air at time t
    const x = t / air.step - .5, i = clamp(Math.floor(x), 0, slots - 2);
    return mix(air[kind][i], air[kind][i + 1], clamp(x - i, 0, 1));
  };
  const noted = Array.from({length: slots}, (_, i) => kinds.slice(1).reduce((s, k) => s + air[k][i], 0));
  const total = noted.map((n, i) => n + air.jet[i]), most = Math.max(...total), top = total.indexOf(most), least = total.indexOf(Math.min(...total));

  let T = calm.matches ? (FROM + TO) / 2 : 10 * 3600, rate = FAST, slowTo = 0, jets = 1, L = null, jump = 0;
  const NX = 122, NY = 76, light = sunlight(Date.parse(day.midnight), NX, NY), height = new Float32Array(NX * NY);
  const shade = document.createElement('canvas'), sg = shade.getContext('2d');
  shade.width = NX; shade.height = NY;
  const sky = sg.createImageData(NX, NY);
  const glow = document.createElement('canvas');              // the light of a propeller plane
  glow.width = glow.height = 32;
  const gg = glow.getContext('2d'), soft = gg.createRadialGradient(16, 16, 0, 16, 16, 16);
  soft.addColorStop(0, '#ffffffb0'); soft.addColorStop(.35, '#ffffff3a'); soft.addColorStop(1, '#ffffff00');
  gg.fillStyle = soft; gg.fillRect(0, 0, 32, 32);

  const box = h('div');
  root.append(box);
  const s = stage(box, {ratio: 1.72, narrow: .69, auto: true, draw, label: 'Map of the US with the aircraft of one day moving across it, and a curve of how many were in the air.'});

  // ---- what stays the same while the day passes: drawn once for each size
  function layout(w, h) {
    const small = w < 560, tall = w < 1.3 * h;                 // tall: a phone or tablet, with the words above the map instead of beside it
    const strip = small ? {x: 16, y: h - 98, w: w - 32, h: 66} : {x: 26, y: h - 122, w: w - 52, h: 88};
    const area = small ? {y: 84, h: w * H / W} : tall ? {y: 92, h: strip.y - 156} : {y: 8, h: strip.y - 30};
    const k = Math.min(w / W, area.h / H), m = {k, x: (w - W * k) / 2 + (tall ? 0 : 16), y: area.y + (area.h - H * k) / 2, w: W * k, h: H * k};
    const px = Math.min(2, devicePixelRatio || 1), sheet = edge => {                                 // edge: map units around it
      const cv = document.createElement('canvas'), g = cv.getContext('2d');
      cv.width = Math.round((W + 2 * edge) * k * px); cv.height = Math.round((H + 2 * edge) * k * px);
      g.scale(cv.width / (W + 2 * edge), cv.height / (H + 2 * edge)); g.translate(edge, edge);
      g.lineJoin = 'round'; g.strokeStyle = g.fillStyle = C.know;
      return [cv, g];
    };
    const [cover, g] = sheet(0), outline = new Path2D(shape);    // a sheet with the country cut out: daylight shows through
    g.fillStyle = C.bg; g.fillRect(0, 0, W, H);
    g.globalCompositeOperation = 'destination-out'; g.fill(outline);
    g.globalCompositeOperation = 'source-over';
    g.globalAlpha = .2; g.lineWidth = .7 / k; g.stroke(new Path2D(us.states));
    g.globalAlpha = .7; g.lineWidth = 1.2 / k; g.stroke(outline);
    const paths = [sheet(EDGE), sheet(EDGE)];                 // where the drawn flights went, jets and the others
    for (const [, q] of paths) q.lineWidth = .7 / k;
    const now = {w, h, small, tall, strip, m, cover, paths: paths.map(([cv]) => cv), floor: tall ? m.h + 12 : strip.y - 26};
    let i = 0;
    const some = () => {
      if (L !== now) return;
      for (const t0 = performance.now(); i < all.length && performance.now() - t0 < 7; i++) {
        const f = all[i], q = paths[f.kind === JET ? 0 : 1][1];
        q.globalAlpha = f.kind === JET ? .032 : .05;
        q.beginPath();
        for (let j = 0; j < f.n; j++) q.lineTo(f.path[2 * j], f.path[2 * j + 1]);
        q.stroke();
      }
      if (i < all.length) requestAnimationFrame(some); else paths.forEach(([, q]) => fade(q));
      if (!s.playing) s.redraw();
    };
    requestAnimationFrame(some);
    return now;
  }

  function fade(g) {                                          // lines that leave the sheet run out softly
    g.globalCompositeOperation = 'destination-out'; g.globalAlpha = 1;
    for (const [x, y, u, v] of [[-EDGE, 0, 1, 0], [W + EDGE, 0, -1, 0], [0, -EDGE, 0, 1], [0, H + EDGE, 0, -1]]) {
      const f = g.createLinearGradient(x, y, x + u * 1.6 * EDGE, y + v * 1.6 * EDGE);
      f.addColorStop(0, '#000'); f.addColorStop(1, '#0000');
      g.fillStyle = f; g.fillRect(-EDGE, -EDGE, W + 2 * EDGE, H + 2 * EDGE);
    }
  }

  const P = new Float32Array(8 * 4096);                       // of every plane in the air: where it is, and was 4, 8 and 12 minutes ago
  function draw(g, w, h, t, dt) {
    if (L?.w !== w || L.h !== h) L = layout(w, h);
    if (!knob.held && !jump) T = (T + dt * rate) % DAY;
    if (rate === SLOW && Math.abs(T - slowTo) < 120) rate = FAST;
    const {m, small} = L;

    light(T, height);
    for (let i = 0; i < NX * NY; i++) {
      const u = clamp((height[i] + .105) / .21, 0, 1), v = u * u * (3 - 2 * u);                        // 6 degrees below to 6 above
      sky.data[4 * i] = mix(6, 33, v); sky.data[4 * i + 1] = mix(24, 74, v); sky.data[4 * i + 2] = mix(53, 126, v); sky.data[4 * i + 3] = 255;
    }
    sg.putImageData(sky, 0, 0);
    g.imageSmoothingEnabled = true;
    g.drawImage(shade, m.x, m.y, m.w, m.h);
    g.drawImage(L.cover, m.x, m.y, m.w, m.h);
    const e = EDGE * m.k;
    g.globalAlpha = jets; g.drawImage(L.paths[0], m.x - e, m.y - e, m.w + 2 * e, m.h + 2 * e);
    g.globalAlpha = 1; g.drawImage(L.paths[1], m.x - e, m.y - e, m.w + 2 * e, m.h + 2 * e);
    g.save();
    g.beginPath(); g.rect(0, L.tall ? L.m.y - 6 : 0, w, L.floor); g.clip();
    planes(g, small);
    g.restore();
    words(g, w);
    curve(g);
    say.set(story());
  }

  function planes(g, small) {
    const {m} = L, base = clamp(Math.floor(T / STEP), 0, active.length - 1), u = T / STEP - base, list = active[base];
    list.forEach((i, q) => {
      const f = all[i], p = f.path, j = base - f.first;
      for (let a = 0; a < 4; a++) {
        const k = j - a, v = k < 0 ? 0 : u, c = Math.max(0, k);
        P[8 * q + 2 * a] = m.x + m.k * (p[2 * c] + (p[2 * c + 2] - p[2 * c]) * v);
        P[8 * q + 2 * a + 1] = m.y + m.k * (p[2 * c + 1] + (p[2 * c + 3] - p[2 * c + 1]) * v);
      }
    });
    const each = (want, f) => list.forEach((i, q) => { if (want(all[i].kind)) f(P[8 * q], P[8 * q + 1], 8 * q); });
    g.strokeStyle = g.fillStyle = '#ffffff';
    g.lineCap = 'butt';
    for (const jet of [true, false]) {
      const shown = jet ? jets : 1, want = k => (k === JET) === jet;
      if (!shown) continue;
      g.lineWidth = jet ? .9 : 1.3;
      [.8, .45, .2].forEach((alpha, a) => {                   // the tail, fainter towards its end
        g.globalAlpha = shown * alpha * (jet ? .42 : .9);
        g.beginPath();
        each(want, (x, y, q) => { g.moveTo(P[q + 2 * a], P[q + 2 * a + 1]); g.lineTo(P[q + 2 * a + 2], P[q + 2 * a + 3]); });
        g.stroke();
      });
    }
    const r = small ? .8 : 1.15;
    g.globalAlpha = .62 * jets;
    g.beginPath();
    each(k => k === JET, (x, y) => g.rect(x - r, y - r, 2 * r, 2 * r));
    g.fill();
    g.globalAlpha = 1;
    const wide = small ? 9 : 15;
    each(k => k === 1, (x, y) => g.drawImage(glow, x - wide / 2, y - wide / 2, wide, wide));
    g.beginPath();
    each(k => k === 1, (x, y) => { g.moveTo(x + r * 1.35, y); g.arc(x, y, r * 1.35, 0, 7); });
    g.fill();
    g.lineWidth = small ? 1 : 1.4;
    g.beginPath();
    each(k => k === HELICOPTER, (x, y) => { g.moveTo(x + 3 * r, y); g.arc(x, y, 3 * r, 0, 7); });
    each(k => k === UNKNOWN, (x, y) => { g.moveTo(x - 3 * r, y); g.lineTo(x + 3 * r, y); g.moveTo(x, y - 3 * r); g.lineTo(x, y + 3 * r); });
    g.stroke();
  }

  const mark = {                                              // the four kinds, as they look on the map
    jet: (g, x, y) => { g.globalAlpha *= .62; g.fillRect(x - 1.5, y - 1.5, 3, 3); },
    propeller: (g, x, y) => { g.drawImage(glow, x - 9, y - 9, 18, 18); dot(g, x, y, 2, C.know); },
    helicopter: (g, x, y) => { g.beginPath(); g.arc(x, y, 4, 0, 7); g.stroke(); },
    unknown: (g, x, y) => { g.beginPath(); g.moveTo(x - 4, y); g.lineTo(x + 4, y); g.moveTo(x, y - 4); g.lineTo(x, y + 4); g.stroke(); },
  };
  const NAME = {jet: 'jets', propeller: 'propeller planes', helicopter: 'helicopters', unknown: 'type not known'};
  const round = n => (Math.round(n / 10) * 10).toLocaleString('en-US');
  function words(g, w) {
    const {small, tall} = L, sum = kinds.reduce((a, k) => a + (k === 'jet' ? jets : 1) * count(k, T), 0), x = small ? 16 : 26, head = small ? 24 : tall ? 34 : 40;
    text(g, jets < .5 ? 'With a steady note, now' : 'In the air now', x, head, {size: 14, color: C.soft});
    text(g, round(sum), x - 1, head + (small ? 38 : 44), {size: small ? 38 : 46, head: true});
    const right = tall ? w - x : x, align = tall ? 'right' : 'left', y = tall ? head : 122;
    text(g, small ? 'In New York' : 'In New York it is', right, y, {size: 14, color: C.soft, align});
    text(g, newYork(T), right, y + 27, {size: 23, head: true, align});
    text(g, `${String(Math.floor(T / 3600)).padStart(2, '0')}:${String(Math.floor(T / 60) % 60).padStart(2, '0')} UTC`, right, y + 47, {size: 13, color: C.soft, align});
    kinds.forEach((k, i) => {                                 // over the Atlantic, or under the map, on phones two and two
      const a = small ? 24 + (i % 2) * (w / 2 - 26) : tall ? 32 + [0, .205, .53, .788][i] * (w - 52) : w - 182;
      const b = tall ? L.m.y + L.m.h + 18 + (small ? i >> 1 : 0) * 21 : L.strip.y - 138 + i * 25;
      g.save();
      g.globalAlpha = k === 'jet' ? mix(.35, 1, jets) : 1;
      g.fillStyle = g.strokeStyle = C.know; g.lineWidth = 1.4;
      g.save(); mark[k](g, a, b); g.restore();
      text(g, `${round(count(k, T))} ${NAME[k]}`, a + 13, b + .5, {size: tall ? 12 : 13, base: 'middle'});
      g.restore();
    });
  }

  const X = t => L.strip.x + t / DAY * L.strip.w, Y = n => L.strip.y + L.strip.h * (1 - n / (most * 1.06));
  function curve(g) {
    const {strip, small} = L, right = strip.x + strip.w, foot = strip.y + strip.h;
    const under = values => {
      g.beginPath(); g.moveTo(strip.x, foot);
      values.forEach((n, i) => { if (!i) g.lineTo(strip.x, Y(n)); g.lineTo(X((i + .5) * air.step), Y(n)); });
      g.lineTo(right, Y(values.at(-1))); g.lineTo(right, foot); g.closePath();
    };
    g.fillStyle = '#ffffff'; g.globalAlpha = .17 * jets; under(total); g.fill();
    g.globalAlpha = .5; under(noted); g.fill();
    g.globalAlpha = 1;
    const noon = Math.round(17.2 * 3600 / air.step), name = (words, n, color) => text(g, words, X(17.2 * 3600), Y(n), {size: 12, color, align: 'center', base: 'middle'});
    name('the others', noted[noon] / 2, C.deep);              // the two bands by name, where there is room for it
    g.globalAlpha = jets; name('jets', noted[noon] + air.jet[noon] / 2, C.ink); g.globalAlpha = 1;
    g.fillStyle = `${C.hear}40`; g.fillRect(X(FROM), strip.y - 4, X(TO) - X(FROM), strip.h + 4);        // the recording
    g.fillStyle = C.hear; g.fillRect(X(FROM), foot, X(TO) - X(FROM), 3);
    text(g, small ? 'recording' : 'the recording', (X(FROM) + X(TO)) / 2, strip.y - 10, {size: small ? 12 : 13, color: C.hear, align: 'center'});
    if (jets > .5) for (const i of [top, least]) {
      const x = X((i + .5) * air.step), y = Y(total[i]);
      dot(g, x, y, 2.5, C.know);
      text(g, total[i].toLocaleString('en-US'), x, y - 8, {size: 12, align: 'center'});
    }
    for (let t = 0; t <= 24; t += small ? 8 : 4) {
      const words = t % 24 === 4 ? 'midnight' : t === 16 ? 'noon' : newYork(t * 3600).replace(':00', '');
      text(g, words, X(t * 3600), foot + 9, {size: 12, color: C.soft, base: 'top', align: t ? t < 24 ? 'center' : 'right' : 'left'});
    }
    const x = X(T);
    g.strokeStyle = C.know; g.lineWidth = 2;
    g.beginPath(); g.moveTo(x, strip.y - 4); g.lineTo(x, foot + 3); g.stroke();
    dot(g, x, strip.y + strip.h * .55, 8, C.know, C.bg);
  }

  // ---- moving through the day
  const knob = s.handle({
    at: () => L ? [X(T), L.strip.y + L.strip.h * .55] : [0, 0], label: 'Time of day', hint: true, value: () => `${newYork(T)} in New York`,
    move: x => { rate = FAST; T = clamp((x - L.strip.x) / L.strip.w, 0, .99999) * DAY; },
    nudge: (dx, dy, big) => { rate = FAST; T = clamp(T + (dx - dy) * (big ? 3600 : 600), 0, DAY - 1); },
  });
  let drag = false;
  s.scrub((x, y, phase) => {                                  // pressing anywhere on the curve works as well
    if (phase === 'start') drag = y > L.strip.y - 20;
    if (drag) { rate = FAST; T = clamp((x - L.strip.x) / L.strip.w, 0, .99999) * DAY; knob.held = phase !== 'end'; }
  });
  s.canvas.style.cursor = '';
  s.canvas.addEventListener('pointermove', e => { if (L) s.canvas.style.cursor = e.offsetY > L.strip.y - 20 ? 'ew-resize' : ''; });

  const play = button(s.playing ? 'Pause' : 'Play the day', () => (s.playing ? stop : go)(), {main: true});
  const go = () => { s.play(); play.textContent = 'Pause'; };
  const stop = () => { s.pause(); play.textContent = 'Play the day'; };
  const over = (ms, f) => {                                   // f(0 to 1) over ms milliseconds
    if (calm.matches) { f(1); s.redraw(); return; }
    const t0 = performance.now(), step = now => { const u = clamp((now - t0) / ms, 0, 1); f(ease(u)); s.redraw(); if (u < 1) requestAnimationFrame(step); };
    requestAnimationFrame(step);
  };
  const only = toggle({label: 'Only aircraft that make a steady note', change: on => { const a = jets; over(400, u => { jets = mix(a, on ? 0 : 1, u); }); }});
  const visit = (t, until) => () => {                         // go there, then let the time pass slowly for a while
    const a = T, id = ++jump;
    over(900, u => { if (jump !== id) return; T = mix(a, t, u); if (u === 1) { jump = 0; rate = SLOW; slowTo = until; if (!calm.matches) go(); } });
  };
  // ---- what this time of day is like
  const say = says(), moment = i => newYork((i + .5) * air.step);
  function story() {
    if (T >= FROM && T < TO) return 'This is the hour of the recording. Five of these aircraft are the ones we are looking for.';
    if (only.on) return 'The jets are gone. What is left can hum a steady note, like the planes that the microphone heard.';
    const hour = (T / 3600 + 20) % 24;                        // in New York
    if (hour < 5.75 || hour >= 23) return `Night. At ${moment(least)} only ${total[least]} aircraft are in the air, the fewest of the day. Five in six of them are jets.`;
    if (hour < 10) return 'Morning. The small planes take off with the daylight, first in the east, then further west.';
    if (hour < 13) return `Midday. At ${moment(top)} the day is at its busiest, with ${most.toLocaleString('en-US')} aircraft. Only half of them are jets.`;
    if (hour < 17) return 'Afternoon. About 7,000 aircraft are in the air, and a little more than half of them are jets.';
    return 'Evening. The small planes land first, and most of what stays in the air are jets.';
  }
  root.append(tells(say), row(play, only), tries([
    ['The hour of the recording', visit(FROM, TO)],
    ['The morning rush', visit(11.5 * 3600, 15.5 * 3600)],
    ['The middle of the night', visit(7 * 3600, 9 * 3600)],
  ]), h('figcaption', {}, 'Real flights of 8 September 2026, from adsb.lol. The picture draws one flight in six. The numbers count all of them. '
    + 'Faint lines: where the drawn flights went that day. The lighter part of the country has daylight.'));
  say.set(story());
  if (s.playing) {                                            // a picture that runs by itself keeps quiet until somebody uses it
    say.setAttribute('aria-live', 'off');
    root.addEventListener('click', () => say.setAttribute('aria-live', 'polite'), {once: true});
  }
  s.say('Map of the US with the aircraft of one day moving across it, and a curve of how many were in the air: '
    + `${total[least]} at the quietest moment, ${most.toLocaleString('en-US')} at the busiest.`);
}
