// The hour of the recording, seen from under it: every aircraft within 25 km of the microphone, and beside the map the
// picture of the sound at the same moment. lineup.js shows the same aircraft by distance and moves this picture's clock.
import {stage, watch, C, text, line, dot, plane, pin, colour, calm, HEAD} from '../lib/stage.js';
import {row, button, tries, h} from '../lib/ui.js';
import {hear, where, at, clamp, clock} from '../lib/physics.js';
import {hold, listen} from '../lib/sound.js';
import {json, picture} from '../lib/data.js';
import {coast} from '../lib/maps.js';

export const REACH = 25000;
const HOUR = 3600, FAST = 40, SLOW = 12;                      // times faster than life: when nothing happens, and when a plane is heard

/** The moment shown, and how to go to another one. */
export const now = {t: calm.matches ? 2130 : 2030, visit() {}, changed() {}};

/** The 185 flights, and among them the four that can be heard. */
let kept = null;
export const near = () => (kept ||= json('planes.json').then(({planes, others}) => {
  const caravan = others.find(o => o.kind === 'propeller' && o.t === 784);
  const heard = [
    ...planes.map((p, i) => ({name: `plane ${i + 1}`, type: p.name, f0: p.f0, track: p.track, t: p.closest, d: p.d, from: p.heard[0][0], to: p.heard.at(-1)[0]})),
    {name: 'a fourth plane', type: 'Cessna Caravan', f0: 93.9, track: caravan.track, t: caravan.t, d: caravan.d, from: 752, to: 860},
  ].map(p => ({...p, kind: 'propeller', heard: true, curve: hear(p.track, [0, 0, 5])}));
  const all = [...others.filter(o => o !== caravan), ...heard];
  for (const o of all) { o.track = inside(o.track); o.on = o.track[0][0]; o.off = o.track.at(-1)[0]; }
  return {all, heard};
}));
/** The part of a track within reach, with one more point at each end, so that it comes in and leaves at the rim. */
function inside(track) {
  const close = track.map(p => Math.hypot(p[1], p[2]) < REACH), a = close.indexOf(true), b = close.lastIndexOf(true);
  return a < 0 ? track : track.slice(Math.max(0, a - 1), b + 2);
}
const away = (o, t) => Math.hypot(...where(o.track, t));
export const here = (o, t) => t >= o.on && t <= o.off && away(o, t) < REACH;

