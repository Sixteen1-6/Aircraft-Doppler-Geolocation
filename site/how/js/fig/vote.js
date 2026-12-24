// One spot of the map inside a 24-hour clock. Every plane that passed the spot that day and could have drawn one of our lines
// votes for the moment at which the recording began. At a wrong spot the votes contradict each other. At the right one five
// planes say the same. All of it is worked out live, by the program's own measure (js/lib/flyby.js).
import {stage, watch, calm, C, text, line, dot, plane, pin} from '../lib/stage.js';
import {row, button, tries, says, tells, h} from '../lib/ui.js';
import {clamp, ease, mix, where, SOUND} from '../lib/physics.js';
import {scale} from '../lib/maps.js';
import {json} from '../lib/data.js';
import {flyby, START} from '../lib/flyby.js';
import {stamp} from '../stamps.js';
import {counter} from './vote-count.js';
import {layout, spot, turn, clock, DAY, NOON, CENTRE, WIDE} from './vote-clock.js';
import {beam, lens, told, several, FLY, BACK, TOLD} from './vote-panel.js';

const FIRST = [4000, 5500], ROOM = 6000;                      // m: where the microphone waits, and how far from the middle it can go
const FIVE = 5, WARM = 60;                                    // votes that open the lock; s from the right start that count as close to it
const GRID = 1000, OFF = [-150, -50], PACE = 45, AHEAD = 3;   // the computer's walk: m between spots, and beside the middle; ms a spot at least; spots asked for at once
const TAGS = [, [15, 20, 'left'], [-6, 30, 'center'], [-16, -6, 'right'], [15, 24, 'left'], [17, 19, 'left']];       // px: where the numbers of the five planes stand
const WALK = 'Let the computer walk the grid', ONE = 'One vote, step by step';

