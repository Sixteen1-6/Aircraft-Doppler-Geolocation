// The ten places of the whole country that earned the most points, as towers. Every block is a line of the recording that a plane
// explains there, as high as its points. The right place always stands open at the left. Tap another tower, or slide along the
// row, and it opens and shows who flew there. What silent planes cost isn't in it yet: that is the next chapter.
import {stage, watch, calm, C, FONT, text, line, dot, plane} from '../lib/stage.js';
import {says, tells, tries, h} from '../lib/ui.js';
import {clamp, mix} from '../lib/physics.js';
import {json} from '../lib/data.js';

const TEN = 10, SPEED = 18;                                   // so many towers; points a second by which they grow at first
/** Shorter names, for where there is less room. */
const SHORT = {
  'Pilatus PC-12': ['PC-12'], 'King Air 350': ['King Air'], 'Piper Twin Comanche': ['Twin Comanche', 'Comanche'], 'Robinson R44 helicopter': ['R44 helicopter', 'R44'],
  'King Air 200': ['King Air'], 'King Air 300': ['King Air'], 'Piper Meridian': ['Meridian'], 'Cessna Skylane': ['Skylane'], 'Beech Bonanza': ['Bonanza'],
  'Cirrus SR22': ['SR22'], 'Piper Arrow': ['Arrow'], 'aircraft of unknown type': ['unknown type', 'unknown'],
};
/** What the towers don't show, by the rank of the place once silent planes have cost it something. How often such planes passed a place that
 *  day was counted once for this page: the flights, of all that the program loads for the day, that come within 8 km of the place. */
const STORY = {
  1: 'Here the microphone stood. Four planes of four kinds explain a line each, and none of the four blocks is small. Plane 4 is missing, because it passed 8.4 km away.',
  78: 'Four planes explain a line, high above the sea, but one of them so badly that it takes 1.3 points away. PC-12s passed here 29 times that day. Keep an eye on this place: in the next chapter it falls far back.',
  64: 'Three blocks, but two of them are the same King Air 200, which came by twice.',
  63: 'Five lines are explained here, more than at the right place, but one of them badly. Three belong to PC-12s. They passed here 33 times that day, so luck had many tries.',
  51: 'A PC-12 came near this place only once in the whole day, and that was at just the right moment.',
  26: 'Only 14 planes came near this place in the whole day, not counting jets. Two of them came at just the right moments, and both fit well.',
  544: 'Five lines are explained here, but two of them so badly that they take 3 points away. One PC-12 came by twice.',
  35: 'Four small planes, three of them less than 100 metres up. This place lies beside the airport of Spokane.',
  16: 'Only two planes, but both fit well. A PC-12 and a Cirrus SR22, and five of each kind passed here that day.',
  15: 'Only two planes, but both fit well. Two PC-12s passed here that day, and one of them came at the right moment.',
};
const AT_SEA = [63, 78];
const NOTE = 'Each tower is a place, and each block a line of the recording that a plane explains there, as high as its points. A plane that fits badly takes a little away at the top. '
  + 'Blocks of one and the same plane are tied together. How often planes passed was counted for this page.';

