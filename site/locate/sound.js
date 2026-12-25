// The recording, cut down in the browser to the little that the search uses: one channel, 2000 samples a second,
// 16 bits. The search listens between 36 and 850 Hz, so all of that stays, and everything above 1150 Hz is gone, with it
// most of what makes speech understandable.

export const RATE = 2000;                      // Hz
const PASS = 850;                              // Hz: from there to RATE - PASS sound may fold back, but never below PASS
const QUIET = 80;                              // dB: how far down everything above that is
const PIECE = 1 << 20;                         // sample frames read from a file at a time

export class SoundError extends Error {}

function bessel(x) {                           // I0, for the Kaiser window
  let sum = 1, term = 1;
  for (let k = 1; term > 1e-12 * sum; k++) sum += term *= (x / (2 * k)) ** 2;
  return sum;
}

function commonDivisor(a, b) {
  return b ? commonDivisor(b, a % b) : a;
}

// Takes one channel at any rate, piece by piece, and gives it back at the rate `to`, low-passed. Up to `pass` nothing is
// lost, and above to - pass nothing is left.
export class Reducer {
  constructor(rate, to = RATE, pass = PASS) {
    if (!(rate >= to)) throw new SoundError(`it holds only ${rate} samples a second, and the search needs ${to} or more`);
    this.step = rate / to;
    this.phases = to / commonDivisor(Math.round(rate), to);
    const beta = 0.1102 * (QUIET - 8.7), wide = (QUIET - 8) / (2.285 * 2 * Math.PI * (to - 2 * pass));     // s
    this.half = Math.ceil(wide / 2 * rate);
    this.taps = [];
    for (let p = 0; p < this.phases; p++) {    // one set of weights for each place between two samples
      const between = (p * this.step) % 1, w = new Float32Array(2 * this.half + 1);
      let sum = 0;
      for (let i = 0; i < w.length; i++) {
        const t = i - this.half - between, u = t / (this.half + 1), a = Math.PI * t / this.step;
        w[i] = (Math.abs(a) < 1e-9 ? 1 : Math.sin(a) / a) * bessel(beta * Math.sqrt(Math.max(0, 1 - u * u)));
        sum += w[i];
      }
      this.taps.push(w.map(v => v / sum));
    }
    this.kept = new Float32Array(this.half);   // silence before the first sample
    this.at = -this.half;                      // which sample of the recording kept[0] is
    this.out = [];
    this.made = 0;
  }

  push(piece) {
    const x = new Float32Array(this.kept.length + piece.length);
    x.set(this.kept);
    x.set(piece, this.kept.length);
    const last = this.at + x.length - 1, out = [];
    for (;; this.made++) {
      const centre = Math.floor(this.made * this.step + 1e-9), from = centre - this.half - this.at;
      if (centre + this.half > last) break;
      const w = this.taps[this.made % this.phases];
      let sum = 0;
      for (let i = 0; i < w.length; i++) sum += w[i] * x[from + i];
      out.push(sum);
    }
    const next = Math.floor(this.made * this.step + 1e-9) - this.half;
    this.kept = x.slice(Math.max(0, next - this.at));
    this.at = Math.max(this.at, next);
    this.out.push(Float32Array.from(out));
  }

  finish() {
    this.push(new Float32Array(this.half));
    const all = new Float32Array(this.out.reduce((n, a) => n + a.length, 0));
    let n = 0;
    for (const a of this.out) all.set(a, n), n += a.length;
    return all;
  }
}

// 16-bit samples that use the whole range
export function toSixteenBits(x) {
  let top = 0;
  for (const v of x) top = Math.max(top, Math.abs(v));
  if (!(top > 1e-6)) throw new SoundError("it is silent");
  return Int16Array.from(x, v => Math.round(v / top * 32000));
}

// ---- WAV files are read in pieces, so that an hour of studio sound needs no memory to speak of