export default async function mount(root) {
  const [F, {land}] = await Promise.all([flyby(), json('planes.json')]), ask = counter(), ways = F.flights.map(f => F.way(f));
  const marks = new Map();                                    // a vote's name: the vote, and how it is drawn at this moment
  let L = null, mic = [...FIRST], now = null;                 // now: the votes where the microphone stands
  let mid = NOON, eye = NOON, aim = NOON;                     // the start that the best votes agree on; the middle of the lens; where its beam begins
  let locked = false, armed = true, flash = 1, hand = false;  // armed: the microphone may find the last metres by itself; hand: moved by the reader
  let story = null, peek = null, begun = calm.matches, hush = !begun;               // the vote that is told; the one pointed at; hush: no marks yet
  let walked = [], tried = [], job = 0, busy = false, more = false, rest = 0, flight = 0;

  const box = h('div');
  root.classList.add('hold');
  root.append(box);
  const s = stage(box, {ratio: 1.83, narrow: .6, draw, label: 'A map with a microphone inside a 24-hour clock.'});

  // ---- one picture
  function draw(g, w, hh, t, dt) {
    if (L?.w !== w || L.h !== hh) L = layout(w, hh, land, ways);
    const still = move(dt), {face, small} = L, n = now?.best.length || 0, on = story || peek && !job && {v: peek, age: 99};
    if (n > 1 && !on) beam(g, L, aim);
    g.drawImage(face.cv, face.x, face.y, face.side, face.side);
    g.save();
    g.beginPath(); g.arc(L.cx, L.cy, L.R, 0, 7); g.clip();
    ground(g, on);
    g.restore();
    rim(g, on);
    scale(g, L.v, 2000, small ? 14 : 20, small ? L.cy + L.R + 18 : hh - 20);
    if (on) told(g, L, F, on); else lens(g, L, F, {n, mid, eye, locked, flash, marks: [...marks.values()]});
    if (still && s.playing) s.pause();
  }
  /** Lets everything come a little closer to where it belongs. Says whether it is there. */
  function move(dt) {
    const q = calm.matches ? 1 : 1 - Math.exp(-dt * 13);
    let still = true;
    const near = (a, b) => { if (Math.abs(b - a) < .02) return b; still = false; return a + (b - a) * q; };
    if (story && begun) {
      story.age = calm.matches ? 99 : story.age + dt;
      if (story.first || story.age < TOLD) still = false;
      if (story.first && story.age > TOLD + 2) open(1.3);
    }
    if (flash < 1) { flash = calm.matches ? 1 : Math.min(1, flash + dt / 1.1); still = false; }
    for (const [name, m] of marks) {
      if (hush) break;
      if (m.wait > 0) { m.wait -= dt; still = false; continue; }
      const seen = m.row >= 0;
      m.long = near(m.long, m.to); m.base = near(m.base, m.up); m.show = near(m.show, seen ? 1 : 0); m.start = near(m.start, m.v.start);
      if (seen) m.y = near(m.y, m.row);
      if (!m.to && !m.long && !m.show) marks.delete(name);
    }
    eye = Math.abs(mid - eye) > 40 ? mid : near(eye, mid);
    aim = near(aim, aim + ((mid - aim + 1.5 * DAY) % DAY - DAY / 2));                 // the shorter way around
    return still;
  }

  function ground(g, on) {
    const {v, small} = L, X = v.X(mic[0]), Y = v.Y(mic[1]), side = GRID * v.k - 1;
    g.fillStyle = C.you;
    for (const {at: [e, n], sum} of walked) { g.globalAlpha = glow(sum); g.fillRect(v.X(e) - side / 2, v.Y(n) - side / 2, side, side); }
    for (const {at: [e, n], sum} of tried) { g.globalAlpha = .25 + .75 * glow(sum); dot(g, v.X(e), v.Y(n), 2 + 3 * glow(sum), C.you); }
    g.globalAlpha = 1;
    if (on) passing(g, on.v, 1, 100 * (1 - ease(clamp(on.age / FLY, 0, 1))));
    else for (const m of marks.values()) if (m.show > .05 && (m.row >= 0 || !job)) passing(g, m.v, m.show);
    if (flash < 1) for (const late of [0, .22]) if (flash > late) {
      const u = (flash - late) / (1 - late);
      g.globalAlpha = (1 - u) ** 1.5; dot(g, X, Y, 6 + (small ? 80 : 150) * ease(u), null, C.you); g.globalAlpha = 1;
    }
    pin(g, X, Y, {hollow: !locked, size: small ? .85 : 1});
  }
  const glow = sum => clamp((sum - 6) / 44, 0, 1) ** 1.2;
  /** The plane of a vote where it was nearest to the microphone, or `late` seconds earlier, with its way. */
  function passing(g, q, show, late = 0) {
    const {v, small} = L, way = ways[q.flight], t = q.at - q.near / SOUND, at = u => { const [e, n] = where(way, u); return [v.X(e), v.Y(n)]; };
    const [x, y] = at(t - late), [x2, y2] = at(t - late + 2), mine = F.flights[q.flight].line === q.line + 1 && F.lines[q.line].plane;
    g.save();
    g.globalAlpha = show;
    line(g, way.filter(p => Math.abs(p[0] - t) < 240).map(p => [v.X(p[1]), v.Y(p[2])]), {width: small ? 1.4 : 1.8});
    if (!late) line(g, [[v.X(mic[0]), v.Y(mic[1])], [x, y]], {color: C.you, width: 1.5, dash: [5, 5]});
    plane(g, x, y, Math.atan2(x2 - x, y - y2), {size: small ? 22 : 30});
    if (mine && now.best.length >= FIVE) { const [dx, dy, align] = TAGS[mine]; text(g, `plane ${mine}`, x + dx, y + dy, {size: small ? 12 : 14, bold: true, align, halo: C.bg}); }
    g.restore();
  }

  function rim(g, on) {
    const {R, per, foot, small} = L;
    for (const m of marks.values()) {
      const best = m.row >= 0 && !on, a = foot + m.base * per, b = a + Math.max(0, m.long * per - 1.5);
      if (b <= a) continue;
      line(g, [spot(L, m.start, a), spot(L, m.start, b)], {color: best ? C.you : C.know, width: best ? small ? 3 : 4 : small ? 1.4 : 2, alpha: on ? .3 : best ? 1 : locked ? .35 : .8});
    }
    const ring = small ? 5 : 7, arc = (from, to, color, alpha = 1) => {
      g.globalAlpha = alpha; g.strokeStyle = color; g.lineWidth = ring;
      g.beginPath(); g.arc(L.cx, L.cy, R + ring / 2, turn(from) - Math.PI / 2, turn(to) - Math.PI / 2); g.stroke();
      g.globalAlpha = 1;
    };
    if (flash < 1 && !on) { const far = ease(flash) * DAY / 2; arc(mid - far, mid + far, C.you, 1 - flash); }
    if (!on || on.age < FLY * .9) return;
    const near = F.lines[on.v.line].near, pass = on.v.start + near, back = ease(clamp((on.age - FLY) / BACK, 0, 1));
    arc(pass - near * back, pass, C.hear);
    plane(g, ...spot(L, pass, foot + (small ? 8 : 11)), turn(pass) + Math.PI / 2, {size: small ? 15 : 20});
    if (back === 1) line(g, [spot(L, on.v.start, R), spot(L, on.v.start, foot + Math.max(12, on.v.value * per))], {color: C.you, width: small ? 3 : 4});
  }

  // ---- the votes of the spot where the microphone stands
  const name = v => `${v.flight} ${v.line} ${Math.round(v.at / 400)}`;
  function take(a) {
    const was = now?.best.length || 0, here = new Set();
    now = a;
    for (const v of a.votes) {
      const id = name(v), m = marks.get(id) || {long: 0, base: 0, show: 0, y: 0, start: v.start};
      marks.set(id, Object.assign(m, {v, to: v.value, up: 0, row: -1}));
      here.add(id);
    }
    for (const [id, m] of marks) if (!here.has(id)) Object.assign(m, {to: 0, up: 0, row: -1});
    const best = a.best.map(i => marks.get(name(a.votes[i]))).sort((p, q) => p.v.at - q.v.at);
    let up = 0;
    best.forEach((m, i) => { m.up = up; up += m.v.value; m.row = i; if (m.show < .05) { m.y = i; m.start = m.v.start; } });
    if (best.length) mid = best.reduce((x, m) => x + m.v.start, 0) / best.length;
    if (best.length < FIVE) { locked = false; armed = true; }
    if (hand && best.length >= FIVE && was < FIVE) setTimeout(() => { if (now.best.length >= FIVE) stamp('vote'); }, 500);
    tell();
    s.play();
  }
  /** Counts where the microphone stands, and again while it moves. Then, if five agree, it finds the last metres by itself. */
  async function look(pause = 250) {
    clearTimeout(rest);
    if (busy) { more = true; return; }
    busy = true;
    do {
      more = false;
      const at = [...mic], a = await ask(at);
      if (job) break;
      if (hand) { tried.push({at, sum: a.sum}); if (tried.length > 240) tried.shift(); }
      take(a);
    } while (more);
    busy = false;
    if (!job && armed) rest = setTimeout(settle, pause);
  }
  /** Five agree: the last metres as in the program, to where the curves lie best on their lines. */
  function settle() {
    if (now.best.length < FIVE || !armed) return;
    if (grip.held) { rest = setTimeout(settle, 200); return; }
    armed = false;
    fly(F.settle(mic, mid).at(-1).pin, 420, async () => { await look(); locked = true; flash = 0; if (hand) navigator.vibrate?.(14); tell(); s.play(); });
  }

  // ---- moving
  function fly(to, ms, done = () => {}) {
    cancelAnimationFrame(flight);
    const from = [...mic], t0 = performance.now(), go = t => {
      const u = calm.matches ? 1 : clamp((t - t0) / ms, 0, 1);
      mic = from.map((a, i) => mix(a, to[i], ease(u)));
      s.redraw();
      if (u < 1) flight = requestAnimationFrame(go); else done();
    };
    flight = requestAnimationFrame(go);
  }
  /** Back to all votes, whatever is on. The marks appear one after the other, within so many seconds. */
  function open(sweep = 0) {
    if (hush) for (const m of marks.values()) m.wait = sweep * ((m.v.start - NOON + DAY) % DAY) / DAY;
    hush = false; begun = true; story = peek = null; job = 0;
    cancelAnimationFrame(flight);
    walk.textContent = WALK; one.textContent = ONE;
    tell();
  }
  function put(e, n, pause) {                                 // the microphone, by hand, inside the clock
    const d = [e - CENTRE[0], n - CENTRE[1]], part = Math.min(1, ROOM / Math.hypot(...d));
    hand = true; armed = true; locked = false;
    open();
    mic = d.map((x, i) => CENTRE[i] + x * part);
    look(pause);
  }
  const up = () => L.small ? 20 : 23;                         // px from the tip of the pin to the middle of its head
  const grip = s.handle({
    at: () => L ? [L.v.X(mic[0]), L.v.Y(mic[1]) - up()] : [0, 0], label: 'Microphone', hint: true, size: 52,
    value: () => now ? `${several(now.best.length)} agree` : '',
    move: (x, y) => put(L.v.E(x), L.v.N(y + up())),
    nudge: (dx, dy, big) => put(mic[0] + dx * (big ? 1000 : 200), mic[1] - dy * (big ? 1000 : 200), 1500),
  });

  // ---- one vote: told step by step, or pointed at on the rim
  const outside = (x, y) => Math.hypot(x - L.cx, y - L.cy) - L.R;                    // px beyond the rim, minus: on the map
  function pick(x, y) {
    const r = outside(x, y);
    if (!now || hush || r < -4 || r > (L.small ? 34 : 60)) return null;
    const all = now.votes.map(v => { const [a, b] = spot(L, v.start, r + L.R); return {v, d: Math.hypot(a - x, b - y) - v.value * .2}; });
    return all.reduce((a, b) => b.d < a.d ? b : a, {v: null, d: 13}).v;
  }
  const tale = (v, first = false) => { story = {v, age: 0, first}; one.textContent = first ? ONE : 'Back to all votes'; tell(); s.play(); };
  /** Votes that make a good story: the plane passes on the map, not under the pin, and the line falls late enough in the hour. */
  const good = () => now.votes.filter(v => {
    const [e, n] = where(ways[v.flight], v.at - v.near / SOUND), far = Math.hypot(e - mic[0], n - mic[1]);
    return far > 800 && far < 5000 && F.lines[v.line].near > 900 && Math.hypot(e - CENTRE[0], n - CENTRE[1]) < WIDE * .8 && !/unknown/.test(F.flights[v.flight].type);
  });
  s.hover((x, y) => { peek = x === null || job || story ? null : pick(x, y); });
  s.tap((x, y) => {
    if (outside(x, y) < -4) { const to = [L.v.E(x), L.v.N(y)]; open(); fly(to, 260, () => put(...to)); return; }
    const v = pick(x, y);
    if (v) tale(v);
  });

  // ---- the computer's turn
  async function go() {
    if (job) { open(); look(); return; }
    open();
    clearTimeout(rest);
    const id = job = performance.now(), ahead = [], spots = [];
    walk.textContent = 'Stop';
    walked = []; tried = []; hand = false; locked = false;
    for (let j = 6; j >= -6; j--) for (let i = -6; i <= 6; i++) {
      const at = [(j % 2 ? -i : i) * GRID + OFF[0], j * GRID + OFF[1]];
      if (Math.hypot(...at) <= WIDE - 700) spots.push(at.map((x, k) => CENTRE[k] + x));
    }
    for (let i = 0; i < spots.length; i++) {
      while (ahead.length < AHEAD && i + ahead.length < spots.length) ahead.push(ask(spots[i + ahead.length]));
      const pause = new Promise(r => setTimeout(r, PACE)), a = await ahead.shift();
      await pause;
      if (job !== id) return;
      mic = spots[i];
      walked.push({at: mic, sum: a.sum});
      take(a);
    }
    const best = walked.reduce((a, b) => b.sum > a.sum ? b : a);
    job = 0;
    walk.textContent = WALK;
    fly(best.at, 700, () => { armed = true; look(400); });
  }

  // ---- words
  const say = says(), walk = button(WALK, go, {main: true});
  const another = () => {                                     // the first of the tries: a vote to tell, or back to all of them
    const back = story && !story.first, all = good();
    open();
    if (!back && all.length) tale(all[Math.floor(Math.random() * all.length)]);
  };
  const north = () => { open(); hand = false; locked = false; fly([0, 1000], 500, look); };
  const list = tries([[ONE, another], ['A kilometre north of the right place', north]]), one = list.querySelector('button');
  function tell() {
    const n = now?.best.length || 0, all = now?.votes.length, starts = n ? now.best.map(i => now.votes[i].start) : [0], apart = Math.max(...starts) - Math.min(...starts);
    if (story) say.set('A plane passes, and the program works out what a microphone here would have heard of it. If that looks like one of our lines, the plane votes.');
    else if (job) say.set('The computer asks at one spot after the other. The brighter the square, the more its votes agree.');
    else if (locked) say.set(`${walked.length && !hand ? `The brightest of ${walked.length} spots. ` : ''}Five different planes say the same, within ${Math.ceil(apart)} seconds: the recording began at ${clock(mid)}. This is the place.`);
    else if (n >= FIVE) say.set('Five planes agree. Let go, and the microphone finds the last few metres by itself.');
    else if (n > 1 && Math.abs(mid - START) < WARM) say.set(`You are close. ${several(n)} agree, but their votes are still ${Math.max(2, Math.round(apart))} seconds apart. Move a little, and watch them.`);
    else if (n > 1) say.set(`${all} votes at this spot, all over the day. ${several(n)} agree, but only by accident.`);
    else say.set(`${all || 'No'} votes at this spot, all over the day. No two of them agree.`);
    s.say(`A map with a microphone inside a 24-hour clock with ${all || 'no'} marks on its rim. ${say.textContent}`);
  }
  root.append(tells(say), row(walk), list,
    h('figcaption', {}, 'Each mark on the rim is one vote. The longer it is, the better the plane’s curve fits the line. Point at a mark or tap it to see where it comes from. '
      + 'Votes agree when they lie at most 14 seconds apart: the light band under the lens. Real flights: all that came within 14 km of the microphone that day, jets left out.'));
  await look();
  if (hush) tale(good().sort((a, b) => b.value - a.value)[0], true);
  const seen = watch(box, -200, on => { if (on) { seen.disconnect(); begun = true; s.play(); } });
}
