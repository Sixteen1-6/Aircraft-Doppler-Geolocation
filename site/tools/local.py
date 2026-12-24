"""Build the front page's two maps: site/data/local.json, the coast around Oyster Bay, and us.json, the states.

    python site/tools/local.py ATLAS LANDS

ATLAS: the folder of the npm package us-atlas 3.0.1 (US Census Bureau outlines, public domain).
LANDS: map.geo.json from the npm package @geo-maps/earth-lands-100m 0.6.0 (OpenStreetMap contributors, ODbL).
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

SITE = Path(__file__).resolve().parents[1]
LAT0, LON0 = 40.876466, -73.524951            # the answer colsto gives in the video: the map's origin
BOX = (-32000.0, -25000.0, 32000.0, 21000.0)  # m east and north of the origin: the part of the map that is drawn


def east_north(lat, lon):
    return (lon - LON0) * 111320 * math.cos(math.radians(LAT0)), (lat - LAT0) * 110950


def shore(path):
    """The land inside the map, as rings in m from the origin."""
    pad = (BOX[0] - 500, BOX[1] - 500, BOX[2] + 500, BOX[3] + 500)
    rings = []
    world = json.loads(Path(path).read_text())
    shapes = world["geometries"] if "geometries" in world else [f["geometry"] for f in world.get("features", [world])]
    for g in shapes:
        for poly in g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]:
            q = np.array(poly[0])
            x, y = east_north(q[:, 1], q[:, 0])
            if x.max() < pad[0] or x.min() > pad[2] or y.max() < pad[1] or y.min() > pad[3]:
                continue
            ring = [(round(a), round(b)) for a, b in cut(list(zip(x.tolist(), y.tolist())), pad)]
            if len(ring) > 3:
                rings.append(ring)
    return rings


def cut(ring, box):
    """Sutherland-Hodgman: the ring clipped to the box."""
    for axis, limit, sign in ((0, box[0], 1), (0, box[2], -1), (1, box[1], 1), (1, box[3], -1)):
        out = []
        for a, b in zip(ring, ring[1:] + ring[:1]):
            ia, ib = sign * (a[axis] - limit) >= 0, sign * (b[axis] - limit) >= 0
            if ia:
                out.append(a)
            if ia != ib:
                u = (limit - a[axis]) / (b[axis] - a[axis])
                out.append((a[0] + u * (b[0] - a[0]), a[1] + u * (b[1] - a[1])))
        ring = out
        if not ring:
            break
    return ring


def nation(path):
    """The lower 48 as two SVG paths in us-atlas' own Albers plane: the outline, and the lines between states."""
    topo = json.loads(Path(path).read_text())
    s, t = topo["transform"]["scale"], topo["transform"]["translate"]
    used = {}
    for g in topo["objects"]["states"]["geometries"]:
        if g["properties"]["name"] in ("Alaska", "Hawaii") or int(g["id"]) > 56:
            continue
        for poly in g["arcs"] if g["type"] == "MultiPolygon" else [g["arcs"]]:
            for ring in poly:
                for i in ring:
                    used[i if i >= 0 else ~i] = used.get(i if i >= 0 else ~i, 0) + 1
    paths = {1: [], 2: []}
    for i, n in used.items():
        q = np.cumsum(np.array(topo["arcs"][i]), axis=0) * s + t
        keep = [q[0]]
        for p in q[1:-1]:
            if np.hypot(*(p - keep[-1])) > 0.9:
                keep.append(p)
        paths[n].append("M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in [*keep, q[-1]]))
    return {"outline": "".join(paths[1]), "states": "".join(paths[2])}


def main():
    atlas, lands = Path(sys.argv[1]), sys.argv[2]
    for name, data in (("local.json", {"origin": [LAT0, LON0], "box": BOX, "land": shore(lands)}),
                       ("us.json", nation(atlas / "states-albers-10m.json"))):
        out = SITE / "data" / name
        out.write_text(json.dumps(data, separators=(",", ":")))
        print(name, out.stat().st_size)


if __name__ == "__main__":
    main()