// What a WAV file holds: {rate, channels, bits, float, from, bytes}, or null if it is another kind of file.
export async function readWavHeader(file) {
  const view = async (from, to) => new DataView(await file.slice(from, to).arrayBuffer());
  const word = (v, at) => String.fromCharCode(...[0, 1, 2, 3].map(i => v.getUint8(at + i)));
  let v = await view(0, 12);
  if (v.byteLength < 12 || !["RIFF", "RF64"].includes(word(v, 0)) || word(v, 8) !== "WAVE") return null;
  let format = null;
  for (let at = 12; at + 8 <= file.size;) {
    v = await view(at, at + 48);
    const name = word(v, 0), size = v.getUint32(4, true);
    if (name === "fmt " && v.byteLength >= 24) {
      const kind = v.getUint16(8, true), real = kind === 0xfffe && v.byteLength >= 34 ? v.getUint16(32, true) : kind;
      format = {rate: v.getUint32(12, true), channels: v.getUint16(10, true), bits: v.getUint16(22, true), float: real === 3};
      if (real !== 1 && real !== 3) return null;
    } else if (name === "data" && format) {    // recorders that stop suddenly leave a wrong size behind
      const left = file.size - at - 8, frame = format.channels * format.bits / 8;
      const bytes = size === 0 || size > left ? left : size;
      return {...format, from: at + 8, bytes: bytes - bytes % frame};
    }
    at += 8 + size + size % 2;
  }
  return null;
}

function sampler(v, {bits, float}) {
  if (float) return bits === 64 ? at => v.getFloat64(at, true) : at => v.getFloat32(at, true);
  if (bits === 8) return at => (v.getUint8(at) - 128) / 128;
  if (bits === 16) return at => v.getInt16(at, true) / 32768;
  if (bits === 24) return at => (v.getUint16(at, true) + v.getInt8(at + 2) * 65536) / 8388608;
  if (bits === 32) return at => v.getInt32(at, true) / 2147483648;
  throw new SoundError(`its samples have ${bits} bits, which this page can't read`);
}

// WAV files recorded by some devices are many short ones; this page takes one file at a time.
export async function reduceWav(file, wav, longest, progress = () => {}) {
  const frame = wav.channels * wav.bits / 8, frames = Math.min(wav.bytes / frame, Math.round(longest * wav.rate));
  const reducer = new Reducer(wav.rate);
  for (let done = 0; done < frames; done += PIECE) {
    const n = Math.min(PIECE, frames - done), from = wav.from + done * frame;
    const read = sampler(new DataView(await file.slice(from, from + n * frame).arrayBuffer()), wav);
    const mono = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      let sum = 0;
      for (let c = 0; c < wav.channels; c++) sum += read(i * frame + c * wav.bits / 8);
      mono[i] = sum / wav.channels;
    }
    reducer.push(mono);
    progress((done + n) / frames);
    await new Promise(go => setTimeout(go));   // lets the page draw
  }
  return reducer.finish();
}

// ---- MP3, M4A and the like are decoded a few thousand samples at a time, by the browser's own decoder. Two hours of
// stereo sound as a whole would take gigabytes, more than a phone's browser has.

export const FORMATS = ["ADTS", "FLAC", "MATROSKA", "MP3", "MP4", "OGG", "QTFF", "WAVE", "WEBM"];     // as mediabunny calls them

