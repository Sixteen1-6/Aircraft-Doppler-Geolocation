// Tests of the upload page's parts that need no browser: node --test visitors/tests/page.test.mjs
import assert from "node:assert/strict";
import {execFileSync} from "node:child_process";
import {readFileSync} from "node:fs";
import test from "node:test";
import {length, toUtc, when, ZONES} from "../../site/locate/when.js";
import {RATE, Reducer, readWavHeader, reduce, SoundError, toSixteenBits} from "../../site/locate/sound.js";
import {standalone} from "../../site/locate/keep.js";
import {inWords} from "../../site/locate/place.js";
import {nameOf, newReplyKey, roomBeside, squeeze, toBytes, toText} from "../../site/locate/lock.js";
import * as birds from "../../site/locate/birds.js";
import {PIECE, Refused, send} from "../../site/locate/post.js";
import {lasted, stand} from "../../site/locate/way.js";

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

test("without a time: from the first midnight in the country to the end of the UTC day, whatever the zone", () => {
  for (const {zone} of [...ZONES.map(([zone]) => ({zone})), {zone: undefined}]) {
    const w = ask({zone});
    assert.deepEqual(w.request, {date: "2026-09-08", start: "2026-09-08T14:00:00Z", tol: 36000});
    assert.match(w.notes[0], /until 8:00\sPM Eastern or 5:00\sPM Pacific time/);
  }
  assert.deepEqual(ask({date: "2026-01-15"}).request, {date: "2026-01-15", start: "2026-01-15T14:30:00Z", tol: 34200});
});

test("days without flight records are refused before anything is sent", () => {
  for (const [date, why] of [["2022-05-01", /begin on/], ["2026-05-06", /missing/],
    ["2026-12-23", /published/], ["2027-02-01", /future/], ["", /date/]]) assert.match(ask({date}).problem, why);
  for (const date of ["2026-12-20", "2025-06-02", "2024-12-31", "2023-03-10"]) assert.ok(ask({date}).request);
});

test("times when the flight records have almost nothing", () => {
  assert.match(ask({date: "2026-05-05"}).problem, /almost nothing from May 4.* 6:40\sPM to May 7.* 2:10\sPM Eastern time/);
  assert.match(ask({date: "2026-08-09", time: "09:00", tol: 300}).problem, /almost nothing/);
  for (const o of [{date: "2026-05-07"}, {date: "2026-08-09", time: "07:45", tol: 300}, {date: "2026-08-09", time: "13:30", tol: 3600}]) {
    const w = ask(o);
    assert.ok(w.request);
    assert.match(w.notes.at(-1), /almost nothing/);
  }
  for (const time of ["06:30", "14:10"]) assert.equal(ask({date: "2026-08-09", time, tol: 300}).notes.length, 0);
});

