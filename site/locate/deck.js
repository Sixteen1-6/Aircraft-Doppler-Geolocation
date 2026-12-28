// The mathematics of one recording as slides, with its own numbers in every formula and its own planes in every picture.
import {calm, C, dot, line, plane, stage, text, tip, ticks} from '../how/js/lib/stage.js';
import {at as pitchAt, clamp, clock, ease, hear} from '../how/js/lib/physics.js';
import {button, choice, h, readout, row, says, slider, tells} from '../how/js/lib/ui.js';
import {AROUND, mark, paths, rings} from './chart.js';
import {ink} from './ink.js';
import {degrees} from './place.js';

const LONG = 200, ROWS = 180, STEP = .005, NEAR = 2;           // as in replay.js; rows on each side of a curve that count as on it
const fixed = (x, n = 0) => x.toFixed(n).replace('-', '\u2212');
const many = x => x.toLocaleString('en-US');
export const oneIn = luck => luck < .001 ? 'less than 1 recording in 1,000' : `about 1 recording in ${many(Number((1 / luck).toPrecision(2)))}`;
/** What points mean. By the formula 3 points are 20 to 1; tried on recordings without a right answer, 10 to 1 is nearer. */
export const WORTH = '3 points more make it about ten times likelier.';

// ---- formulas, as MathML
const el = (tag, name) => (...c) => `<${tag}${name ? ` class="${name}"` : ''}>${c.join('')}</${tag}>`;
const [mrow, i, n, o, over, sup, sub, both, under] = ['mrow', 'mi', 'mn', 'mo', 'mfrac', 'msup', 'msub', 'msubsup', 'munder'].map(t => el(t));
const heard = el('mi', 'hear'), you = el('mi', 'you'), t = s => `<mtext>${s}</mtext>`;
const P = '<mi>\u{1d429}</mi>', V = '<mi>\u{1d42f}</mi>', M = '<mi class="you">\u{1d426}</mi>', eq = o('='), minus = o('\u2212'), plus = o('+');
const par = (...c) => mrow(o('('), ...c, o(')')), size = (...c) => mrow(o('|'), ...c, o('|')), sum = s => under(o('\u2211'), i(s));
const Rdot = '<mover accent="true"><mi class="you">R</mi><mo>\u02d9</mo></mover>', ln = mrow(i('ln'), o('\u2061'));
function formula(lines, ...yours) {
  const box = h('div', {class: 'eq', tabindex: '0'});
  for (const l of lines) box.insertAdjacentHTML('beforeend', `<math display="block">${mrow(l)}</math>`);
  return [box, h('p', {class: 'small'}, ...yours)];
}

// ---- how a plane sounds from another place
/** For one fly-over: the curve that its plane makes at a microphone moved by east, north metres, and how much of the
 *  line's ink lies under it, compared with the place that was found. The engine's own note is free, as in the search. */
export function moved(f, picture) {
  const begin = f.middle - LONG / 2, model = (e, no) => { const c = hear(f.track.leg, [e, no, 0]); return u => 90 + Math.log(pitchAt(c, begin + u)) / STEP; };
  const home = model(0, 0), rows = new Map(f.curve.map(p => [p[0], p[1] - home(p[0])])), shift = [...rows.values()], us = f.curve.map(p => p[0]);
  const sums = new Float32Array(picture.w * (picture.h + 1));  // ink above each row, column by column
  for (let x = 0; x < picture.w; x++) for (let y = 0; y < picture.h; y++) sums[x * (picture.h + 1) + y + 1] = sums[x * (picture.h + 1) + y] + picture.levels[y * picture.w + x];
  const under = (u, r) => {
    const x = clamp(Math.floor(u / LONG * picture.w), 0, picture.w - 1), y = (ROWS - r) / ROWS * picture.h, k = x * (picture.h + 1);
    return sums[k + clamp(Math.round(y + NEAR + .5), 0, picture.h)] - sums[k + clamp(Math.round(y - NEAR - .5), 0, picture.h)];
  };
  const total = (curve, a) => { let s = 0; for (const [u, r] of curve) if (u >= f.first && u <= f.last) s += under(u, r + a); return s; };
  const best = total(f.curve, 0) || 1;
  return (e, no) => {
    const m = model(e, no), curve = us.map((u, j) => [u, m(u) + shift[j]]);
    if (Math.hypot(e, no) < 1) return {curve, share: 1};
    let top = -1, off = 0;
    for (let a = -45; a <= 45; a++) { const v = total(curve, a) * (1 - Math.abs(a) * .001); if (v > top) { top = v; off = a; } }
    return {curve: curve.map(([u, r]) => [u, r + off]), share: Math.min(1, top / best)};
  };
}

