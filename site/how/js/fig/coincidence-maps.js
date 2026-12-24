// Chapter "country": the map of the US after each step of the search, painted once for each size, a little at a time.
import {C} from '../lib/stage.js';
import {joined} from '../lib/maps.js';
import {turn} from './vote-clock.js';

export const W = 975, H = 610, RIM = 34;                      // units of the map (us.json), and how far some flights reach beyond its edges
export const BINS = 96;                                       // quarters of an hour in a day
const UNIT = 4900.8, STEP = 240, REACH = 7000 / UNIT;         // m in a unit; s between two positions of a drawn flight; units: how far from a spot planes vote

/** Where a place lies on the map: the projection that us.json uses (d3.geoAlbers at scale 1300). */
const RAD = Math.PI / 180, N = (Math.sin(29.5 * RAD) + Math.sin(45.5 * RAD)) / 2, K = Math.cos(29.5 * RAD) ** 2 + 2 * N * Math.sin(29.5 * RAD);
const raw = (lat, lon) => { const r = Math.sqrt(K - 2 * N * Math.sin(lat * RAD)) / N; return [r * Math.sin(N * lon * RAD), r * Math.cos(N * lon * RAD)]; };
const [X0, Y0] = raw(38.7, -.6);
export const albers = (lat, lon) => { const [x, y] = raw(lat, lon + 96); return [487.5 + 1300 * (x - X0), 305 + 1300 * (y - Y0)]; };

/**
 * The maps for a scale of k pixels a unit. all: flights(). Returns {land, maps, bars, jobs}: work off the jobs one by one, and the canvases
 * fill themselves. maps: 0 all flights, 1 positions without jets, 2 spots, 3 passes, 4 votes. bars: planes in the air by quarter of an hour, all
 * and without jets.
 */
export function atlas(us, all, k, small) {
  const px = Math.min(1.5, devicePixelRatio || 1), noted = all.filter(f => f.kind), outline = new Path2D(joined(us.outline));
  const out = {land: null, maps: [], bars: [new Float32Array(BINS), new Float32Array(BINS)], jobs: []}, {jobs, bars} = out;
  const sheet = () => {
    const cv = document.createElement('canvas'), g = cv.getContext('2d');
    cv.width = Math.round((W + 2 * RIM) * k * px); cv.height = Math.round((H + 2 * RIM) * k * px);
    g.scale(cv.width / (W + 2 * RIM), cv.height / (H + 2 * RIM));
    g.translate(RIM, RIM);
    g.lineJoin = g.lineCap = 'round'; g.strokeStyle = g.fillStyle = C.know;
    return g;
  };
  /** Map i: f gets a function that paints a list, 25 of its entries in each job. */
  const page = (i, f) => {
    let g;
    jobs.push(() => { g = sheet(); out.maps[i] = g.canvas; });
    f((list, paint) => { for (let a = 0; a < list.length; a += 25) jobs.push(() => list.slice(a, a + 25).forEach(q => paint(g, q))); });
  };
  const trail = (g, {path, n}) => { g.beginPath(); for (let j = 0; j < n; j++) g.lineTo(path[2 * j], path[2 * j + 1]); g.stroke(); };

  jobs.push(() => {
    const g = sheet();
    g.fillStyle = '#123463'; g.fill(outline);
    g.globalAlpha = .16; g.lineWidth = .7 / k; g.stroke(new Path2D(us.states));
    g.globalAlpha = .5; g.lineWidth = 1.1 / k; g.stroke(outline);
    out.land = g.canvas;
  });
  page(0, each => each(all, (g, f) => {
    g.globalAlpha = f.kind ? .1 : .045; g.lineWidth = .7 / k;
    trail(g, f);
    for (let q = 0; q < 4 * f.n; q++) {                        // a position stands for the 4 minutes after it
      const b = Math.floor((f.first * STEP + q * 60) / 900);
      if (b < BINS) { bars[0][b]++; if (f.kind) bars[1][b]++; }
    }
  }));
  page(1, each => each(noted, (g, f) => {
    const a = (small ? .8 : 1.2) / k;
    g.globalAlpha = .55;
    for (let j = 0; j < f.n; j++) g.fillRect(f.path[2 * j] - a / 2, f.path[2 * j + 1] - a / 2, a, a);
  }));
  page(2, each => each(Array.from({length: 58}, (_, r) => 24 + r * 50 / 110.95), (g, lat) => {      // one dot for 100 rows and 100 columns of the grid
    const a = (small ? .9 : 1.7) / k;
    g.globalAlpha = .8;
    for (let c = 0; c < 120; c++) {
      const [x, y] = albers(lat, -125 + c * 50 / (111.32 * Math.cos(lat * RAD)));
      if (x < W + RIM && y < H - 14) g.fillRect(x - a / 2, y - a / 2, a, a);
    }
  }));
  page(3, each => each(noted, (g, f) => { g.globalAlpha = .1; g.lineWidth = 2 * REACH; trail(g, f); }));
  page(4, each => {
    const step = (small ? 28 : 36) / k, clocks = new Map(), probe = document.createElement('canvas').getContext('2d');
    for (let r = 0; r * step < H; r++) for (let c = 0; c * step < W; c++) clocks.set(r * 1000 + c, {x: (c + (r % 2 ? .75 : .25)) * step, y: (r + .5) * step, marks: []});
    each(noted, (g, f) => passes(f, clocks, step));
    each([...clocks.values()], (g, q) => { if (probe.isPointInPath(outline, q.x, q.y)) dial(g, q, step / 4, k); });
  });
  return out;
}

/** Notes at each clock when flight f passed there. */
function passes({path, first, n}, clocks, step) {
  const seen = new Map();
  for (let j = 0; j < n - 1; j++) {
    const x = path[2 * j], y = path[2 * j + 1], x2 = path[2 * j + 2], y2 = path[2 * j + 3], dx = x2 - x, dy = y2 - y, long = dx * dx + dy * dy;
    for (let r = Math.floor((Math.min(y, y2) - REACH) / step); r <= (Math.max(y, y2) + REACH) / step; r++) {
      for (let c = Math.floor((Math.min(x, x2) - REACH) / step - .75); c <= (Math.max(x, x2) + REACH) / step; c++) {
        const q = clocks.get(r * 1000 + c);
        if (!q) continue;
        const u = long ? Math.min(1, Math.max(0, ((q.x - x) * dx + (q.y - y) * dy) / long)) : 0;
        if (Math.hypot(x + u * dx - q.x, y + u * dy - q.y) > REACH || j - (seen.get(q) ?? -9) < 2) continue;
        seen.set(q, j);
        q.marks.push((first + j + u) * STEP);
      }
    }
  }
}
/** A little 24-hour clock of radius R with a mark for each pass. */
function dial(g, {x, y, marks}, R, k) {
  const at = (a, r) => [x + Math.sin(a) * r, y - Math.cos(a) * r];
  g.lineWidth = 1.1 / k;
  g.globalAlpha = marks.length ? .5 : .2;
  g.beginPath(); g.arc(x, y, R, 0, 7); g.stroke();
  g.globalAlpha = .95;
  g.beginPath();
  for (const t of marks) { const a = turn(t); g.moveTo(...at(a, R * 1.15)); g.lineTo(...at(a, R * 1.7)); }
  g.stroke();
}
