// A recording as a strip: time to the right, pitch upwards. It can be pointed at, listened to, and locked before your eyes.
import {stage, calm, C, text, dot, tip, ticks, colour} from '../how/js/lib/stage.js';
import {clamp, clock, ease, random} from '../how/js/lib/physics.js';
import {play, stop} from '../how/js/lib/sound.js';

export const FASTER = 8;                                      // times: a plane's hum becomes a whistle that small speakers can play
const RATE = 2000, SWEEP = 1.6, SEAL = 1.5;                   // Hz; seconds that drawing and locking take

/** host: the box. Returns {show(picture), seal(bytes), listen(done), ...}. A picture: {levels, w, h, low, high, seconds,
 *  even: true if its pitches are evenly spaced, samples: to listen to, marks: [[second, words], …]}. */
export function strip(host, {label}) {
  let p = null, image = null, noise = null, shown = 0, sealed = null, head = null, heard = null, over = null, late = 0;
  const s = stage(host, {draw, ratio: 3.1, narrow: 1.25, label});
  s.scrub((x, y, kind) => { if (p && !noise) { head = clamp(T(x), 0, p.seconds - 1); if (kind === 'end' && heard) start(); } });
  s.hover((x, y) => { over = x === null || noise ? null : [x, y]; });

  const L = 46, R = 12, TOP = 30, FOOT = 30;                  // room for the numbers
  const X = t => L + t / p.seconds * (s.w - L - R), T = x => (x - L) / (s.w - L - R) * p.seconds;
  const Y = f => { const u = p.even ? (f - p.low) / (p.high - p.low) : Math.log(f / p.low) / Math.log(p.high / p.low); return s.h - FOOT - u * (s.h - FOOT - TOP); };
  const F = y => { const u = (s.h - FOOT - y) / (s.h - FOOT - TOP); return p.even ? p.low + u * (p.high - p.low) : p.low * (p.high / p.low) ** u; };

  function draw(g, w, h, t) {
    g.fillStyle = '#071e3f'; g.fillRect(0, 0, w, h);
    if (!p) {                                                 // the recording is being read
      if (!s.playing) return;
      for (let x = 0; x < w; x += 3) { const u = (x / w - t * .35) % 1; g.globalAlpha = .5 * Math.max(0, 1 - Math.abs((u + 1) % 1 - .5) * 5); g.fillStyle = C.hear; const a = (h - FOOT - TOP) * .5 * (.25 + .75 * Math.abs(Math.sin(x * 1.7) * Math.cos(x * .137))); g.fillRect(x, h / 2 - a / 2, 1.5, a); }
      g.globalAlpha = 1;
      return;
    }
    const iw = w - L - R, ih = h - FOOT - TOP, u = calm.matches ? 1 : clamp((t - shown) / SWEEP, 0, 1), edge = L + iw * ease(u);
    g.save();
    g.beginPath(); g.rect(L, TOP, edge - L, ih); g.clip();
    g.imageSmoothingEnabled = true;
    g.drawImage(image, L, TOP, iw, ih);
    if (noise) {                                              // column by column the real locked bytes take its place
      const v = calm.matches ? 1 : clamp((t - sealed) / SEAL, 0, 1);
      g.imageSmoothingEnabled = false;
      noise.order.forEach((at, j) => {
        if (at > v * 1.02) return;
        const n = noise.order.length, sw = noise.image.width / n;
        g.drawImage(noise.image, j * sw, 0, sw, noise.image.height, L + iw * j / n, TOP, iw / n + 1, ih);
      });
    }
    g.restore();
    if (noise && (calm.matches || t - sealed > SEAL)) s.pause();
    if (u < 1) { g.fillStyle = C.ink; g.fillRect(edge - 1, TOP, 2, ih); }
    if (noise && (calm.matches || t - sealed > SEAL)) return;                  // nothing is left to read off
    for (const f of p.even ? [80, 120, 160, 200] : [50, 100, 200, 400, 800]) text(g, f, L - 7, Y(f), {size: 12, color: C.soft, align: 'right', base: 'middle'});
    text(g, 'Hz', L - 7, 14, {size: 12, color: C.soft, align: 'right', base: 'middle'});
    for (const m of ticks(0, p.seconds / 60, clamp(w / 90, 3, 10))) if (m * 60 <= p.seconds) text(g, m ? m : '0 min', X(m * 60), h - 10, {size: 12, color: C.soft, align: m ? 'center' : 'left'});
    if (noise) return;
    if (u === 1) for (const [at, words] of p.marks || []) {
      const x = X(at), end = x > w - 130;
      g.strokeStyle = '#ffffff8c'; g.lineWidth = 1; g.beginPath(); g.moveTo(x, TOP); g.lineTo(x, 9); g.stroke();
      text(g, words, x + (end ? -6 : 6), 17, {size: 13, align: end ? 'right' : 'left'});
    }
    if (heard) {
      head = heard.from + (performance.now() - heard.since) / 1000 * FASTER;
      if (!s.playing) s.play();
    }
    if (head !== null && head < p.seconds) {
      const x = X(head);
      g.fillStyle = C.you; g.fillRect(x - 1, TOP - 6, 2, ih + 6);
      dot(g, x, TOP - 6, 5, C.you);
      text(g, clock(head), x + (x > w - 60 ? -9 : 9), TOP - 8, {size: 13, bold: true, color: C.you, align: x > w - 60 ? 'right' : 'left', halo: '#071e3f'});
    }
    if (over && over[0] > L && over[0] < w - R && over[1] > TOP && over[1] < h - FOOT && !heard) tip(g, `${clock(T(over[0]))}, ${Math.round(F(over[1]))} Hz`, ...over, {w});
    if (u === 1 && !heard && s.playing) s.pause();
  }

  function start() {
    if (heard) { heard.quiet = true; stop(); }
    const from = head !== null && head < p.seconds - 5 ? head : 0, me = {from, since: performance.now() + 60};
    let loud = 0;
    for (let i = 0; i < p.samples.length; i += 97) loud += p.samples[i] ** 2;
    const gain = .12 / (Math.sqrt(loud / (p.samples.length / 97)) || 1);
    play(Float32Array.from(p.samples.subarray(Math.round(from * RATE)), v => clamp(v * gain, -1, 1)), RATE * FASTER, {
      volume: .8, done() { if (heard === me) { heard = null; if (!me.quiet) late?.(); s.redraw(); } },
    });
    heard = me;
    s.play();
  }
  return {
    stage: s,
    get picture() { return p; },
    /** Nothing to show yet, but something is coming. */
    wait() { stop(); p = null; if (calm.matches) s.redraw(); else s.play(); },
    /** drawn: it is there at once, without the sweep from left to right. */
    show(picture, {drawn = false} = {}) {
      if (heard) stop();
      [p, noise, head, shown] = [picture, null, null, drawn ? -SWEEP : s.t];
      image = colour(p.levels, p.w, p.h);
      if (calm.matches) s.redraw(); else s.play();
    },
    /** Starts listening at the pink line, or at the beginning. done() is called when it is over. */
    listen(done) { late = done; heard = null; start(); },
    seal(bytes) {
      const w = 260, h = 60, at = Math.min(bytes.length - 1, 600), roll = random(5);
      noise = {image: colour(Uint8Array.from({length: w * h}, (_, i) => bytes[(at + i) % bytes.length] * .8), w, h), order: Array.from({length: 65}, () => roll())};
      sealed = s.t;
      if (calm.matches) s.redraw(); else s.play();
    },
  };
}
