// The front page's pictures, all from one real run on the Oyster Bay recording. data/ is made by site/tools/day.py and local.py. The
// planes, their lines and the program's own measure are the walkthrough's: how/data/ and how/js/lib/flyby.js. No libraries.
{
const $ = id => document.getElementById(id);
const calm = matchMedia('(prefers-reduced-motion: reduce)');
const css = name => {                                        // a colour variable, resolved for the current theme
  const probe = document.createElement('i');
  probe.style.color = `var(${name})`;
  document.body.append(probe);
  const c = getComputedStyle(probe).color;
  probe.remove();
  return c;
};
const PAINT = {};                                            // the colours that the canvases use
const mix = () => { for (const name of ['sea', 'land', 'ink', 'mag', 'plot', 'pink']) PAINT[name] = css(`--${name}`); };
const onTheme = f => {
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', f);
  new MutationObserver(f).observe(document.documentElement, {attributes: true, attributeFilter: ['data-theme']});
};
mix();
onTheme(mix);
const FONT = 'B612, Verdana, sans-serif', {PI, max, min, hypot, log, exp} = Math;
const part = v => min(1, max(0, v)), ease = v => 1 - (1 - part(v)) ** 3;
const number = v => v.toLocaleString('en-US');
const clock = s => `${Math.floor(Math.round(s) / 60)}:${String(Math.round(s) % 60).padStart(2, '0')}`;
const fitCanvas = cv => {                                    // the canvas at the screen's own resolution
  const r = cv.getBoundingClientRect(), k = devicePixelRatio || 1;
  const w = Math.round(r.width * k), h = Math.round(r.height * k);
  if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; }
  const g = cv.getContext('2d');
  g.setTransform(k, 0, 0, k, 0, 0);
  g.clearRect(0, 0, r.width, r.height);
  return [g, r.width, r.height];
};
const file = async name => {
  const r = await fetch(name);
  if (!r.ok) throw new Error(`${name}: ${r.status}`);
  return r;
};
const load = async name => (await file(name)).json();
const picture = async name => { const im = new Image(); im.src = name; await im.decode(); return im; };
const near = (el, f) => {                                    // calls f once, shortly before el comes into view
  const eye = new IntersectionObserver(all => { if (all.at(-1).isIntersecting) { eye.disconnect(); f(); } }, {rootMargin: '900px 0px'});
  eye.observe(el);
};
const land = (g, rings, X, Y, fill = PAINT.land, line = PAINT.plot) => {       // the coast, rings of [east, north] in metres from the microphone
  g.beginPath();
  for (const ring of rings) { ring.forEach(([x, y], i) => i ? g.lineTo(X(x), Y(y)) : g.moveTo(X(x), Y(y))); g.closePath(); }
  g.fillStyle = fill; g.fill();
  g.strokeStyle = line; g.lineWidth = .8; g.save(); g.globalAlpha *= .6; g.stroke(); g.restore();
};
const HALF = [[0, -13], [2.4, -8], [2.4, -4], [14, 0], [14, 3], [2.2, 2], [1.6, 8], [6, 11], [6, 13], [0, 12]];
const PLANE = new Path2D(`M${[...HALF, ...HALF.slice(1, -1).reverse().map(([x, y]) => [-x, y])].join('L')}Z`);
const BODY = new Path2D('M0 -8.5C5.3 -8.5 5.3 4.5 0 4.5S-5.3 -8.5 0 -8.5ZM-1 4H1V12H3.5V13.8H-3.5V12H-1Z'), ROTOR = new Path2D('M8.4 6.6L-8.4 -10.6M-8.4 6.6L8.4 -10.6');
const aircraft = (g, x, y, turn, size, helicopter) => {      // seen from above, its nose turned clockwise from north
  const shape = helicopter ? BODY : PLANE;
  g.save();
  g.translate(x, y); g.rotate(turn); g.scale(size, size);
  g.fillStyle = PAINT.plot; g.strokeStyle = PAINT.land; g.lineWidth = 1.2; g.lineCap = 'round';
  g.stroke(shape); g.fill(shape);
  if (helicopter) { g.strokeStyle = PAINT.plot; g.lineWidth = 1.8; g.stroke(ROTOR); }
  g.restore();
};
const words = (g, text, x, y, {font = `13px ${FONT}`, fill = PAINT.ink, halo = PAINT.land, align = 'left'} = {}) => {
  g.font = font; g.textAlign = align; g.lineJoin = 'round';
  if (halo) { g.strokeStyle = halo; g.lineWidth = 4; g.strokeText(text, x, y); }
  g.fillStyle = fill; g.fillText(text, x, y);
};

