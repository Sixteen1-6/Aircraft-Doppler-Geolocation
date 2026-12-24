// The opening: a real flight over Long Island Sound, its sound spreading over the water, and the note one microphone
// hears of it. A small program on the graphics chip works out, for every pixel, when the sound arriving there now was sent.
import {stage, watch, calm, C, FONT, HEAD, text, line, dot, plane, pin} from '../lib/stage.js';
import {h, button} from '../lib/ui.js';
import {hear, at, where, nearest, clamp, SOUND} from '../lib/physics.js';
import {hold, listen, stop} from '../lib/sound.js';
import {json} from '../lib/data.js';

const SPEED = 12, BEFORE = 135, AFTER = 140, GAP = 28;       // times faster than life; seconds shown; pixels between two rings
const LOW = 84, HIGH = 192;                                  // the notes that fit in the strip, Hz

const VERTEX = `#version 300 es
void main() { vec2 p = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 4. - 1.; gl_Position = vec4(p, 0., 1.); }`;
const FRAGMENT = `#version 300 es
precision highp float;
uniform highp sampler2D way;                                 // the flight: east, north, height (km), one point every STEP s
uniform sampler2D chart;                                     // sea, land and names, drawn once
uniform vec2 size, corner;                                   // canvas in pixels; its top left corner in km
uniform float scale, now, every, points, fade, shade;        // km a pixel; s since the first point; s between two rings
out vec4 color;
const float C = .343, STEP = 4.;                             // speed of sound, km/s
void main() {
  vec2 px = vec2(gl_FragCoord.x, size.y - gl_FragCoord.y);
  vec3 here = vec3(corner + vec2(px.x, -px.y) * scale, 0.), way0, way1, r;
  float s = now - 5., R, rate;
  for (int k = 0; k < 5; k++) {                              // Newton's method on: sent + distance / C = now
    float i = clamp(s / STEP, 0., points - 1.001);
    way0 = texelFetch(way, ivec2(int(i), 0), 0).xyz;
    way1 = texelFetch(way, ivec2(int(i) + 1, 0), 0).xyz;
    r = mix(way0, way1, s / STEP - floor(i)) - here;
    R = length(r);
    rate = dot(r, way1 - way0) / STEP / R;                   // how fast the distance grows, km/s
    s -= (s + R / C - now) / (1. + rate / C);
  }
  float part = fract(s / every);                             // 0 where a ring is, growing towards the plane
  float gap = every * C * (1. + rate / C) * R / max(length(r.xy), .001) / scale;      // pixels to the next ring here
  float front = smoothstep(1.6, .2, min(part, 1. - part) * gap), tail = exp(-part * 4.5);
  float loud = 1. / (1. + R / 5.5) * fade * smoothstep(0., 6., s);
  vec3 c = texture(chart, px / size).rgb;
  c += (vec3(.20, .44, .80) * tail + vec3(.55, .74, .95) * front) * loud + vec3(.25, .42, .62) * exp(-R / 1.1) * fade;
  c *= mix(1. - shade * .72, 1., smoothstep(.2, .6, px.x / size.x));      // darker behind the words
  color = vec4(c, 1.);
}`;