export default async function mount(root) {
  const [{accounts}, {lines}] = await Promise.all([json('places.json'), json('lines.json')]);
  const ten = accounts.map(a => ({...a, earned: a.points - a.cost})).sort((a, b) => b.earned - a.earned).slice(0, TEN), [ours] = ten;
  for (const a of ten) {                                      // the blocks from the ground up: ours as in the first picture, the others with the highest first and those of one plane together
    a.blocks = a.earns.map(([l, type, , , , , share, points, who]) => ({l, type, share, points, who, n: lines[l - 1].plane}));
    a.same = [...new Set(a.blocks.map(b => b.who))].map(w => a.blocks.filter(b => b.who === w).map(b => b.l)).filter(ls => ls.length > 1);      // lines that one aircraft explains
    const most = b => Math.max(...a.blocks.filter(c => c.who === b.who).map(c => c.points));
    a.blocks.sort(a === ours ? (p, q) => q.n - p.n : (p, q) => most(q) - most(p) || q.points - p.points);
  }

  let open = 1, going = calm.matches, grown = calm.matches ? 1e9 : 0, last = 0;            // the open tower; how far all of them have grown, points
  const wide = ten.map((_, i) => +(i < 2));                   // how far each is open, 0 to 1
  /** What is shown follows what is chosen. */
  function follow(ms) {
    const dt = calm.matches ? 9 : Math.min(.05, (ms - last) / 1000), some = 1 - Math.exp(-dt / .07);
    let still = true;
    last = ms;
    for (let i = 1; i < TEN; i++) {
      const to = +(i === open), d = to - wide[i];
      if (Math.abs(d) < .003) wide[i] = to; else { wide[i] += d * some; still = false; }
    }
    if (going && grown < ours.earned + 6) { grown += dt * SPEED; still = false; }
    return still;
  }

  const box = h('div');
  root.append(box);
  addEventListener('beforeprint', () => { grown = 1e9; });    // on paper they have their full height
  const s = stage(box, {ratio: 2.2, narrow: .64, draw});

  /** Where the towers stand: [{x, w}, …]. Ours and the open one are wide, the others share what is left. */
  function plan(w, how = wide) {
    const small = w < 640, edge = small ? 8 : 22, gap = small ? 4 : 12, thin = small ? 11 : clamp((w - 340) * .081, 26, 66);
    const full = (w - 2 * edge - (TEN - 1) * gap - (TEN - 2) * thin) / 2;
    let x = edge;
    return {small, gap, turned: thin + gap < 74, spots: how.map(u => { const at = x, own = mix(thin, full, u); x += own + gap; return {x: at, w: own}; })};
  }
  const foot = small => small ? 84 : 92;                      // px for the track and the names under the towers

  function draw(g, w, hh) {
    const still = follow(performance.now()), {small, turned, spots} = plan(w), base = hh - foot(small), k = (base - (small ? 44 : 48)) / ours.earned, goal = base - ours.earned * k;
    const done = clamp((grown - ours.earned) / 5, 0, 1), last = spots.at(-1);
    g.fillStyle = C.line; g.fillRect(spots[0].x - 4, base, last.x + last.w - spots[0].x + 8, 1.5);
    if (done) line(g, [[spots[0].x + spots[0].w, goal], [last.x + last.w, goal]], {color: C.you, width: 1.5, dash: [4, 6], alpha: .7 * done});
    ten.forEach((a, i) => tower(g, a, spots[i], wide[i], {small, turned, base, k, goal, done}));
    track(g, spots, base, small);
    if (!still) s.redraw();
  }

  function tower(g, a, {x, w}, u, {small, turned, base, k, goal, done}) {
    const sum = Math.min(a.earned, grown), mid = x + w / 2, mine = a === ours, more = clamp(u * 3 - 2, 0, 1);         // more: how clearly the words of an open tower are seen
    const seats = new Map();                                  // where the plane of each line sits in its block
    let from = 0, top = base;
    for (const b of a.blocks) {
      const whole = Math.min(from + b.points, a.earned), to = Math.min(whole, grown), y = base - to * k, high = (to - from) * k;
      if (high <= 0) continue;                                // a plane that fits badly has no block. It takes a little away at the top
      if (high > .5) {
        g.fillStyle = mine ? C.you : C.youDim; g.fillRect(x, y, w, Math.max(1, high - (high > 4 ? 2 : 1)));
        if (to === whole) { words(g, b, x, y, w, high - 2, {small, mine, more}); seats.set(b.l, {y: y + high / 2 - 1 + (small && high > 39 ? 9 : 0), high}); }
      }
      from = to; top = y;
    }
    if (more) planes(g, seats, a.same, small ? x + w - 16 : x + 23, {small, mine, more});
    // what it lacks to ours
    if (!mine && more * done) {
      g.save();
      g.globalAlpha = more * done;
      g.strokeStyle = C.you; g.lineWidth = 1.5; g.setLineDash([4, 6]);
      g.beginPath(); g.moveTo(x + 1, top - 2); g.lineTo(x + 1, goal); g.moveTo(x + w - 1, top - 2); g.lineTo(x + w - 1, goal); g.stroke();
      text(g, `${(ours.earned - a.earned).toFixed(1)} less`, mid, goal + (small ? 20 : 24), {size: small ? 13 : 15, align: 'center', color: C.you});
      g.restore();
    }
    // its sum on top, its name below it; where there is no room, both are turned
    const n = sum.toFixed(1), near = a.km ? `${a.km} km from` : 'the right place';
    if (turned && u < .5) {
      g.save();
      g.globalAlpha = 1 - 2 * u;
      g.translate(mid, top - 8); g.rotate(-Math.PI / 2);
      const wide = text(g, a.town, 0, 0, {size: 12, base: 'middle', color: C.soft, halo: C.bg});
      text(g, n, wide + 6, 0, {size: 12, base: 'middle', bold: true, halo: C.bg});
      g.restore();
    } else {
      const big = small ? mix(12, 22, u) : mix(16, mine ? 32 : 26, u);
      g.save();
      g.globalAlpha = turned ? 2 * u - 1 : 1;
      const wide = text(g, n, mid - (mine ? 22 : 0), top - 9, {size: big, head: true, align: 'center', color: mine ? C.you : C.ink});
      if (mine) text(g, 'points', mid - 22 + wide / 2 + 6, top - 9, {size: small ? 12 : 14, color: C.soft});
      text(g, near, mid, base + (small ? 53 : 58), {size: 12, align: 'center', color: C.soft});
      text(g, a.town, mid, base + (small ? 70 : 77), {size: small ? 13 : u ? 15 : 12.5, bold: u > .5, align: 'center'});
      g.restore();
    }
  }
  /** The plane of every block. Blocks of one and the same aircraft are tied together. */
  function planes(g, seats, same, x, {small, mine, more}) {
    g.save();
    g.globalAlpha = more;
    for (const l of same) { const y = l.filter(k => seats.has(k)).map(k => seats.get(k).y); if (y.length > 1) line(g, [[x, Math.min(...y)], [x, Math.max(...y)]], {width: 1.5}); }
    for (const [l, {y, high}] of seats) {
      if (high > (small ? 39 : 17)) plane(g, x, y, 0, {size: small ? 17 : 20, color: mine ? C.deep : C.know, edge: null});
      else if (same.some(k => k.includes(l))) dot(g, x, y, 2.5, C.know);
    }
    g.restore();
  }
  /** What stands in a block: in an open tower who it is, in a closed one only the points. */
  function words(g, b, x, y, w, high, {small, mine, more}) {
    if (high < 15) return;
    const color = mine ? C.deep : C.ink, size = small ? 12 : 14, pad = small ? 7 : 12, left = x + (small ? 7 : 43), points = b.points.toFixed(1), mid = y + high / 2;
    g.save();
    if (more < 1 && w > 30) { g.globalAlpha = 1 - more; text(g, points, x + w / 2, mid, {size, bold: true, align: 'center', base: 'middle', color}); }
    g.globalAlpha = more;
    if (more) {
      const two = high > 37, first = mid - (two ? 8 : 0), beside = !small || !two;         // two lines of words; are the points beside the name?
      g.beginPath(); g.rect(x, y, w, high); g.clip();
      g.font = `700 ${size}px ${FONT}`;
      const names = [b.type, ...SHORT[b.type] || []], room = x + w - pad - left - (beside ? g.measureText(points).width + 8 : 0);
      text(g, names.find(n => g.measureText(n).width <= room) || names.at(-1), left, first, {size, bold: true, base: 'middle', color});
      if (beside) text(g, points, x + w - pad, first, {size, bold: !small, base: 'middle', align: 'right', color});
      const fit = `${mine ? `plane ${b.n}, ` : ''}${Math.round(b.share * 100)} %${w > 215 ? ' on the curve' : ''}`;
      if (two) text(g, small ? points : fit, left, first + (small ? 17 : 18), {size: small ? 13 : 12.5, base: 'middle', color});
    }
    g.restore();
  }
  /** The track under the row with its knob: slide it along the towers. */
  function track(g, spots, base, small) {
    const y = base + 20, middle = i => spots[i].x + spots[i].w / 2, x = knob(spots);
    line(g, [[middle(1), y], [middle(TEN - 1), y]], {color: C.line, width: 3});
    for (let i = 1; i < TEN; i++) dot(g, middle(i), y, 2.5, C.soft);
    dot(g, x, y, small ? 10 : 11, C.you, C.bg);
    g.fillStyle = C.bg;
    for (const d of [-1, 1]) { g.beginPath(); g.moveTo(x + d * 7, y); g.lineTo(x + d * 2.5, y - 4); g.lineTo(x + d * 2.5, y + 4); g.fill(); }
  }
  const knob = spots => { let sum = 0, all = 0; for (let i = 1; i < TEN; i++) { sum += wide[i] * (spots[i].x + spots[i].w / 2); all += wide[i]; } return sum / all; };

  // ---- choosing
  const say = says();
  function tell(i) {
    const a = ten[i], where = a === ours ? a.town : `${AT_SEA.includes(a.rank) ? 'At sea, ' : ''}${a.km} km from ${a.town}`;
    say.set(`${where}, ${a.earned.toFixed(1)} points. ${STORY[a.rank] || ''}`);
    s.say(`Ten towers of blocks, the places with the most points. Oyster Bay has ${ours.earned.toFixed(1)}. ${say.textContent}`);
  }
  function choose(i) { open = clamp(i, 1, TEN - 1); going = true; grip.el.classList.remove('hint'); tell(open); s.redraw(); }
  /** The tower at x, once all have come to rest. */
  const hit = x => { const {spots, gap} = plan(s.w, ten.map((_, i) => +(i === 0 || i === open))), i = spots.findIndex(p => x < p.x + p.w + gap / 2); return i < 0 ? TEN - 1 : i; };
  const step = () => (s.w - plan(s.w).spots[1].x) / (TEN - 1);          // sliding from the first to the last tower takes the whole row
  let x0 = 0, i0 = 1, slid = false;
  s.scrub((x, y, what) => {
    if (what === 'start') { x0 = x; i0 = hit(x); slid = false; }
    if (what === 'move' && (slid ||= Math.abs(x - x0) > 6) && i0) { const i = clamp(i0 + Math.round((x - x0) / step()), 1, TEN - 1); if (i !== open) choose(i); }
  });
  s.tap(x => { if (slid) return; const i = hit(x); if (i) choose(i); else tell(0); });
  const grip = s.handle({
    at: () => { const {small, spots} = plan(s.w); return [knob(spots), s.h - foot(small) + 20]; }, label: 'Place', hint: true, size: 48, cursor: 'ew-resize',
    value: () => `${ten[open].km} km from ${ten[open].town}, ${ten[open].earned.toFixed(1)} points`,
    move: x => { const i = 1 + Math.floor((x - plan(s.w).spots[1].x) / step()); if (i !== open) choose(i); },
    nudge: dx => choose(open + dx),
  });

  const to = rank => () => choose(ten.findIndex(a => a.rank === rank));
  root.append(tells(say), tries([['One plane, twice', to(64)], ['Five lines at sea', to(63)], ['Two planes, both good', to(26)]]),
    h('figcaption', {}, NOTE));
  tell(1);
  const eye = watch(box, -Math.round(innerHeight * .35), on => { if (on) { going = true; eye.disconnect(); s.redraw(); } });
}