const parts = {us: load('data/us.json'), day: load('data/day.json'), coast: load('data/local.json')};
let kept;
const measure = () => kept ??= import('./how/js/lib/flyby.js').then(async m => [await m.flyby(), m.START]);

// ---- the US map: what each step of the search leaves
const usMap = (us, day, {land: shore}, cloud) => {
  $('usline').innerHTML = `<path d="${us.outline}" stroke-width="1.4" opacity=".9"/><path d="${us.states}" stroke-width=".7" opacity=".35"/>`;
  const {answer, places} = day, [ours] = places;
  const rare = answer.luck < .001 ? 'less than 1 recording in 1,000' : `about 1 recording in ${number(Math.round(1 / answer.luck))}`;
  const steps = [
    [number(day.aircraft), 'aircraft over the US that day'],
    [number(day.agree), 'places and times where two or more of them fit the sound'],
    [number(places.length), 'best ones, each worked out exactly'],
    ['1', `stands out. Luck does this well in ${rare}`],
    [`${answer.off} m`, 'from the microphone'],
  ];
  $('steps').innerHTML = steps.map(([n, t], i) => `<li><button type="button" id="step${i}"><b>${n}</b> <span>${t}</span></button></li>`).join('');
  const midnight = Date.parse(`${day.date}T00:00:00Z`), hour = new Intl.DateTimeFormat('en-US', {timeZone: 'America/New_York', timeStyle: 'medium'});
  $('began').textContent = `The recording began at ${hour.format(midnight + 1000 * answer.start).replace(/\s?([AP])M/, (_, a) => `\u00a0${a.toLowerCase()}m`)}`;

  // how clear each layer is at each step, how long the step moves and how long it stays while the search plays
  const CLEAR = {cloud: [0, 1, .15, .06, .04], stars: [0, 0, 1, .3, .2], ours: [0, 0, 0, 1, 1]};
  const MOVES = [600, 2200, 1100, 700, 3000], STAYS = [2400, 3400, 2800, 3600];
  let at = 0, from = 0, since = 0, timer = 0;
  const rain = rainOf(cloud), late = places.map((_, i) => i * 7919 % 1000 / 2);      // ms, in no order
  const draw = () => {
    const [g, w, h] = fitCanvas($('dots')), k = w / 975, small = w < 500, t = calm.matches ? 1e9 : performance.now() - since, turn = part(t / 500);
    const clear = what => CLEAR[what][from] * (1 - turn) + CLEAR[what][at] * turn;
    if (clear('cloud') > .02) {
      g.globalAlpha = at === 1 && from < 1 ? 1 : clear('cloud');
      g.drawImage(rain(at === 1 && from < 1 ? t / MOVES[1] : 1), 0, 0, w, h);
    }
    g.fillStyle = '#fff';
    if (clear('stars') > .02) places.forEach(([x, y, points], i) => {        // the more points, the bigger
      const grown = at === 2 && from < 2 ? ease((t - late[i]) / 400) : 1;
      if (!i && at > 2 || !grown) return;
      g.globalAlpha = .92 * clear('stars');
      g.beginPath(); g.arc(x * k, y * k, grown * (small ? .6 : 1) * (1.2 + .27 * max(0, points - 17)), 0, 7); g.fill();
    });
    const [x, y] = [ours[0] * k, ours[1] * k], pink = clear('ours');
    if (at === 4) lens(g, w, h, x, y, t);
    if (pink > .02) {
      g.globalAlpha = pink; g.fillStyle = g.strokeStyle = PAINT.pink; g.lineWidth = 2;
      g.beginPath(); g.arc(x, y, small ? 4 : 5.5, 0, 7); g.fill();
      g.beginPath(); g.arc(x, y, (small ? 10 : 13) + 30 * (at === 3 && from < 3 ? 1 - ease(t / 700) : 0), 0, 7); g.stroke();
    }
  };
  // The last step under a magnifying glass: from the whole coast down to the two spots, the program's and the microphone's.
  const lens = (g, w, h, x, y, t) => {
    const full = min(118, max(62, .15 * w)), R = full * ease(t / 450), cx = w * (w < 500 ? .47 : .57), cy = h * .53;
    if (R < 1) return;
    const far = hypot(cx - x, cy - y), lean = Math.atan2(cy - y, cx - x), side = Math.acos(R / far);
    g.globalAlpha = .16; g.fillStyle = '#fff';
    g.beginPath(); g.moveTo(x, y); g.arc(cx, cy, R, lean + PI + side, lean + PI - side, false); g.closePath(); g.fill();
    g.globalAlpha = 1;
    g.save();
    g.beginPath(); g.arc(cx, cy, R, 0, 7); g.clip();
    const u = part((t - 400) / 2300), wide = 26000 * (105 / 26000) ** (u * u * (3 - 2 * u)), m = full / wide;     // half its width, in metres
    const X = e => cx + (e - answer.east / 2) * m, Y = n => cy - (n - answer.north / 2) * m;
    const coast = part((wide - 500) / 1000);                 // drawn to some 100 m only, so it fades before that shows
    g.fillStyle = PAINT.land; g.fillRect(cx - R, cy - R, 2 * R, 2 * R);
    if (coast) { g.globalAlpha = coast; g.fillStyle = PAINT.sea; g.fillRect(cx - R, cy - R, 2 * R, 2 * R); land(g, shore, X, Y); }
    g.globalAlpha = .2 * (1 - coast);
    g.strokeStyle = PAINT.ink; g.lineWidth = 1;
    for (let r = 25; r < 200; r += 25) { g.beginPath(); g.arc(X(0), Y(0), r * m, 0, 7); g.stroke(); }          // every 25 m around the microphone
    g.globalAlpha = part((t - 2400) / 500);
    g.strokeStyle = PAINT.ink; g.lineWidth = 1.5;
    g.beginPath(); g.moveTo(X(0), Y(0)); g.lineTo(X(answer.east), Y(answer.north)); g.stroke();
    words(g, `${answer.off} m`, X(answer.east / 2) + 9, Y(answer.north / 2) + 12, {font: `700 ${w < 500 ? 13 : 16}px ${FONT}`});
    microphone(g, X(0), Y(0));
    g.globalAlpha = 1;
    g.fillStyle = PAINT.mag;
    g.beginPath(); g.arc(X(answer.east), Y(answer.north), w < 500 ? 5 : 7, 0, 7); g.fill();
    g.restore();
    g.strokeStyle = '#fff'; g.lineWidth = 2.5;
    g.beginPath(); g.arc(cx, cy, R, 0, 7); g.stroke();
  };
  const run = () => {
    draw();
    if (performance.now() - since < MOVES[at] && !calm.matches) requestAnimationFrame(run);
  };
  const show = i => {
    from = at; at = i; since = performance.now();
    steps.forEach((_, j) => $(`step${j}`).toggleAttribute('aria-current', j === i));
    $('us').setAttribute('aria-label', `Map of the US. ${steps[i].join(' ')}.`);
    $('tracks').style.opacity = i ? .1 : .95;
    const f = $('found');
    f.hidden = i !== 3;
    f.style.left = `${ours[0] / 9.75 + 1}%`;
    f.style.top = `${ours[1] / 6.1 + 2}%`;
    requestAnimationFrame(run);
  };
  const stop = () => { clearTimeout(timer); timer = 0; $('play').textContent = 'Play the search'; };
  const play = i => {
    show(i);
    timer = i < 4 ? setTimeout(() => play(i + 1), STAYS[i]) : 0;
    $('play').textContent = timer ? 'Stop' : 'Play the search';
  };
  steps.forEach((_, i) => $(`step${i}`).addEventListener('click', () => { stop(); show(i); }));
  $('play').addEventListener('click', () => timer ? stop() : play(0));
  new ResizeObserver(draw).observe($('us'));
  onTheme(draw);
  if (calm.matches) show(4); else play(0);
};
// A picture whose pixels light up one by one, in no order: gives a canvas with that share of them (0 to 1).
const rainOf = image => {
  const cv = document.createElement('canvas'), w = cv.width = image.naturalWidth, h = cv.height = image.naturalHeight;
  const g = cv.getContext('2d', {willReadFrequently: true});
  g.drawImage(image, 0, 0);
  const all = g.getImageData(0, 0, w, h), some = g.createImageData(w, h), a = new Uint32Array(all.data.buffer), b = new Uint32Array(some.data.buffer), order = [];
  for (let i = 0; i < a.length; i++) if (all.data[4 * i + 3] > 6) order.push(i);
  for (let i = order.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [order[i], order[j]] = [order[j], order[i]]; }
  let lit = order.length;
  return share => {
    const n = Math.round(part(share) * order.length);
    if (n === lit) return cv;
    if (n < lit) { b.fill(0); lit = 0; }
    for (; lit < n; lit++) b[order[lit]] = a[order[lit]];
    g.putImageData(some, 0, 0);
    return cv;
  };
};
const microphone = (g, x, y) => {                            // it stands on the point x, y
  g.save();
  g.translate(x, y);
  g.fillStyle = g.strokeStyle = PAINT.ink; g.lineWidth = 2; g.lineCap = 'round';
  g.beginPath(); g.moveTo(-5, 0); g.lineTo(5, 0); g.moveTo(0, 0); g.lineTo(0, -6); g.stroke();
  g.beginPath(); g.arc(0, -13, 7, 0, PI); g.stroke();
  g.beginPath(); g.arc(0, -20, 4, PI, 0); g.arc(0, -13, 4, 0, PI); g.closePath(); g.fill();
  g.restore();
};

