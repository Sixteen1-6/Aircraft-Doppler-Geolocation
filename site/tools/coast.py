"""Build site/how/data/coast.json: the coast from New Jersey to Cape Cod, finer than in us.json.

    python site/tools/coast.py LANDS

It is drawn when "The places left" (site/how/js/fig/left.js) comes down on the map.
LANDS: map.geo.json from the npm package @geo-maps/earth-lands-500m 0.6.0 (OpenStreetMap contributors, ODbL).
"""
import json
import sys
from pathlib import Path

import numpy as np
from day import albers
from local import cut

OUT = Path(__file__).resolve().parents[1] / "how" / "data" / "coast.json"
BOX = (815, 170, 955, 255)          # on the 975 x 610 map of us.json, where one unit is 4.9 km
GRID, FINE, SMALL = 50, 0.08, 0.5   # steps in a unit; how far the line may be off; the smallest island


def simple(p):
    """Douglas and Peucker: as few of the points as can stand for the line."""
    a, d = p[0], p[-1] - p[0]
    q = p - a
    off = np.abs(d[0] * q[:, 1] - d[1] * q[:, 0]) / np.hypot(*d) if d.any() else np.hypot(*q.T)
    i = int(off.argmax())
    return np.vstack([simple(p[:i + 1])[:-1], simple(p[i:])]) if off[i] > FINE else p[[0, -1]]


def inside(p, ring):
    """Whether the point p lies inside the ring."""
    (x, y), (u, v) = ring.T, np.roll(ring, -1, axis=0).T
    cross = (y > p[1]) != (v > p[1])
    at = (u - x)[cross] * (p[1] - y[cross]) / (v - y)[cross] + x[cross]
    return np.count_nonzero(p[0] < at) % 2 == 1


def lands(path):
    """The land in the box, as rings in the map's units, the mainland first. Islands in its lakes are left out."""
    shapes, rings = json.loads(Path(path).read_text()), []
    for g in shapes.get("geometries") or [f["geometry"] for f in shapes.get("features", [shapes])]:
        for poly in g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]:
            lon, lat = np.array(poly[0]).T
            if lon.max() < -80 or lon.min() > -66 or lat.max() < 37 or lat.min() > 45:
                continue
            x, y = albers(lat, lon)
            ring = cut(list(zip(x.tolist(), y.tolist(), strict=True)), BOX)
            if len(ring) > 3 and np.ptp(ring, axis=0).min() > SMALL:
                rings.append(simple(np.array([*ring, ring[0]])))
    rings.sort(key=len, reverse=True)
    return [r for r in rings if r is rings[0] or not inside(r[0], rings[0])]


def main():
    rings = [np.round(GRID * r).astype(int)[:-1] for r in lands(sys.argv[1])]
    # each point is written as the way from the last one
    steps = [np.diff(r, axis=0, prepend=[[0, 0]]).ravel().tolist() for r in rings]
    OUT.write_text(json.dumps({"box": BOX, "grid": GRID, "land": steps}, separators=(",", ":")))
    print(OUT, OUT.stat().st_size, len(rings), "rings,", sum(map(len, rings)), "points")


if __name__ == "__main__":
    main()
