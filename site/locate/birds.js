// For the birds: ten minutes of sound in which they can still be told apart. They sing far above what the search for
// planes listens to, so this is a second, much better piece of the recording, and speech in it can be understood. It is
// made only when the visitor ticks the box.
//
// It is ten pieces of a minute, spread evenly over the recording and joined: on ten recordings that said more than ten
// minutes in one stretch. One channel, 16,000 samples a second, Opus at 64 kbit/s in an Ogg file, made by the browser.
import {FORMATS, Reducer, SoundError} from "./sound.js";

export const RATE = 16000, PIECES = 10, PIECE = 60;             // Hz; how many; s
const BITS = 64000, PASS = 7200;                                // bit/s; Hz: up to there nothing is lost
const opus = {codec: "opus", sampleRate: RATE, numberOfChannels: 1, bitrate: BITS};

// Can this browser do it? iPhones can from iOS 26 on.
export async function canCut() {
  try {
    return Boolean(globalThis.AudioDecoder) && (await AudioEncoder.isConfigSupported(opus)).supported === true;
  } catch {
    return false;
  }
}

// Where the pieces start, in s: as many as fit into `room` bytes, none if not even one does.
export function starts(seconds, room) {
  const n = Math.max(0, Math.min(PIECES, Math.floor(room / (PIECE * BITS / 8 * 1.04)), Math.floor(seconds / PIECE)));
  return Array.from({length: n}, (_, i) => (i + 0.5) * seconds / n - PIECE / 2);
}

// The Ogg file, as bytes. seconds: how much of the recording is used; room: how many bytes there are for it.
export async function cut(file, seconds, room, progress = () => {}) {
  const {AudioSample, AudioSampleSink, AudioSampleSource, BlobSource, BufferTarget, Input, OggOutputFormat, Output, ...kinds} = await import("./vendor/mediabunny.js");
  const input = new Input({source: new BlobSource(file), formats: FORMATS.map(name => kinds[name])});
  try {
    const track = await input.getPrimaryAudioTrack();
    if (!track || !await track.canDecode()) throw new SoundError("this browser can't cut out the pieces for the birds");
    const sink = new AudioSampleSink(track), pieces = [], at = starts(seconds, room);
    let top = 0;
    for (const from of at) {
      let mono = null, rate = 0;
      for await (const sample of sink.samples(from, from + PIECE)) {
        rate ||= sample.sampleRate;
        if (rate < RATE) {
          sample.close();
          throw new SoundError(`the recording holds only ${rate} samples a second, and the birds need ${RATE} or more`);
        }
        mono ??= new Float32Array(PIECE * rate);
        const n = sample.numberOfFrames, x = new Float32Array(n), first = Math.round((sample.timestamp - from) * rate);
        for (let c = 0; c < sample.numberOfChannels; c++) {
          sample.copyTo(x, {planeIndex: c, format: "f32-planar"});
          for (let i = Math.max(0, -first); i < n && first + i < mono.length; i++) mono[first + i] += x[i] / sample.numberOfChannels;
        }
        sample.close();
      }
      if (!mono) continue;                     // the file has a hole there
      const reducer = new Reducer(rate, RATE, PASS);
      reducer.push(mono);
      pieces.push(reducer.finish());
      for (const v of pieces.at(-1)) top = Math.max(top, Math.abs(v));
      progress(pieces.length / at.length);
      await new Promise(go => setTimeout(go)); // lets the page draw
    }
    if (!(top > 1e-6)) throw new SoundError("the pieces for the birds are silent");
    const output = new Output({format: new OggOutputFormat(), target: new BufferTarget()});
    const source = new AudioSampleSource({codec: "opus", bitrate: BITS, bitrateMode: "constant"});
    output.addAudioTrack(source);
    await output.start();
    let made = 0;
    for (const x of pieces) {
      const sample = new AudioSample({data: x.map(v => v / top * 0.95), format: "f32", numberOfChannels: 1, sampleRate: RATE, timestamp: made / RATE});
      await source.add(sample);
      sample.close();
      made += x.length;
    }
    await output.finalize();
    return new Uint8Array(output.target.buffer);
  } finally {
    input.dispose();
  }
}
