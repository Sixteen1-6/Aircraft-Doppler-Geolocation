// A plane seen from above, its waves as rings, and a microphone to move. Real distances and speeds: only the number of
// rings is thinned out, one for each second of sound. x runs along the flight path, y away from it, both in metres.
import {stage, watch, C, text, line, dot, plane, pin, axes, ticks} from '../lib/stage.js';
import {h, row, slider, pausing, tries, readout, says, tells} from '../lib/ui.js';
import {pass, limits, clamp, mix, ease, SOUND} from '../lib/physics.js';
import {hold, listen, stop} from '../lib/sound.js';

const F0 = 113, PACE = 3, SPAN = 30;                         // own note, Hz; faster than life; the plot runs from -30 to 30 s
const START = {v: 120, x: 500, y: 1500};

export default function mount(root) {
  const mic = {x: START.x, y: START.y};
  let v = START.v, x = -2400, beat = .4, shown = 1, tween = 0, note = null, V = null, last = 0;

  root.classList.add('hold');
  const box = h('div');
  root.append(box);
  const s = stage(box, {ratio: 1.95, narrow: .68, auto: true, draw});

  // Everything the microphone hears at this moment. Times are counted from the plane's closest point.
  const still = () => v < 3;
  function heard() {
    const d = Math.max(15, Math.abs(mic.y));
    if (still()) {
      const r = Math.hypot(x - mic.x, d);
      return {T: beat % (2 * SPAN) - SPAN, f: F0, r, from: x, rate: 0, curve: () => F0, d};
    }
    const T = (x - mic.x) / v, p = pass(T, {v, d, f0: F0});
    return {T, f: p.f, r: p.r, from: mic.x + v * p.sent, rate: p.rate, curve: t => pass(t, {v, d, f0: F0}).f, d};
  }
  const reach = k => {                                       // ring k: how long ago it left, and when it gets to the microphone
    const age = beat - k;
    return {age, due: Math.hypot(x - v * age - mic.x, Math.max(15, Math.abs(mic.y))) / SOUND - age};
  };
  const ends = () => {                                       // where a flight through the picture starts and stops
    const half = V ? V.half : 4000;
    return [Math.max(mic.x - SPAN * v, -half - 700), Math.min(mic.x + SPAN * v, half + 700)];
  };

  function draw(g, w, hh, t, dt) {
    const small = w < 560, W = small ? w : Math.round(w * .655), H = small ? Math.round(hh * .56) : hh, k = W / (small ? 5000 : 7600);
    V = {W, H, k, half: W / 2 / k, y0: H * (small ? .3 : .33), X: a => W / 2 + a * k, Y: b => V.y0 + b * k};
    const [from, to] = ends();
    if (!wings?.held) { x += v * dt * PACE; beat += dt * PACE; shown = Math.min(1, shown + dt / .4); }
    if (!still() && !wings?.held && x > to) { x = from; shown = 0; }
    const now = heard(), fade = still() || wings?.held ? 1 : Math.min(shown, clamp((to - x) / (v * PACE * .4), 0, 1));

    g.save();
    g.beginPath(); g.rect(0, 0, W, H); g.clip();
    g.fillStyle = C.sea; g.fillRect(0, 0, W, H);
    g.strokeStyle = C.faint; g.lineWidth = 1;
    g.beginPath();
    for (let a = Math.ceil(-V.half / 1000); a <= V.half / 1000; a++) { g.moveTo(V.X(a * 1000), 0); g.lineTo(V.X(a * 1000), H); }
    for (let b = -Math.floor(V.y0 / k / 1000); b <= (H - V.y0) / k / 1000; b++) { g.moveTo(0, V.Y(b * 1000)); g.lineTo(W, V.Y(b * 1000)); }
    g.stroke();
    line(g, [[0, V.y0], [W, V.y0]], {width: 1, dash: [2, 7], alpha: .55});
    g.globalAlpha = fade;
    rings(g, W, H, k);
    g.globalAlpha = 1;

    const px = V.X(mic.x), py = V.Y(mic.y), gx = V.X(now.from), last1 = reach(Math.floor(beat - now.r / SOUND));
    if (gx > -40 && gx < W + 40) {
      line(g, [[gx, V.y0], [px, py]], {color: C.hear, width: 2, dash: [7, 6], alpha: fade});
      if (!still()) plane(g, gx, V.y0, Math.PI / 2, {size: 34, alpha: .4 * fade});
    }
    plane(g, V.X(x), V.y0, Math.PI / 2, {size: small ? 34 : 42, alpha: fade});
    const ping = clamp(-last1.due / .55, 0, 1);              // a ring has just come in
    if (ping < 1) dot(g, px, py, 5 + 24 * ping, null, `rgba(125, 184, 255, ${(1 - ping).toFixed(2)})`);
    pin(g, px, py, {size: 1.1});
    words(g, now, px, py, gx, small, fade);
    g.fillStyle = C.ink; g.fillRect(14, H - 16, 1000 * k, 2.5);
    text(g, '1 km', 14, H - 23, {size: 12, color: C.soft, halo: C.sea});
    g.restore();

    if (small) panel(g, now, {x: 0, y: H, w, h: hh - H}, small); else panel(g, now, {x: W, y: 0, w: w - W, h: hh}, small);
    note?.set(2 * now.f, clamp(1300 / now.r, .12, 1) ** .7);
    if (Math.abs(t - last) > .2 || !s.playing) { last = t; numbers(now); }
    wings.el.style.visibility = V.X(x) > 10 && V.X(x) < W - 10 || wings.el === document.activeElement ? '' : 'hidden';
  }

  function rings(g, W, H, k) {
    const first = Math.floor(beat), a0 = g.globalAlpha;
    for (let i = first; i > first - 60; i--) {
      const age = beat - i, r = SOUND * age * k, cx = V.X(x - v * age), gap = Math.abs(Math.hypot(cx - V.X(mic.x), V.y0 - V.Y(mic.y)) - r);
      if (r > Math.hypot(Math.max(cx, W - cx), Math.max(V.y0, H - V.y0))) break;      // this ring and all older ones are outside
      const near = clamp(1 - gap / (60 * k + 3), 0, 1), fadeOut = clamp(1.05 - SOUND * age / 9500, .12, 1);
      g.beginPath(); g.arc(cx, V.y0, r, 0, 7);
      g.strokeStyle = C.hear;
      g.globalAlpha = a0 * .1 * fadeOut; g.lineWidth = 150 * k; g.stroke();
      g.globalAlpha = a0 * mix(.75 * fadeOut, 1, near); g.lineWidth = 1.5 + 1.6 * near; g.stroke();
    }
    g.globalAlpha = a0;
  }

  function words(g, now, px, py, gx, small, fade) {
    const up = mic.y > 0, b = V.y0 + (up ? -46 : 44), say = (str, a, y, color) => text(g, str, a, y, {size: 12, color, align: 'center', halo: C.sea});
    const beside = py + 19 > V.H - 40 && px < 1000 * V.k + 72;                                  // the scale is under the pin
    text(g, 'the microphone', beside ? px + 20 : clamp(px, 56, V.W - 56), beside ? py - 22 : Math.min(V.H - 8, py + 19),
      {color: C.you, bold: true, align: beside ? 'left' : 'center', halo: C.sea});
    if (still() || fade < 1) return;                         // the other words stay on the far side of the path
    if (gx > 0 && gx < V.W) {
      const a = clamp(gx, 80, V.W - 80);
      say('the sound you hear now', a, b, C.hear);
      say(`left here ${(now.r / SOUND).toFixed(0)} s ago`, a, b + 16, C.hear);
    }
    const ahead = V.X(x) + 165, behind = Math.min(gx, V.X(x)) - 160;
    if (!small && ahead < V.W - 60 && ahead > 60) say('close together', ahead, b + 8, C.ink);
    if (!small && behind > 60 && behind < V.W - 60) say('far apart', behind, b + 8, C.ink);
  }

  // The note over time. What has been heard is bright, what is still to come is dashed.
  function panel(g, now, P, small) {
    g.fillStyle = C.bg; g.fillRect(P.x, P.y, P.w, P.h);
    const n = Math.round(now.f), tight = P.w < 285, lead = small ? 44 : tight ? 132 : 118;
    if (small) {
      text(g, `${n} Hz`, P.x + 16, P.y + 36, {size: 31, head: true, color: C.hear});
      text(g, `${n} waves a second,`, P.x + P.w - 14, P.y + 21, {size: 12, color: C.soft, align: 'right'});
      text(g, `the plane sends ${F0}`, P.x + P.w - 14, P.y + 37, {size: 12, color: C.soft, align: 'right'});
    } else {
      const lines = tight ? [`${n} waves reach you`, 'each second,', `the plane sends ${F0}`] : [`${n} waves reach you each second,`, `the plane sends ${F0}`];
      text(g, `${n} Hz`, P.x + (tight ? 16 : 26), P.y + (tight ? 52 : 62), {size: tight ? 38 : 50, head: true, color: C.hear});
      lines.forEach((l, i) => text(g, l, P.x + (tight ? 16 : 26), P.y + (tight ? 76 + 18 * i : 90 + 19 * i), {size: tight ? 13 : 14, color: C.soft}));
    }
    const [hi, lo] = still() ? [F0, F0] : limits({v, f0: F0}), top = Math.max(200, hi * 1.06);
    const L = {x: P.x + 48, y: P.y + lead + (small ? 26 : 40), w: P.w - (small ? 62 : 72)};
    L.h = P.y + P.h - L.y - (small ? 40 : 58);
    const {X, Y} = axes(g, {...L, tr: [-SPAN, SPAN], fr: [0, top], xs: [-20, 0, 20], ys: ticks(0, top, small ? 3 : 5), yName: 'Pitch, Hz',
      fx: a => a ? `${a > 0 ? '+' : '−'}${Math.abs(a)} s` : 'closest', size: 12});
    line(g, [[L.x, Y(F0)], [L.x + L.w, Y(F0)]], {width: 1, dash: [3, 5], alpha: .8});
    text(g, tight ? 'own note' : 'the plane’s own note', L.x + 7, Y(F0) + (Y(F0) + 18 < L.y + L.h - 13 ? 15 : -7), {size: 12, halo: C.bg});      // clear of the ticks
    const past = [], next = [], N = 150;
    for (let i = 0; i <= N; i++) { const a = mix(-SPAN, SPAN, i / N); (a <= now.T ? past : next).push([X(a), Y(now.curve(a))]); }
    const here = clamp(now.T, -SPAN, SPAN), tip = [X(here), Y(now.curve(here))];
    if (past.length) next.unshift(tip);
    past.push(tip);
    line(g, next, {color: C.hear, width: 2, dash: [2, 6], alpha: .75});
    line(g, past, {color: C.hear, width: 3.5});
    g.lineWidth = 1.5; g.lineCap = 'butt';                   // one tick for each ring that comes in
    for (let i = Math.floor(beat) + 2 * SPAN, back = beat - 30 - 2 * SPAN / (1 - v / SOUND); i > back; i--) {
      const a = now.T + reach(i).due;
      if (a < -SPAN || a > SPAN) continue;
      g.strokeStyle = a <= now.T ? C.hear : C.hearDim;
      g.beginPath(); g.moveTo(X(a), L.y + L.h - 1); g.lineTo(X(a), L.y + L.h - (a <= now.T ? 13 : 8)); g.stroke();
    }
    dot(g, ...tip, 6, C.hear, C.ink);
    if (!small && !tight) text(g, 'a tick for each ring that reaches you', L.x + L.w, L.y + L.h + 28, {size: 12, color: C.hear, align: 'right', base: 'top'});
    const under = Y(lo) + 24, late = now.T > Math.min(14, .6 * (ends()[1] - mic.x) / v);      // below the end of the line, or above it when that is down among the ticks
    const fits = under < L.y + L.h - 18, end = `${lo.toFixed(0)} Hz${tight && !fits ? '' : ' in the end'}`;
    if (Math.abs(lo - hi) > 1 && !small && late) text(g, end, X(SPAN) - 2, fits ? under : Y(F0) - 9, {size: 12, color: C.hear, align: 'right', halo: C.bg});
  }

  // ---- the parts you can hold
  s.handle({
    label: 'The microphone', hint: true, at: () => V ? [V.X(mic.x), V.Y(mic.y) - 26] : [0, 0],
    value: () => `${(Math.abs(mic.y) / 1000).toFixed(1)} km from the path`,
    move: (a, b) => put((a - V.W / 2) / V.k, (b + 26 - V.y0) / V.k),
    nudge: (dx, dy, big) => put(mic.x + dx * (big ? 800 : 150), mic.y + dy * (big ? 800 : 150)),
  });
  const wings = s.handle({
    label: 'The plane', at: () => V ? [V.X(x), V.y0] : [0, 0], cursor: 'ew-resize',
    value: () => `${Math.round(heard().f)} hertz at the microphone`,
    move: a => { x = (a - V.W / 2) / V.k; },
    nudge: (dx, dy, big) => { x += dx * (big ? 800 : 150); },
  });
  s.tap((a, b) => { if (a < V.W && b < V.H) go({x: (a - V.W / 2) / V.k, y: (b - V.y0) / V.k}, 450); });
  const put = (a, b) => {
    cancelAnimationFrame(tween);
    const m = 14 / V.k;
    mic.x = clamp(a, -V.half + m, V.half - m);
    mic.y = clamp(b, (40 - V.y0) / V.k, (V.H - V.y0) / V.k - 24 / V.k);
    if (!still()) x = clamp(x, mic.x - (SPAN + 6) * v, mic.x + (SPAN - 4) * v);      // no further off in time than the plot shows
    said();
  };

  // ---- controls
  const speed = slider({
    label: 'Plane’s speed', min: 0, max: 275, step: 5, value: v, kind: 'know', write: a => a ? `${a} m/s, ${Math.round(a * 3.6)} km/h` : 'standing still',
    change: a => {                                           // the same moment, at another speed
      cancelAnimationFrame(tween);
      const there = still() ? x : mic.x + (x - mic.x) * a / v, edge = (V ? V.half : 4000) * .8;
      v = a;
      x = still() ? clamp(x, -edge, edge) : Math.max(there, ends()[0]);
      said(); s.redraw();
    },
  });
  const hear = listen('Hear it', () => { s.play(); note = hold({done: () => { note = null; }}); });
  const pause = pausing(s);
  pause.addEventListener('click', () => { if (!s.playing) stop(); });
  function go(to, ms = 900) {                                 // slide over, so the eye can follow
    cancelAnimationFrame(tween);
    const a = {v, x: mic.x, y: mic.y}, t0 = performance.now(), b = {...a, ...to};
    if (V) b.y = clamp(b.y, (40 - V.y0) / V.k, (V.H - V.y0) / V.k - 24 / V.k);
    const step = t => {
      const u = ease(clamp((t - t0) / ms, 0, 1));
      v = mix(a.v, b.v, u); mic.x = mix(a.x, b.x, u); mic.y = mix(a.y, b.y, u);
      speed.value = Math.round(v / 5) * 5;
      if (u < 1) tween = requestAnimationFrame(step); else said();
      s.redraw();
    };
    tween = requestAnimationFrame(step);
  }
  const ideas = tries([
    ['Stop the plane', () => { if (Math.abs(x) > V.half * .7) x = -V.half * .4; go({v: 0}); }],
    ['Stand right under its path', () => { x = Math.min(x, mic.x - 1500); go({v: Math.max(v, START.v), y: 0}); }],
    ['Stand far away', () => { x = Math.min(x, mic.x - 2000); go({v: Math.max(v, START.v), y: 1e5}); }],
    ['Start again', () => go(START)],
  ]);
  const say = says(), front = readout('Rings in front are', 'hear'), back = readout('Rings behind are', 'hear');
  root.append(tells(say, front, back), row(speed, hear, pause), ideas, h('figcaption', {},
    `Real waves are about ${(SOUND / F0).toFixed(0)} metres apart, too close together to draw. Each ring here stands for one second of sound, which is ${F0} waves. `,
    'The picture runs three times faster than life, and “Hear it” plays the note an octave higher. The plane is invented, and its height is left out.'));

  function numbers(now) {
    front.set(`${Math.round(SOUND - v)} m apart`, still() ? 'the same on all sides' : 'the plane follows them');
    back.set(`${Math.round(SOUND + v)} m apart`, still() ? 'the same on all sides' : 'it flies away from them');
    tell(now);
  }
  function tell(now) {                                         // what is happening, in words
    const [hi, lo] = limits({v, f0: F0}), d = Math.abs(mic.y), part = now.rate / Math.max(v, 1);     // from -1, coming, to 1, leaving
    const what = still() ? `The plane stands still. All rings have the same centre and arrive evenly, so you hear its own note, ${F0} Hz, all the time.`
      : v > 240 ? `At ${(v / SOUND).toFixed(1)} of the speed of sound the rings crowd together in front. The note falls from ${hi.toFixed(0)} to ${lo.toFixed(0)} Hz.`
        : d < 150 ? 'Right under the path the plane comes straight at you and then straight away from you. The note drops in one step.'
          : d > 2300 ? 'From far away the plane takes longer to go past, so the note slides down gently. In the end it falls just as far.' : null;
    say.setAttribute('aria-live', what ? 'polite' : 'off');    // the words below change by themselves, too often to be read out
    say.set(what || (part < -.7 ? 'The plane is coming. Each ring starts closer to you than the last, so they arrive close together, and the note is high.'
      : part < .7 ? 'The plane is going past. The gaps between the rings grow, and the note falls.'
        : 'The plane is leaving. Each ring starts further away than the last, so they arrive far apart, and the note is low.'));
  }
  function said() {
    const [hi, lo] = limits({v, f0: F0}), falls = still() ? `The note stays at ${F0} hertz.` : `The note falls from about ${hi.toFixed(0)} to ${lo.toFixed(0)} hertz.`;
    s.say(`Seen from above, a plane sends out rings of sound and a microphone ${(Math.abs(mic.y) / 1000).toFixed(1)} km from its path hears them. ${falls}`);
  }
  said();
  numbers(heard());
  if (!s.playing) { x = 900; s.redraw(); }                    // less motion wanted: a telling moment, standing still
  watch(box, 0, on => { if (!on) note?.stop(); });
  document.addEventListener('visibilitychange', () => { if (document.hidden) note?.stop(); });
}