/** Draws a fly-over's ink into a box, with curves over it. */
function closeUp(g, f, p, x, y, w, hh, curves, {small = false} = {}) {
  const X = u => x + u / LONG * w, Y = r => y + hh - r / ROWS * hh;
  if (p) g.drawImage(p.image, x, y, w, hh); else { g.fillStyle = C.bg; g.fillRect(x, y, w, hh); }
  g.save();
  g.beginPath(); g.rect(x, y, w, hh); g.clip();
  for (const [curve, o = {}] of curves) {
    if (!o.dash) line(g, curve, {X, Y, color: '#05152d', width: 6, alpha: .5});
    line(g, curve, {X, Y, color: C.you, width: small ? 2 : 2.6, ...o});
  }
  g.restore();
  if (small) return;
  for (const q of [30, 60, 90, 120, 150]) text(g, q === 90 ? '0 %' : `${q > 90 ? '+' : '\u2212'}${Math.round(Math.abs(Math.exp(STEP * (q - 90)) - 1) * 100)} %`, x - 6, Y(q), {size: 12, color: C.soft, align: 'right', base: 'middle'});
  for (const m of [-60, 0, 60]) text(g, m ? `${m > 0 ? '+' : '\u2212'}1 min` : clock(f.middle), X(LONG / 2 + m), y + hh + 18, {size: 12, color: C.soft, align: 'center'});
}