// ---- the hour: the five planes' lines in the picture, each in the lane where it must run at the place that was found
const hourOf = (F, {answer}) => {
  const box = $('sound'), [image, cv] = [box.querySelector('img'), box.querySelector('canvas')], LOW = 36, ROWS = 632, ROW = .005, LANE = 11;
  const pin = [answer.east, answer.north];
  const planes = F.pairs(pin, answer.start).map(m => ({l: m.l, curve: F.drawn(m.l, m.f, pin, answer.start, m.note, 120).pts
    .filter(([s]) => s > m.l.first - 114 && s < m.l.last - 86)}));                 // as long as its line, and 14 s more on both sides
  $('notes').innerHTML = planes.map(({l}) => `<div class="note" style="left:${l.near / 36}%"><b>Plane ${l.plane}</b> ${clock(l.near)}</div>`).join('');
  const draw = () => {
    const [g, w, h] = fitCanvas(cv), k = cv.width / w, way = new Path2D();
    if (!w) return;
    for (const {l, curve} of planes) for (const [hz] of l.tones) curve.forEach(([s, row], i) => {
      const x = (l.middle + s) / 3600 * w, y = h * (1 - (log(hz / LOW) / ROW + row - 90) / ROWS);
      if (i) way.lineTo(x, y); else way.moveTo(x, y);
    });
    g.lineJoin = 'round'; g.strokeStyle = PAINT.pink;                                // the lanes' edges: a wide line less a narrower one
    g.lineWidth = LANE + 3; g.stroke(way);
    g.globalCompositeOperation = 'destination-out';
    g.lineWidth = LANE; g.stroke(way);
    g.globalCompositeOperation = 'source-over';
    const inside = document.createElement('canvas'), q = inside.getContext('2d');    // and in them the picture at its clearest
    inside.width = cv.width; inside.height = cv.height;
    q.setTransform(k, 0, 0, k, 0, 0);
    q.lineJoin = 'round'; q.lineWidth = LANE; q.strokeStyle = '#fff'; q.stroke(way);
    q.globalCompositeOperation = 'source-in';
    q.drawImage(image, 0, 0, w, h);
    g.drawImage(inside, 0, 0, w, h);
    g.globalAlpha = .6;
    g.drawImage(inside, 0, 0, w, h);
    g.globalAlpha = 1;
  };
  image.decode().catch(() => {}).then(() => { draw(); new ResizeObserver(draw).observe(box); box.dataset.lanes = 'on'; });
  $('lanes').hidden = false;
  $('lanes').addEventListener('change', e => { box.dataset.lanes = e.target.value; });
};
$('ticks').innerHTML = [0, 10, 20, 30, 40, 50, 60].map(m => `<span style="--at:${m / .6}%">${m} min</span>`).join('');
{ const box = $('sound').parentElement; if (box.clientWidth < 600) box.scrollLeft = box.scrollWidth * .137; }       // on a phone: from the first of the five planes on

