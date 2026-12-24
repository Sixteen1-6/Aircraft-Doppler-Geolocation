// Every fly-over once more: the planes on their real paths, their sound on its way to the microphone, and the line that
// it left in the recording, with the curve that this plane must make at this place.
import {stage, calm, C, text, line, dot} from '../how/js/lib/stage.js';
import {clamp, clock} from '../how/js/lib/physics.js';
import {hold, listen} from '../how/js/lib/sound.js';
import {choice, h, pausing, row, says} from '../how/js/lib/ui.js';
import {AROUND, flying, heardFrom, mark, paths, position, rings} from './chart.js';
import {ink} from './ink.js';

const FAST = 12, LONG = 200, ROWS = 180, STEP = .005;          // times faster than life; s, rows of an ink picture, a row in ln(pitch)
export const words = p => `${p.name || p.icao}, ${(p.distance / 1000).toFixed(1)} km away and ${Math.round(p.height).toLocaleString('en-US')} m up`;
/** The row of a curve [[second, row], ...] at second u, or null outside it. */
export function rowAt(curve, u) {
  const i = curve.findIndex(p => p[0] >= u);
  if (i <= 0) return null;
  const a = curve[i - 1], b = curve[i];
  return a[1] + (b[1] - a[1]) * (u - a[0]) / (b[0] - a[0] || 1);
}

export function replay(host, {run, tracks, sure}) {
  const fits = run.fly_overs.map((f, i) => ({...f, number: i + 1, track: tracks.find(p => p.line === i + 1)})).filter(f => f.plane && f.track?.leg).sort((a, b) => a.t - b.t);
  if (!fits.length) return null;
  const pictures = new Map(), box = h('div'), say = says();
  let f = fits[0], u = 0, tone = null, ended = 0;
  fits.forEach(x => ink(x.ink).then(p => { pictures.set(x, p); s.redraw(); }));

  function draw(g, w, h, t, dt) {
    const tall = w < 700, R = tall ? Math.min(w / 2 - 10, h * .3) : Math.min(h / 2 - 16, w * .23), v = {x: tall ? w / 2 : R + 22, y: R + 14, k: R / AROUND};
    u += dt * FAST;
    if (u >= LONG) { u = LONG; ended += dt; if (ended > 1 && s.playing) { pick(fits[(fits.indexOf(f) + 1) % fits.length]); } }
    const now = f.middle - LONG / 2 + u;
    g.fillStyle = '#05152d'; g.fillRect(0, 0, w, h);
    g.save();
    g.beginPath(); g.arc(v.x, v.y, R + 1, 0, 7); g.clip();
    g.fillStyle = '#0a2850'; g.fillRect(v.x - R, v.y - R, 2 * R, 2 * R);
    rings(g, v);
    paths(g, tracks, v, p => p === f.track);
    for (const p of tracks) if (p !== f.track && position(p, now)) dot(g, v.x + position(p, now)[0] * v.k, v.y - position(p, now)[1] * v.k, 3, C.soft);
    flying(g, f.track, now, v, {name: false});
    const from = heardFrom(f.track, now);
    if (from) {
      const X = v.x + from[0] * v.k, Y = v.y - from[1] * v.k;
      line(g, [[X, Y], [v.x, v.y]], {color: C.hear, width: 2});
      dot(g, X, Y, 4.5, C.hear);
    }
    mark(g, v, calm.matches ? .3 : t);
    g.restore();

    // the line in the recording
    const x = tall ? 44 : 2 * R + 92, y = tall ? 2 * R + 48 : 34, W = w - x - 14, H = h - y - 30, X = a => x + a / LONG * W, Y = r => y + H - r / ROWS * H;
    const p = pictures.get(f);
    if (p) g.drawImage(p.image, x, y, W, H); else { g.fillStyle = '#0a2850'; g.fillRect(x, y, W, H); }
    g.fillStyle = '#05152d99'; g.fillRect(X(u), y, x + W - X(u), H);
    const done = f.curve.filter(q => q[0] <= u), r = rowAt(f.curve, u);
    if (r !== null) done.push([u, r]);
    line(g, f.curve, {X, Y, color: C.you, width: 1.2, alpha: .45, dash: [3, 5]});
    line(g, done, {X, Y, color: '#05152d', width: 6, alpha: .5});
    line(g, done, {X, Y, color: C.you, width: 2.5});
    g.fillStyle = C.ink; g.fillRect(X(u) - .75, y, 1.5, H);
    if (r !== null) dot(g, X(u), Y(r), 5, C.you, '#05152d');
    text(g, `${clock(now)} into the recording`, x, y - 11, {size: 13, color: C.soft});
    for (const q of [30, 60, 90, 120, 150]) text(g, q === 90 ? '0 %' : `${q > 90 ? '+' : '\u2212'}${Math.round(Math.abs(Math.exp(STEP * (q - 90)) - 1) * 100)} %`, x - 6, Y(q), {size: 12, color: C.soft, align: 'right', base: 'middle'});
    for (const m of [-60, 0, 60]) text(g, m ? `${m > 0 ? '+' : '\u2212'}1 min` : clock(f.middle), X(LONG / 2 + m), y + H + 19, {size: 12, color: C.soft, align: 'center'});
    if (tone?.on) { if (r === null || !s.playing) tone.set(100, 0); else tone.set((f.spacing > 0 ? f.spacing : 90) * Math.exp(STEP * (r - 90)) * 1.6, clamp(1.3 - Math.hypot(...(from || [0, 0]).slice(0, 2)) / 9000, .15, 1)); }
  }
  const pick = x => {
    f = x; u = 0; ended = 0;
    which.value = String(x.number);
    say.set(`${sure ? 'Heard' : 'If the best guess is right, heard'} at ${clock(f.track.t)}: ${words(f.track)}. ${Math.round(100 * f.plane.close)} % of the line lies within 1 % of its curve.`);
    s.say(`Fly-over ${f.number}: ${words(f.track)}. The plane's path around the microphone and the line it left in the recording, with the curve it must make there.`);
    if (calm.matches) u = LONG;
    s.redraw();
  };
  const which = choice({label: 'Fly-over', options: fits.map(x => [String(x.number), String(x.number)]), value: String(f.number), change: n => { pick(fits.find(x => String(x.number) === n)); if (!calm.matches) s.play(); }});
  host.append(box);
  const s = stage(box, {draw, ratio: 2.15, narrow: .64, auto: true});
  s.scrub((x, y) => {
    const tall = s.w < 700, R = tall ? Math.min(s.w / 2 - 10, s.h * .3) : Math.min(s.h / 2 - 16, s.w * .23), a = tall ? 44 : 2 * R + 92;
    if (tall ? y > 2 * R + 30 : x > a - 10) { u = clamp((x - a) / (s.w - a - 14) * LONG, 0, LONG); ended = 0; }
  });
  host.append(say, row(which, pausing(s, () => { if (u >= LONG) pick(f); }), listen('Hear the note', () => { tone = hold({timbre: 'engine', volume: .16}); s.play(); })));
  pick(f);
  return s;
}
