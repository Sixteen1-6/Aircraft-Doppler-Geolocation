"""The shapes of the lower 48 states and DC for site/locate/, to name the state that a place lies in.

    python site/tools/states.py states-albers-10m.json        from the npm package us-atlas 3.0.1 (ISC)

Writes site/locate/states.json, {name: SVG path}, on the same sheet of 975 x 610 as site/data/us.json.
"""
import json
import sys
from pathlib import Path

CLOSE = 0.35                   # a corner that lies closer to the line without it is left out (one unit is 4.9 km)
SMALL = 1.5                    # smaller islands are left out
ELSEWHERE = ("Alaska", "Hawaii")


def simpler(p):
    """Douglas and Peucker's method."""
    keep, todo = {0, len(p) - 1}, [(0, len(p) - 1)]
    while todo:
        a, b = todo.pop()
        (x0, y0), (x1, y1) = p[a], p[b]
        length = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** .5
        off = [(abs((x1 - x0) * (y0 - y) - (x0 - x) * (y1 - y0)) / length if length
                else ((x - x0) ** 2 + (y - y0) ** 2) ** .5, i) for i, (x, y) in enumerate(p[a + 1:b], a + 1)]
        if off and max(off)[0] >= CLOSE:
            i = max(off)[1]
            keep.add(i)
            todo += [(a, i), (i, b)]
    return [p[i] for i in sorted(keep)]


def main():
    topo = json.loads(Path(sys.argv[1]).read_text())
    (kx, ky), (dx, dy) = topo["transform"]["scale"], topo["transform"]["translate"]
    arcs = []
    for arc in topo["arcs"]:
        x = y = 0
        points = []
        for a, b in arc:
            x, y = x + a, y + b
            points.append((x * kx + dx, y * ky + dy))
        arcs.append(simpler(points))
    out = {}
    for g in topo["objects"]["states"]["geometries"]:
        if g["properties"]["name"] in ELSEWHERE or int(g["id"]) > 56:
            continue
        path = ""
        for polygon in g["arcs"] if g["type"] == "MultiPolygon" else [g["arcs"]]:
            for ring in polygon:
                p = [q for i in ring for q in (arcs[i] if i >= 0 else arcs[~i][::-1])[1:]]
                if abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1]))) / 2 > SMALL:
                    path += "M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in p) + "Z"
        out[g["properties"]["name"]] = path
    target = Path(__file__).resolve().parents[1] / "locate" / "states.json"
    target.write_text(json.dumps(dict(sorted(out.items())), separators=(",", ":")) + "\n")
    print(f"{len(out)} shapes, {target.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