test("a recording that runs past the end of the flight day gets a note only if the next day's flights aren't there", () => {
  assert.deepEqual(ask({time: "19:45", tol: 60}).notes, []);
  assert.match(ask({date: "2026-12-22", time: "18:45", tol: 60}).notes[0], /can't be matched yet/);
  assert.match(ask({date: "2026-05-05", time: "19:45", tol: 60}).problem, /almost nothing/);        // the next day is missing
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

test("keys and names", async () => {
  const key = newReplyKey();
  assert.equal(toBytes(key).length, 32);
  assert.equal(toText(toBytes(key)), key);
  assert.match(await nameOf(key), /^[0-9a-f]{20}$/);
});

/** Stands in for the browser's XMLHttpRequest: answers(method, url, body) gives [status, text], or null for no connection. */
function mailbox(answers) {
  return class {
    upload = {};
    open(method, url) { this.what = [method, url]; }
    send(body) {
      this.upload.onprogress?.({loaded: (body?.length ?? 0) / 2});
      const said = answers(...this.what, body);
      queueMicrotask(() => { if (!said) return this.onerror(); [this.status, this.responseText] = said; this.onload(); });
    }
  };
}

test("a recording is sent in pieces, and a lost piece is sent again", async () => {
  const bytes = new Uint8Array(PIECE * 2 + 10).fill(3), got = {}, moved = [], stuck = [];
  let turn = 0;
  globalThis.XMLHttpRequest = mailbox((method, url, body) => {
    if (++turn === 2) return null;
    if (turn === 3) return [500, "<html>"];
    if (method === "PUT") got[url] = body.length;
    return [200, method === "PUT" ? "{}" : '{"state": "starting", "seconds": 0}'];
  });
  const said = await send("https://box", "ab", bytes, {moved: n => moved.push(n), stuck: is => stuck.push(is), pause: async () => {}});
  assert.equal(said.state, "starting");
  assert.deepEqual(got, {"https://box/ab/0": PIECE, "https://box/ab/1": PIECE, "https://box/ab/2": 10});
  assert.equal(moved.at(-1), bytes.length);
  assert.ok(stuck.includes(true) && stuck.at(-1) === false);
  for (const [status, text, words] of [[429, '{"why": "visitor"}', /come back tomorrow/], [503, '{"why": "full"}', /line is full/], [400, '{"why": "refused", "words": "it is short"}', /^it is short$/], [403, "<html>", /later/]]) {
    globalThis.XMLHttpRequest = mailbox(() => [status, text]);
    await assert.rejects(send("b", "ab", bytes), e => e instanceof Refused && words.test(e.words));
  }
  globalThis.XMLHttpRequest = mailbox(() => null);
  await assert.rejects(send("b", "ab", bytes, {pause: async () => {}}), TypeError);
});

test("the page shows a step only when something has said so", () => {
  const at = (...x) => { const s = stand(...x); return {...s, now: s.now.join(" and ")}; };
  assert.deepEqual([at({doing: "lock"}).now, at({doing: "lock"}).part], ["lock", {}]);
  assert.deepEqual([at({doing: "lock", part: .3}).part, at({doing: "lock", part: .3}).notes.lock], [{lock: .3}, "It cuts out the pieces for the birds first."]);
  const half = at({doing: "send", sent: 5e6, size: 1e7});
  assert.deepEqual([half.now, half.part, half.notes.send], ["send", {send: .5}, "5.0 of 10.0 MB"]);
  assert.match(stand({doing: "send", sent: 0, size: 1, stuck: true}).words, /no connection/);
  assert.deepEqual([at(null, {state: "waiting", ahead: 2, seconds: 1}).now, at(null, {state: "waiting", ahead: 2}).notes.line], ["line", "2 ahead of yours. "]);
  assert.match(at(null, {state: "waiting", ahead: 0, opens: Date.parse("2026-12-25T00:00:00Z")}).notes.line, /^Today.s searches are used up. Yours starts by itself \w+day at /);
  assert.equal(at(null, {state: "starting", seconds: 3}).now, "computer");
  assert.equal(at(null, {state: "searching", seconds: 3}, null).now, "computer");
  const told = {done: [["listen", "60 minutes", 4], ["lines", "9 fly-overs heard", 2]], open: [["flights", 5]]}, s = at(null, {state: "searching", seconds: 3}, told);
  assert.deepEqual([s.now, s.notes, s.took, s.part, s.since], ["flights", {listen: "9 fly-overs heard."}, {listen: 6}, {}, {flights: 8}]);
  assert.equal(at(null, {state: "searching"}, {done: [...told.done, ["flights", "x", 1], ["luck", "y", 1]], open: [["search", 0]]}).now, "search");
  assert.equal(at(null, {state: "searching"}, {done: [...told.done, ["report", "", 1]], open: []}).now, "answer");
  assert.equal(at(null, {state: "done"}, null).now, "answer");
  assert.equal(at(null, {state: "searching", seconds: 3}, null, {here: true}).now, "listen");
  // the hum: its records come one by one, then up to three searches, and the clues that this browser remembers count until
  // the search names its own
  const said = {state: "searching", seconds: 3}, clues = ["hum", "birds"];
  assert.deepEqual([stand(null, said, null, {ticked: ["hum"]}).clues, stand(null, said, null).clues, stand(null, said, {done: [], open: [["hum", 0]], clues}).clues], [["hum"], [], clues]);
  assert.equal(at(null, said, null, {here: true, ticked: clues}).now, "hum");
  const between = (done, clues) => at(null, said, {done: done.map(name => [name, "x", 1]), open: [], clues}).now;
  assert.deepEqual([[], ["hum"], ["hum", "birds"], ["hum", "birds", "listen", "lines"], ["hum", "birds", "lines", "luck", "search 2"], ["report"]].map(done => between(done, clues)),
    ["hum", "birds", "listen", "flights", "search", "answer"]);
  assert.deepEqual([[], ["listen", "lines"]].map(done => between(done, [])), ["listen", "flights"]);
  const reading = at(null, said, {done: [], open: [["hum", 9]], clues, part: [2, 3]}), three = [["search", "x", 5], ["search 2", "y", 6], ["search 3", "z; luck judged by the whole country", 7]];
  assert.deepEqual([reading.now, reading.part], ["hum", {hum: .5}]);
  assert.match(reading.notes.hum, /2 of 3 are done\.$/);
  const late = at(null, said, {done: [["hum", "It began at noon.", 300], ["birds", "No birds.", 60], ...three], open: [["report", 0]], clues});
  assert.deepEqual([late.now, late.notes, late.took], ["answer", {hum: "It began at noon.", birds: "No birds.", search: "z."}, {hum: 300, birds: 60, search: 18}]);
  const again = at(null, said, {done: three.slice(0, 1), open: [["search 2", 2]], clues});
  assert.deepEqual([again.now, again.notes.search, again.since], ["search", "It searches again with other clues, to compare.", {search: 10}]);
  // the hum is read while the planes are heard and the flights are read
  const both = at(null, said, {done: [["listen", "x", 4]], open: [["hum", 6], ["lines", 1]], clues: ["hum"], part: [0, 3]});
  assert.deepEqual([both.now, both.since, both.part], ["hum and listen", {hum: 9, listen: 8}, {hum: 0}]);
  const luck = at(null, said, {done: [["listen", "x", 4], ["lines", "y", 1], ["flights", "9 flights", 20]], open: [["hum", 6], ["luck", 1]], clues: ["hum"], part: [3, 3]});
  assert.deepEqual([luck.now, luck.notes.flights], ["hum and flights", "9 flights. Random planes of that day show what luck can do."]);
  assert.deepEqual([lasted(7.4), lasted(65), lasted(600)], ["7 s", "1 min 05 s", "10 min 00 s"]);
});

test("the pieces for the birds are spread evenly and fit beside the recording", () => {
  const hour = birds.starts(3600, roomBeside(3600 * RATE)), long = birds.starts(7200, roomBeside(7200 * RATE));
  assert.equal(hour.length, birds.PIECES);
  assert.equal(hour[0], 150);
  assert.equal(hour.at(-1) + birds.PIECE, 3600 - 150);
  assert.equal(long.length, 6);
  assert.deepEqual(birds.starts(900, 1e7).map(s => s + 30), Array.from({length: 10}, (_, i) => 45 + 90 * i));
  assert.deepEqual(birds.starts(3600, 1000), []);
  assert.equal(squeeze(new Int16Array(1000)).length, 25e6 - 20e3 - roomBeside(1000));
});

test("sound is made smaller for the birds without losing what they sing", () => {
  const rate = 44100, tone = hz => Float32Array.from({length: rate}, (_, i) => Math.sin(2 * Math.PI * hz * i / rate));
  const loud = hz => {
    const r = new Reducer(rate, 16000, 7200);
    r.push(tone(hz));
    const y = r.finish().subarray(2000, 14000);
    return Math.hypot(...y) / Math.sqrt(y.length / 2);
  };
  for (const hz of [500, 3000, 7000]) assert.ok(Math.abs(loud(hz) - 1) < 0.01, String(hz));
  for (const hz of [9000, 15000]) assert.ok(loud(hz) < 0.001, String(hz));
});

const example = name => JSON.parse(readFileSync(new URL(`../../site/locate/${name}.json`, import.meta.url)));

test("the place in words", () => {
  const words = (near, state) => Object.values(inWords(near, state));
  const bay = {town: "Oyster Bay", km: 0, county: "Nassau County", state: "New York", code: "NY"};
  assert.deepEqual(words({...bay, street: "Bayview Ave", zip: "11771"}, "New York"), ["Near Oyster Bay, New York", ["Bayview Ave", "Oyster Bay, NY 11771"], "Nassau County"]);
  assert.deepEqual(words({...bay, street: null, zip: null}, "New York"), ["Near Oyster Bay, New York", [], "Nassau County"]);
  assert.deepEqual(words({town: "Fort Klamath", km: 26.7, county: "Klamath County", state: "Oregon", code: "OR", street: null, zip: "97604"}, "Oregon"),
    ["In Oregon", ["Oregon 97604"], "About 27 km from Fort Klamath, Klamath County"]);
  assert.deepEqual(words({town: null, km: null, county: null, state: null, code: null, street: null, zip: null}, "near Michigan"), ["Near Michigan", [], ""]);
  assert.deepEqual(words(null, "Ohio"), ["In Ohio", [], ""]);
  assert.deepEqual(words(undefined, null), ["Found", [], ""]);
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
