// Chapter "country": what stands beside the clock. Either a lens on the votes that agree best, or how one vote comes about.
import {C, FONT, text, line} from '../lib/stage.js';
import {clamp} from '../lib/physics.js';
import {clock, into, spot, LANES} from './vote-clock.js';

export const FLY = 1.7, BACK = 1.2, TOLD = 3.6;               // s: one vote told: the plane comes, the clock goes back, all is said
const LENS = 30, AGREE = 14;                                  // s: what the lens shows, and how far apart votes may be that agree
const COUNT = ['No two', 'One', 'Two', 'Three', 'Four', 'Five', 'Six'];
/** 3 is "Three planes", or "Three" and any other word. */
export const several = (n, what = 'planes') => `${COUNT[n] ?? n} ${what}`;

/** The first of the words that fits into w pixels. If none does, the last one is squeezed. */
function fitting(g, words, x, y, w, style) {
  g.font = `${style.bold ? 700 : 400} ${style.size}px ${FONT}`;
  const str = words.find(s => g.measureText(s).width <= w) ?? words.at(-1);
  g.save();
  g.translate(x, y); g.scale(Math.min(1, w / g.measureText(str).width), 1);
  text(g, str, 0, 0, style);
  g.restore();
}
/** Words of several colours, one behind the other: [['12:59', C.hear], …]. */
function chain(g, parts, x, y, w, size) {
  g.font = `400 ${size}px ${FONT}`;
  const all = g.measureText(parts.map(([s]) => s).join('')).width;
  g.save();
  g.translate(x, y); g.scale(Math.min(1, w / all), 1);
  parts.reduce((at, [s, color]) => at + text(g, s, at, 0, {size, color}), 0);
  g.restore();
}
/** What a vote says, in whole seconds, so that the subtraction comes out right: [when the plane passed, how far into the recording, the start]. */
const sum = (F, v) => { const near = Math.round(F.lines[v.line].near), start = Math.round(v.start); return [start + near, near, start]; };
/** Who voted, in long and in short. */
function who(F, v) {
  const {type, line: own} = F.flights[v.flight], short = type.replace(/ (helicopter|of the 1940s)$/, ''), {plane} = F.lines[v.line];
  return own === v.line + 1 ? [`Plane ${plane}, ${type}`, `Plane ${plane}, ${short}`] : [type, short].map(s => s[0].toUpperCase() + s.slice(1));
}

/** From the time t on the rim to the lens that magnifies it. Drawn before the clock, which covers what lies behind it. */
export function beam(g, L, t) {
  const {x, y, w, h} = L.box, ends = L.small ? [[x, y], [x + w, y]] : [[x, y], [x, y + h]], from = spot(L, t, L.foot);
  g.fillStyle = '#ffffff10';
  g.beginPath();
  for (const p of [from, ...ends]) g.lineTo(...p);
  g.fill();
  for (const p of ends) line(g, [from, p], {width: 1, alpha: .28});
}