export async function reducePieces(file, longest, progress = () => {}) {
  if (!globalThis.AudioDecoder) return null;
  const {AudioSampleSink, BlobSource, Input, ...kinds} = await import("./vendor/mediabunny.js");
  const input = new Input({source: new BlobSource(file), formats: FORMATS.map(name => kinds[name])});
  let reducer = null, rate = 0, given = 0, mono = null, filled = 0, first = 0;
  const empty = async () => {
    reducer.push(mono.subarray(0, filled));
    filled = 0;
    progress(Math.min(1, given / rate / longest));
    await new Promise(go => setTimeout(go));
  };
  const add = async v => {
    mono[filled++] = v;
    given++;
    if (filled === mono.length) await empty();
  };
  try {
    const track = await input.getPrimaryAudioTrack();
    if (!track || !await track.canDecode()) return null;
    const seconds = await track.computeDuration();
    longest = Math.min(longest, seconds);
    for await (const sample of new AudioSampleSink(track).samples(0, longest)) {
      const n = sample.numberOfFrames, x = new Float32Array(n), all = new Float32Array(n);
      if (!reducer) {
        rate = sample.sampleRate;
        first = Math.max(0, sample.timestamp);
        reducer = new Reducer(rate);
        mono = new Float32Array(PIECE);
      } else if (sample.sampleRate !== rate) throw new SoundError("its sample rate changes on the way");
      for (let c = 0; c < sample.numberOfChannels; c++) {
        sample.copyTo(x, {planeIndex: c, format: "f32-planar"});
        for (let i = 0; i < n; i++) all[i] += x[i] / sample.numberOfChannels;
      }
      // what is missing in the file is silence, so that nothing after it moves
      for (let gap = Math.round((sample.timestamp - first) * rate) - given; gap > rate / 50; gap--) await add(0);
      for (let i = 0; i < n && given < longest * rate; i++) if (filled < mono.length - 1) { mono[filled++] = all[i]; given++; } else await add(all[i]);
      sample.close();
    }
    if (!reducer) return null;
    if (filled) await empty();
    return {samples: reducer.finish(), seconds};
  } finally {
    input.dispose();
  }
}

// ---- where the browser has no decoder for pieces, it decodes the file as a whole

export async function reduceDecoded(sound, longest, progress = () => {}) {
  const frames = Math.min(sound.length, Math.round(longest * sound.sampleRate)), reducer = new Reducer(sound.sampleRate);
  const channels = Array.from({length: sound.numberOfChannels}, (_, c) => sound.getChannelData(c));
  for (let done = 0; done < frames; done += PIECE) {
    const n = Math.min(PIECE, frames - done), mono = new Float32Array(n);
    for (const x of channels) for (let i = 0; i < n; i++) mono[i] += x[done + i] / channels.length;
    reducer.push(mono);
    progress((done + n) / frames);
    await new Promise(go => setTimeout(go));
  }
  return reducer.finish();
}

// How long a sound file is, in seconds, without decoding it; null if the browser can't tell.
export async function lengthOf(file) {
  const wav = await readWavHeader(file);
  if (wav) return wav.bytes / (wav.channels * wav.bits / 8) / wav.rate;
  const player = document.createElement("audio"), url = URL.createObjectURL(file);
  try {
    return await new Promise(done => {
      player.preload = "metadata";
      player.onloadedmetadata = () => done(Number.isFinite(player.duration) ? player.duration : null);
      player.onerror = () => done(null);
      setTimeout(done, 8000, null);
      player.src = url;
    });
  } finally {
    URL.revokeObjectURL(url);
  }
}

// The first `longest` seconds of a sound file as 16-bit samples at RATE, and how long the whole file is.
export async function reduce(file, longest, progress) {
  const wav = await readWavHeader(file);
  if (wav) {
    const seconds = wav.bytes / (wav.channels * wav.bits / 8) / wav.rate;
    return {samples: toSixteenBits(await reduceWav(file, wav, longest, progress)), seconds};
  }
  try {
    const read = await reducePieces(file, longest, progress);
    if (read) return {samples: toSixteenBits(read.samples), seconds: read.seconds};
  } catch (error) {
    if (error instanceof SoundError) throw error;
    console.warn(error);                       // the browser may still manage the file as a whole
  }
  let sound;
  try {
    sound = await new OfflineAudioContext(1, 1, 8000).decodeAudioData(await file.arrayBuffer());
  } catch {
    throw new SoundError("this browser can't read it. Save it as WAV, MP3 or M4A and try again");
  }
  return {samples: toSixteenBits(await reduceDecoded(sound, longest, progress)), seconds: sound.duration};
}