export function deck(host, {run: D, code: CODE, rules: RULE, lead: LEAD, tracks}) {
  const fits = D.fly_overs.map((f, k) => ({...f, number: k + 1, track: tracks.find(x => x.line === k + 1)})).filter(f => f.plane).sort((a, b) => b.plane.worth - a.plane.worth);
  const missed = D.tracks.filter(x => !x.line), g0 = D.guess, sure = D.outcome === 'located', place = sure ? 'this place' : 'the best guess';
  const movable = fits.filter(f => f.track?.leg), best = movable[0] || fits[0], pictures = new Map(), If = sure ? '' : 'If the best guess is right: ';
  const picture = (f, s) => { if (!pictures.has(f)) { pictures.set(f, null); ink(f.ink).then(p => { pictures.set(f, p); s.redraw(); }); } return pictures.get(f); };
  const code = name => {
    const c = CODE[name];
    return c && h('details', {class: 'more'}, h('summary', {}, 'The code that does it', h('span', {}, `${c.name}() in ${c.file}, line ${c.line}`)), h('div', {}, h('pre', {tabindex: '0'}, c.text)));
  };
  const p = (...words) => h('p', {}, ...words);
  // What the birds' region adds to the best place or takes from it, and how good that place is by the planes alone
  const birds = D.likely?.used ? D.places[0]?.extra ?? 0 : 0, alone = g0 ? g0.value - birds : 0;
  // The part of the country that counts: the visitor's state, or the power grid that the hum names, or with both the area
  // "New York, on this power grid"
  const area = typeof D.area === 'string' ? D.area : null, shared = area?.endsWith(', on this power grid') ? area.slice(0, -', on this power grid'.length) : null;
  const within = D.state ?? (shared ? `the part of ${shared} on that power grid` : area);
  const beyond = Boolean(D.outside) && D.reason.includes('outside'), against = !beyond && (Boolean(D.outside) || D.reason.includes('contradict'));
  const aircraft = new Set(fits.map(f => f.plane.icao)).size, few = D.luck === null && D.outcome === 'ambiguous';     // few: too few wrong places to tell

  // ---- pictures
  function whole(box) {
    let im = null, over = null, picked = null;
    ink(D.picture).then(x => { im = x; s.redraw(); });
    const order = D.fly_overs.map((f, k) => ({...f, number: k + 1})).sort((a, b) => a.t - b.t);
    const L = 44, X = v => L + v / D.length * (s.w - L - 10);
    let rows = 1, spots = [];
    const s = stage(box, {ratio: 1.75, narrow: 1.05, label: `The recording as a picture of pitch against time, with ${order.length} fly-overs marked`, draw(g, w, hh, tt) {
      const ends = [];
      spots = order.map(f => { let r = 0; while (X(f.t) - (ends[r] ?? -99) < 25) r++; ends[r] = X(f.t); return [f, X(f.t), r]; });
      rows = ends.length;
      const y = 14 + rows * 25, H = hh - y - 28, Y = f => y + H - Math.log(f / D.low) / Math.log(D.high / D.low) * H, u = calm.matches ? 1 : ease(clamp(tt / 1.6, 0, 1));
      g.fillStyle = C.bg; g.fillRect(0, 0, w, hh);
      if (im) { g.save(); g.beginPath(); g.rect(L, y, (w - L - 10) * u, H); g.clip(); g.drawImage(im.image, L, y, w - L - 10, H); g.restore(); }
      for (const f of [50, 100, 200, 400, 800]) text(g, f === 800 ? '800 Hz' : f, f === 800 ? 0 : L - 6, Y(f), {size: 12, color: C.soft, align: f === 800 ? 'left' : 'right', base: 'middle'});
      for (const m of ticks(0, D.length / 60, w / 90)) if (m * 60 <= D.length) text(g, m || '0 min', X(m * 60), hh - 9, {size: 12, color: C.soft, align: m ? 'center' : 'left'});
      for (const [f, x, r] of spots) {
        const on = f === picked, by = y - 13 - r * 25;
        line(g, [[x, by], [x, y + H]], {color: f.plane ? C.you : C.soft, width: on ? 2 : 1, alpha: on ? 1 : .5});
        dot(g, x, by, 11, on ? C.ink : f.plane ? C.you : '#2b4d80');
        text(g, f.number, x, by + .5, {size: 12, bold: true, align: 'center', base: 'middle', color: on || f.plane ? '#05152d' : C.ink});
      }
      if (picked) {
        const W = Math.min(210, w * .5), HH = W * .72, x0 = clamp(X(picked.t) - W / 2, L + 4, w - W - 14), y0 = y + H - HH - 10;
        g.fillStyle = C.ink; g.fillRect(x0 - 2, y0 - 2, W + 4, HH + 4);
        closeUp(g, picked, picture(picked, s), x0, y0, W, HH, picked.curve ? [[picked.curve]] : [], {small: true});
      } else if (over) tip(g, `${clock((over[0] - L) / (w - L - 10) * D.length)}`, ...over, {w});
      if (u === 1 && s.playing) s.pause();
    }, auto: true});
    const say = says('Tap a number to look closer. Pink ones are explained by a plane.');
    s.tap((x, y) => {
      const near = spots.map(q => [Math.hypot(q[1] - x, 14 + rows * 25 - 13 - q[2] * 25 - y), q[0]]).sort((a, b) => a[0] - b[0])[0];
      picked = near && near[0] < 22 ? near[1] : null;
      if (picked) say.set(`Fly-over ${picked.number}, ${clock(picked.t)} into the recording, all its harmonics laid on top of each other. ${picked.plane ? `${picked.plane.name || picked.plane.icao} explains it.` : `No plane at ${place} explains it.`}`);
    });
    box.after(say);
  }
  function squeeze(box) {
    let v = Math.round(best ? best.plane.speed : 80);
    const s = stage(box, {ratio: 2, narrow: 1.25, auto: true, label: 'A plane flying to the right; its sound waves crowd together ahead of it and spread out behind it', draw(g, w, hh, tt) {
      const y = hh * .52, span = w + 160, T = 5.2, x = calm.matches ? w * .5 : (tt % T) / T * span - 80, speed = span / T, c = speed / (v / 343);
      g.fillStyle = C.bg; g.fillRect(0, 0, w, hh);
      const gap = 34 / c;                                      // s between two rings that are drawn
      for (let k = 0; k < 90; k++) {
        const age = ((calm.matches ? 0 : tt % T) % gap) + k * gap, r = c * age, X = x - speed * age;
        if (r > w * 1.3) break;
        g.strokeStyle = C.hear; g.globalAlpha = .75 * (1 - r / (w * 1.3)); g.lineWidth = 1.5;
        g.beginPath(); g.arc(X, y, r, 0, 7); g.stroke();
      }
      g.globalAlpha = 1;
      plane(g, x, y, Math.PI / 2, {size: 40});
      text(g, 'higher ahead', w - 14, hh - 16, {size: 14, color: C.hear, align: 'right', halo: C.bg});
      text(g, 'lower behind', 14, hh - 16, {size: 14, color: C.hear, halo: C.bg});
    }});
    const up = readout('Flying at you', 'hear'), down = readout('Flying away', 'hear');
    const say = () => { up.set(`+${fixed(100 * v / (343 - v))} %`); down.set(`\u2212${fixed(100 * v / (343 + v))} %`); };
    say();
    box.after(h('div', {class: 'readouts'}, up, down), row(slider({label: 'Speed of the plane', min: 20, max: 200, step: 1, value: v, write: x => `${Math.round(x)} m/s`, kind: '', change: x => { v = x; say(); s.redraw(); }})));
  }
  /** The microphone can be moved; every fly-over in list shows what its curve would be there. */
  function drag(box, list) {
    let pos = [0, 0], out = [], back = null;
    const one = list.length === 1, say = says(), share = readout('Ink under the curve' + (one ? '' : 's'), 'you'), tools = new Map();
    const lay = (w, hh) => { const tall = w < 640, R = tall ? Math.min(w / 2 - 12, hh * .27) : Math.min(hh / 2 - 14, w * .24); return {tall, R, x: tall ? w / 2 : R + 14, y: R + 14, k: R / AROUND}; };
    function draw(g, w, hh, tt, dt) {
      const v = lay(w, hh), left = v.tall ? 0 : 2 * v.R + 34, top = v.tall ? 2 * v.R + 30 : 0;
      if (back) { const q = clamp((back.t += dt) / .7, 0, 1); pos = back.from.map(a => a * (1 - ease(q))); if (q === 1) { back = null; s.pause(); } }
      g.fillStyle = C.bg; g.fillRect(0, 0, w, hh);
      rings(g, v);
      g.save(); g.beginPath(); g.arc(v.x, v.y, v.R, 0, 7); g.clip();
      paths(g, tracks, v, x => list.some(f => f.track === x));
      g.restore();
      if (Math.hypot(...pos) > 60) dot(g, v.x, v.y, 5, null, C.you);
      const all = list.map(f => { const im = picture(f, s); if (im && !tools.has(f)) tools.set(f, moved(f, im)); return tools.get(f)?.(...pos); });
      out = all.filter(Boolean);
      const W = w - left, H = hh - top;
      if (one) closeUp(g, list[0], picture(list[0], s), left + 48, top + 12, W - 60, H - 42, [[list[0].curve, {dash: [3, 5], alpha: .5, width: 1.4}], ...all[0] ? [[all[0].curve]] : []]);
      else {
        const cols = Math.ceil(Math.sqrt(list.length * W / H / 1.25)), lines = Math.ceil(list.length / cols), cw = W / cols, ch = H / lines;
        list.forEach((f, j) => {
          const x = left + (j % cols) * cw + 4, y = top + Math.floor(j / cols) * ch + 4;
          closeUp(g, f, picture(f, s), x, y, cw - 8, ch - 8, all[j] ? [[all[j].curve]] : [], {small: true});
          text(g, f.number, x + 8, y + 18, {size: 14, bold: true, halo: C.bg});
          if (all[j]) { g.fillStyle = '#ffffff30'; g.fillRect(x, y + ch - 12, cw - 8, 4); g.fillStyle = C.you; g.fillRect(x, y + ch - 12, (cw - 8) * all[j].share, 4); }
        });
      }
      if (out.length) {
        const mean = out.reduce((a, b) => a + b.share, 0) / out.length, off = Math.hypot(...pos);
        share.set(`${Math.round(100 * mean)} %`, 'of what it is at the pin');
        say.set(off < 60 ? `The microphone stands at ${place}. Move it, and see the curve${one ? '' : 's'} leave the line${one ? '' : 's'}.`
          : `${(off / 1000).toFixed(1)} km away from ${place}: ${mean > .9 ? `the curve${one ? ' still fits. One plane alone leaves many places open.' : 's still fit.'}` : mean > .6 ? `the curve${one ? ' starts' : 's start'} to leave the line${one ? '' : 's'}.` : `the curve${one ? ' misses its line' : 's miss their lines'}.`}`);
      }
    }
    const s = stage(box, {draw, ratio: 2, narrow: one ? .78 : .7, label: 'A map with a microphone that can be moved, and the line in the recording with the curve of the plane'});
    const move = (x, y) => { const v = lay(s.w, s.h), a = (x - v.x) / v.k, b = (v.y - y) / v.k, r = Math.hypot(a, b), q = r > AROUND ? AROUND / r : 1; pos = [a * q, b * q]; back = null; };
    s.handle({at: () => { const v = lay(s.w, s.h); mark(s.g, {x: v.x + pos[0] * v.k, y: v.y - pos[1] * v.k}, .3); return [v.x + pos[0] * v.k, v.y - pos[1] * v.k]; }, move, hint: true, label: 'Microphone', value: () => `${(pos[0] / 1000).toFixed(1)} km east, ${(pos[1] / 1000).toFixed(1)} km north`});
    box.after(tells(say, share), row(button(`Back to ${place}`, () => { back = {from: pos, t: 0}; if (calm.matches) { pos = [0, 0]; back = null; s.redraw(); } else s.play(); })));
  }
  function fitting(box) {
    let f = best, since = 0;
    const s = stage(box, {ratio: 1.6, narrow: 1.15, auto: true, label: 'A fly-over in the recording with the curve of its plane', draw(g, w, hh, tt) {
      const u = calm.matches ? 1 : ease(clamp((tt - since) / 1.3, 0, 1));
      g.fillStyle = C.bg; g.fillRect(0, 0, w, hh);
      closeUp(g, f, picture(f, s), 52, 12, w - 64, hh - 44, [[f.curve.slice(0, Math.max(2, Math.ceil(u * f.curve.length)))]]);
      if (u === 1) s.pause();
    }});
    const close = readout('On the curve', 'you'), worth = readout('Points'), say = says();
    const show = x => {
      f = x; since = s.t;
      close.set(`${Math.round(100 * f.plane.close)} %`, 'of the line, within 1 %');
      worth.set(fixed(f.plane.worth, 1));
      say.set(`${If}${f.plane.name || f.plane.icao}, ${fixed(f.plane.distance / 1000, 1)} km away at its closest.`);
      if (calm.matches) s.redraw(); else s.play();
    };
    const order = [...fits].sort((a, b) => a.number - b.number);
    box.after(tells(say, close, worth), row(choice({label: 'Fly-over', options: order.map(x => [String(x.number), String(x.number)]), value: String(best.number), change: k => show(order.find(x => String(x.number) === k))})));
    show(best);
  }
  function sums(box) {
    const total = D.places[0].value, items = [...fits].sort((a, b) => a.number - b.number).map(f => [`${f.number}`, f.plane.name || f.plane.icao, f.plane.worth]);
    const rest = Math.min(0, (D.values[0] ?? alone) - items.reduce((a, b) => a + b[2], 0));      // values: two decimals, places only one
    if (missed.length) items.push(['', `${missed.length} not heard`, rest]);
    if (birds) items.push(['', 'the birds', birds]);
    const most = Math.max(total, items.reduce((a, b) => a + Math.max(0, b[2]), 0));
    const s = stage(box, {ratio: Math.max(1.25, 13 / (items.length + 2)), narrow: Math.max(.8, 7.6 / (items.length + 2)), auto: true, label: `Points: ${items.map(q => `${q[1]} ${fixed(q[2], 1)}`).join(', ')}. Total ${fixed(total, 1)}`, draw(g, w, hh, tt) {
      const L = w < 560 ? 134 : 170, k = (w - L - 66) / most, H = (hh - 24) / (items.length + 1);
      let x = 0;
      g.fillStyle = C.bg; g.fillRect(0, 0, w, hh);
      items.forEach(([num, name, v], j) => {
        const u = calm.matches ? 1 : ease(clamp((tt - .3 - j * .35) / .5, 0, 1)), y = 12 + j * H, bh = Math.min(34, H * .62), a = x + (v < 0 ? v * u : 0), wide = Math.max(2, Math.abs(v) * u * k);
        if (num) { dot(g, 18, y + H / 2, 11, C.you); text(g, num, 18, y + H / 2 + .5, {size: 12, bold: true, align: 'center', base: 'middle', color: '#05152d'}); }
        text(g, name.slice(0, w < 560 ? 12 : 18), num ? 36 : 8, y + H / 2, {size: 13, base: 'middle'});
        g.fillStyle = v < 0 ? C.soft : C.you; g.fillRect(L + a * k, y + (H - bh) / 2, wide, bh);
        if (u) text(g, (v < 0 ? '' : '+') + fixed(v * u, 1), L + a * k + wide + 7, y + H / 2, {size: 13, bold: true, base: 'middle'});
        line(g, [[L + (x + v) * k, y + H / 2], [L + (x + v) * k, y + H * 1.5]], {color: C.line, width: 1, alpha: u});
        x += v;
      });
      const y = 12 + items.length * H, bh = Math.min(38, H * .7), u = calm.matches ? 1 : ease(clamp((tt - .5 - items.length * .35) / .6, 0, 1));
      text(g, 'Total', 8, y + H / 2, {size: 15, bold: true, base: 'middle'});
      g.fillStyle = C.ink; g.fillRect(L, y + (H - bh) / 2, total * k * u, bh);
      text(g, fixed(total * u, 1), L + total * k * u + 7, y + H / 2, {size: 17, bold: true, base: 'middle'});
      if (u === 1) s.pause();
    }});
  }
  function luck(box) {
    const all = [alone, ...D.values.slice(1)], lo = Math.floor(Math.min(...all)) - 1, hi = Math.max(Math.ceil(all[0]) + 2, lo + 14), bins = new Map();
    const dots = all.slice(1).map((v, j) => { const b = Math.floor(v * 2); bins.set(b, (bins.get(b) || 0) + 1); return [(b + .5) / 2, bins.get(b), j]; }).reverse(), most = Math.max(...bins.values(), 1);
    const s = stage(box, {ratio: 1.9, narrow: 1.05, auto: true, label: `The points of the best ${all.length} places: ${fixed(all[0], 1)} for ${place}, ${fixed(all[1] ?? 0, 1)} for the next one`, draw(g, w, hh, tt) {
      const base = hh - 44, X = v => 16 + (v - lo) / (hi - lo) * (w - 32), gap = Math.min(15, (base - 70) / most), r = Math.min(5.5, gap * .42, (X(.5) - X(0)) * .44);
      g.fillStyle = C.bg; g.fillRect(0, 0, w, hh);
      line(g, [[16, base], [w - 16, base]], {color: C.line, width: 1});
      for (const v of ticks(lo, hi, w / 80)) text(g, v, X(v), base + 18, {size: 12, color: C.soft, align: 'center'});
      text(g, 'points', w - 16, base + 36, {size: 12, color: C.soft, align: 'right'});
      dots.forEach(([v, k], j) => {
        const u = calm.matches ? 1 : clamp((tt - j * .012) / .45, 0, 1);
        if (u) dot(g, X(v), (base - 2 - gap * (k - .5)) * u * u + (1 - u * u) * -10, r, C.hear);
      });
      const u = calm.matches ? 1 : ease(clamp((tt - 1.8) / .7, 0, 1)), x = X(all[0]);
      if (u) {
        const y = (base - 11) * u - (1 - u) * 20;
        dot(g, x, y, 9, C.you, '#05152d');
        if (u === 1) text(g, `${place}, ${fixed(all[0], 1)}`, x, y - 20, {size: 15, head: true, color: C.you, align: x > w - 110 ? 'right' : x < 110 ? 'left' : 'center', halo: C.bg});
      }
      if (u === 1) s.pause();
    }});
  }

  // ---- the slides: [title, words, picture]
  const steps = [];
  if (D.picture) steps.push(['The sound becomes a picture', () => [
    p('Each column is half a second, each row a pitch. A spot is bright when that pitch is louder than its surroundings. Hum, wind and steady tones are taken out.'),
    ...formula([mrow(i('r'), eq, over(n(1), n('0.005')), ln, over(heard('f'), t('36 Hz')))], 'Row r holds pitch ', h('b', {class: 'hear'}, 'f'), '. If a pitch moves by some percent, all its harmonics move by the same number of rows. So one plane draws the same line many times.'),
    p(`In these ${Math.round(D.length / 60)} minutes the program found ${D.heard || 'no'} line${D.heard === 1 ? '' : 's'} that fall${D.heard === 1 ? 's' : ''} like a passing plane's${D.heard > D.fly_overs.length ? `, and used the ${D.fly_overs.length} clearest` : ''}.`),
    code('picture')], whole]);
  steps.push(['Why the note falls when a plane passes', () => [
    p('Coming towards you, a plane runs after its own sound and squeezes it: you hear a higher note. Going away, it stretches it: a lower one.'),
    ...formula([mrow(heard('f'), eq, over(sub(heard('f'), n(0)), mrow(n(1), plus, Rdot, o('/'), i('c'))))], h('b', {class: 'hear'}, 'f\u2080'), ' is the engine\'s own note and c = 343 m/s the speed of sound. ', h('b', {class: 'you'}, 'R\u0307'), ' is how fast the distance grows: below zero while the plane comes closer, above zero when it leaves.'),
    best && (() => { const v = best.curve.map(q => q[1]); return p(`${If}Fly-over ${best.number} is a plane at ${Math.round(best.plane.speed)} m/s when it was closest. While it was heard, its note fell by ${fixed(100 * (1 - Math.exp(STEP * (Math.min(...v) - Math.max(...v)))))} %.`); })()], squeeze]);
  if (best) {
    if (best.track?.leg) steps.push(['The curve a plane must make at one place', () => [
      p('Public flight data says where every plane was, every few seconds. Pick a place ', h('b', {class: 'you'}, 'm'), ' on the map, and the curve that a microphone there records follows. Only the engine\'s own note is taken from the sound.'),
      ...formula([mrow(you('R'), eq, size(P, minus, M)), mrow(Rdot, eq, over(mrow(par(P, minus, M), o('\u00b7'), V), you('R'))), mrow(sub(heard('t'), t('heard')), eq, i('t'), plus, you('R'), o('/'), i('c'))], 'p and v are the plane\'s position and velocity at time t. The last line adds the time that the sound needs to arrive.'),
      p(`At ${place}, the plane of fly-over ${best.number} came as close as ${fixed(best.track.distance / 1000, 1)} km. Its sound took ${fixed(best.track.distance / 343, 1)} seconds to arrive.`),
      code('curve')], box => drag(box, [best])]);
    steps.push(['How well does each curve fit?', () => [
      p('The share s says how much of the line lies on the curve: 1 is a perfect fit. Then ', RULE.PLANES ? many(RULE.PLANES) : 'many', ' random planes of the same day are laid on the same line, to see how often luck does as well.'),
      ...formula([mrow(i('s'), eq, over(mrow(sum('k'), sub(heard('w'), i('k')), sup(i('e'), mrow(minus, both(i('d'), i('k'), n(2)), o('/'), n(2), both(i('\u03c3'), i('k'), n(2))))), mrow(sum('k'), sub(heard('w'), i('k'))))),
        mrow(t('points'), eq, ln, over(mrow(i('P'), par(i('s'), o('|'), t('the right plane'))), mrow(i('P'), par(i('s'), o('|'), t('a random plane')))))],
      'w is how loud second k of the line is, d how far it lies from the curve, \u03c3 how much an engine wanders. Points say how much likelier the right plane is to fit like this than a random one. They also count whether such a plane can be heard at all, and whether the notes in the sound are the ones that its type makes.'),
      code('share'), code('worth'), code('notes')], fitting]);
    if (movable.length > 1) steps.push(['One place and one start for all of them', () => [
      p('One plane alone fits at thousands of places. So all curves must fit at the same place, with the same start time. The place and the start are moved until every curve lies on its line as well as it can:'),
      ...formula([mrow(under(i('min'), mrow(M, o(','), sub(i('T'), n(0)), o(','), sub(i('a'), i('j')))), sum('j'), sum('k'), sub(heard('w'), mrow(i('j'), i('k'))), sup(par(sub(heard('\u2113'), mrow(i('j'), i('k'))), minus, sub(i('q'), i('j')), par(M, o(','), sub(i('T'), n(0))), minus, sub(i('a'), i('j'))), n(2)))],
        '\u2113 is the line of fly-over j at second k, q the plane\'s curve, a the engine\'s own note. The place ', h('b', {class: 'you'}, 'm'), ' and the start T\u2080 are the same for all.'),
      p(`Here this ends at ${degrees(g0)}, with a start at ${g0.start_utc.slice(11)} UTC.`), code('solve')], box => drag(box, [...movable].sort((a, b) => a.number - b.number).slice(0, 12))]);
    steps.push(['Adding up, also what was not heard', () => [
      p('A plane that passed low and close should be in the recording. If it isn\'t, that counts against the place. The chance h to hear a plane was measured on recordings from known places.'),
      ...formula([mrow(t('total'), eq, sum('heard'), t('points'), plus, sum('missed'), ln, par(n(1), minus, i('h')))], 'A plane that is heard half of the time and wasn\'t costs ln(1 \u2212 0.5) = \u22120.7 points.'),
      aircraft < fits.length && p('Some of these fly-overs are passes of the same plane. What it sounds like counts only once, however often it passes.'),
      p(missed.length ? `${missed.length} plane${missed.length > 1 ? 's' : ''} passed ${place} without being found in the sound.` : `No plane passed ${place} without being found in the sound.`,
        birds ? ` The birds count too: ${place} lies ${birds > 0 ? 'in' : 'outside'} the region they point to.` : ''), code('odds')], sums]);
    steps.push(['Could it be luck?', () => [
      p('The search looks at millions of places and times, so something always fits a little. At most one place is right. All the others are wrong, and they show how far luck gets with this recording on this day.'),
      D.more && p(D.state ? `You said it was made in ${D.state}, so a wrong place elsewhere can\u2019t mislead, and only a part of the luck counts`
        : shared ? `You said it was made in ${shared}, and the hum names the power grid. A wrong place elsewhere can\u2019t mislead then, and only a part of the luck counts`
        : within ? `The hum says that it was made in ${within}. A wrong place elsewhere can\u2019t mislead then, and only a part of the luck counts` : birds ? 'The birds make some places likelier than others, and that changes how much of the luck counts' : 'The start you gave leaves few wrong places to learn from', '. So here luck was judged by ', D.more, '.'),
      ...formula([mrow(i('L'), par(i('x')), eq, ...D.more ? [i('a'), o('\u00b7')] : [], i('k'), sup(par(n(1), plus, over(mrow(i('x'), minus, i('u')), mrow(i('S'), plus, n(RULE.THEORY)))), mrow(minus, par(i('k'), plus, n(RULE.THEORY)))))],
        `L is how many wrong places with x points or more luck makes. k is the ${RULE.TAIL} best wrong places, u the points of the last of them, S how far they lie above it in all.${D.more ? ' a is the part of that wider search that was asked for.' : ''}`),
      p(`The best place has x = ${fixed(alone, 1)} points${birds ? ' for its planes' : ''}. `, few ? 'There are too few wrong places to say how likely luck is, so the answer can\u2019t be sure.' : D.luck === null || D.luck >= .5 ? 'Wrong places this good turn up in most recordings.'
        : `That gives L ${D.luck < .001 ? '< 0.001' : `= ${Number(D.luck.toPrecision(2))}`}: a wrong place this good turns up in ${oneIn(D.luck)}.`),
      code('luck')], luck]);
  }
  steps.push([sure ? 'The answer' : 'Why there is no sure answer', () => [
    p(D.reason[0].toUpperCase() + D.reason.slice(1) + '.', g0 ? ` ${sure ? 'The' : 'At the best guess, the'} recording started at ${g0.start_utc.slice(11)} UTC.` : ''),
    h('p', {class: 'small'}, 'A result is a lead, not proof. Check it another way before you rely on it. Flight data: adsb.lol contributors, ODbL 1.0.'),
    code('verdict')], box => {
    box.className = 'checks';
    box.append(h('p', {class: 'huge'}, sure ? degrees(g0) : D.outcome === 'ambiguous' ? 'Not sure' : 'Not located'));
    if (!best) return;
    const check = (ok, what, is) => h('li', {class: ok ? 'yes' : 'no'}, h('b', {}, ok ? '\u2713' : '\u2715'), h('span', {}, what, h('small', {}, `Here: ${is}`)));
    box.append(h('p', {}, `\u201cLocated\u201d needs all ${['three', 'four', 'five'][Boolean(within) + Boolean(D.notes?.length)]}:`), h('ul', {},
      check(D.luck !== null && D.luck <= RULE.SURE, `Luck does as well in at most 1 recording in ${Math.round(1 / RULE.SURE)}`, few ? 'too few wrong places to tell' : D.luck === null || D.luck >= .5 ? 'in most recordings' : oneIn(D.luck)),
      check(LEAD >= RULE.LEAD, `At least ${RULE.LEAD} points ahead of any place more than 2 km away`, LEAD > 0 ? `${fixed(LEAD, 1)} points ahead` : 'another place fits as well'),
      check(aircraft > 1, 'At least two different planes fit', aircraft < fits.length ? `${aircraft} plane${aircraft > 1 ? 's' : ''} in ${fits.length} fly-overs` : String(aircraft)),
      within && check(!beyond, `No place outside ${within} stands out instead`, beyond ? degrees(D.outside) : 'none does'),
      D.notes?.length && check(!against, 'No other clue names another place', against ? D.outside ? degrees(D.outside) : 'one does' : 'none does')),
      h('p', {class: 'small'}, WORTH));
  }]);

  // ---- one slide at a time
  let k = -1;
  const slide = h('div', {class: 'slide', tabindex: '-1'}), dots = h('ol', {}), back = button('Back', () => go(k - 1)), next = button('Next', () => go(k + 1), {main: true});
  const full = document.fullscreenEnabled ? button('Full screen', () => document.fullscreenElement ? document.exitFullscreen() : host.requestFullscreen().catch(() => full.remove())) : null;
  steps.forEach(([title], j) => dots.append(h('li', {}, h('button', {type: 'button', 'aria-label': `Slide ${j + 1}: ${title}`, title, onclick: () => go(j)}))));
  function go(j, focus = true) {
    if (j < 0 || j >= steps.length || j === k) return;
    k = j;
    const [title, words, show] = steps[k], box = h('div'), fig = h('div', {class: 'show'}, box);
    slide.replaceChildren(h('p', {class: 'count'}, `${k + 1} of ${steps.length}`), h('h3', {}, title), fig, h('div', {class: 'words'}, ...words().filter(Boolean)));
    show(box);
    if (focus) { slide.focus({preventScroll: true}); const top = host.getBoundingClientRect().top; if (top < -40) host.scrollIntoView(); }
    [...dots.children].forEach((l, m) => { if (m === k) l.firstChild.setAttribute('aria-current', 'step'); else l.firstChild.removeAttribute('aria-current'); });
    back.disabled = k === 0; next.disabled = k === steps.length - 1;
  }
  host.append(slide, h('nav', {'aria-label': 'Slides'}, back, dots, next, full));
  host.addEventListener('keydown', e => {
    if (e.altKey || e.ctrlKey || e.metaKey || e.target.closest('input, .grip, .eq, pre')) return;
    const by = {ArrowRight: 1, PageDown: 1, ArrowLeft: -1, PageUp: -1}[e.key];
    if (by) { e.preventDefault(); go(k + by); }
  });
  go(0, false);
  return {go};
}
