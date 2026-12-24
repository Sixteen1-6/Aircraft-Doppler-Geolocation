// The quiet check for all places at once: 4,299 dots over the US, and those that go because a plane passed unheard.
import {stage, C, text, line, dot, calm} from '../lib/stage.js';
import {row, button, readout, says, tells, h} from '../lib/ui.js';
import {random} from '../lib/physics.js';
import {json} from '../lib/data.js';
import {america} from '../lib/maps.js';

const LONG = 6, FLASH = .05;                                  // seconds until all are asked; how long a place that goes flashes, of that

export default async function mount(root) {
  const [us, {spots, truth}] = await Promise.all([json('us.json'), json('spots.json')]);
  const r = random(7), n = spots.length, turn = Float32Array.from({length: n}, () => r());      // when each place is asked, 0 to 1
  let done = 0, running = false, map = null, size = '';

  const box = h('div');
  root.append(box);
  const s = stage(box, {ratio: 1.75, narrow: 1.35, draw, label: ''});

  function draw(g, w, hh, t, dt) {
    if (size !== `${w}x${hh}`) { map = america(us, w, hh, {pad: w < 560 ? 6 : 18}); size = `${w}x${hh}`; }
    if (running) { done = Math.min(1, done + dt / LONG); if (done === 1) { running = false; s.pause(); } words(); }
    map.draw(g, {fill: '#123463', alpha: .5});
    const big = Math.max(1.5, 2.2 * map.k);
    for (let i = 0; i < n; i++) {
      const [x, y, keep] = spots[i], age = done - turn[i];
      if (keep || age < 0) { g.globalAlpha = .8; dot(g, map.X(x), map.Y(y), big, C.you); continue; }
      if (age < FLASH && done < 1) { g.globalAlpha = 1 - age / FLASH; dot(g, map.X(x), map.Y(y), big * (1 + 3 * age / FLASH), null, C.ink); continue; }
      g.globalAlpha = .4; dot(g, map.X(x), map.Y(y), big, null, C.soft);                       // a ring stays where it was
    }
    g.globalAlpha = 1;
    if (done === 1) {
      const [x, y] = spots[truth], X = map.X(x), Y = map.Y(y), small = w < 560;
      dot(g, X, Y, 9, null, C.ink);
      if (small) line(g, [[X, Y + 10], [X, Y + 34]], {width: 1.2});                   // the words stand in the sea below
      ['the real', 'microphone,', 'still in'].forEach((words, i) => text(g, words, small ? w - 8 : X + 15, Y + (small ? 48 : 28) + 16 * i,
        {size: 12, bold: true, align: small ? 'right' : 'left', halo: C.bg}));
    }
  }
  const say = says(), left = readout('Places left', 'you'), gone = readout('Ruled out');
  const go = button('Ask every place', () => {
    if (done === 1) done = 0;
    if (calm.matches) { done = 1; words(); s.redraw(); return; }
    running = !running;
    if (running) s.play(); else s.pause();
    words();
  }, {main: true});
  root.append(tells(say, left, gone), row(go));

  function words() {
    let out = 0;
    for (let i = 0; i < n; i++) if (!spots[i][2] && turn[i] <= done) out++;
    left.set((n - out).toLocaleString('en-GB'), `of ${n.toLocaleString('en-GB')}`);
    gone.set(out.toLocaleString('en-GB'), 'by a plane nobody heard');
    go.textContent = running ? 'Stop' : done === 1 ? 'Ask them again' : done ? 'Go on' : 'Ask every place';
    if (running) return;
    say.set(done === 1 ? 'At every place with a ring, a plane passed that should be in the recording and isn’t. The real place is still in.'
      : 'Two planes fit at every one of these places. But where did another one come close, one that should be in the recording?');
    s.say(`Map of the US with ${(n - out).toLocaleString('en-GB')} places${done === 1 ? ' left, among them the real one' : ' where two planes fit'}.`);
  }
  words();
}
