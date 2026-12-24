// The 25 places that sound best, and one question: which of them have a plane at the moment the third plane is heard?
// Below the rows, the same question for every other half minute of the hour, where a match can only be luck.
import {stage, calm, C, text, line, dot} from '../lib/stage.js';
import {row, button, says, tells, readout, h} from '../lib/ui.js';
import {clock, clamp, random, ease, mix} from '../lib/physics.js';
import {json} from '../lib/data.js';
import {byHand} from '../stamps.js';
import {rows, label, minutes, has, name, mmss, HOUR, FOURTH} from './luck-rows.js';

const HEARD = {                                               // what is heard at a moment, in full and for a phone
  third: ['the third plane is heard', 'the third plane'], fourth: ['a fourth plane is heard', 'a fourth plane'],
  one: ['plane 1', 'plane 1'], two: ['plane 2', 'plane 2'], none: ['no plane is heard passing', 'no plane heard'],
};
const LIFT = 34;                                              // px: how far above the rows the line is held

export default async function mount(root) {
  const [{spots, window: WIN, third: THIRD, others, bar}, {planes}] = await Promise.all([json('luck.json'), json('planes.json')]);
  const N = spots.length, HALF = 2 * WIN, SEARCH = [planes[0].closest, planes[1].closest];

  // Every half minute of the hour, laid so that the third plane is in the middle of one. Planes 1 and 2 have their own.
  const ask = (m, kind, time = mmss(m)) => { const fits = spots.map(p => has(p, m, WIN)); return {m, kind, time, fits, n: fits.filter(Boolean).length}; };
  const all = SEARCH.map((m, i) => ask(m, i ? 'two' : 'one', clock(m)));
  for (let k = Math.ceil((WIN - THIRD) / HALF), m; (m = THIRD + k * HALF) <= HOUR - WIN; k++) {
    if (SEARCH.some(t => Math.abs(m - t) < HALF)) continue;
    all.push(!k ? ask(m, 'third') : Math.abs(m - FOURTH) <= WIN ? ask(m, 'fourth', mmss(FOURTH)) : ask(m, 'none'));
  }
  all.sort((a, b) => a.m - b.m);
  const third = all.find(a => a.kind === 'third'), empty = all.filter(a => a.kind === 'none'), luckiest = empty.reduce((a, b) => b.n > a.n ? b : a);
  const chosen = a => a.kind === 'one' || a.kind === 'two', r = random(11);
  let now = third, tween = 0, B = null;

  const box = h('div');
  root.classList.add('hold');
  root.append(box);
  const s = stage(box, {ratio: 1.9, narrow: .8, draw});

  function draw(g, w, hh) {
    const small = w < 560, left = small ? 18 : 30, top = small ? 80 : 86, tall = Math.round(hh * .165), base = hh - 28;
    const O = {x: left, y: top, w: w - left - (small ? 12 : 164), h: base - tall - (small ? 28 : 32) - top};
    const wide = Math.max(3, HALF / HOUR * O.w), hue = now.kind === 'none' ? C.ink : C.hear;
    const {X, Y} = rows(g, O, spots, {
      lit: now.fits, hit: t => Math.abs(t - now.m) <= WIN, size: small ? 1.9 : 2.7,
      under(X) {
        for (const t of [...SEARCH, THIRD]) line(g, [[X(t), top - 4], [X(t), base]], {color: C.hear, width: 1, alpha: .6});
        g.fillStyle = hue + (hue === C.ink ? '40' : '60'); g.fillRect(X(now.m) - wide / 2, top - 4, wide, base - top + 4);
      },
    });
    B = {small, O, X, w, base, tall, wide, hue};
    const x = X(now.m), names = {inside: small, left: x > O.x + O.w * .6 && small};
    if (now.n < 7) spots.forEach((p, i) => { if (now.fits[i]) label(g, p, small ? x : O.x + O.w + 12, Y(i), names); });
    counts(g);
    head(g);
    minutes(g, X, base + 8, small);
  }

  // below the rows: how many places have a plane, in every half minute
  function counts(g) {
    const {small, O, X, base, tall, wide} = B, unit = tall / 4.3, bw = wide - (small ? .8 : 1.6), end = O.x + O.w, y = base - tall;
    text(g, O.w < 480 ? 'Places with a plane, each half minute' : 'How many of the 25 places have a plane, in every half minute of the hour', O.x, y - 10, {size: small ? 12 : 13, color: C.soft, halo: C.bg});
    for (let n = 1; n < 5; n++) {
      line(g, [[O.x, base - n * unit], [end, base - n * unit]], {color: C.faint, width: 1});
      text(g, n, O.x - 8, base - n * unit, {size: 12, color: C.soft, align: 'right', base: 'middle'});
    }
    for (const a of all) {                                    // bright: as many as now, or more
      const x = X(a.m) - bw / 2;
      g.fillStyle = a === now ? C.you : chosen(a) ? C.hearDim : a.n >= now.n ? '#ffffffe8' : '#ffffff78';
      if (chosen(a)) g.fillRect(x, y, bw, tall);
      else for (let k = 0; k < a.n; k++) g.fillRect(x, base - (k + 1) * unit + 1, bw, unit - 2);
    }
    if (now.n && !chosen(now)) line(g, [[O.x, base - now.n * unit], [end, base - now.n * unit]], {color: C.you, width: 1.5, dash: [4, 5]});
    if (small) return;
    text(g, `${now.n} at ${now.time}`, end + 12, y + 14, {size: 16, color: C.you, bold: true});
    text(g, '1 or 2 at most', end + 12, y + 40, {bold: true});
    text(g, 'other moments', end + 12, y + 58, {bold: true});
  }

  // above them: the line to take hold of, and what is heard at that moment
  function head(g) {
    const {small, O, X, w, hue} = B, x = X(now.m), y = O.y - LIFT, gap = small ? 22 : 28, left = x + gap + (small ? 150 : 235) > w;
    text(g, `25 places, one row each${O.w < 590 ? '. A dot is a plane.' : ', the best-sounding on top. A white dot is a plane that passed there.'}`, O.x, small ? 20 : 24, {size: small ? 12 : 13, color: C.soft});
    line(g, [[x, y], [x, O.y]], {color: hue});
    dot(g, x, y, 7, hue, hue === C.ink ? C.bg : C.ink);
    text(g, `${now.time}, ${HEARD[now.kind][+small]}`, x + (left ? -gap : gap), y + 5, {color: hue, bold: true, align: left ? 'right' : 'left'});
    [...SEARCH, THIRD].forEach((t, i) => { if (Math.abs(X(t) - x) > 34) text(g, `plane ${i + 1}`, X(t), O.y - 9, {size: 12, color: C.hear, align: 'center'}); });
  }

  // ---- the line can be held, and moved with a tap
  const nearest = m => all.reduce((a, b) => Math.abs(b.m - m) < Math.abs(a.m - m) ? b : a), under = x => nearest((x - B.O.x) / B.O.w * HOUR);
  const point = byHand('luck', () => now.n > 3 && !chosen(now), go);
  s.handle({
    at: () => B ? [B.X(now.m), B.O.y - LIFT] : [0, 0], label: 'The moment to ask about', hint: true, cursor: 'ew-resize',
    value: () => `${now.time}: ${now.n} of ${N} places have a plane`,
    move: x => point(under(x)), nudge: (dx, dy, big) => point(all[clamp(all.indexOf(now) + (dx || -dy) * (big ? 10 : 1), 0, all.length - 1)]),
  });
  s.scrub((x, y, phase) => { if (phase !== 'end') point(under(x)); });

  // ---- controls
  const say = says(), luck = readout('Luck lets through'), back = button(`Back to ${third.time}`, () => slide(third));
  luck.set(others.toFixed(1), `wrong places on average. For “located” it must be under ${bar}`);
  root.append(tells(say, luck), row(button('Try a random moment', () => slide(r.pick(empty)), {main: true}), button('Find the luckiest one', () => slide(luckiest)), back),
    h('figcaption', {}, 'The dots leave out jets, which draw no clear line in the sound. A place counts when a plane is heard closest there within 15 seconds of the moment, from no more than '
      + '10 km away. At planes 1 and 2 nearly every place has a dot, because the search chose the places by those two.'));

  function go(a) {
    cancelAnimationFrame(tween);
    now = a;
    show();
  }
  function slide(goal) {                                      // asks at every moment on its way
    const from = now.m, t0 = performance.now(), step = t => {
      const u = calm.matches ? 1 : clamp((t - t0) / 900, 0, 1);
      go(u < 1 ? nearest(mix(from, goal.m, ease(u))) : goal);
      if (u < 1) tween = requestAnimationFrame(step);
    };
    cancelAnimationFrame(tween);
    tween = requestAnimationFrame(step);
  }
  function words() {
    const {kind, time, n, fits, m} = now, some = n === N ? `all ${N} places` : `${n} of the ${N} places`;
    if (kind === 'third') return `At ${time} a plane passed ${some}, the real one and one ${name(spots.find((p, i) => fits[i] && p.km > 1))}. `
      + 'But at most other moments 1 or 2 places have a plane too, so this proves little.';
    if (kind === 'fourth') return `At ${time}, ${some} have a plane, and here one is really heard: a fourth plane, which nobody told the program about. More about it below.`;
    if (chosen(now)) return `At ${time}, ${some} have a plane. No wonder: this is ${HEARD[kind][0]}, and the search chose the places by it.`;
    if (!n) return `At ${time} no plane is heard passing, and none of the ${N} places has one.`;
    const real = spots.find((p, i) => fits[i] && p.km < 1), quiet = real && real.planes.find(([t]) => Math.abs(t - m) <= WIN);
    return `At ${time} no plane is heard passing, and still ${some} ${n > 1 ? 'have' : 'has'} one at that moment. `
      + (quiet ? `The plane at the real place was ${Math.round(quiet[1] / 1000)} km away, too quiet to pick out.` : 'That is luck.');
  }
  function show() {
    say.set(words());
    back.hidden = now === third;
    s.say(`25 places in rows, with a dot for each plane that passed them during the recording. ${words()}`);
    s.redraw();
  }
  show();
}
