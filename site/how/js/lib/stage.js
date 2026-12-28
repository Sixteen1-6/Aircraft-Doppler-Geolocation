// The drawing surface every picture uses: a sharp canvas that draws only while it is on screen, with parts you can
// hold and move by mouse, finger or arrow keys. One set of colours, the same in light and dark mode.
import {clamp} from './physics.js';

export const calm = matchMedia('(prefers-reduced-motion: reduce)');

// Blue is what the microphone hears. White is what the flight data says. Pink is where you are, the thing we look for.
export const C = {
  bg: '#0a2850', deep: '#071e3f', lift: '#12386b', line: '#ffffff30', faint: '#ffffff18', ink: '#ffffff', soft: '#b7cbe8',
  hear: '#7db8ff', hearDim: '#3f73b5', know: '#ffffff', you: '#ff6aa9', youDim: '#a34a78', sea: '#0c2c57', land: '#1c3f6e', coast: '#6f9ed6',
};
export const FONT = 'B612, Verdana, sans-serif', HEAD = 'Jost, "Century Gothic", Futura, sans-serif';

/** Calls f(true) when el comes within margin pixels of the window and f(false) when it has gone. The last entry counts:
 *  something passed quickly reports both at once. In a frame the margin works only with the document named as the root. */
export function watch(el, margin, f) {
  const look = all => f(all[all.length - 1].isIntersecting), to = {rootMargin: `${margin}px 0px`};
  let eye;
  try { eye = new IntersectionObserver(look, {...to, root: document}); } catch { eye = new IntersectionObserver(look, to); }
  eye.observe(el);
  return eye;
}

/**
 * A canvas inside host.
 *   draw(g, w, h, t, dt)   draws one picture; units are CSS pixels, t is seconds of play so far, dt since the last one
 *   ratio, narrow          width / height, on wide and on narrow (under 560 px) stages
 *   label                  what the picture shows, for people who can't see it (keep it current with say())
 *   auto                   starts playing by itself, unless the reader asked for less motion
 * Returns {w, h, g, canvas, host, redraw, play, pause, playing, t, handle, tap, hover, scrub, say}.
 */
