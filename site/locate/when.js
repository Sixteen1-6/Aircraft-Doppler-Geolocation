// What the visitor knows about the time, as the search needs it: a UTC date, and which starts are possible.

export const ZONES = [
  ["America/New_York", "Eastern"], ["America/Chicago", "Central"], ["America/Denver", "Mountain"],
  ["America/Phoenix", "Arizona"], ["America/Los_Angeles", "Pacific"], ["UTC", "UTC"],
];
const EAST = "America/New_York", WEST = "America/Los_Angeles";
export const GIVE_OR_TAKE = [
  [15, "15 seconds"], [60, "1 minute"], [300, "5 minutes"], [1800, "30 minutes"], [3600, "1 hour"], [10800, "3 hours"],
];

// Lengths, in minutes. README.md in visitors/ says where they come from.
export const SHORTEST = 15, GOOD = 40, LONGEST = 120;

// The public flight archive begins on FIRST_DAY and lacks one day (every day was looked up on 24 December 2026). A day
// appears there some hours after it has ended, UTC.
export const FIRST_DAY = "2023-03-10";
const MISSING = "2026-05-06";
// Stretches of an hour or more, UTC, in which it has almost nothing (flight-data/README.md; 2025 and 2026 were looked at).
const HOLES = [
  ["2026-01-23T23:00", "2026-01-24T00:00"], ["2026-03-07T14:30", "2026-03-07T15:30"], ["2026-05-04T22:40", "2026-05-07T18:10"],
  ["2026-08-01T15:40", "2026-08-02T02:30"], ["2026-08-09T12:20", "2026-08-09T18:00"], ["2026-08-12T20:30", "2026-08-13T07:20"],
  ["2026-08-19T14:30", "2026-08-19T15:30"],
].map(hole => hole.map(t => Date.parse(t + "Z")));
const LATE = 24 * 3600e3;                      // ms after a day's end until its flights are surely there

const DAY = 86400e3, pad = n => String(n).padStart(2, "0");
const iso = ms => new Date(ms).toISOString().slice(0, 19) + "Z";

// A clock time in a time zone as ms since 1970. A time that the clocks skip in spring counts as an hour later.
export function toUtc(date, time, zone) {
  const [y, m, d] = date.split("-").map(Number), [hour, minute, second = 0] = time.split(":").map(Number);
  const wanted = Date.UTC(y, m - 1, d, hour, minute, second);
  const clock = new Intl.DateTimeFormat("en-US", {timeZone: zone, hourCycle: "h23", year: "numeric", month: "numeric",
    day: "numeric", hour: "numeric", minute: "numeric", second: "numeric"});
  const shown = ms => {
    const p = Object.fromEntries(clock.formatToParts(ms).map(x => [x.type, Number(x.value)]));
    return Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute, p.second);
  };
  let at = wanted;
  for (let i = 0; i < 2; i++) at += wanted - shown(at);
  return at;
}

export function clockIn(ms, zone) {
  return new Intl.DateTimeFormat("en-US", {timeZone: zone, hour: "numeric", minute: "2-digit"}).format(ms);
}

const moment = (ms, zone) => new Intl.DateTimeFormat("en-US", {timeZone: zone, month: "long", day: "numeric", hour: "numeric", minute: "2-digit"}).format(ms);

// {date, time, tol, zone, seconds} as typed: time "" if unknown, tol in s, zone: the time's (without a time it doesn't
// matter), seconds: the recording's length or null.
// Returns {problem} or {request: {date, start, tol}, notes: [text, ...]}.
export function when({date, time, tol, zone, seconds}, now = Date.now()) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) return {problem: "Give the date on which it was recorded."};
  const notes = [];
  let from, to;
  if (time) {
    const start = toUtc(date, time, zone);
    [from, to] = [start - tol * 1000, start + tol * 1000];
  } else {                                     // any time that day, wherever it was: from the first midnight in the
    zone = EAST;                               // lower 48 states, which is the Eastern one, as far as that day's flights go
    from = toUtc(date, "00:00", EAST);
    to = Date.parse(date + "T00:00:00Z") + DAY;
  }
  const middle = (from + to) / 2, day = iso(middle).slice(0, 10), begins = Date.parse(day + "T00:00:00Z"), ends = begins + DAY;
  if (middle > now) return {problem: "That is in the future."};
  if (day < FIRST_DAY) return {problem: "The public flight records begin on 10 March 2023."};
  if (day === MISSING) return {problem: `The public flight records of ${day} (UTC) are missing, so nothing can be found for that day.`};
  if (ends + LATE > now) return {problem: `The flights of that day are published about a day later. Come back after ${new Date(ends + LATE).toLocaleDateString("en-US", {month: "long", day: "numeric"})}.`};
  if (!time) {
    notes.push(`Without a time, starts until ${clockIn(ends, EAST)} Eastern or ${clockIn(ends, WEST)} Pacific time are searched. Was it later that day? Then give a rough time.`);
  } else if (time && (from < begins || to > ends)) {
    const edge = from < begins ? begins : ends;
    notes.push(`Only starts ${from < begins ? "after" : "before"} ${clockIn(edge, zone)} can be searched: the flight records change to another day then.`);
  }
  // with a time the search uses the next day's flights too (flyby/run.py), once they are published
  const goesOn = time && ends + DAY + LATE <= now;
  if (time && !goesOn && seconds && to <= ends && from + seconds * 1000 > ends - 600e3) {
    notes.push(`Planes after ${clockIn(ends, zone)} can't be matched yet: their flights are published about a day later.`);
  }
  from = Math.max(from, begins), to = Math.min(to, ends);
  const over = Math.min(to + (seconds ?? 0) * 1000, goesOn ? ends + DAY : ends);   // when the recording has ended in any case
  for (const [a, b] of HOLES) {
    if (a >= over || b <= from) continue;
    const span = `from ${moment(a, zone)} to ${moment(b, zone)}${time ? "" : " Eastern time"}`;
    if (a <= from && b >= over) return {problem: `The public flight records have almost nothing ${span}, so nothing can be found for that time.`};
    notes.push(`The public flight records have almost nothing ${span}. Planes from then can't be matched.`);
  }
  return {request: {date: day, start: iso((from + to) / 2), tol: Math.round((to - from) / 2000)}, notes};
}

// Is the length all right? {problem} or {note}, or {} for the lengths it was tested with.
export function length(seconds) {
  const minutes = seconds / 60;
  if (minutes < SHORTEST) return {problem: `It is ${minutes < 1 ? "less than a minute" : `only ${Math.floor(minutes)} minute${minutes < 2 ? "" : "s"}`} long. ${SHORTEST} is the least, and ${GOOD} minutes to ${LONGEST / 60} hours work best.`};
  if (minutes > LONGEST + 0.5) return {note: `It is ${Math.floor(minutes)} minutes long. Only the first ${LONGEST / 60} hours are used.`};
  if (minutes < GOOD) return {note: `It is ${Math.floor(minutes)} minutes long. That is found less often than ${GOOD} minutes to ${LONGEST / 60} hours: fewer planes pass.`};
  return {};
}
