// Places on the sheet of 975 x 610 that the maps of the states are drawn on, and the state that a place lies in.
const RAD = Math.PI / 180;
export const UNIT = 6371 / 1300;                               // km: one unit of the sheet

/** [x, y] of a place on the sheet: Albers' projection as in site/tools/day.py. */
export function onMap(lat, lon) {
  const s0 = Math.sin(29.5 * RAD), n = (s0 + Math.sin(45.5 * RAD)) / 2, c = 1 + s0 * (2 * n - s0);
  const plane = (la, lo) => {
    const ring = Math.sqrt(c - 2 * n * Math.sin(la * RAD)) / n;
    return [ring * Math.sin(n * lo * RAD), ring * Math.cos(n * lo * RAD)];
  };
  const [x, y] = plane(lat, lon + 96), [x0, y0] = plane(38.7, -0.6);
  return [487.5 + 1300 * (x - x0), 305 + 1300 * (y - y0)];
}

let shapes;
/** The name of the state, with "near " before it for a place outside it on the water or across the border, or null. */
export async function stateOf(lat, lon) {
  shapes ??= fetch(new URL('states.json', import.meta.url)).then(r => r.json()).then(all => Object.entries(all).map(([name, d]) => [name, new Path2D(d)]));
  const g = document.createElement('canvas').getContext('2d'), [x, y] = onMap(lat, lon), all = await shapes;
  const inside = all.find(([, d]) => g.isPointInPath(d, x, y));
  if (inside) return inside[0];
  for (const wide of [2, 5, 10, 20, 40]) {                     // twice the distance to the shore
    g.lineWidth = wide;
    const near = all.find(([, d]) => g.isPointInStroke(d, x, y));
    if (near) return (wide > 2 ? 'near ' : '') + near[0];
  }
  return null;
}

/** The answer's place in words. near: what visitors/places.py found, or nothing. state: from stateOf(), or null. */
export function inWords(near, state) {
  const title = near?.town && near.km < 2 ? `Near ${near.town}${near.state ? `, ${near.state}` : ''}`
    : state ? (state.startsWith('near ') ? `Near ${state.slice(5)}` : `In ${state}`) : 'Found';
  const far = near?.town && near.km >= 2 ? `About ${Math.round(near.km)} km from ${near.town}` : null;
  return {title, line: [far, near?.county].filter(Boolean).join(', ')};
}

/** The nearest street, from OpenStreetMap, which learns the place by this. Only when the visitor asks for it. */
export async function streetAt({lat, lon}) {
  const r = await fetch(`https://nominatim.openstreetmap.org/reverse?format=jsonv2&zoom=17&accept-language=en&lat=${lat}&lon=${lon}`, {referrerPolicy: 'origin', signal: AbortSignal.timeout(15000)});
  if (!r.ok) throw Error(`OpenStreetMap answered ${r.status}`);
  return (await r.json()).address?.road || null;
}

export const degrees = p => `${p.lat.toFixed(5)}, ${p.lon.toFixed(5)}`.replace(/-/g, '\u2212');
export const mapLink = p => `https://www.openstreetmap.org/?mlat=${p.lat}&mlon=${p.lon}#map=14/${p.lat}/${p.lon}`;