export default async function mount(root) {
  const [{all, heard}, {land}, hour] = await Promise.all([near(), json('planes.json'), picture('hour-clean.webp')]);
  const sound = colour(hour.px, hour.w, hour.h), END = 21300, more = [[-4e4, END], [8536, END], [17536, 27000], [-4e4, 27000]];      // the data ends here, the land goes on
  let L = null, voice = null, slowly = 0, told = null;
  const box = h('div');
  root.append(box);
  const s = stage(box, {ratio: 2.05, narrow: .59, auto: true, draw,
    label: 'All aircraft within 25 km of the microphone, from above, and beside them the picture of the sound with the same moment marked.'});

  function layout(g, w, hh) {
    const small = w < 560, tight = !small && w < 900;         // tight: a tablet, where the words beside the map need 310 px
    const r = small ? w / 2 - 14 : tight ? Math.min(hh / 2 - 18, (w - 380) / 2) : hh / 2 - 18, cx = small ? w / 2 : r + (tight ? 20 : 26);
    const cy = small ? r + 14 : hh / 2, k = r / REACH, x = small ? 16 : cx + r + (tight ? 28 : 48);
    const strip = small ? {x, y: 2 * r + 138, w: w - 32, h: hh - 2 * r - 176} : {x, y: 52, w: w - x - (tight ? 20 : 28), h: tight ? hh - 206 : hh * .47};
    const image = document.createElement('canvas'), fine = Math.min(2, devicePixelRatio || 1), size = small ? 26 : tight ? 30 : 38;
    image.width = strip.w * fine; image.height = strip.h * fine;
    const c = image.getContext('2d');
    c.imageSmoothingQuality = 'high';
    c.drawImage(sound, 0, 0, image.width, image.height);
    const fade = g.createRadialGradient(cx, cy, r * .8, cx, cy, r);         // the shore in the data ends just before the rim
    fade.addColorStop(0, `${C.bg}00`); fade.addColorStop(1, C.bg);
    g.font = `600 ${size}px ${HEAD}`;
    return {w, h: hh, small, tight, short: strip.w < 500, r, cx, cy, v: {k, X: e => cx + e * k, Y: n => cy - n * k}, strip, image, fade, size, clock: g.measureText('00:00').width + 10,
      words: small ? {x, y: 2 * r + 48, step: 20, size: 13, side: 20} : tight ? {x, y: strip.y + strip.h + 60, step: 22, size: 13, side: 22}
        : {x, y: strip.y + strip.h + 82, step: 29, size: 16, side: 30}};
  }
  const X = t => L.strip.x + t / HOUR * L.strip.w, Y = f => L.strip.y + (hour.f[1] - f) / (hour.f[1] - hour.f[0]) * L.strip.h;

  function draw(g, w, hh, t, dt) {
    if (L?.w !== w || L.h !== hh) L = layout(g, w, hh);
    const before = now.t, loud = heard.find(p => now.t >= p.from && now.t <= p.to);
    if (!knob.held) now.t = (now.t + dt * (loud || slowly > now.t ? SLOW : FAST)) % HOUR;
    if (now.t < before) slowly = 0;
    const above = all.filter(o => here(o, now.t));
    map(g, now.t, loud);
    recording(g, now.t);
    words(g, now.t, loud, above);
    voice?.set(loud ? 2 * loud.f0 * at(loud.curve, now.t) : 200, loud ? clamp(loud.d / away(loud, now.t), 0, 1) ** 2 : 0);
    now.changed();
    if (told === loud) return;
    told = loud;
    s.say(`${clock(now.t)} into the recording: ${loud ? `${loud.name}, a ${loud.type}, can be heard` : 'no plane can be heard'}. ${above.length} aircraft are within 25 km.`);
  }

  /** The plane that is heard: where it is drawn, and where its name goes, on the far side of the plane if it fits there. */
  function plate(loud, T) {
    const {cx, r, v, small, tight} = L, [e, n] = where(loud.track, T), x = v.X(e), y = v.Y(n), out = x > cx ? 1 : -1;
    const name = loud.name[0].toUpperCase() + loud.name.slice(1), words = small || tight ? name : `${name}, ${loud.type}`, gap = small ? 18 : 24;
    const long = gap + 7.6 * words.length, side = out * (x - cx) + long < r ? out : -out;
    return {x, y, words, side, gap, left: x - (side < 0 ? long : 20), right: x + (side < 0 ? 20 : long), base: y + (where(loud.track, T + 5)[1] > n ? -12 : 22)};
  }
  function map(g, T, loud) {
    const {cx, cy, r, v, small, tight} = L, p = loud && plate(loud, T);
    g.save();
    g.beginPath(); g.arc(cx, cy, r, 0, 7); g.clip();
    coast(g, [more], v, L.w, L.h, {edge: null});
    g.save();
    g.beginPath(); g.rect(cx - r, v.Y(END), 2 * r, 2 * r); g.clip();
    coast(g, land, v, L.w, L.h);
    g.restore();
    g.fillStyle = L.fade; g.fillRect(cx - r, cy - r, 2 * r, 2 * r);
    for (const d of [5, 10, 15, 20]) { g.strokeStyle = C.line; g.lineWidth = 1; g.beginPath(); g.arc(cx, cy, d * 1000 * v.k, 0, 7); g.stroke(); }
    for (const d of small || tight ? [10, 20] : [5, 10, 15, 20]) {     // to the north-east, over the water
      const x = cx + d * 707 * v.k, y = cy - d * 707 * v.k;
      if (p && x > p.left - 18 && x < p.right + 18 && Math.abs(y - p.y) < 28) continue;
      text(g, `${d} km`, x, y, {size: 12, color: C.soft, align: 'center', base: 'middle', halo: C.sea});
    }
    pin(g, cx, cy, {size: small || tight ? .8 : 1});
    for (const o of all) if (T >= o.on && T < o.off + 90) flight(g, o, T, o === loud);
    g.restore();
    g.strokeStyle = C.line; g.lineWidth = 1.5; g.beginPath(); g.arc(cx, cy, r, 0, 7); g.stroke();
    if (!p) return;
    line(g, [[cx, cy], [p.x, p.y]], {color: C.hear, width: 2.5, dash: [1, 7]});             // its sound on the way to the microphone
    text(g, p.words, p.x + p.side * p.gap, p.base, {bold: true, color: C.hear, align: p.side < 0 ? 'right' : 'left', halo: C.deep});
  }
  function flight(g, o, T, loud) {                            // where it is, and the last minute and a half of its way
    const {v, small, tight} = L, jet = o.kind === 'jet', to = Math.min(T, o.off), [e, n] = where(o.track, to);
    for (let i = 0; i < 6; i++) {
      const a = Math.max(o.on, Math.min(o.off, T - i * 15)), b = Math.max(o.on, Math.min(o.off, T - i * 15 - 15));
      if (a > b) line(g, [where(o.track, a), where(o.track, b)], {X: v.X, Y: v.Y, width: jet ? 1.2 : 2, alpha: (jet ? .35 : .8) * (1 - i / 6)});
    }
    if (T > o.off) return;
    const p = where(o.track, Math.max(o.on, T - 2)), q = where(o.track, Math.min(o.off, T + 2)), x = v.X(e), y = v.Y(n);
    if (loud) dot(g, x, y, small ? 14 : 18, null, C.hear);
    if (o.kind === 'helicopter') dot(g, x, y, small ? 4 : 5.5, C.land, C.know);
    else plane(g, x, y, Math.atan2(q[0] - p[0], q[1] - p[1]), {size: (small ? 14 : tight ? 16 : 19) + (loud ? 5 : 0), alpha: jet ? .5 : 1, edge: C.land});
  }

  function recording(g, T) {
    const a = L.strip;
    if (!L.small) text(g, 'The recording as a picture of its notes', a.x, a.y - 13, {color: C.soft});
    g.globalAlpha = .85;
    g.drawImage(L.image, a.x, a.y, a.w, a.h);
    g.globalAlpha = 1;
    g.globalCompositeOperation = 'lighter';                   // a glow behind the line in the sound, where the flight says it must be
    for (const p of heard) {
      const pts = [];
      for (let t = p.from; t < Math.min(T, p.to); t += 3) pts.push([t, p.f0 * at(p.curve, t)]);
      if (pts.length) line(g, pts, {X, Y, color: '#a82a3c', width: L.small ? 7 : 9});
    }
    g.globalCompositeOperation = 'source-over';
    g.strokeStyle = C.line; g.lineWidth = 1; g.strokeRect(a.x, a.y, a.w, a.h);
    for (const m of a.w < 400 ? [0, 20, 40, 60] : [0, 10, 20, 30, 40, 50, 60]) {
      const align = !m ? 'left' : m < 60 ? 'center' : 'right';
      if (Math.abs(X(m * 60) - X(T)) > 14) text(g, m ? `${m} min` : '0', X(m * 60), a.y + a.h + 11, {size: 12, color: C.soft, base: 'top', align});
    }
    line(g, [[X(T), a.y], [X(T), a.y + a.h]], {width: 1.5});
    dot(g, X(T), a.y + a.h, 8, C.know, C.bg);
  }

  function words(g, T, loud, above) {
    const {x, y, step, size, side} = L.words, jets = above.filter(o => o.kind === 'jet').length, rest = above.filter(o => o.kind !== 'jet' && o !== loud);
    const down = i => y + 6 + i * step, km = (d, n) => `${(d / 1000).toFixed(n)} km away`, plural = n => n === 1 ? '' : 's';
    const closest = rest.length ? `: the nearest ${L.short ? '' : 'is '}${km(Math.min(...rest.map(o => away(o, T))), 0)}` : '';
    text(g, clock(T), x, y, {size: L.size, head: true});
    text(g, 'into the recording', x + L.clock, y, {size: 13, color: C.soft});
    [[`${jets} jet${plural(jets)} within 25 km: a roar without a note`, C.soft, .5],
      [`${rest.length} other${plural(rest.length)}, not heard${closest}`, C.ink, 1],
      loud ? [`Heard now: ${L.short ? '' : `${loud.name}, `}a ${loud.type}, ${km(away(loud, T), 1)}`, C.hear, 1] : ['Heard now: nothing', C.soft, 0],
    ].forEach(([str, color, alpha], i) => {
      if (alpha) plane(g, x + 7, down(i + 1) - size * .36, .8, {size: size < 15 ? 13 : 18, alpha});
      if (i === 2 && loud) dot(g, x + 7, down(3) - size * .36, size < 15 ? 9 : 12, null, C.hear);
      text(g, str, x + (alpha ? side : 0), down(i + 1), {size, color, bold: i === 2 && !!loud});
    });
  }

  // ---- through the hour: play, drag, or jump
  const to = x => { now.t = clamp((x - L.strip.x) / L.strip.w, 0, .9999) * HOUR; slowly = 0; };
  const knob = s.handle({at: () => L ? [X(now.t), L.strip.y + L.strip.h] : [0, 0], label: 'Time in the recording', hint: true, value: () => clock(now.t), move: to,
    nudge: (dx, dy, big) => { now.t = clamp(now.t + (dx - dy) * (big ? 300 : 20), 0, HOUR - 1); }});
  let sliding = false;
  s.scrub((x, y, phase) => {
    if (phase === 'start') sliding = x > L.strip.x - 12 && y > L.strip.y - 6 && y < L.strip.y + L.strip.h + 34;
    if (sliding) { to(x); knob.held = phase !== 'end'; }
  });
  s.canvas.style.cursor = '';

  const play = button(s.playing ? 'Pause' : 'Play the hour', () => (s.playing ? stop : go)(), {main: true});
  const go = () => { s.play(); play.textContent = 'Pause'; };
  const stop = () => { s.pause(); voice?.stop(); play.textContent = 'Play the hour'; };
  const along = listen('Listen along', () => {                // from here on, or from the next plane if there is nothing to hear now
    voice = hold({done: () => { voice = null; }});
    if (!heard.some(p => now.t >= p.from && now.t <= p.to)) now.t = (heard.map(p => p.from).sort((a, b) => a - b).find(t => t > now.t) || 752) - 40;
    go();
  });
  watch(box, 0, on => { if (!on) voice?.stop(); });          // out of sight, out of hearing
  now.visit = t => {                                          // t is a minute early, to see things come. Where nothing moves, show the moment itself.
    const still = calm.matches && !s.playing;
    now.t = Math.min(HOUR - 1, still ? t + 58 : t); slowly = t + 130;
    if (still) s.redraw(); else go();
  };
  root.append(row(play, along), tries([
    ['Plane 1 goes by', () => now.visit(2050)],
    ['A jet right overhead', () => now.visit(630)],
    ['A quiet stretch', () => now.visit(2440)],
  ]), h('figcaption', {}, 'White: where the aircraft were, from the flight data. Blue: what the microphone hears. The pink glow in the picture of the sound '
    + 'shows where the note of a heard plane has to be, worked out from its flight. The hour runs 40 times faster than life, and 12 times while a plane can be heard. '
    + '“Listen along” plays that note one octave higher.'));
}