export function stage(host, {draw, ratio = 16 / 9, narrow = 1, label = '', auto = false} = {}) {
  host.classList.add('stage');
  const canvas = document.createElement('canvas'), g = canvas.getContext('2d');
  canvas.setAttribute('role', 'img');
  canvas.setAttribute('aria-label', label);
  host.prepend(canvas);
  const s = {w: 0, h: 0, t: 0, g, canvas, host, playing: false};
  const grips = [];
  let seen = false, kept = true, blank = true, paper = '', queued = 0, last = 0;

  const frame = now => {
    queued = 0;
    if (!s.w || s.h < 2 || !kept) return;                            // a panel is flat until its styles are there
    const dt = s.playing && last ? clamp((now - last) / 1000, 0, .05) : 0;
    last = now;
    s.t += dt;
    const k = Math.min(2, devicePixelRatio || 1);
    g.setTransform(k, 0, 0, k, 0, 0);
    if (!blank) g.clearRect(0, 0, s.w, s.h);                         // on paper, clearing would leave white
    blank = false;
    if (paper) { g.fillStyle = paper; g.fillRect(0, 0, s.w, s.h); }  // and it does so by itself where the picture was moving
    draw(g, s.w, s.h, s.t, dt);
    for (const p of grips) {
      p.place();
      if (s.playing && p.el === document.activeElement) continue;                                              // no chatter while it plays
      if (now - p.told > 500) { p.told = now; p.read(); } else p.later ||= setTimeout(() => { p.later = 0; p.read(); }, 500);
    }
    if (s.playing && seen && !queued) queued = requestAnimationFrame(frame);
  };
  s.redraw = () => { if (!queued) queued = requestAnimationFrame(frame); };
  s.play = () => { if (s.playing) return; s.playing = true; last = 0; s.redraw(); s.changed?.(); };
  s.pause = () => { s.playing = false; s.changed?.(); };
  s.say = text => { if (canvas.getAttribute('aria-label') !== text) canvas.setAttribute('aria-label', text); };

  const size = () => {
    const w = host.clientWidth;
    host.style.aspectRatio = String(w < 560 ? narrow : ratio);
    const h = host.clientHeight, k = Math.min(2, devicePixelRatio || 1);
    if (!w || (w === s.w && h === s.h && canvas.width === Math.round(w * k))) return;
    s.w = w; s.h = h;
    host.parentElement.style.setProperty('--h', `${h}px`);          // for .hold in style.css
    if (!kept) return;
    canvas.width = Math.round(w * k); canvas.height = Math.round(h * k);
    blank = true;
    cancelAnimationFrame(queued); queued = 0;
    s.redraw();
  };
  new ResizeObserver(size).observe(host);
  watch(host, 80, on => { seen = on; last = 0; if (on) s.redraw(); });
  // A canvas far away gives its memory back: all of them together would be too much for a tablet. For paper all come back.
  watch(host, 1200, on => { kept = on; if (on) size(); else canvas.width = canvas.height = 0; });
  addEventListener('beforeprint', () => { paper = getComputedStyle(host).backgroundColor; kept = true; s.w = 0; size(); cancelAnimationFrame(queued); frame(performance.now()); });
  addEventListener('afterprint', () => { paper = ''; s.redraw(); });
  document.fonts?.ready.then(s.redraw);
  document.fonts?.addEventListener('loadingdone', s.redraw);         // a face first used on a canvas arrives later
  size();
  if (auto && !calm.matches) s.play();

  const point = e => { const r = canvas.getBoundingClientRect(); return [(e.clientX - r.left) * s.w / r.width, (e.clientY - r.top) * s.h / r.height]; };

  /** A part of the drawing people can move. at() gives its place in pixels, move(x, y) is called with the new one.
   *  nudge(dx, dy, big) handles the arrow keys (default: 8 px, with Shift 40). label names it, value() reads it out. */
  s.handle = ({at, move, nudge, label: name, value, hint = false, size: d = 48, cursor = 'grab'}) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = `grip${hint ? ' hint' : ''}`;
    b.style.width = b.style.height = `${d}px`;
    b.style.cursor = cursor;
    b.setAttribute('role', 'slider');
    b.setAttribute('aria-label', name);
    host.append(b);
    b.setAttribute('aria-valuenow', '0');
    let said = '';
    const read = () => { const v = value?.() ?? ''; if (v !== said) { said = v; b.setAttribute('aria-valuetext', v); } };
    const p = {el: b, held: false, told: 0, later: 0, read, place() { const [x, y] = at(); b.style.transform = `translate(${x - d / 2}px, ${y - d / 2}px)`; }};
    let off = [0, 0];
    b.addEventListener('pointerdown', e => {
      if (e.button) return;
      const [x, y] = point(e), [a, c] = at();
      off = [a - x, c - y];
      p.held = true;
      b.setPointerCapture(e.pointerId);
      b.classList.remove('hint');
      b.classList.add('held');
    });
    b.addEventListener('pointermove', e => {
      if (!p.held) return;
      const [x, y] = point(e);
      move(clamp(x + off[0], 0, s.w), clamp(y + off[1], 0, s.h));
      s.redraw();
    });
    for (const end of ['pointerup', 'pointercancel']) b.addEventListener(end, () => { p.held = false; b.classList.remove('held'); read(); });
    b.addEventListener('keydown', e => {
      const to = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1]}[e.key];
      if (!to || e.altKey || e.ctrlKey || e.metaKey) return;
      e.preventDefault();
      b.classList.remove('hint');
      if (nudge) nudge(to[0], to[1], e.shiftKey);
      else { const [x, y] = at(), k = e.shiftKey ? 40 : 8; move(clamp(x + to[0] * k, 0, s.w), clamp(y + to[1] * k, 0, s.h)); }
      read();
      s.redraw();
    });
    b.addEventListener('focus', read);
    grips.push(p);
    read();
    p.place();
    return p;
  };
  /** A click or a tap on the picture itself: f(x, y). */
  s.tap = f => { canvas.style.cursor = 'pointer'; canvas.addEventListener('click', e => { f(...point(e)); s.redraw(); }); };
  /** Pointing at the picture without pressing: f(x, y), and f(null) when the pointer leaves. A tap counts too. */
  s.hover = f => {
    canvas.addEventListener('pointermove', e => { f(...point(e)); s.redraw(); });
    canvas.addEventListener('pointerdown', e => { f(...point(e)); s.redraw(); });
    canvas.addEventListener('pointerleave', e => { if (e.pointerType !== 'touch') { f(null); s.redraw(); } });       // what a finger tapped stays
  };
  /** Sliding along the picture with the button or a finger down: f(x, y, 'start' | 'move' | 'end'). A swipe up or down
   *  still scrolls the page. */
  s.scrub = f => {
    let on = false;
    canvas.style.touchAction = 'pan-y pinch-zoom';
    canvas.style.cursor = 'ew-resize';
    canvas.addEventListener('pointerdown', e => { if (e.button) return; on = true; canvas.setPointerCapture(e.pointerId); f(...point(e), 'start'); s.redraw(); });
    canvas.addEventListener('pointermove', e => { if (on) { f(...point(e), 'move'); s.redraw(); } });
    for (const end of ['pointerup', 'pointercancel']) canvas.addEventListener(end, e => { if (on) { on = false; f(...point(e), 'end'); s.redraw(); } });
  };
  return s;
}

