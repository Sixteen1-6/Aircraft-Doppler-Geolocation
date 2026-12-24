// The scene before the part "Your turn": the title floats on still water. Wherever you touch the water rings go out, a
// plane that crosses now and then draws its own, and the letters bob on whatever passes under them.
import {scene, calm} from '../lib/scene.js';
import {C, FONT, plane, pin} from '../lib/stage.js';
import {clamp} from '../lib/physics.js';
import {title} from './scene-kit.js';
import {water} from './scene-water.js';

const TILT = .4;                                             // a ring on the water looks this much as high as it is wide
const M = .4;                                                // the plane's speed in speeds of its waves, as in the scene of the sound
const LANDS = .5;                                            // how far the page has been scrolled when the pin touches the water
const dim = b => clamp(b / .09, 0, 1) * (1 - .8 * clamp((b - .68) / .15, 0, 1));             // fades into the page above, and behind the sentence

export default function mount(root) {
  let V = null, now = 0, rings = [], fly = null, next = .8, flights = 0, high = 1, afloat = false, beat = 0, taps = 0, tried = 0, mouse = null;
  const senders = new Map();                                  // whatever moves the water up and down: fingers, the plane, the pin

  const s = scene(root, {rest: .8, draw, label: 'The words float on still, dark water. Where you tap, rings go out, and the letters bob on them.'});

  function layout(w, h) {
    const small = w < 560, name = title('Your turn', w, h, small ? .035 : .07), {size, y, letters} = name, speed = size * (small ? 1.7 : 1.3);
    V = {w, h, small, size, y, speed, every: .62 * size / speed, wide: size * .15, gap: (letters[3].right + letters[4].left) / 2, pin: small ? 1.02 : size / 116,
      sea: water(s.host, w, h, {cell: Math.max(3.2, size / 40), tilt: TILT, speed, bright: 190 / size, dim}),
      letters: letters.map((l, i) => ({...l, mid: l.x + l.w / 2, side: i < 4 ? -1 : 1, z: 0, vz: 0, lean: 0, turn: 0})), buoy: {z: 0, vz: 0, lean: 0, turn: 0}, past: 0};
    rings = []; senders.clear(); fly = null; high = 1; afloat = false;
  }

  function draw(g, w, h, u, t, dt) {
    if (!V || V.w !== w || V.h !== h) layout(w, h);
    now = t + V.past;
    above(u, dt);
    if (calm.matches && !V.past) { for (; now < 1.4; now += .02) V.sea.run(.02, send); V.past = now; }           // a still picture: the pin has just come down
    V.sea.run(dt, send);
    V.sea.show();
    lines(g);
    if (fly) wings(g);
    letters(g, dt, clamp((u - .3) / (LANDS - .3), 0, 1));
    buoy(g, dt);
    hint(g);
  }

  // ---- rings
  function ring(x, y, bright, pink) { rings.push({x, y, bright, pink, born: now}); if (rings.length > 50) rings.shift(); }
  const send = seconds => {
    for (const [id, e] of senders) {
      const part = seconds / V.every;
      e.phase += part;
      V.sea.push(e.x, e.y, e.much * Math.sin(2 * Math.PI * e.phase) * part * 7, V.wide * (e.wide || 1));
      if (e.phase >= e.count) { e.count++; ring(e.x, e.y, e.bright, e.pink); }
      if (e.fade) { e.much *= Math.exp(-.9 * part); e.bright *= Math.exp(-.9 * part); if (e.phase > 2.6) senders.delete(id); }
    }
  };
  /** Something falls into the water: a dent at once, and two or three rings after it. */
  function drop(id, x, y, much, pink = false) {
    V.sea.push(x, y, -much, V.wide);
    ring(x, y, 1, pink);
    senders.set(id, {x, y, much: much * .3, bright: .8, pink, phase: .5, count: 1, fade: true});
  }

  // ---- from above come a plane, now and then, and the pin, which the reader's scrolling lowers
  function above(u, dt) {
    const {w, h, size, speed, y, small, gap} = V, was = high;
    if (!fly && now > next && !calm.matches) {
      const way = flights++ % 2 ? -1 : 1;
      senders.set('plane', fly = {x: way > 0 ? -50 : w + 50, y: small ? y - h * .24 : h * .2, way, much: size * .022, bright: .6, wide: .85, phase: 0, count: 1});
    }
    if (fly) {
      fly.x += fly.way * speed * M * dt;
      if (fly.x < -70 || fly.x > w + 70) { senders.delete('plane'); fly = null; next = now + 6; }
    }
    high = 1 - clamp(u / LANDS, 0, 1) ** 1.4;
    if (high < .004) high = 0;
    if (!high && !afloat && (dt || calm.matches)) drop('pin', gap, y, size * clamp(was / Math.max(dt, .016) * .1, .1, .28), true);      // it splashes as hard as it falls
    if (high && afloat && dt) ring(gap, y, .6, true);
    if (!high !== afloat) { afloat = !high; beat = now; }
    if (afloat && now - beat > 3) { beat = now; drop('pin', gap, y, size * .05, true); }
  }

  function lines(g) {
    const {speed, size, h} = V, blue = g.createLinearGradient(0, 0, 0, h), rose = g.createLinearGradient(0, 0, 0, h);
    for (const b of [0, .09, .68, .83, 1]) { blue.addColorStop(b, `rgba(160, 205, 255, ${dim(b)})`); rose.addColorStop(b, `rgba(255, 106, 169, ${dim(b)})`); }
    rings = rings.filter(r => now - r.born < 3.6);
    for (const {x, y, bright, pink, born} of rings) {
      const r = (now - born) * speed + size * .05, a = bright / (1 + r / (size * 1.8)) * (1 - (now - born) / 3.6);
      g.strokeStyle = pink ? rose : blue;
      g.beginPath(); g.ellipse(x, y, r, r * TILT, 0, 0, 7);
      if (pink) { g.globalAlpha = a * .3; g.lineWidth = 7; g.stroke(); }
      g.globalAlpha = Math.min(1, a * (pink ? 1.6 : 1.1)); g.lineWidth = pink ? 2 : 1.4; g.stroke();
    }
    g.globalAlpha = 1;
  }
  function wings(g) {                                         // the plane, and what the water shows of it
    const {size} = V, span = clamp(size * .52, 30, 84), up = size * .15;
    for (const way of [-1, 1]) {
      g.save();
      g.translate(fly.x, fly.y - way * up); g.scale(1, way * .62);
      plane(g, 0, 0, fly.way * Math.PI / 2, {size: span, edge: null, color: way > 0 ? C.know : C.hear, alpha: way > 0 ? 1 : .28});
      g.restore();
    }
  }

  // ---- what floats: it follows the water under it, a little late, and leans with it
  const lift = (x, y) => { const most = V.size * .17; return most * Math.tanh(V.sea.height(x, y) * 4 / most); };
  function ride(b, height, slope, dt, pull, drag, deep) {
    if (!dt) { if (calm.matches) { b.z = height; b.lean = slope; } return; }
    b.vz += ((height - b.z) * pull - b.vz * drag) * dt; b.z = Math.max(height - deep, b.z + b.vz * dt);
    b.turn += ((slope - b.lean) * pull - b.turn * drag) * dt; b.lean += b.turn * dt;
  }
  function letters(g, dt, open) {
    const {y, size, sea} = V, face = new Path2D(), mirror = new Path2D(), e = size * .06;
    for (const l of V.letters) {
      const mid = l.mid + l.side * open * size * .045, a = lift(mid - l.w * .3, y), b = lift(mid + l.w * .3, y), here = (a + b + lift(mid, y)) / 3, edge = y - here;
      ride(l, here, clamp((a - b) / l.w * 1.2, -.06, .06), dt, 170, 8, size * .13);
      const co = Math.cos(l.lean), si = Math.sin(l.lean);
      for (const r of l.rings) {
        for (let i = 0; i < r.length; i += 2) {
          // The letter stands a little in the water: what is lower than the water's edge is not seen, and what is above it
          // appears once more upside down, the more shaken by the waves the higher it is.
          const x = r[i] - l.mid, up = y - r[i + 1] - size * .03, X = mid + x * co + up * si;
          const H = Math.max(0, up * co - x * si + l.z - here), Y = edge + H, k = Math.min(H, size) * .5 / e;
          const sx = (sea.height(X + e, Y) - sea.height(X - e, Y)) * k, sy = (sea.height(X, Y + e * TILT) - sea.height(X, Y - e * TILT)) * k;
          if (i) { face.lineTo(X, edge - H); mirror.lineTo(X + sx, Y + sy); } else { face.moveTo(X, edge - H); mirror.moveTo(X + sx, Y + sy); }
        }
        face.closePath(); mirror.closePath();
      }
    }
    const down = g.createLinearGradient(0, y, 0, y + size * .56), skin = g.createLinearGradient(0, y - size * .3, 0, y);
    down.addColorStop(0, 'rgba(150, 196, 255, .5)'); down.addColorStop(.5, 'rgba(125, 184, 255, .19)'); down.addColorStop(1, 'rgba(125, 184, 255, 0)');
    skin.addColorStop(0, C.ink); skin.addColorStop(1, '#cfe2ff');
    g.fillStyle = down; g.fill(mirror);
    g.fillStyle = skin; g.fill(face);
  }
  function buoy(g, dt) {                                      // the pin: in the air with its mirror image coming up to meet it, then afloat between the two words
    const {gap: x, y, size, small, buoy: b, pin: k, h} = V, up = high * (y + 46 * k), a = lift(x - size * .12, y), c = lift(x + size * .12, y), here = up ? 0 : (a + c) / 2;
    if (up) Object.assign(b, {z: 0, vz: 0, lean: 0, turn: 0}); else ride(b, here, clamp((a - c) / size * 5, -.16, .16), dt, 150, 6, 3 * k);
    const edge = y - here, over = up || b.z - here - 3.5 * k;
    for (const way of [-1, 1]) {
      g.save();
      g.beginPath(); g.rect(x - 60 * k, way > 0 ? edge - h : edge, 120 * k, h); g.clip();
      g.translate(x, edge - way * over); g.scale(1, way); g.rotate(b.lean);
      pin(g, 0, 0, {size: k, edge: '#05152d', alpha: way > 0 ? 1 : .42 * clamp(1 - up / (size * (small ? 1.5 : .8)), 0, 1)});
      g.restore();
    }
  }
  function hint(g) {
    const {w, h, y, size, small} = V, a = calm.matches ? 0 : clamp(now * 1.2 - .6, 0, 1) * (tried ? clamp(2.5 - (now - tried), 0, 1) : 1);
    if (!a) return;
    g.globalAlpha = a; g.fillStyle = C.soft; g.font = `${small ? 15 : 17}px ${FONT}`; g.textAlign = small ? 'center' : 'right'; g.textBaseline = 'alphabetic';
    if (small) g.fillText('Tap anywhere.', w / 2, y + size * 1.5); else g.fillText('Tap anywhere.', w - Math.max(w * .05, w / 2 - 620), h - 58);
    g.globalAlpha = 1;
  }

  // ---- hands on: a tap at once, and rings at equal times for as long as the finger stays. The page still scrolls under a
  // finger that moves up or down.
  const at = e => { const r = s.canvas.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
  s.canvas.addEventListener('pointerdown', e => {
    if (e.button || !V || calm.matches) return;
    const {y, size} = V;
    let [a, b] = at(e);
    const l = V.letters.find(l => a > l.left && a < l.right && b > l.top && b < y);
    if (l) { l.vz -= size * 2.2; a = l.mid; b = y; }          // a letter is pushed under
    drop(`tap ${taps++ % 5}`, a, b, size * .2);
    senders.set(e.pointerId, {x: a, y: b, much: size * .035, bright: .7, phase: 0, count: 1});
  });
  s.canvas.addEventListener('pointermove', e => {
    const f = senders.get(e.pointerId), [x, y] = at(e);
    if (f) { f.x = x; f.y = y; }
    else if (V && mouse && !calm.matches) V.sea.push(x, y, -.02 * V.size * Math.min(1, Math.hypot(x - mouse[0], y - mouse[1]) / 30), V.wide * .5);     // it strokes the water
    mouse = e.pointerType === 'mouse' ? [x, y] : null;
  });
  s.canvas.addEventListener('pointerleave', () => { mouse = null; });
  for (const end of ['pointerup', 'pointercancel', 'pointerleave']) s.canvas.addEventListener(end, e => senders.delete(e.pointerId));
  s.canvas.addEventListener('pointerup', () => { tried ||= now; });      // a touch that scrolls the page ends in pointercancel: the hint stays
}