export default async function mount(root) {
  const {planes, land, origin} = await json('planes.json');
  const home = root.closest('section'), king = planes[1], track = king.track, t0 = track[0][0], from = king.closest - BEFORE, to = king.closest + AFTER;
  const mic = {x: 0, y: 0, heard: null, rings: []};
  let v = null, every = 3, start = calm.matches ? BEFORE + 9 : BEFORE - 62, held = null;

  const box = h('div');
  root.append(box);
  const s = stage(box, {draw, auto: true, ratio: 2, narrow: .8, label: 'Night map of Long Island Sound. A plane flies past a microphone, its sound spreads in rings, and the note at the microphone falls.'});
  const chart = document.createElement('canvas');
  let sea = null;                                             // the graphics chip's part, or null: then rings are drawn one by one

  const time = () => from + ((start + s.t * SPEED) % (to - from) + (to - from)) % (to - from);

  // ---- what the microphone hears: the curve, and the moments the rings pass it
  function listenAt(x, y) {
    mic.x = x; mic.y = y;
    mic.heard = hear(track, [x, y, 5]);
    mic.rings = [];
    for (let j = 0, t; (t = t0 + j * every) < track.at(-1)[0]; j++) {
      const [a, b, z] = where(track, t);
      mic.rings.push(t + Math.hypot(a - x, b - y, z - 5) / SOUND);
    }
  }
  const note = t => king.f0 * at(mic.heard, t);

  // ---- the map: the same place in every size, with the flight in the open part of the picture
  function layout(w, h) {
    const wide = w > 960, km = wide ? 52 : clamp(w / 24, 21, 32), k = w / km / 1000, strip = wide && h > 610 ? 172 : 138;
    const east = wide ? -6000 : -1200, north = (h - strip) * (wide ? .57 : .55) / k;
    v = {w, h, k, strip, wide, gut: Math.max(w * .05, 16, wide ? w / 2 - 620 : 0),
      X: x => w / 2 + (x - east) * k, Y: y => (north - y) * k, E: a => east + (a - w / 2) / k, N: b => north - b / k};
    every = GAP / (k * SOUND);
    measure();
    paint();
    listenAt(mic.x, mic.y);
    home.querySelector('.waves').textContent = `about ${Math.round(every * king.f0 / 10) * 10}`;
    home.style.setProperty('--strip', `${strip}px`);
  }
  // How far the words reach that stand on the picture on wide screens: the pin stays out from under them.
  function measure() {
    const {left, top} = box.getBoundingClientRect(), r = document.createRange();
    v.words = [0, 0];
    for (const e of v.wide ? home.querySelectorAll('.say > :not(.fine)') : []) {
      r.selectNodeContents(e);
      const {right, bottom} = r.getBoundingClientRect();
      v.words = [Math.max(v.words[0], right - left), Math.max(v.words[1], bottom - top)];
    }
  }
  function paint() {
    const {w, h, k, X, Y, wide} = v, res = Math.min(2, devicePixelRatio || 1), g = chart.getContext('2d');
    chart.width = Math.round(w * res); chart.height = Math.round(h * res);
    g.scale(res, res);
    const deep = g.createRadialGradient(w * .62, h * .4, 0, w * .62, h * .4, Math.max(w, h) * .75);
    deep.addColorStop(0, '#0a2a55'); deep.addColorStop(1, '#05152d');
    g.fillStyle = deep; g.fillRect(0, 0, w, h);
    const shore = new Path2D();
    for (const ring of land) { ring.forEach(([x, y], i) => i ? shore.lineTo(X(x), Y(y)) : shore.moveTo(X(x), Y(y))); shore.closePath(); }
    g.lineJoin = 'round';
    for (const [width, alpha] of [[46, .05], [30, .06], [17, .08], [8, .11]]) { g.strokeStyle = `rgba(125, 184, 255, ${alpha})`; g.lineWidth = width; g.stroke(shore); }
    const ground = g.createLinearGradient(0, 0, 0, h);
    ground.addColorStop(0, '#2d568d'); ground.addColorStop(1, '#1c4072');
    g.fillStyle = ground; g.fill(shore);
    g.strokeStyle = 'rgba(143, 189, 245, .75)'; g.lineWidth = 1; g.stroke(shore);
    g.strokeStyle = 'rgba(255, 255, 255, .07)';                // every tenth of a degree of latitude and longitude
    g.beginPath();
    for (let d = -5; d <= 5; d++) {
      const y = Y((Math.round(origin[0] * 10 + d) / 10 - origin[0]) * 110950), x = X((Math.round(origin[1] * 10 + d) / 10 - origin[1]) * 111320 * Math.cos(origin[0] * Math.PI / 180));
      g.moveTo(0, y); g.lineTo(w, y); g.moveTo(x, 0); g.lineTo(x, h);
    }
    g.stroke();
    if (sea) sea.chart(chart);
  }

  // ---- one picture
  let last = 0, slow = 0, seen = 0;
  function draw(g, w, h, t, dt) {
    if (!v || v.w !== w || v.h !== h) layout(w, h);
    const T = time(), edge = Math.min(1, (T - from) / 9, (to - T) / 9), {X, Y} = v;
    if (sea) {
      const clock = performance.now();
      sea.draw(T - t0, edge);
      if (dt && last) { slow += clock - last; if (++seen === 40) { if (slow / seen > 24) sea.coarser(); slow = seen = 0; } }
      last = dt ? clock : 0;
    } else rings(g, T, edge);

    g.save();
    g.translate(X(v.wide ? -8600 : -7300), Y(v.wide ? 8300 : 7900)); g.rotate(-.42);
    g.font = `italic ${v.wide ? 17 : 14}px ${FONT}`; g.textAlign = 'center'; g.fillStyle = '#d6e6fcb8';
    g.fillText('Long Island Sound', 0, 0);
    g.restore();
    g.save();                                                 // the flight: flown, and still to come
    g.globalAlpha = .75 * edge;
    line(g, track.filter(p => p[0] <= T).map(p => [X(p[1]), Y(p[2])]), {width: 1.2, alpha: .55});
    line(g, track.filter(p => p[0] >= T - 4).map(p => [X(p[1]), Y(p[2])]), {width: 1.2, dash: [2, 7], alpha: .8});
    g.restore();

    const f = note(T), mx = X(mic.x), my = Y(mic.y);
    for (const r of mic.rings) {                              // every ring that arrives makes the microphone answer
      const age = (T - r) / SPEED;
      if (age >= 0 && age < .5) { g.globalAlpha = (1 - age / .5) * edge * .8; dot(g, mx, my, 5 + age * 62, null, C.you); }
    }
    g.globalAlpha = 1;
    pin(g, mx, my, {size: v.wide ? 1.35 : 1.15});
    const right = mx < w - 130;
    number(g, f, mx + (right ? 24 : -24), my - (v.wide ? 34 : 28), right);

    const [a, b] = where(track, T), [a1, b1] = where(track, T + 2);
    plane(g, X(a), Y(b), Math.atan2(a1 - a, b1 - b), {size: v.wide ? 46 : 36, alpha: Math.max(0, edge)});
    strip(g, w, h, T, f);
    if (held?.on) held.set(2 * f, Math.max(0, edge) * clamp(4500 / Math.hypot(a - mic.x, b - mic.y, 1000), .12, 1));
  }

  function number(g, f, x, y, right) {
    const words = `${f.toFixed(0)} Hz`, size = v.wide ? 22 : 18;
    g.font = `600 ${size}px ${HEAD}`;
    const w = g.measureText('188 Hz').width + 18;
    g.fillStyle = '#05152dd9';
    g.beginPath(); g.roundRect(right ? x : x - w, y - size * .72, w, size * 1.44, size * .72); g.fill();
    text(g, words, right ? x + 9 : x - 9, y + size * .06, {size, head: true, color: C.hear, align: right ? 'left' : 'right', base: 'middle'});
  }

  // Without the graphics chip: every ring is a circle around the place where the plane was when it sent it.
  function rings(g, T, edge) {
    g.drawImage(chart, 0, 0, v.w, v.h);
    g.save();
    g.strokeStyle = '#9cc8ff';
    for (let j = Math.floor((T - t0) / every); j >= 0; j--) {
      const sent = t0 + j * every, far = (T - sent) * SOUND, [a, b, z] = where(track, sent);
      if (far <= z) continue;
      if (far > 60000) break;
      const loud = Math.max(0, edge) / (1 + far / 9000);
      g.beginPath(); g.arc(v.X(a), v.Y(b), Math.sqrt(far * far - z * z) * v.k, 0, 7);
      g.globalAlpha = loud * .22; g.lineWidth = 7; g.stroke();
      g.globalAlpha = loud; g.lineWidth = 1.7; g.stroke();
    }
    g.globalAlpha = 1;
    if (v.wide) {                                             // darker behind the words
      const shade = g.createLinearGradient(v.w * .2, 0, v.w * .6, 0);
      shade.addColorStop(0, '#05152db8'); shade.addColorStop(1, '#05152d00');
      g.fillStyle = shade; g.fillRect(0, 0, v.w, v.h);
    }
    g.restore();
  }

  // The strip along the bottom: the note over time, and one tick for every ring as it arrives.
  function strip(g, w, h, T, f) {
    const top = h - v.strip, pad = v.wide ? 54 : 49, foot = 30, x = t => (t - from) / (to - from) * w;
    const y = n => top + pad + (HIGH - n) / (HIGH - LOW) * (v.strip - pad - foot);
    const shade = g.createLinearGradient(0, top - 26, 0, top + 34);
    shade.addColorStop(0, '#05152d00'); shade.addColorStop(1, '#05152de0');
    g.fillStyle = shade; g.fillRect(0, top - 26, w, v.strip + 26);
    const curve = [];
    for (let i = 0; i <= 160; i++) { const t = from + (to - from) * i / 160; curve.push([x(t), y(note(t))]); }
    line(g, curve, {color: C.hear, width: 2, alpha: .38});
    const n = curve.findIndex(p => p[0] > x(T));
    line(g, [...curve.slice(0, n < 0 ? curve.length : n), [x(T), y(f)]], {color: C.hear, width: 3.5});
    g.lineWidth = 1.5; g.strokeStyle = C.hear;
    for (const pass of [false, true]) {
      g.globalAlpha = pass ? .95 : .35;
      g.beginPath();
      for (const r of mic.rings) if (r > from && r < to && r <= T === pass) { g.moveTo(x(r), h - 19); g.lineTo(x(r), h - 8); }
      g.stroke();
    }
    g.globalAlpha = 1;
    dot(g, x(T), y(f), 6.5, C.hear, C.ink);
    const late = x(T) > w - 86;
    text(g, `${f.toFixed(0)} Hz`, x(T) + (late ? -10 : 10), y(f) - 12, {size: v.wide ? 19 : 16, head: true, color: C.hear, halo: '#05152d', align: late ? 'right' : 'left'});
    text(g, 'The note at the microphone', v.gut, top + 18, {size: v.wide ? 14 : 13, color: C.ink, halo: '#05152d99'});
    if (v.wide) text(g, 'one tick for each ring that arrives', w - v.gut, h - 27, {size: 12, color: C.soft, align: 'right', halo: '#05152d'});
  }

  // ---- hands on
  function place(x, y) {
    const right = v.words[0] + 26, bottom = v.words[1] + 66;
    if (x < right && y < bottom) { if (right - x < bottom - y) x = right; else y = bottom; }
    listenAt(v.E(clamp(x, 18, v.w - 18)), v.N(clamp(y, v.wide ? 56 : 48, v.h - v.strip - 6)));
  }
  const told = h('p', {class: 'sr', 'aria-live': 'polite'});
  const tell = () => {
    const near = nearest(track, [mic.x, mic.y, 5]);
    told.textContent = `At this place the note falls from ${note(near.heard - 45).toFixed(0)} to ${note(near.heard + 45).toFixed(0)} hertz, and the plane comes as close as ${(near.d / 1000).toFixed(1)} kilometres.`;
  };
  s.handle({
    label: 'Microphone', hint: true, size: 60,
    at: () => v ? [v.X(mic.x), v.Y(mic.y) - 20] : [0, 0],
    value: () => v ? `${note(time()).toFixed(0)} hertz now, plane at its closest ${(nearest(track, [mic.x, mic.y, 5]).d / 1000).toFixed(1)} kilometres away` : undefined,
    move: (x, y) => { place(x, y + 20); clearTimeout(tell.later); tell.later = setTimeout(tell, 700); },
  });
  s.tap((x, y) => {
    if (y > v.h - v.strip) start += from + x / v.w * (to - from) - time();       // on the strip: go to that moment
    else { place(x, y); tell(); }
  });

  const bar = home.querySelector('.go');
  const hear1 = listen('Hear the note', () => {
    if (calm.matches) s.play();
    held = hold({done: () => { held = null; if (calm.matches) s.pause(); }});
  });
  const pause = button(calm.matches ? 'Play' : 'Pause', () => {
    if (s.playing) { s.pause(); stop(); } else s.play();
    pause.textContent = s.playing ? 'Pause' : 'Play';
  });
  bar.append(h('div', {class: 'play'}, hear1, pause));
  root.append(told);
  watch(box, 0, on => { if (!on && held) stop(); });
  document.addEventListener('visibilitychange', () => { if (document.hidden && held) stop(); });

  // ---- the graphics chip
  function chip() {
    const cv = document.createElement('canvas'), gl = cv.getContext('webgl2', {alpha: false, antialias: false, powerPreference: 'low-power'});
    if (!gl) return null;
    cv.setAttribute('aria-hidden', 'true');
    let u, res = 0, gone = false, fine = 1;
    const make = () => {
      const prog = gl.createProgram();
      for (const [kind, code] of [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, FRAGMENT]]) { const x = gl.createShader(kind); gl.shaderSource(x, code); gl.compileShader(x); gl.attachShader(prog, x); }
      gl.linkProgram(prog);
      if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) return false;
      gl.useProgram(prog);
      u = new Proxy({}, {get: (o, k) => o[k] ??= gl.getUniformLocation(prog, k)});
      const points = Float32Array.from(track.flatMap(p => [p[1] / 1000, p[2] / 1000, p[3] / 1000, 0]));
      gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA32F, track.length, 1, 0, gl.RGBA, gl.FLOAT, points);
      for (const k of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_2D, k, gl.NEAREST);
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
      for (const [k, x] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, x);
      gl.uniform1i(u.way, 1); gl.uniform1i(u.chart, 0); gl.uniform1f(u.points, track.length);
      return true;
    };
    if (!make()) return null;
    cv.addEventListener('webglcontextlost', e => { e.preventDefault(); gone = true; sea = null; cv.hidden = true; s.redraw(); });
    cv.addEventListener('webglcontextrestored', () => { gone = false; res = 0; if (make()) { sea = me; cv.hidden = false; me.chart(chart); s.redraw(); } });
    box.prepend(cv);
    const me = {
      chart(from) { if (!gone) { gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, from); res = 0; } },
      coarser() { if (fine > .5) { fine *= .75; res = 0; } },
      draw(now, fade) {
        if (!res) {                                           // enough pixels to look sharp, not more than the chip can do
          res = Math.min(devicePixelRatio || 1, 1.6, Math.sqrt(1.7e6 / (v.w * v.h))) * fine;
          cv.width = Math.round(v.w * res); cv.height = Math.round(v.h * res);
          gl.viewport(0, 0, cv.width, cv.height);
          gl.uniform2f(u.size, cv.width, cv.height);
          gl.uniform2f(u.corner, v.E(0) / 1000, v.N(0) / 1000);
          gl.uniform1f(u.scale, 1 / (v.k * 1000 * res));
          gl.uniform1f(u.every, every); gl.uniform1f(u.shade, v.wide ? 1 : 0);
        }
        gl.uniform1f(u.now, now); gl.uniform1f(u.fade, Math.max(0, fade));
        gl.drawArrays(gl.TRIANGLES, 0, 3);
      },
    };
    return me;
  }
  sea = chip();
  document.fonts?.ready.then(() => { if (v) { measure(); paint(); s.redraw(); } });
  s.redraw();
}