// ---- drawing

export function text(g, str, x, y, {size = 13, color = C.ink, align = 'left', base = 'alphabetic', bold = false, halo = null, head = false} = {}) {
  g.font = `${head ? 600 : bold ? 700 : 400} ${size}px ${head ? HEAD : FONT}`;
  g.textAlign = align; g.textBaseline = base;
  if (halo) { g.lineWidth = 4; g.lineJoin = 'round'; g.strokeStyle = halo; g.strokeText(str, x, y); }
  g.fillStyle = color;
  g.fillText(str, x, y);
  return g.measureText(str).width;
}

/** A line through points [[x, y], …] given in pixels (or through X and Y first). NaN breaks it. */
export function line(g, pts, {color = C.ink, width = 2, dash = null, X = a => a, Y = b => b, alpha = 1} = {}) {
  g.save();
  g.globalAlpha *= alpha;
  g.strokeStyle = color; g.lineWidth = width; g.lineJoin = g.lineCap = 'round';
  if (dash) g.setLineDash(dash);
  g.beginPath();
  let up = true;
  for (const [a, b] of pts) {
    const x = X(a), y = Y(b);
    if (!Number.isFinite(x + y)) { up = true; continue; }
    if (up) g.moveTo(x, y); else g.lineTo(x, y);
    up = false;
  }
  g.stroke();
  g.restore();
}

export function dot(g, x, y, r, color, ring = null) {
  g.beginPath(); g.arc(x, y, r, 0, 7);
  if (color) { g.fillStyle = color; g.fill(); }
  if (ring) { g.strokeStyle = ring; g.lineWidth = 2; g.stroke(); }
}

export function arrow(g, x0, y0, x1, y1, {color = C.ink, width = 2, head = 8, dash = null} = {}) {
  const a = Math.atan2(y1 - y0, x1 - x0), n = Math.hypot(x1 - x0, y1 - y0);
  if (n < 1) return;
  g.save();
  g.strokeStyle = g.fillStyle = color; g.lineWidth = width; g.lineCap = 'round';
  if (dash) g.setLineDash(dash);
  g.beginPath(); g.moveTo(x0, y0); g.lineTo(x1 - Math.cos(a) * head * .8, y1 - Math.sin(a) * head * .8); g.stroke();
  g.setLineDash([]);
  g.translate(x1, y1); g.rotate(a);
  g.beginPath(); g.moveTo(0, 0); g.lineTo(-head * 1.2, -head * .55); g.lineTo(-head * 1.2, head * .55); g.closePath(); g.fill();
  g.restore();
}

const PLANE = [[0, -13], [2.4, -8], [2.4, -4], [14, 0], [14, 3], [2.2, 2], [1.6, 8], [6, 11], [6, 13], [0, 12], [-6, 13], [-6, 11], [-1.6, 8], [-2.2, 2], [-14, 3], [-14, 0], [-2.4, -4], [-2.4, -8]];
/** A plane seen from above, nose towards heading (radians, 0 is up, clockwise). size: wing span in pixels. */
export function plane(g, x, y, heading = 0, {size = 30, color = C.know, edge = C.bg, alpha = 1} = {}) {
  g.save();
  g.globalAlpha *= alpha;
  g.translate(x, y); g.rotate(heading); g.scale(size / 28, size / 28);
  g.beginPath();
  for (const [a, b] of PLANE) g.lineTo(a, b);
  g.closePath();
  g.fillStyle = color; g.fill();
  if (edge) { g.strokeStyle = edge; g.lineWidth = 1; g.stroke(); }
  g.restore();
}

/** A map pin with its tip at x, y: the microphone. */
export function pin(g, x, y, {size = 1, color = C.you, edge = C.bg, hollow = false, alpha = 1} = {}) {
  g.save();
  g.globalAlpha *= alpha;
  g.translate(x, y); g.scale(size, size);
  g.beginPath(); g.moveTo(0, 0); g.bezierCurveTo(-5, -11, -12, -16, -12, -24); g.arc(0, -24, 12, Math.PI, 0); g.bezierCurveTo(12, -16, 5, -11, 0, 0); g.closePath();
  if (hollow) { g.fillStyle = edge; g.fill(); g.strokeStyle = color; g.lineWidth = 2.5; g.stroke(); dot(g, 0, -24, 4, color); }
  else { g.fillStyle = color; g.fill(); g.strokeStyle = edge; g.lineWidth = 2; g.stroke(); dot(g, 0, -24, 4.5, edge); }
  g.restore();
}

