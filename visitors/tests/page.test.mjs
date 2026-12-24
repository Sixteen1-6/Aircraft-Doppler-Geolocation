// Tests of the upload page's parts that need no browser: node --test visitors/tests/page.test.mjs
import assert from "node:assert/strict";
import {execFileSync} from "node:child_process";
import {readFileSync} from "node:fs";
import test from "node:test";
import {length, toUtc, when} from "../../site/locate/when.js";
import {RATE, Reducer, readWavHeader, reduce, SoundError, toSixteenBits} from "../../site/locate/sound.js";
import {standalone} from "../../site/locate/keep.js";
import {inWords} from "../../site/locate/place.js";
import {nameOf, newReplyKey, toBytes, toText, zip} from "../../site/locate/lock.js";

const NOW = Date.parse("2026-12-24T00:00:00Z");
const ask = (o, now = NOW) => when({date: "2026-09-08", time: "", tol: 60, zone: "America/New_York", seconds: 2400, ...o}, now);

test("local time becomes UTC, summer and winter", () => {
  assert.equal(toUtc("2026-07-01", "12:00", "America/New_York"), Date.parse("2026-07-01T16:00:00Z"));
  assert.equal(toUtc("2026-01-15", "12:00:30", "America/New_York"), Date.parse("2026-01-15T17:00:30Z"));
  assert.equal(toUtc("2026-07-01", "12:00", "America/Phoenix"), Date.parse("2026-07-01T19:00:00Z"));
  assert.equal(toUtc("2026-03-08", "00:30", "America/Los_Angeles"), Date.parse("2026-03-08T08:30:00Z"));
  assert.equal(toUtc("2026-03-08", "03:30", "America/Los_Angeles"), Date.parse("2026-03-08T10:30:00Z"));
});

test("a start with a give or take", () => {
  const w = ask({time: "15:17:30", tol: 15});
  assert.deepEqual(w.request, {date: "2026-09-08", start: "2026-09-08T19:17:30Z", tol: 15});
  assert.equal(w.notes.length, 0);
});

test("an evening start belongs to the next UTC day", () => {
  const w = ask({time: "21:00", tol: 300});
  assert.deepEqual(w.request, {date: "2026-09-09", start: "2026-09-09T01:00:00Z", tol: 300});
});

test("a give or take across the change of the UTC day is cut, and the page says so", () => {
  const w = ask({time: "20:30", tol: 3600});
  assert.equal(w.request.date, "2026-09-09");
  assert.deepEqual([w.request.start, w.request.tol], ["2026-09-09T00:45:00Z", 2700]);
  assert.match(w.notes[0], /after 8:00\sPM/);
});

test("without a time: from local midnight to the end of the UTC day", () => {
  const w = ask({});
  assert.deepEqual(w.request, {date: "2026-09-08", start: "2026-09-08T14:00:00Z", tol: 36000});
  assert.match(w.notes[0], /midnight to 8:00\sPM/);
  assert.equal(ask({zone: "UTC"}).notes.length, 0);
});

test("days without flight records are refused before anything is sent", () => {
  for (const [date, why] of [["2022-05-01", /begin on/], ["2026-05-06", /missing/],
    ["2026-12-23", /published/], ["2027-02-01", /future/], ["", /date/]]) assert.match(ask({date}).problem, why);
  for (const date of ["2026-12-20", "2025-06-02", "2024-12-31", "2023-03-10"]) assert.ok(ask({date}).request);
});

test("times when the flight records have almost nothing", () => {
  assert.match(ask({date: "2026-05-05"}).problem, /almost nothing from May 4.* 6:40\sPM to May 7.* 2:10\sPM/);
  assert.match(ask({date: "2026-08-09", time: "09:00", tol: 300}).problem, /almost nothing/);
  for (const o of [{date: "2026-05-07"}, {date: "2026-08-09", time: "07:45", tol: 300}, {date: "2026-08-09", time: "13:30", tol: 3600}]) {
    const w = ask(o);
    assert.ok(w.request);
    assert.match(w.notes.at(-1), /almost nothing/);
  }
  for (const time of ["06:30", "14:10"]) assert.equal(ask({date: "2026-08-09", time, tol: 300}).notes.length, 0);
});

