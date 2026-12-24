// The hour of the recording, seen from under it: every aircraft within 25 km of the microphone, and beside the map the
// picture of the sound around the same moment. The bar below it is the whole hour. lineup.js shows the same aircraft by
// distance and moves this picture's clock.
import {stage, watch, C, text, line, dot, plane, pin, axes, colour, calm} from '../lib/stage.js';
import {row, button, tries, says, tells, h} from '../lib/ui.js';
import {hear, where, at, clamp, clock, SOUND} from '../lib/physics.js';
import {hold, listen} from '../lib/sound.js';
import {json, picture} from '../lib/data.js';
import {coast} from '../lib/maps.js';

export const REACH = 25000;
const HOUR = 3600, FAST = 40, SLOW = 12;                      // times faster than life: when nothing happens, and when a plane is heard
const SPAN = 480, OVER = .64;                                 // the seconds of sound in the picture, and the share of them that is over

/** The moment shown, and until when the hour runs slowly although nothing is heard. visit(t) goes to another moment: a minute
 *  early, to see things come, or where nothing moves the moment itself. It works before the picture is there, too. */
export const now = {
  t: calm.matches ? 2215 : 2030, slowly: 0,
  visit(t, still = calm.matches) { now.t = Math.min(HOUR - 1, still ? t + 58 : t); now.slowly = t + 130; },
  changed() {},
};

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
const note = (p, t) => p.f0 * at(p.curve, t);
/** When the sound that is heard at time t left the plane. */
const sent = (p, t) => { let s = t; for (let i = 0; i < 12; i++) s = t - away(p, s) / SOUND; return s; };
const big = str => str[0].toUpperCase() + str.slice(1);
const km = d => d < 1000 ? `${Math.round(d / 100) * 100} metres` : `${(d / 1000).toFixed(1)} kilometres`;
const WHAT = {propeller: 'A propeller plane', helicopter: 'A helicopter', unknown: 'An aircraft of unknown type'};