/** Round numbers between a and b, about n of them. */
export function ticks(a, b, n = 5) {
  const span = Math.abs(b - a), raw = span / Math.max(1, n), p = 10 ** Math.floor(Math.log10(raw)), m = raw / p;
  const step = (m < 1.5 ? 1 : m < 3.5 ? 2 : m < 7.5 ? 5 : 10) * p, out = [];
  for (let x = Math.ceil(Math.min(a, b) / step - 1e-9) * step; x <= Math.max(a, b) + 1e-9 * step; x += step) out.push(+x.toFixed(10));
  return out;
}

/** A plot's frame: box in pixels {x, y, w, h}, ranges tr = [left, right] and fr = [bottom, top]. Draws the grid and its
 *  numbers and returns {X, Y, T, F}: value to pixel, and back. xs, ys: the tick values; fx, fy: how to write them. */
export function axes(g, {x, y, w, h, tr, fr, xs, ys, fx = v => v, fy = v => v, xName = '', yName = '', grid = true, size = 12}) {
  const X = t => x + (t - tr[0]) / (tr[1] - tr[0]) * w, Y = f => y + h - (f - fr[0]) / (fr[1] - fr[0]) * h;
  g.save();
  g.lineWidth = 1;
  for (const f of ys || ticks(fr[0], fr[1], h / 55)) {
    if (grid) { g.strokeStyle = C.faint; g.beginPath(); g.moveTo(x, Y(f)); g.lineTo(x + w, Y(f)); g.stroke(); }
    text(g, fy(f), x - 7, Y(f), {size, color: C.soft, align: 'right', base: 'middle'});
  }
  for (const t of xs || ticks(tr[0], tr[1], w / 90)) {
    if (grid) { g.strokeStyle = C.faint; g.beginPath(); g.moveTo(X(t), y); g.lineTo(X(t), y + h); g.stroke(); }
    text(g, fx(t), X(t), y + h + 7, {size, color: C.soft, align: 'center', base: 'top'});
  }
  g.strokeStyle = C.line;
  g.beginPath(); g.moveTo(x, y); g.lineTo(x, y + h); g.lineTo(x + w, y + h); g.stroke();
  if (yName) text(g, yName, x, y - 9, {size, color: C.soft});
  if (xName) text(g, xName, x + w, y + h + 24, {size, color: C.soft, align: 'right', base: 'top'});
  g.restore();
  return {X, Y, T: a => tr[0] + (a - x) / w * (tr[1] - tr[0]), F: b => fr[0] + (y + h - b) / h * (fr[1] - fr[0])};
}

/** A small box with words, kept inside the stage: for numbers next to a pointer. */
export function tip(g, str, x, y, {w = Infinity, size = 13} = {}) {
  const lines = String(str).split('\n');
  g.font = `400 ${size}px ${FONT}`;
  const bw = Math.max(...lines.map(l => g.measureText(l).width)) + 18, bh = lines.length * (size + 5) + 11;
  let a = x + 12, b = y - bh - 10;
  if (a + bw > w - 4) a = x - bw - 12;
  a = Math.max(4, a);
  if (b < 4) b = y + 14;
  g.save();
  g.fillStyle = '#ffffff';
  g.beginPath(); g.roundRect(a, b, bw, bh, 5); g.fill();
  lines.forEach((l, i) => text(g, l, a + 9, b + 8 + i * (size + 5), {size, color: '#10264a', base: 'top'}));
  g.restore();
}

// ---- grey pictures to colour. Quiet is the stage's own navy, loud is white.
const RAMP = [[0, 10, 40, 80], [.28, 22, 74, 138], [.6, 92, 158, 236], [.85, 190, 220, 255], [1, 255, 255, 255]];
export const lut = (ramp = RAMP) => {
  const out = new Uint8ClampedArray(1024);
  for (let i = 0; i < 256; i++) {
    const u = i / 255;
    let k = 1;
    while (k < ramp.length - 1 && ramp[k][0] < u) k++;
    const a = ramp[k - 1], b = ramp[k], v = (u - a[0]) / (b[0] - a[0]);
    for (let c = 0; c < 3; c++) out[i * 4 + c] = a[c + 1] + (b[c + 1] - a[c + 1]) * v;
    out[i * 4 + 3] = 255;
  }
  return out;
};
const BLUES = lut();

/** Turns grey levels (0 to 255, row by row from the top) into a canvas in the stage's colours. */
export function colour(levels, w, h, table = BLUES) {
  const cv = document.createElement('canvas');
  cv.width = w; cv.height = h;
  const g = cv.getContext('2d'), im = g.createImageData(w, h);
  for (let i = 0; i < w * h; i++) {
    const v = levels[i] * 4;
    im.data[i * 4] = table[v]; im.data[i * 4 + 1] = table[v + 1]; im.data[i * 4 + 2] = table[v + 2]; im.data[i * 4 + 3] = table[v + 3];
  }
  g.putImageData(im, 0, 0);
  return cv;
}
