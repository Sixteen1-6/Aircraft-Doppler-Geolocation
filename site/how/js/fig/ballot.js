// Why votes and not pairs: the same votes on two clocks, and a race at equal pace. On the left every vote is compared with every other one,
// on the right only with the next one on the rim. Both find the same five planes.
import {stage, watch, calm, C, text, line, dot} from '../lib/stage.js';
import {row, button, slider, says, tells, h} from '../lib/ui.js';
import {clamp, random} from '../lib/physics.js';
import {FOUND} from '../lib/flyby.js';
import {counter} from './vote-count.js';
import {turn} from './vote-clock.js';

const AGREE = 14;                                             // s: votes this close agree
const PACE = 40, LONGEST = 20;                                // comparisons a second on both sides, more if the left one would take longer than this, s
const thousands = n => n.toLocaleString('en-US');

export default async function mount(root) {
  const {votes, best} = await counter()(FOUND.pin), draws = random(12), five = best.map(i => votes[i]);
  const others = votes.filter(v => !five.includes(v)).map(v => [draws(), v]).sort((a, b) => a[0] - b[0]).map(([, v]) => v);
  let list = [], looks = [], pairs = 0, age = 0, L = null, web = null;                 // looks: the comparisons on the right; web: those on the left as far as they are drawn

  const box = h('div');
  root.append(box);
  const s = stage(box, {ratio: 2.5, narrow: 1.56, draw, label: 'Two clocks with the same votes on their rims.'});

  /** n votes on both rims, the five that agree among them. */
  function choose(n) {
    list = [...five, ...others.slice(0, n - five.length)].sort((a, b) => a.start - b.start);
    pairs = n * (n - 1) / 2;
    looks = [];
    for (let i = 0; i < n - 1; i++) for (let j = i + 1; j < n; j++) { const hit = list[j].start - list[i].start <= AGREE; looks.push({i, j, hit}); if (!hit) break; }
    age = 99; web = null;
    tell();
    s.redraw();
  }
  const pace = () => Math.max(PACE, pairs / LONGEST);
  const race = () => { age = 0; web = null; tell(); s.play(); };

  function layout(w, hh) {
    const small = w < 560, top = small ? 56 : 58, R = small ? Math.min(w / 4 - 21, (hh - top) / 2 - 14) : Math.min((hh - top) / 2 - 30, w / 4 - 60), cy = top + (hh - top) / 2 - (small ? 4 : 2);
    return {w, h: hh, small, R, cy, x: [w * (small ? .255 : .27), w * (small ? .745 : .73)], foot: small ? 22 : 34};
  }
  const spot = (side, v, r) => { const a = turn(v.start); return [L.x[side] + Math.sin(a) * r, L.cy - Math.cos(a) * r]; };

  function draw(g, w, hh, t, dt) {
    if (L?.w !== w || L.h !== hh) { L = layout(w, hh); web = null; }
    const before = age;
    age += dt;
    const done = Math.floor(age * pace()), left = Math.min(done, pairs), right = Math.min(done, looks.length);
    clockFace(g, 0, left, ['Every vote', 'with every other'], left === pairs);
    clockFace(g, 1, right, ['Every vote', 'with the next one'], right === looks.length);
    if ([looks.length, pairs].some(n => before * pace() < n && age * pace() >= n)) tell();
    if (left === pairs && s.playing) s.pause();
  }
  function clockFace(g, side, done, title, ready) {
    const {R, cy, small, foot} = L, x = L.x[side];
    (small ? title : [title.join(' ')]).forEach((words, i) => text(g, words, x, foot + i * 17, {size: small ? 13 : 18, bold: true, align: 'center'}));
    g.beginPath(); g.arc(x, cy, R, 0, 7); g.fillStyle = C.sea; g.fill();
    if (side) hops(g, done); else g.drawImage(threads(done), 0, 0, L.w, L.h);
    dot(g, x, cy, R, null, C.hearDim);
    for (const v of list) {
      const found = five.includes(v) && ready;
      line(g, [spot(side, v, R + 2), spot(side, v, R + (small ? 7 : 11) + (found ? 4 : 0))], {color: found ? C.you : C.know, width: found ? 3 : small ? 1.4 : 2, alpha: found ? 1 : .85});
    }
    g.globalAlpha = .82; dot(g, x, cy, Math.max(42, R * .46), C.bg); g.globalAlpha = 1;
    const size = small ? 12 : 15;
    text(g, thousands(done), x, cy + (small ? 0 : 4), {size: small ? 21 : 38, head: true, align: 'center'});
    text(g, 'comparisons', x, cy + size + (small ? 3 : 10), {size, align: 'center', color: C.soft});
    if (ready) text(g, 'five found', x, cy + 2 * size + (small ? 7 : 18), {size, bold: true, align: 'center', color: C.you});
  }
  /** Left: a thread for every pair, on a canvas that keeps them. */
  function threads(done) {
    const px = Math.min(2, devicePixelRatio || 1);
    if (!web) {
      const cv = document.createElement('canvas');
      cv.width = Math.round(L.w * px); cv.height = Math.round(L.h * px);
      web = {cv, n: 0, i: 0, j: 1};
      cv.getContext('2d').scale(px, px);
    }
    const g = web.cv.getContext('2d');
    g.strokeStyle = C.know; g.lineWidth = .8; g.globalAlpha = clamp((L.small ? 5 : 8) / list.length, .03, .3);
    for (; web.n < done; web.n++) {
      g.beginPath(); g.moveTo(...spot(0, list[web.i], L.R)); g.lineTo(...spot(0, list[web.j], L.R)); g.stroke();
      if (++web.j === list.length) { web.i++; web.j = web.i + 1; }
    }
    return web.cv;
  }
  /** Right: a hop along the rim from each vote to the next. */
  function hops(g, done) {
    const {R, cy, small} = L, r = R - (small ? 7 : 11);
    for (const {i, j, hit} of looks.slice(0, done)) if (!hit) {
      const a = turn(list[i].start) - Math.PI / 2, b = turn(list[j].start) - Math.PI / 2, gap = Math.min(.02, (b - a) / 4);
      g.strokeStyle = C.know; g.globalAlpha = .6; g.lineWidth = small ? 1.4 : 2;
      g.beginPath(); g.arc(L.x[1], cy, r, a + gap, b - gap); g.stroke();
    }
    g.globalAlpha = 1;
  }

  const say = says(), many = slider({label: 'Votes on the rim', min: 10, max: votes.length, step: 1, value: 40, write: n => `${n}`, change: choose});
  function tell() {
    const n = list.length, going = age * pace() < pairs, half = age * pace() >= looks.length;
    say.set(!going ? `${n} votes make ${thousands(pairs)} pairs. In order of time, ${looks.length} comparisons will do. Both ways find the same five planes.`
      : half ? 'The right side has found the five planes that agree. The left side goes on comparing.' : 'Both sides compare at the same pace.');
    s.say(`Two clocks with the same ${n} votes on their rims. ${say.textContent}`);
  }
  choose(40);
  root.append(tells(say), row(button('Start the race', race, {main: true}), many),
    h('figcaption', {}, 'Real votes at the place that the program found, picked at random, with the five that agree among them. Putting them in order is not counted here.'));
  if (calm.matches) return;
  age = 0; tell();
  const seen = watch(box, -120, on => { if (on) { seen.disconnect(); race(); } });
}