// ---- find the microphone
const BOX = [-18000, -14000, 18000, 14000];                  // m west, south, east and north of the microphone: also the area of land.bin
const FITS = 3;                                              // points for the curve alone: the right plane fits its line this well 20 times as often as a random one
const lab = (F, START, {land: shore}, {answer}) => {
  const [x0, y0, x1, y1] = BOX, GOAL = [answer.east, answer.north], pin = {x: 3500, y: -5500};
  const away = () => hypot(pin.x - GOAL[0], pin.y - GOAL[1]);
  const planes = F.pairs(GOAL, START).map(({l, f}) => {
    const path = F.way(f, START + l.near - 190, START + l.near + 190), a = l.first - 6, b = l.last + 6;
    const rows = l.level.filter((_, i) => l.strength[i] > 0), lo = min(...rows) - 12, hi = max(...rows) + 12;
    return {l, f, path, a, b, X: s => (s - a) / (b - a) * 200, Y: r => (hi - r) / (hi - lo) * 100};
  });
  const line = pts => pts.map(([x, y], i) => `${i ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)}`).join('');
  $('verdict').insertAdjacentHTML('beforebegin', planes.map(({l, f, X, Y}, i) => {
    const heard = l.level.map((r, s) => l.strength[s] > 0 ? `${l.strength[s - 1] > 0 ? 'L' : 'M'}${X(s).toFixed(1)} ${Y(r).toFixed(1)}` : '').join('');
    return `<button type="button" id="ear${i}" class="ear"><span><b><u>Plane </u>${l.plane}</b> ${f.type.replace(/^Piper |Robinson /, '')}</span><i></i>
      <svg viewBox="0 0 200 100" preserveAspectRatio="none" aria-hidden="true"><path class="heard" d="${heard}"/><path class="here"/><path class="now"/></svg></button>`;
  }).join(''));

  const cv = $('map');
  let heat = 'none', spots = null;
  const layer = document.createElement('canvas'), COLUMNS = layer.width = 91, LINES = layer.height = 71;
  const RANGE = {0: [0, 10], 1: [0, 12], all: [12, 40]};     // points: from colourless to full colour
  const paintHeat = async () => {
    spots ??= new Uint8Array(await (await file('how/data/land.bin')).arrayBuffer());
    if (heat === 'none') return;
    const n = COLUMNS * LINES, who = heat === 'all' ? [0, 1, 2, 3, 4] : [+heat], [lo, hi] = RANGE[heat];
    const colour = PAINT.mag.match(/[\d.]+/g).slice(0, 3).map(Number), g = layer.getContext('2d'), im = g.createImageData(COLUMNS, LINES);
    for (let i = 0; i < n; i++) {
      let best = 0;                                          // with the start of the recording that suits these planes best
      for (let c = 0; c < 4; c++) best = max(best, who.reduce((sum, p) => sum + spots[(4 * p + c) * n + i], 0) / 12);
      im.data.set([...colour, 235 * part((best - lo) / (hi - lo))], ((LINES - 1 - Math.floor(i / COLUMNS)) * COLUMNS + i % COLUMNS) * 4);
    }
    g.putImageData(im, 0, 0);
  };
  const map = () => {
    const [g, w, h] = fitCanvas(cv), X = x => (x - x0) / (x1 - x0) * w, Y = y => (y1 - y) / (y1 - y0) * h, small = w < 500;
    g.fillStyle = PAINT.sea; g.fillRect(0, 0, w, h);
    land(g, shore, X, Y);
    const half = 200;                                        // m: half a cell of land.bin
    if (heat !== 'none') g.drawImage(layer, X(x0 - half), Y(y1 + half), X(x1 + half) - X(x0 - half), Y(y0 - half) - Y(y1 + half));
    const name = {font: `${small ? 12 : 14}px ${FONT}`, align: 'center', halo: ''};
    g.globalAlpha = .75;
    words(g, 'Long Island Sound', X(small ? 10300 : 9000), Y(11200), name);
    words(g, 'Long Island', X(4500), Y(-11300), name);
    g.globalAlpha = 1;
    for (const {path} of planes) {
      g.strokeStyle = PAINT.plot; g.lineWidth = small ? 1.5 : 2;
      g.beginPath(); path.forEach(([, x, y], i) => i ? g.lineTo(X(x), Y(y)) : g.moveTo(X(x), Y(y))); g.stroke();
    }
    for (const {l, f, path} of planes) {                     // each plane where it is closest to the pin
      const far = path.map(([, x, y]) => hypot(x - pin.x, y - pin.y)), i = max(1, min(path.length - 2, far.indexOf(min(...far))));
      const [, x, y] = path[i], [, u, v] = path[i + 1], turn = Math.atan2(u - x, v - y);
      g.strokeStyle = PAINT.mag; g.lineWidth = 1.5;
      g.beginPath(); g.moveTo(X(pin.x), Y(pin.y)); g.lineTo(X(x), Y(y)); g.stroke();
      aircraft(g, X(x), Y(y), turn, small ? .85 : 1, f.type.includes('helicopter'));
      // its number on the side away from the pin
      const d = hypot(x - pin.x, y - pin.y) || 1, gap = small ? 19 : 23;
      words(g, l.plane, X(x) + (x - pin.x) / d * gap, Y(y) - (y - pin.y) / d * gap + 5, {font: `700 ${small ? 14 : 16}px ${FONT}`, align: 'center'});
    }
    const px = X(pin.x), py = Y(pin.y);                      // the microphone
    g.fillStyle = PAINT.mag; g.strokeStyle = PAINT.land; g.lineWidth = 2;
    g.beginPath(); g.moveTo(px, py); g.bezierCurveTo(px - 5, py - 11, px - 12, py - 16, px - 12, py - 24);
    g.arc(px, py - 24, 12, PI, 0); g.bezierCurveTo(px + 12, py - 16, px + 5, py - 11, px, py); g.fill(); g.stroke();
    g.fillStyle = PAINT.land; g.beginPath(); g.arc(px, py - 24, 4.5, 0, 7); g.fill();
    const bar = w * 5000 / (x1 - x0);
    g.fillStyle = PAINT.ink; g.fillRect(w - 14 - bar, h - 16, bar, 3);
    words(g, '5 km', w - 14, h - 23, {align: 'right'});
  };

  let now = [], start = START, said = '';
  const lies = m => m.worth - m.sound >= FITS;
  const update = () => {
    const here = [pin.x, pin.y];
    start = F.clock(here, START);                            // like the program, it takes the start that suits each place best
    now = F.pairs(here, start);
    map();
    now.forEach((m, i) => {
      const {X, Y, l, f} = planes[i], fits = lies(m), ear = $(`ear${i}`);
      m.curve = F.drawn(l, f, here, start, m.note, 110).pts.map(([s, row]) => [s + 100, row]);
      ear.querySelector('.here').setAttribute('d', line(m.curve.map(([s, row]) => [X(s), Y(row)])));
      ear.toggleAttribute('data-fits', fits);
      ear.querySelector('i').textContent = fits ? 'fits' : '';
      ear.setAttribute('aria-label', `Plane ${l.plane}, ${f.type}: ${fits ? 'fits' : 'does not fit'} here. Hear it`);
    });
    const n = now.filter(lies).length;
    const off = away() < 1 ? `${answer.off}\u00a0m` : `about ${number(Math.round(hypot(pin.x, pin.y) / 10) * 10)}\u00a0m`;
    const say = n === 5 ? `<b>All five fit</b> You are ${off} from the real microphone.` : `<b>${n} of 5</b> planes ${n === 1 ? 'fits' : 'fit'} here.`;
    if (say !== said) $('verdict').innerHTML = said = say;   // a screen reader reads out each change
  };
  let queued = false;
  const later = () => { if (!queued) { queued = true; requestAnimationFrame(() => { queued = false; update(); }); } };
  const move = (x, y) => { pin.x = min(x1, max(x0, x)); pin.y = min(y1, max(y0, y)); later(); };
  let gliding = 0;
  const glide = ([x, y], ms) => {
    const from = {...pin}, t0 = performance.now(), me = ++gliding, step = t => {
      if (me !== gliding) return;
      const u = calm.matches ? 1 : ease((t - t0) / ms);
      move(from.x + (x - from.x) * u, from.y + (y - from.y) * u);
      if (u < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  };
  // The program begins at the spots of a grid and finds the last metres by itself. So does a pin that is let go close to its answer.
  const settle = before => { if (away() < 900 && away() < before) glide(GOAL, 500); };

  let held = null, before = 0, finger = false;               // held: from the pin's tip to the finger or mouse that holds it
  const spot = e => { const r = cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top, r.width, r.height]; };
  const point = e => { const [x, y, w, h] = spot(e); move(x0 + (x - held[0]) / w * (x1 - x0), y1 - (y - held[1]) / h * (y1 - y0)); };
  const reach = e => { const [x, y, w, h] = spot(e); return [x - (pin.x - x0) / (x1 - x0) * w, y - (y1 - pin.y) / (y1 - y0) * h]; };
  const onPin = e => { const [x, y] = reach(e); return hypot(x, y + 16) < 40; };
  // A finger on the pin drags it. Anywhere else a tap moves the pin, and a swipe scrolls the page.
  cv.addEventListener('touchstart', e => { if (e.touches.length === 1 && onPin(e.touches[0])) e.preventDefault(); }, {passive: false});
  cv.addEventListener('pointerdown', e => {
    finger = e.pointerType === 'touch';
    if (finger && !onPin(e)) return;
    gliding++;
    before = away();
    held = finger ? reach(e) : [0, 0];
    cv.setPointerCapture(e.pointerId);
    if (!finger) point(e);
  });
  cv.addEventListener('pointermove', e => {
    if (!held) return;
    if (finger) held = [held[0] * .85, held[1] + (38 - held[1]) * .15];       // the tip rises above the finger, to be seen
    point(e);
  });
  for (const end of ['pointerup', 'pointercancel']) cv.addEventListener(end, () => { if (held) { held = null; settle(before); } });
  cv.addEventListener('click', e => {
    if (!finger) return;                                     // a mouse has moved it already
    gliding++;
    before = away();
    held = [0, 0]; point(e); held = null;
    settle(before);
  });
  cv.addEventListener('keydown', e => {
    const to = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1]}[e.key];
    if (!to) return;
    e.preventDefault();
    gliding++;
    const m = e.shiftKey ? 2000 : 200;
    before = away();
    move(pin.x + to[0] * m, pin.y + to[1] * m);
  });
  cv.addEventListener('keyup', e => { if (e.key.startsWith('Arrow')) settle(before); });
  const why = {none: '', 0: 'Plane 1 alone leaves a strip of possible places.', 1: 'Plane 2 alone leaves two spots, one on each side of its path.',
    all: 'All five together leave one.'};
  $('heat').addEventListener('change', async e => {
    heat = e.target.value;
    $('why').textContent = why[heat];
    try { await paintHeat(); } catch { $('why').textContent = 'The spots could not load. Reload to try again.'; heat = 'none'; }
    later();
  });
  $('answer').addEventListener('click', () => glide(GOAL, 900));

  // Both lines as tones, one on top of the other: what the recording holds and what the pin would hear. Made up, not the recording.
  let audio, playing;
  const iphone = navigator.maxTouchPoints > 0 && /iPhone|iPad|iPod|Macintosh/.test(navigator.userAgent), SECONDS = 4.5, N = 240;
  const at = (pts, s) => {                                   // the row of a curve at second s of the line
    const i = max(1, pts.findIndex(p => p[0] > s)), [a, b] = [pts[i - 1], pts[i]];
    return a[1] + (b[1] - a[1]) * part((s - a[0]) / (b[0] - a[0]));
  };
  planes.forEach(({l, a, b, X}, n) => $(`ear${n}`).addEventListener('click', () => {
    if (navigator.audioSession) navigator.audioSession.type = 'playback';     // media, so an iPhone on silent plays it too
    $('mute').hidden = !iphone;                              // older ones still stay silent
    audio ||= new (window.AudioContext || window.webkitAudioContext)();
    audio.resume();
    playing?.stop();
    const [tone] = l.tones.reduce((p, q) => q[1] > p[1] ? q : p), low = audio.createBiquadFilter(), vol = audio.createGain(), t0 = audio.currentTime + .05;
    const heard = l.level.map((r, s) => [s, r]).filter((_, s) => l.strength[s] > 0);
    low.type = 'lowpass';
    low.frequency.value = 1100;
    vol.gain.setValueCurveAtTime(Float32Array.from({length: N}, (_, i) => .01 + .09 * Math.sin(PI * i / (N - 1)) ** .7), t0, SECONDS);
    vol.gain.setValueAtTime(0, t0 + SECONDS + .01);
    low.connect(vol).connect(audio.destination);
    const both = [heard, now[n].curve].map(pts => {
      const osc = audio.createOscillator();
      const row = i => at(pts, l.first + (l.last - l.first) * i / (N - 1));
      osc.type = 'sawtooth';
      osc.frequency.setValueCurveAtTime(Float32Array.from({length: N}, (_, i) => 2 * tone * exp((row(i) - 90) * .005)), t0, SECONDS);
      osc.connect(low);
      osc.start(t0);
      osc.stop(t0 + SECONDS + .05);
      return osc;
    });
    const hand = $(`ear${n}`).querySelector('.now'), me = playing = {stop() { both.forEach(osc => osc.stop()); hand.setAttribute('d', ''); }};
    both[0].onended = () => {
      hand.setAttribute('d', '');
      if (playing === me) { playing = null; audio.suspend(); }         // gives the phone's sound back to other apps
    };
    const run = () => {                                      // a hand that moves along with the sound
      if (playing !== me) return;
      const x = X(l.first + (l.last - l.first) * part((audio.currentTime - t0) / SECONDS)).toFixed(1);
      hand.setAttribute('d', `M${x} 0V100`);
      requestAnimationFrame(run);
    };
    run();
  }));
  new ResizeObserver(later).observe($('land'));
  onTheme(async () => { await paintHeat(); later(); });
  document.fonts?.ready.then(later);
};

