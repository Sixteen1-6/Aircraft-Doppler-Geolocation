// What the visitor knows about the time, as the search needs it: a UTC date, and which starts are possible.

export const ZONES = [
  ["America/New_York", "Eastern"], ["America/Chicago", "Central"], ["America/Denver", "Mountain"],
  ["America/Phoenix", "Arizona"], ["America/Los_Angeles", "Pacific"], ["UTC", "UTC"],
];
export const GIVE_OR_TAKE = [
  [15, "15 seconds"], [60, "1 minute"], [300, "5 minutes"], [1800, "30 minutes"], [3600, "1 hour"], [10800, "3 hours"],
];

// Lengths, in minutes. README.md in visitors/ says where they come from.
export const SHORTEST = 10, GOOD = 25, LONGEST = 60;

// The public flight archive begins on FIRST_DAY and has these holes (looked up on 24 December 2026), among them the last
// day of every year. A day appears there some hours after it has ended, UTC.
export const FIRST_DAY = "2023-03-10";
const missing = day => day.endsWith("-12-31") || day === "2026-05-06" || (day >= "2025-05-28" && day <= "2025-06-10");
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

// {date, time, tol, zone, seconds} as typed: time "" if unknown, tol in s, seconds: the recording's length or null.
// Returns {problem} or {request: {date, start, tol}, notes: [text, ...]}.
export function when({date, time, tol, zone, seconds}, now = Date.now()) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) return {problem: "Give the date on which it was recorded."};
  const midnight = toUtc(date, "00:00", zone), notes = [];
  let from, to;
  if (time) {
    const start = toUtc(date, time, zone);
    [from, to] = [start - tol * 1000, start + tol * 1000];
  } else {                                     // any time that day, as far as that day's flights go
    from = midnight;
    to = Math.min(toUtc(date, "23:59:59", zone) + 1000, Date.parse(date + "T00:00:00Z") + DAY);
  }
  const middle = (from + to) / 2, day = iso(middle).slice(0, 10), begins = Date.parse(day + "T00:00:00Z"), ends = begins + DAY;
  if (middle > now) return {problem: "That is in the future."};
  if (day < FIRST_DAY) return {problem: "The public flight records begin on 10 March 2023."};
  if (missing(day)) return {problem: `The public flight records of ${day} (UTC) are missing, so nothing can be found for that day.`};
  if (ends + LATE > now) return {problem: `The flights of that day are published about a day later. Come back after ${new Date(ends + LATE).toLocaleDateString("en-US", {month: "long", day: "numeric"})}.`};
  if (!time && to < toUtc(date, "23:59:59", zone)) {
    notes.push(`Without a time, starts from midnight to ${clockIn(ends, zone)} are searched. Was it later in the evening? Then give a rough time.`);
  } else if (time && (from < begins || to > ends)) {
    const edge = from < begins ? begins : ends;
    notes.push(`Only starts ${from < begins ? "after" : "before"} ${clockIn(edge, zone)} can be searched: the flight records change to another day then.`);
  }
  if (time && seconds && to <= ends && from + seconds * 1000 > ends - 600e3) {
    notes.push(`Planes after ${clockIn(ends, zone)} can't be matched: the flight records of the day end then.`);
  }
  from = Math.max(from, begins), to = Math.min(to, ends);
  return {request: {date: day, start: iso((from + to) / 2), tol: Math.round((to - from) / 2000)}, notes};
}

// Is the length all right? {problem} or {note}, or {} for the lengths it was tested with.
export function length(seconds) {
  const minutes = seconds / 60;
  if (minutes < SHORTEST) return {problem: `It is ${minutes < 1 ? "less than a minute" : `only ${Math.floor(minutes)} minute${minutes < 2 ? "" : "s"}`} long. At least ${SHORTEST} are needed for two planes to pass, and ${GOOD} to ${LONGEST} work best.`};
  if (minutes > LONGEST + 0.5) return {note: `It is ${Math.floor(minutes)} minutes long. Only the first ${LONGEST} are used.`};
  if (minutes < GOOD) return {note: `It is ${Math.floor(minutes)} minutes long. That can work, but ${GOOD} to ${LONGEST} minutes work far better.`};
  return {};
}
