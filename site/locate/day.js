// The day of the recording as a ribbon from midnight to midnight: the sky, how many small planes are in the air at each
// hour, and the recording, which can be moved to its place.
import {stage, C, text, dot, tip} from '../how/js/lib/stage.js';
import {clamp, mix} from '../how/js/lib/physics.js';
import {json} from '../how/js/lib/data.js';
import {clockIn, toUtc, ZONES} from './when.js';

const HOURS = 3600e3, RAD = Math.PI / 180, UNKNOWN = 2700;     // ms; s: the length drawn before a recording is chosen
const MIDDLE = {'America/New_York': [40, -77], 'America/Chicago': [39, -92], 'America/Denver': [40, -106], 'America/Phoenix': [33.5, -112], 'America/Los_Angeles': [38, -121], UTC: [39, -96]};

/** The sine of the sun's height at a moment (ms since 1970) and a place. */
export function sun(ms, [lat, lon]) {
  const n = ms / 86400e3 - 10957.5, g = (357.528 + .9856003 * n) * RAD, L = 280.46 + .9856474 * n, l = (L + 1.915 * Math.sin(g) + .02 * Math.sin(2 * g)) * RAD, e = 23.439 * RAD;
  const up = Math.asin(Math.sin(e) * Math.sin(l)), across = Math.atan2(Math.cos(e) * Math.sin(l), Math.cos(l)), hour = ((18.697374558 + 24.06570982441908 * n) * 15 + lon) * RAD - across;
  return Math.sin(lat * RAD) * Math.sin(up) + Math.cos(lat * RAD) * Math.cos(up) * Math.cos(hour);
}
const SKY = [[-.25, 5, 21, 45], [-.1, 14, 44, 88], [0, 60, 92, 150], [.12, 82, 134, 199], [.5, 104, 162, 224]];
const shade = s => { let i = 1; while (i < SKY.length - 1 && SKY[i][0] < s) i++; const a = SKY[i - 1], b = SKY[i], u = clamp((s - a[0]) / (b[0] - a[0]), 0, 1); return `rgb(${[1, 2, 3].map(k => Math.round(mix(a[k], b[k], u))).join()})`; };
const after = date => new Date(Date.parse(`${date}T00:00:00Z`) + 86400e3).toISOString().slice(0, 10);

/** changed('HH:MM') is called when the recording is moved. set({date, zone, time, seconds, search}): what is known now;
 *  search: [from, to] in ms, the starts that will be searched, or null. */