// ---- the results: one mark for each recording, sorted by how it came out. They stand for the totals, not for single recordings
const KINDS = [['on', 'located, all right'], ['half', 'ambiguous'], ['', 'not located']];
for (const [id, counts] of [['all', [23, 5, 39]], ['ordinary', [3, 1, 16]]])
  $(id).innerHTML = counts.map((n, i) => `<i class="${KINDS[i][0]}"></i>`.repeat(n)).join('');
$('key').innerHTML = KINDS.map(([kind, text]) => `<span><i class="${kind}" aria-hidden="true"></i>${text}</span>`).join('');
$('planes').innerHTML = [['Four or more', 21, 27], ['Three', 2, 5], ['Two or fewer', 0, 35]].map(([n, right, all]) =>
  `<div style="--part:${100 * right / all}%"><dt>${n}</dt><dd>${right} of ${all}</dd></div>`).join('');

// ---- the way to the walkthrough: the plane that flies past a title there flies past this one too, once it is near
near($('tour'), async () => {
  try {
    const {default: mount} = await import('./how/js/fig/scene-sound.js');
    mount($('tour'));
    $('tour').dataset.ready = '';
  } catch (e) { console.error(e); }                          // then its words stand there as text
});

// ---- copy buttons
for (const b of document.querySelectorAll('[data-copy]')) b.addEventListener('click', async () => {
  try { await navigator.clipboard.writeText($(b.dataset.copy).textContent); b.textContent = 'Copied'; }
  catch { getSelection().selectAllChildren($(b.dataset.copy)); b.textContent = 'Selected'; }
  setTimeout(() => { b.textContent = 'Copy'; }, 1800);
});

