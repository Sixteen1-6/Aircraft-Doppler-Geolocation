"""The town, county and state that a point lies in, looked up here, so that nobody else learns the point.

    near(lat, lon, folder)      {"town": "Oyster Bay", "km": 0.0, "county": "Nassau County", "state": "New York"}

The outlines are the US Census Bureau's cartographic boundary files (public domain) of all places and counties. They are
downloaded whole, 35 MB once per folder, so the download says nothing about the point.
"""
import math
import struct
import subprocess
import zipfile
from itertools import pairwise

SOURCE = "https://www2.census.gov/geo/tiger/GENZ2024/shp/cb_2024_us_{}_500k.zip"
FARTHEST = 40                                  # km: a town that is farther away than this is no help


def outlines(kind, folder):
    """The zip of one kind ("place" or "county"), downloaded on first use."""
    path = folder / f"us_{kind}.zip"
    if not path.exists():
        folder.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix(".part")
        subprocess.run(["curl", "-fsSL", "--proto", "=https", "--retry", "3", "--max-time", "300", "-o", str(part),
                        SOURCE.format(kind)], check=True, capture_output=True)
        part.replace(path)
    return path


def table(dbf):
    """The rows of a dBASE file, as a function: row number -> {column: text}."""
    head, size = struct.unpack("<HH", dbf[8:12])
    columns, at = [], 1
    for i in range(32, head - 1, 32):
        name, width = dbf[i:i + 11].rstrip(b"\0").decode(), dbf[i + 16]
        columns.append((name, at, at + width))
        at += width
    return lambda n: {name: dbf[head + n * size + a:head + n * size + b].decode("utf-8").strip()
                      for name, a, b in columns}


def distance(rings, lat, lon):
    """How far a point is from an area, in km: 0 inside it. rings: its outlines, and those of its holes."""
    kx, ky = 111.32 * math.cos(math.radians(lat)), 110.95
    inside, best = False, math.inf
    for ring in rings:
        xy = [((x - lon) * kx, (y - lat) * ky) for x, y in ring]
        for (x0, y0), (x1, y1) in pairwise(xy):
            if (y0 > 0) != (y1 > 0) and x0 - y0 * (x1 - x0) / (y1 - y0) > 0:
                inside = not inside
            dx, dy = x1 - x0, y1 - y0
            t = min(1, max(0, -(x0 * dx + y0 * dy) / (dx * dx + dy * dy or 1)))
            best = min(best, math.hypot(x0 + t * dx, y0 + t * dy))
    return 0.0 if inside else best


def nearest(path, lat, lon):
    """(km, its row) of the area in a zip that holds the point or is nearest to it, or None beyond FARTHEST."""
    with zipfile.ZipFile(path) as z:
        parts = {n[-3:]: z.read(n) for n in z.namelist() if n.endswith((".shp", ".shx", ".dbf"))}
    shp, shx, best = parts["shp"], parts["shx"], None
    up, side = FARTHEST / 110.95, FARTHEST / (111.32 * math.cos(math.radians(lat)))
    for n in range((len(shx) - 100) // 8):
        at = struct.unpack_from(">i", shx, 100 + 8 * n)[0] * 2 + 8
        if struct.unpack_from("<i", shp, at)[0] != 5:            # 5: an area; anything else here is an empty row
            continue
        west, south, east, north = struct.unpack_from("<4d", shp, at + 4)
        if not (west - side < lon < east + side and south - up < lat < north + up):
            continue
        rings, points = struct.unpack_from("<2i", shp, at + 36)
        starts = [*struct.unpack_from(f"<{rings}i", shp, at + 44), points]
        flat = struct.unpack_from(f"<{2 * points}d", shp, at + 44 + 4 * rings)
        xy = list(zip(flat[::2], flat[1::2], strict=True))
        far = distance([xy[a:b] for a, b in pairwise(starts)], lat, lon)
        if far < FARTHEST and (best is None or far < best[0]):
            best = far, n
            if far == 0:
                break
    return best and (best[0], table(parts["dbf"])(best[1]))


def near(lat, lon, folder):
    """What the page shows beside the coordinates. A part that isn't known is None."""
    town, county = (nearest(outlines(kind, folder), lat, lon) for kind in ("place", "county"))
    return dict(town=town and town[1]["NAME"], km=town and round(town[0], 1),
                county=county and county[1]["NAMELSAD"], state=county and county[1]["STATE_NAME"])