test("a recording that runs past the end of the flight day gets a note", () => {
  assert.match(ask({time: "19:45", tol: 60}).notes[0], /can't be matched/);
});

test("lengths", () => {
  assert.match(length(30).problem, /less than a minute/);
  assert.match(length(9 * 60).problem, /only 9 minutes long.*15 is the least/);
  assert.match(length(25 * 60).note, /found less often than 40 minutes to 2 hours/);
  assert.deepEqual(length(40 * 60), {});
  assert.deepEqual(length(120 * 60 + 5), {});
  assert.match(length(150 * 60).note, /first 2 hours/);
});

function tone(hz, rate, seconds, size = 0.5) {
  return Float32Array.from({length: rate * seconds}, (_, i) => size * Math.sin(2 * Math.PI * hz * i / rate));
}
const loud = x => Math.sqrt(x.slice(400, -400).reduce((s, v) => s + v * v, 0) / (x.length - 800));

test("what the search hears stays, the rest is gone, at every rate", () => {
  for (const rate of [2000, 4000, 8000, 11025, 16000, 44100, 48000, 96000]) {
    for (const hz of [40, 300, 850, 1200, 3000]) {
      if (hz > rate / 2) continue;
      const r = new Reducer(rate), x = tone(hz, rate, 3);
      for (let i = 0; i < x.length; i += 7001) r.push(x.slice(i, i + 7001));
      const y = r.finish(), db = 20 * Math.log10(loud(y) / (0.5 / Math.SQRT2));
      assert.ok(Math.abs(y.length - 3 * RATE) <= 1, `${rate} Hz: ${y.length} samples`);
      if (hz <= 850) assert.ok(Math.abs(db) < 0.05, `${hz} Hz at ${rate}: ${db} dB`);
      else assert.ok(db < -75, `${hz} Hz at ${rate}: ${db} dB`);
    }
  }
});

test("time doesn't shift: a click stays where it was", () => {
  const x = new Float32Array(44100 * 4), r = new Reducer(44100);
  x[Math.round(2.5 * 44100)] = 1;
  r.push(x);
  const y = r.finish();
  assert.equal(y.reduce((b, v, i) => Math.abs(v) > Math.abs(y[b]) ? i : b, 0), 5000);
});

test("silence is refused, quiet sound is made loud", () => {
  assert.throws(() => toSixteenBits(new Float32Array(100)), SoundError);
  assert.equal(Math.max(...toSixteenBits(Float32Array.of(0.001, -0.002))), 16000);
});

function wav(rate, channels, bits, frames, value, {float = false, size, extra = 0} = {}) {
  const bytes = frames * channels * bits / 8, b = Buffer.alloc(44 + extra + bytes);
  b.write("RIFF", 0), b.writeUInt32LE(36 + extra + bytes, 4), b.write("WAVEfmt ", 8), b.writeUInt32LE(16, 16);
  b.writeUInt16LE(float ? 3 : 1, 20), b.writeUInt16LE(channels, 22), b.writeUInt32LE(rate, 24);
  b.writeUInt32LE(rate * channels * bits / 8, 28), b.writeUInt16LE(channels * bits / 8, 32), b.writeUInt16LE(bits, 34);
  if (extra) b.write("LIST", 36), b.writeUInt32LE(extra - 8, 40);
  b.write("data", 36 + extra), b.writeUInt32LE(size ?? bytes, 40 + extra);
  for (let i = 0; i < frames; i++) for (let c = 0; c < channels; c++) {
    const v = value(i / rate, c), at = 44 + extra + (i * channels + c) * bits / 8;
    if (float) b.writeFloatLE(v, at);
    else if (bits === 8) b.writeUInt8(Math.round(v * 127) + 128, at);
    else b.writeIntLE(Math.round(v * (2 ** (bits - 1) - 1)), at, bits / 8);
  }
  return new Blob([b]);
}

test("WAV files of every kind, also with a wrong size in the header", async () => {
  const value = (t, c) => c ? 0 : 0.8 * Math.sin(2 * Math.PI * 100 * t);
  for (const [bits, o] of [[8], [16], [24], [32], [32, {float: true}], [16, {extra: 60}], [16, {size: 0}], [16, {size: 0xffffffff}]]) {
    const file = wav(8000, 2, bits, 16000, value, o), {samples, seconds} = await reduce(file, 60);
    assert.equal(seconds, 2);
    assert.equal(samples.length, 4000);
    assert.ok(Math.abs(samples[1005] - 32000 * Math.sin(2 * Math.PI * 100 * 1005 / 2000)) < 400, `${bits} bits`);
  }
  assert.equal((await reduce(wav(8000, 1, 16, 16000, value), 1)).samples.length, 2000);      // the first second only
  assert.equal(await readWavHeader(new Blob(["OggS and more of it"])), null);
});

test("keys, names and the zip file", async () => {
  const key = newReplyKey();
  assert.equal(toBytes(key).length, 32);
  assert.equal(toText(toBytes(key)), key);
  assert.match(await nameOf(key), /^[0-9a-f]{20}$/);
  const z = Buffer.from(zip("a.sealed", Uint8Array.of(1, 2, 3)));
  assert.equal(z.length, 30 + 8 + 3 + 46 + 8 + 22);
  assert.equal(z.readUInt32LE(14), 0x55bc801d);                    // crc32 of 1, 2, 3
});

const example = name => JSON.parse(readFileSync(new URL(`../../site/locate/${name}.json`, import.meta.url)));

test("the place in words", () => {
  const words = (near, state) => Object.values(inWords(near, state));
  assert.deepEqual(words({town: "Oyster Bay", km: 0, county: "Nassau County", state: "New York"}, "New York"), ["Near Oyster Bay, New York", "Nassau County"]);
  assert.deepEqual(words({town: "Fort Klamath", km: 26.7, county: "Klamath County", state: "Oregon"}, "Oregon"), ["In Oregon", "About 27 km from Fort Klamath, Klamath County"]);
  assert.deepEqual(words({town: null, km: null, county: null, state: null}, "near Michigan"), ["Near Michigan", ""]);
  assert.deepEqual(words(null, "Ohio"), ["In Ohio", ""]);
  assert.deepEqual(words(undefined, null), ["Found", ""]);
});

test("both examples are real answers with 15 ranked places", () => {
  for (const [name, outcome] of [["example", "located"], ["example-unsure", "not located"]]) {
    const a = example(name), values = a.run.places.map(p => p.value);
    assert.equal(a.outcome, outcome);
    assert.equal(values.length, 15);
    assert.deepEqual(values, values.toSorted((x, y) => y - x));
    assert.equal(a.report.split("/*DATA*/null").length, 2);
    for (const plane of [...a.run.fly_overs.map(f => f.plane).filter(Boolean), ...a.run.tracks]) {       // no registrations
      assert.match(plane.icao, /^plane \d+$/);
      assert.ok(plane.name === plane.type || plane.name === plane.icao);
    }
  }
});

test("a saved answer is one file without anything left to load", async () => {
  const kept = globalThis.fetch;
  globalThis.fetch = async url => ({text: async () => readFileSync(new URL(url), "utf8")});
  try {
    const page = await standalone(example("example-unsure")), code = /<script type="module">\n(.*)<\/script>/s.exec(page)[1];
    assert.doesNotMatch(code, /^(import|export) /m);
    assert.equal(page.match(/<\/script/g).length, 1);
    execFileSync(process.execPath, ["--check", "--input-type=module", "-"], {input: code});
  } finally {
    globalThis.fetch = kept;
  }
});
