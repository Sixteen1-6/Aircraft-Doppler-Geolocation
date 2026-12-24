// Everything on the page that makes a noise. One sound at a time. All of it is made here from numbers: no recording is
// played, because the Oyster Bay recording isn't ours to share.
let ctx, out, stopNow = null, stopLabel = null;
const waves = new Map();

function audio() {
  if (navigator.audioSession) navigator.audioSession.type = 'playback';     // media, so an iPhone on silent plays it too
  if (!ctx) {
    ctx = new (window.AudioContext || window.webkitAudioContext)();
    out = ctx.createDynamicsCompressor();
    out.connect(ctx.destination);
  }
  ctx.resume();
  return ctx;
}

/** How loud each multiple of the note is. A propeller has many, a flute has nearly one. */
export const TIMBRE = {
  pure: [1],
  propeller: [1, .8, .62, .5, .38, .3, .24, .19, .15, .12, .09, .07, .05],
  engine: [.5, 1, .45, .7, .3, .5, .2, .32, .14, .22, .1, .14],
};
function wave(name) {
  if (!waves.has(name)) {
    const k = TIMBRE[name] || name, re = new Float32Array(k.length + 1), im = new Float32Array(k.length + 1);
    k.forEach((a, i) => { im[i + 1] = a * (i % 2 ? .92 : 1); re[i + 1] = a * .3 * Math.sin(i * 1.7); });
    waves.set(name, ctx.createPeriodicWave(re, im));
  }
  return waves.get(name);
}

export function stop() { stopNow?.(); stopNow = null; stopLabel?.(); stopLabel = null; }

/** Plays a gliding note. curve: [[seconds, hertz, loudness 0..1], …]. Returns stop(). done() is called at the end. */
export function glide(curve, {timbre = 'propeller', volume = .22, done = () => {}} = {}) {
  stop();
  audio();
  const t0 = ctx.currentTime + .06, a = curve[0][0], secs = curve.at(-1)[0] - a, n = Math.max(2, Math.min(2000, Math.ceil(secs * 60)));
  const f = new Float32Array(n), v = new Float32Array(n);
  for (let i = 0, k = 1; i < n; i++) {
    const t = a + secs * i / (n - 1);
    while (k < curve.length - 1 && curve[k][0] < t) k++;
    const p = curve[k - 1], q = curve[k], u = Math.min(1, Math.max(0, (t - p[0]) / (q[0] - p[0] || 1)));
    f[i] = p[1] + (q[1] - p[1]) * u;
    v[i] = volume * ((p[2] ?? 1) + ((q[2] ?? 1) - (p[2] ?? 1)) * u) * Math.min(1, i / (n * .03), (n - 1 - i) / (n * .03));
  }
  const osc = ctx.createOscillator(), gain = ctx.createGain();
  osc.setPeriodicWave(wave(timbre));
  osc.frequency.setValueCurveAtTime(f, t0, secs);
  gain.gain.setValueCurveAtTime(v, t0, secs);
  osc.connect(gain).connect(out);
  osc.start(t0); osc.stop(t0 + secs + .05);
  let over = false;
  const end = () => { if (!over) { over = true; try { osc.stop(); } catch { /* it has already stopped */ } done(); } };
  osc.onended = () => { if (stopNow === end) stop(); else end(); };
  stopNow = end;
  return end;
}

/** A note that keeps sounding until stopped, for pictures that move: n = hold(); n.set(hertz, loudness); n.stop(). */
export function hold({timbre = 'propeller', volume = .2, done = () => {}} = {}) {
  stop();
  audio();
  const osc = ctx.createOscillator(), gain = ctx.createGain();
  osc.setPeriodicWave(wave(timbre));
  gain.gain.value = 0;
  osc.connect(gain).connect(out);
  osc.start();
  let over = false;
  const end = () => { if (!over) { over = true; gain.gain.setTargetAtTime(0, ctx.currentTime, .03); osc.stop(ctx.currentTime + .2); done(); } };
  stopNow = end;
  return {
    set(f, loud = 1) { if (!over) { osc.frequency.setTargetAtTime(f, ctx.currentTime, .02); gain.gain.setTargetAtTime(volume * loud, ctx.currentTime, .03); } },
    stop() { if (stopNow === end) stop(); else end(); },
    get on() { return !over; },
  };
}

/** Plays samples (numbers from -1 to 1) at rate a second. */
export function play(samples, rate, {volume = .5, done = () => {}} = {}) {
  stop();
  audio();
  const buf = ctx.createBuffer(1, samples.length, rate), src = ctx.createBufferSource(), gain = ctx.createGain();
  buf.copyToChannel(samples instanceof Float32Array ? samples : Float32Array.from(samples), 0);
  gain.gain.value = volume;
  src.buffer = buf;
  src.connect(gain).connect(out);
  src.start();
  let over = false;
  const end = () => { if (!over) { over = true; try { src.stop(); } catch { /* it has already stopped */ } done(); } };
  src.onended = () => { if (stopNow === end) stop(); else end(); };
  stopNow = end;
  return end;
}

/** A button that starts a sound and stops it: listen('Hear it', () => glide(…)). begin must start the sound. */
export function listen(words, begin, {stopWords = 'Stop'} = {}) {
  const b = document.createElement('button');
  let on = false;
  b.type = 'button';
  b.className = 'listen';
  b.textContent = words;
  const off = () => { on = false; b.textContent = words; b.classList.remove('on'); };
  b.addEventListener('click', () => {
    if (on) { stop(); return; }
    b.style.minWidth = `${b.offsetWidth}px`;                        // the word changes, the button keeps its size
    stop();
    begin();
    on = true;
    stopLabel = off;
    b.textContent = stopWords;
    b.classList.add('on');
  });
  return b;
}