/** The votes that agree best, a lane for each plane. n: how many; mid: their start; eye: the middle of the lens. */
export function lens(g, L, F, {n, mid, eye, locked, flash, marks}) {
  const {small, P, box: {x, y, w, h}} = L, X = t => x + w / 2 + (t - eye) / LENS * w, ink = locked ? C.you : C.ink;
  text(g, n > 1 ? `${several(n)} agree` : 'No two planes agree', P.x, P.top, {size: small ? 21 : 32, head: true, color: ink});
  const style = {size: small ? 14 : 17, bold: true, color: C.you};
  if (n > 1 && small) text(g, clock(mid), P.x + P.w, P.top, {...style, align: 'right'});
  else if (n > 1) text(g, `that it began at ${clock(mid)}`, P.x, P.top + 28, style);
  g.save();
  g.beginPath(); g.roundRect(x, y, w, h, 4); g.clip();
  g.fillStyle = C.lift; g.fillRect(x, y, w, h);
  if (n > 1) { g.fillStyle = '#ffffff16'; g.fillRect(X(mid - AGREE / 2), y, AGREE / LENS * w, h); }
  for (let i = 1; i < LANES; i++) line(g, [[x, y + i * P.high], [x + w, y + i * P.high]], {color: C.line, width: 1});
  if (locked && flash < 1) { g.globalAlpha = .7 * (1 - flash); g.fillStyle = C.you; g.fillRect(X(mid) - 12, y, 24, h * Math.min(1, flash * 4)); g.globalAlpha = 1; }
  const wide = small ? 4 : 6;
  for (const m of marks) if (m.show > .02) {
    g.globalAlpha = m.show; g.fillStyle = C.you;
    g.fillRect(X(m.start) - wide / 2, y + m.y * P.high + 1, wide, P.high - 2);
  }
  g.restore();
  g.strokeStyle = C.line; g.lineWidth = 1;
  g.beginPath(); g.roundRect(x, y, w, h, 4); g.stroke();
  text(g, `${LENS} seconds${w < 150 ? '' : ' of the rim'}`, x + w / 2, y + h + (small ? 16 : 22), {size: small ? 12 : 14, color: C.soft, align: 'center'});
  const tx = x + w + (small ? 10 : 20), tw = P.x + P.w - tx, size = small ? 12 : clamp(tw / 16, 12, 15);
  for (const m of marks) if (m.row >= 0 && m.show > .02) {            // names that leave go at once: the next ones stand in the same lanes
    const mid = y + (m.y + .5) * P.high, [pass, near, start] = sum(F, m.v);
    g.globalAlpha = m.show;
    fitting(g, who(F, m.v), tx, mid - size * .3, tw, {size, bold: true});
    chain(g, [[clock(pass, false), C.know], [' − ', C.soft], [into(near), C.hear], [' = ', C.soft], [clock(start, false), C.you]], tx, mid + size * 1.15, tw, size);
    g.globalAlpha = 1;
  }
}

/** One vote as a subtraction, line by line, age seconds after it began to be told. */
export function told(g, L, F, {v, age}) {
  const {small, P, box} = L, [pass, near, start] = sum(F, v), {type} = F.flights[v.flight], size = small ? 19 : clamp(P.w / 15.5, 17, 28), step = small ? 46 : 78;
  text(g, 'How one vote comes about', P.x, P.top, {size: small ? 21 : clamp(P.w / 13, 22, 32), head: true});
  g.font = `700 ${size}px ${FONT}`;
  const edge = P.x + g.measureText('12:58:00 pm').width, after = g.measureText(' pm').width, base = box.y + (small ? 30 : 48);
  const tx = edge + (small ? 14 : 22), tw = P.x + P.w - tx, words = clamp(tw / 11, 13, 16);
  const say = (i, number, both, color, from) => {
    if (age < from) return;
    const y = base + step * i + (i > 1 ? 8 : 0);
    g.globalAlpha = clamp((age - from) / .35, 0, 1);
    text(g, number, edge - (/m$/.test(number) ? 0 : after), y, {size, bold: true, color, align: 'right'});
    both.forEach((w, j) => fitting(g, [w], tx, y - size * .36 + (j - .5) * words * 1.32, tw, {size: words, base: 'middle'}));
    g.globalAlpha = 1;
  };
  say(0, clock(pass), [`${/^[aeiou]/i.test(type) ? 'an' : 'a'} ${type}`, 'passes here'], C.know, FLY * .7);
  say(1, `− ${into(near)}`, ['into the recording,', 'one of our lines falls'], C.hear, FLY + .3);
  if (age > FLY + BACK) line(g, [[P.x, base + step + (small ? 16 : 28)], [edge, base + step + (small ? 16 : 28)]], {width: 1.5});
  say(2, clock(start), ['the recording began,', 'if it drew that line'], C.you, FLY + BACK);
}