// ---- the way to the upload page: the coast at its end, and its plane, which sets off each time the picture comes into view
near($('way'), () => parts.coast.then(({land: shore}) => {
  const way = $('way'), cv = way.querySelector('canvas'), draw = () => {
    const [g, w, h] = fitCanvas(cv), m = 90, x0 = (.84 - .62) / .38 * w, y0 = .6 * h;          // m: metres for each pixel, the pin's tip at x0, y0
    land(g, shore, x => x0 + x / m, y => y0 - y / m, '#2b62ad', '#9cc4f8');
  };
  new ResizeObserver(draw).observe(cv);
  if (calm.matches) return;
  way.classList.add('soon');
  new IntersectionObserver(all => {
    const on = all.at(-1).intersectionRatio > .6;
    if (on) way.classList.replace('soon', 'on'); else if (!all.at(-1).isIntersecting) way.classList.replace('on', 'soon');
  }, {threshold: [0, .7]}).observe(way);
}).catch(e => console.error(e)));

Promise.all([parts.us, parts.day, parts.coast, picture('data/places.webp')]).then(all => usMap(...all))
  .catch(e => { $('uscap').textContent = `The US map could not load (${e.message}). Reload to try again.`; });
near($('hour'), () => {
  Promise.all([measure(), parts.day]).then(([[F], day]) => hourOf(F, day)).catch(e => console.error(e));       // then the picture stands there alone
  Promise.all([measure(), parts.coast, parts.day]).then(([[F, START], coast, day]) => lab(F, START, coast, day))
    .catch(e => { $('verdict').textContent = `The map could not load (${e.message}). Reload to try again.`; });
});
}