export function ribbon(host, {changed}) {
  let now = {date: '2026-09-08', zone: 'America/New_York', time: '', seconds: null, search: null}, from, to, air = null, over = null;
  json('day.json').then(d => { air = d.air.propeller.map((n, i) => n + d.air.helicopter[i]); s.redraw(); }, () => {});
  const L = 14, X = ms => L + (ms - from) / (to - from) * (s.w - 2 * L), T = x => from + clamp((x - L) / (s.w - 2 * L), 0, 1) * (to - from);
  const zoneName = () => ZONES.find(([z]) => z === now.zone)[1];
  const planes = ms => air ? air[Math.floor((ms % 86400e3 + 86400e3) % 86400e3 / 600e3)] : 0;
  const start = () => now.time ? toUtc(now.date, now.time, now.zone) : (from + to) / 2, long = () => (now.seconds || UNKNOWN) * 1000;
  const s = stage(host, {ratio: 4.6, narrow: 1.75, label: '', draw(g, w, h) {
    const top = 44, base = h - 34, r = (Math.min(devicePixelRatio || 1, 2) * w) | 0;
    for (let i = 0; i < r; i += 3) { g.fillStyle = shade(sun(T(i / r * w), MIDDLE[now.zone])); g.fillRect(i / r * w, 0, 3 / r * w + 1, h); }
    if (air) {                                                 // the small planes that are in the air, as a skyline
      const most = Math.max(...air), H = (base - top) * .62;
      g.fillStyle = '#05152db0';
      g.beginPath(); g.moveTo(L, base);
      for (let x = L; x <= w - L; x += 2) g.lineTo(x, base - planes(T(x)) / most * H);
      g.lineTo(w - L, base); g.closePath(); g.fill();
    }
    if (air) text(g, 'small planes in the air, hour by hour', w < 560 ? w - L - 4 : X(from + 15 * HOURS), base - 10, {size: 12, color: C.soft, align: w < 560 ? 'right' : 'center'});
    g.fillStyle = '#05152d'; g.fillRect(0, base, w, h - base);
    const step = w < 560 ? 6 : 3;
    for (let i = 0; i <= 24; i += step) {
      const ms = i === 24 ? to : toUtc(now.date, `${i}:00`, now.zone);
      text(g, clockIn(ms, now.zone).replace(':00', '') + (i === 12 ? ` ${zoneName()}` : ''), clamp(X(ms), L, w - L), h - 12, {size: 12, color: C.soft, align: i === 0 ? 'left' : i === 24 ? 'right' : 'center'});
      if (i % 24) { g.fillStyle = '#ffffff30'; g.fillRect(X(ms), base - 5, 1, 5); }
    }
    if (now.search) {
      const a = Math.max(L, X(now.search[0])), b = Math.min(w - L, X(now.search[1]));
      g.fillStyle = '#ff6aa940'; g.fillRect(a, top, Math.max(2, b - a), base - top);
      g.fillStyle = C.you; for (const x of [a, b]) g.fillRect(x - .75, top, 1.5, base - top);
      const words = now.time ? 'starts that are searched' : 'any start in here is searched', wide = b - a > 210;
      text(g, words, wide ? (a + b) / 2 : a > w / 2 ? a - 8 : b + 8, top + 56, {size: 13, align: wide ? 'center' : a > w / 2 ? 'right' : 'left', halo: '#05152d80'});
    }
    const x = X(start()), W = Math.max(6, long() / (to - from) * (w - 2 * L)), y = top + 8;
    g.globalAlpha = now.time ? 1 : .55;
    g.fillStyle = C.you; g.beginPath(); g.roundRect(x, y, Math.min(W, w - x), 26, 4); g.fill();
    g.strokeStyle = '#05152d'; g.lineWidth = 1;
    for (let q = x + 5; q < Math.min(x + W, w) - 3; q += 4) { const a = 3 + 7 * Math.abs(Math.sin(q * 1.7) * Math.cos(q * .37)); g.beginPath(); g.moveTo(q, y + 13 - a); g.lineTo(q, y + 13 + a); g.stroke(); }
    g.globalAlpha = 1;
    text(g, now.time ? clockIn(start(), now.zone) : 'Your recording: when?', clamp(x, L, w - (now.time ? 80 : 190)), top - 8, {size: 16, head: true, halo: '#05152d66'});
    if (over && over[1] > top && over[1] < base && air) tip(g, `${clockIn(T(over[0]), now.zone)}: about ${(Math.round(planes(T(over[0])) / 100) * 100).toLocaleString('en-US')}\nsmall planes in the air`, ...over, {w});
  }});
  s.hover((x, y) => { over = x === null || grip.held ? null : [x, y]; });
  const hhmm = ms => new Intl.DateTimeFormat('en-GB', {timeZone: now.zone, hour: '2-digit', minute: '2-digit', hourCycle: 'h23'}).format(ms);
  const put = (ms, step) => changed(hhmm(clamp(Math.round(ms / step) * step, from, to - 60e3)));
  const middle = () => Math.min(long() / (to - from) * (s.w - 2 * L), 60) / 2;
  limits();
  const grip = s.handle({at: () => [X(start()) + middle(), 65], move: x => { over = null; put(T(x - middle()), 300e3); }, nudge: (dx, dy, big) => put(start() + (dx - dy) * (big ? 900e3 : 60e3), 60e3),
    label: 'Start of the recording', value: () => now.time ? clockIn(start(), now.zone) : 'not known', hint: true, cursor: 'ew-resize'});
  function limits() { from = toUtc(now.date, '00:00', now.zone); to = toUtc(after(now.date), '00:00', now.zone); }
  return {
    set(next) {
      now = {...now, ...next};
      now.date ||= '2026-09-08';
      limits();
      s.say(`The day from midnight to midnight, ${zoneName()} time. ${now.time ? `The recording starts at ${clockIn(start(), now.zone)}.` : 'The start is not known.'} Small planes fly mostly by day: about ${Math.round(planes(from + 14 * HOURS) / 100) * 100} at 2 PM, ${Math.round(planes(from + 3 * HOURS) / 100) * 100} at 3 AM.`);
      s.redraw();
    },
  };
}