export default async function mount(root) {
  const [{all, heard}, {land}, hour] = await Promise.all([near(), json('planes.json'), picture('hour-clean.webp')]);
  const sound = colour(hour.px, hour.w, hour.h), END = 21300, more = [[-4e4, END], [8536, END], [17536, 27000], [-4e4, 27000]];      // the data ends here, the land goes on
  for (const p of heard) {
    p.line = [];
    for (let t = p.from; t <= p.to; t += 2) p.line.push([t, note(p, t)]);
  }
  let L = null, voice = null;
  const box = h('div');
  root.append(box);
  const s = stage(box, {ratio: 2.05, narrow: .56, auto: true, draw,
    label: 'All aircraft within 25 km of the microphone, from above, and beside them the picture of the sound with the same moment marked.'});

  function layout(g, w, hh) {
    const small = w < 560, tight = !small && w < 900;         // tight: a tablet
    const r = small ? w / 2 - 14 : tight ? Math.min(hh / 2 - 18, (w - 380) / 2) : hh / 2 - 18, cx = small ? w / 2 : r + (tight ? 20 : 26);
    const cy = small ? r + 14 : hh / 2, k = r / REACH, x = small ? 38 : cx + r + (tight ? 56 : 82), y = small ? 2 * r + 50 : 42;
    const P = {x, y, w: w - x - (small ? 12 : 26), h: hh - y - (small ? 92 : 108)};
    const fade = g.createRadialGradient(cx, cy, r * .8, cx, cy, r);         // the shore in the data ends just before the rim
    fade.addColorStop(0, `${C.bg}00`); fade.addColorStop(1, C.bg);
    return {w, h: hh, small, tight, r, cx, cy, v: {k, X: e => cx + e * k, Y: n => cy - n * k}, P, bar: {x, w: P.w, y: hh - 36}, fade};
  }
  const X = t => L.bar.x + t / HOUR * L.bar.w;

  function draw(g, w, hh, t, dt) {
    if (L?.w !== w || L.h !== hh) L = layout(g, w, hh);
    const before = now.t, loud = heard.find(p => now.t >= p.from && now.t <= p.to);
    if (!knob.held) now.t = (now.t + dt * (loud || now.slowly > now.t ? SLOW : FAST)) % HOUR;
    if (now.t < before) now.slowly = 0;
    const above = all.filter(o => here(o, now.t));
    map(g, now.t, loud, above);
    recording(g, now.t, loud);
    whole(g, now.t);
    tell(now.t, loud, above);
    voice?.set(loud ? 2 * note(loud, now.t) : 200, loud ? clamp(loud.d / away(loud, now.t), 0, 1) ** 2 : 0);
    now.changed();
  }

  /** The plane that is heard: where it is drawn, and where its name goes, on the far side of the plane if it fits there. */
  function plate(loud, T) {
    const {cx, r, v, small, tight} = L, [e, n] = where(loud.track, T), x = v.X(e), y = v.Y(n), out = x > cx ? 1 : -1;
    const name = big(loud.name), words = small || tight ? name : `${name}, ${loud.type}`, gap = small ? 18 : 24;
    const long = gap + 7.6 * words.length, side = out * (x - cx) + long < r ? out : -out;
    return {x, y, words, side, gap, left: x - (side < 0 ? long : 20), right: x + (side < 0 ? 20 : long), base: y + (where(loud.track, T + 5)[1] > n ? -12 : 22)};
  }
  function map(g, T, loud, above) {
    const {cx, cy, r, v, small, tight} = L, p = loud && plate(loud, T), from = loud && where(loud.track, sent(loud, T));
    g.save();
    g.beginPath(); g.arc(cx, cy, r, 0, 7); g.clip();
    coast(g, [more], v, L.w, L.h, {edge: null});
    g.save();
    g.beginPath(); g.rect(cx - r, v.Y(END), 2 * r, 2 * r); g.clip();
    coast(g, land, v, L.w, L.h);
    g.restore();
    g.fillStyle = L.fade; g.fillRect(cx - r, cy - r, 2 * r, 2 * r);
    for (const d of [5, 10, 15, 20]) { g.strokeStyle = C.line; g.lineWidth = 1; g.beginPath(); g.arc(cx, cy, d * 1000 * v.k, 0, 7); g.stroke(); }
    if (loud) line(g, [[cx, cy], [v.X(from[0]), v.Y(from[1])]], {color: C.hear, width: 2.5, dash: [1, 7]});         // the way of the sound that arrives now
    for (const d of small || tight ? [10, 20] : [5, 10, 15, 20]) {     // to the north-east, over the water
      const x = cx + d * 707 * v.k, y = cy - d * 707 * v.k;
      if (p && (x > p.left - 18 && x < p.right + 18 && Math.abs(y - p.y) < 28 || beside(x, y, from) < 20)) continue;
      text(g, `${d} km`, x, y, {size: 12, color: C.soft, align: 'center', base: 'middle', halo: C.sea});
    }
    pin(g, cx, cy, {size: small || tight ? .8 : 1});
    for (const o of all) if (T >= o.on && T < o.off + 90) flight(g, o, T, o === loud);
    if (loud) dot(g, v.X(from[0]), v.Y(from[1]), small ? 3.5 : 4.5, C.hear, C.deep);
    g.restore();
    g.strokeStyle = C.line; g.lineWidth = 1.5; g.beginPath(); g.arc(cx, cy, r, 0, 7); g.stroke();
    if (p) text(g, p.words, p.x + p.side * p.gap, p.base, {bold: true, color: C.hear, align: p.side < 0 ? 'right' : 'left', halo: C.deep});
    const jets = above.filter(o => o.kind === 'jet').length, rest = above.length - jets, x = cx - r - (small ? 0 : 4);
    [[jets, 'jet', cy - r + 8], [rest, 'other', small ? cy - r + 8 : cy + r]].forEach(([n, name, y], i) => {               // which is which, and how many
      const a = i && small ? cx + r - 74 : x;
      plane(g, a + 7, y - 4.5, .8, {size: 15, alpha: i ? 1 : .5});
      text(g, `${n} ${name}${n === 1 ? '' : 's'}`, a + 20, y, {color: i ? C.ink : C.soft});
    });
  }
  /** How far a pixel is from the straight way of the sound, from the place it left to the microphone. */
  function beside(x, y, [e, n]) {
    const {cx, cy, v} = L, a = v.X(e) - cx, b = v.Y(n) - cy, u = clamp(((x - cx) * a + (y - cy) * b) / (a * a + b * b), 0, 1);
    return Math.hypot(x - cx - u * a, y - cy - u * b);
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

  /** The sound around this moment: it runs past the white line, which stays where it is. */
  function recording(g, T, loud) {
    const {P, small} = L, a = clamp(T - OVER * SPAN, 0, HOUR - SPAN), tr = [a, a + SPAN], k = hour.w / HOUR, x = P.x + (T - a) / SPAN * P.w;
    g.imageSmoothingEnabled = true; g.imageSmoothingQuality = 'high';
    g.drawImage(sound, a * k, 0, SPAN * k, hour.h, P.x, P.y, P.w, P.h);
    g.fillStyle = '#071e3f99'; g.fillRect(x, P.y, P.x + P.w - x, P.h);     // still to come
    const xs = [];
    for (let t = Math.ceil(a / 120) * 120; t <= a + SPAN; t += 120) if (Math.abs(P.x + (t - a) / SPAN * P.w - x) > 44) xs.push(t);
    const B = axes(g, {...P, tr, fr: hour.f, ys: [80, 120, 160, 200], xs, fx: clock, yName: small ? 'The sound, Hz' : 'The recording as a picture of its notes, Hz', grid: false});
    rails(g, heard.filter(p => p.from < T && p.to > a).map(p => p.line.filter(q => q[0] <= T).map(([t, f]) => [B.X(t), B.Y(f)])));
    line(g, [[x, P.y], [x, P.y + P.h]], {width: 1.5});
    text(g, clock(T), x, P.y + P.h + 7, {size: 14, bold: true, align: 'center', base: 'top'});
    if (!loud) return;
    const y = B.Y(note(loud, T));
    dot(g, x, y, 6, C.hear, C.ink);
    text(g, `${note(loud, T).toFixed(0)} Hz`, x + 14, y - 6, {bold: true, size: small ? 13 : 15, color: C.hear, halo: C.deep});
  }
  const rail = document.createElement('canvas');
  /** Two thin rails beside each of the lines, so that what the recording holds between them stays visible. */
  function rails(g, lines) {
    const {P} = L, fine = Math.min(2, devicePixelRatio || 1), W = Math.round(P.w * fine), H = Math.round(P.h * fine), r = rail.getContext('2d');
    if (rail.width !== W || rail.height !== H) { rail.width = W; rail.height = H; }
    r.setTransform(fine, 0, 0, fine, -P.x * fine, -P.y * fine);
    r.clearRect(P.x, P.y, P.w, P.h);
    const longer = (p, q) => { const n = Math.hypot(p[0] - q[0], p[1] - q[1]) || 1; return [p[0] + (p[0] - q[0]) / n * 12, p[1] + (p[1] - q[1]) / n * 12]; };
    for (const pts of lines) if (pts.length > 1) {
      line(r, pts, {color: C.you, width: 17});
      r.globalCompositeOperation = 'destination-out';         // hollowed out, and open at both ends
      line(r, [longer(pts[0], pts[1]), ...pts, longer(pts.at(-1), pts.at(-2))], {color: '#000', width: 13.5});
      r.globalCompositeOperation = 'source-over';
    }
    g.drawImage(rail, P.x, P.y, P.w, P.h);
  }

  /** The whole hour as a bar, blue where a plane can be heard. */
  function whole(g, T) {
    const {bar} = L;
    line(g, [[bar.x, bar.y], [bar.x + bar.w, bar.y]], {color: C.line, width: 3});
    for (const p of heard) {
      line(g, [[X(p.from), bar.y], [X(p.to), bar.y]], {color: C.hear, width: 5});
      text(g, p.name === 'a fourth plane' ? 'a fourth' : p.name, X(p.t), bar.y - 13, {size: 12, color: C.hear, align: 'center'});
    }
    for (const m of bar.w < 400 ? [0, 20, 40, 60] : [0, 10, 20, 30, 40, 50, 60]) {
      text(g, m ? `${m} min` : '0', X(m * 60), bar.y + 14, {size: 12, color: C.soft, base: 'top', align: !m ? 'left' : m < 60 ? 'center' : 'right'});
    }
    dot(g, X(T), bar.y, 8, C.know, C.bg);
  }

  // ---- what this moment says
  const say = says();
  function story(T, loud, above) {
    if (loud) {
      const f = note(loud, T), name = `${big(loud.name)}, a ${loud.type},`;
      return f > (loud.line[0][1] + loud.f0) / 2 ? `${name} is coming closer. Its line begins high, above the plane’s own note of ${loud.f0.toFixed(0)} hertz.`
        : f > (loud.line.at(-1)[1] + loud.f0) / 2 ? `${name} passes ${km(loud.d)} away, and its note falls. The line runs between the two rails that its flight predicts.`
          : `${name} flies away. Its note has fallen, and stays low until nothing can be heard any more.`;
    }
    const close = above.filter(o => o.kind !== 'jet' && away(o, T) < 10000), other = close.find(o => !o.heard), soon = close.find(o => o.heard);
    if (other) return `${WHAT[other.kind]} passes ${km(other.d)} away. The recording shows no clear line for it.`;
    const jet = above.filter(o => o.kind === 'jet' && o.d < 2500 && Math.abs(o.t - T) < 60).sort((a, b) => Math.abs(a.t - T) - Math.abs(b.t - T))[0];
    if (jet) return `A jet passes ${km(jet.d)} away. It roars, and a roar leaves no line in the picture.`;
    if (soon) return `${big(soon.name)}, a ${soon.type}, is less than 10 kilometres away, but its line ${T < soon.from ? 'hasn’t begun yet' : 'has ended'}.`;
    return 'No plane can be heard now. Apart from jets, nothing is closer than 10 kilometres.';
  }
  function tell(T, loud, above) {
    const words = story(T, loud, above);
    if (say.textContent === words) return;
    say.set(words);
    s.say(`Every aircraft within 25 km of the microphone, from above, and the picture of the sound at the same moment. ${words}`);
  }

  // ---- through the hour: play, drag, or jump
  const to = x => { now.t = clamp((x - L.bar.x) / L.bar.w, 0, .9999) * HOUR; now.slowly = 0; };
  const knob = s.handle({at: () => L ? [X(now.t), L.bar.y] : [0, 0], label: 'Time in the recording', hint: true, value: () => clock(now.t), move: to,
    nudge: (dx, dy, big) => { now.t = clamp(now.t + (dx - dy) * (big ? 300 : 20), 0, HOUR - 1); }});
  let from = null;                                            // on the bar: the place pressed. In the picture above it: like paper that is pulled along
  s.scrub((x, y, phase) => {
    if (phase === 'start') from = x < L.bar.x - 12 ? null : y > L.bar.y - 26 ? 'bar' : [x, now.t];
    if (!from) return;
    if (from === 'bar') to(x);
    else { now.t = clamp(from[1] - (x - from[0]) / L.P.w * SPAN, 0, HOUR - 1); now.slowly = 0; }
    knob.held = phase !== 'end';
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
  const {visit} = now;
  now.visit = t => {
    const still = calm.matches && !s.playing;
    say.setAttribute('aria-live', 'polite');
    visit(t, still);
    if (still) s.redraw(); else go();
  };
  root.append(tells(say), row(play, along), tries([
    ['Plane 1 goes by', () => now.visit(2050)],
    ['A jet right overhead', () => now.visit(630)],
    ['A quiet stretch', () => now.visit(2440)],
  ]), h('figcaption', {}, 'The two pink rails in the picture of the sound show where the note of a heard plane has to be, worked out from its flight. '
    + 'The dotted line on the map is the way of its sound. It starts a little behind the plane, because sound is slow. A small ring is a helicopter. '
    + 'Distances count the height too: a plane high above stands closer to the middle of the map than its distance says. '
    + 'The hour runs 40 times faster than life, and 12 times while a plane is heard. “Listen along” plays its note one octave higher.'));
  if (s.playing) {                                            // a picture that runs by itself keeps quiet until somebody uses it
    say.setAttribute('aria-live', 'off');
    root.addEventListener('click', () => say.setAttribute('aria-live', 'polite'), {once: true});
  }
}
