"""The address of a point, as far as it can be told, looked up here, so that the point itself is sent to nobody.

    near(lat, lon, folder)      {"town": "Oyster Bay", "km": 0.0, "county": "Nassau County", "state": "New York",
                                 "code": "NY", "street": "Bayview Ave", "zip": "11771"}

The outlines are the US Census Bureau's cartographic boundary files (public domain) of all places and counties, 35 MB
once per folder. The street and the ZIP code come from its file of the streets with addresses in that one county, 0.1 to
26 MB, so the Bureau's server sees that a computer has asked for the county. A house number is left out on purpose: a
located place can be 750 m off, so it would name somebody else's house.
"""
import math
import struct
import subprocess
import zipfile
from contextlib import suppress
from itertools import pairwise

CENSUS = "https://www2.census.gov/geo/tiger/"
OUTLINES, STREETS = "GENZ2024/shp/cb_2024_us_{}_500k.zip", "TIGER2024/ADDRFEAT/tl_2024_{}_addrfeat.zip"
AREA, LINE = 5, 3                              # the kinds of shape in the files; anything else is an empty row
FARTHEST = 40                                  # km: a town that is farther away than this is no help
STREET, ZIP = 1, 5                             # km: the same for a street, and for the ZIP code of the nearest one


def fetched(source, path):
    """A file of the Census Bureau, downloaded on first use."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix(".part")
        subprocess.run(["curl", "-fsSL", "--proto", "=https", "--retry", "3", "--max-time", "300", "-o", str(part),
                        CENSUS + source], check=True, capture_output=True)
        part.replace(path)
    return path


def outlines(kind, folder):
    """The zip of all areas of one kind, "place" or "county"."""
    return fetched(OUTLINES.format(kind), folder / f"us_{kind}.zip")


def streets(county, folder):
    """The zip of the streets with addresses in one county, given by its number."""
    return fetched(STREETS.format(county), folder / f"streets_{county}.zip")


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


def distance(lines, lat, lon):
    """How far a point is from some lines, in km, and on which side of the nearest one it is: "L" or "R"."""
    kx, ky = 111.32 * math.cos(math.radians(lat)), 110.95
    best = math.inf, None
    for line in lines:
        xy = [((x - lon) * kx, (y - lat) * ky) for x, y in line]
        for (x0, y0), (x1, y1) in pairwise(xy):
            dx, dy = x1 - x0, y1 - y0
            t = min(1, max(0, -(x0 * dx + y0 * dy) / (dx * dx + dy * dy or 1)))
            far = math.hypot(x0 + t * dx, y0 + t * dy)
            if far < best[0]:
                best = far, "L" if x0 * dy > y0 * dx else "R"
    return best


def inside(rings, lat, lon):
    """Whether an area holds a point. rings: its outlines, and those of its holes."""
    odd = False
    for ring in rings:
        for (x0, y0), (x1, y1) in pairwise(ring):
            if (y0 > lat) != (y1 > lat) and x0 + (lat - y0) * (x1 - x0) / (y1 - y0) > lon:
                odd = not odd
    return odd


def nearest(path, lat, lon, kind=AREA, farthest=FARTHEST):
    """(km, its row, side) of the shape in a zip that holds the point or is nearest to it, or None beyond farthest."""
    with zipfile.ZipFile(path) as z:
        parts = {n[-3:]: z.read(n) for n in z.namelist() if n.endswith((".shp", ".shx", ".dbf"))}
    shp, shx, best = parts["shp"], parts["shx"], None
    up, wide = farthest / 110.95, farthest / (111.32 * math.cos(math.radians(lat)))
    for n in range((len(shx) - 100) // 8):
        at = struct.unpack_from(">i", shx, 100 + 8 * n)[0] * 2 + 8
        if struct.unpack_from("<i", shp, at)[0] != kind:
            continue
        west, south, east, north = struct.unpack_from("<4d", shp, at + 4)
        if not (west - wide < lon < east + wide and south - up < lat < north + up):
            continue
        lines, points = struct.unpack_from("<2i", shp, at + 36)
        starts = [*struct.unpack_from(f"<{lines}i", shp, at + 44), points]
        flat = struct.unpack_from(f"<{2 * points}d", shp, at + 44 + 4 * lines)
        xy = list(zip(flat[::2], flat[1::2], strict=True))
        shape = [xy[a:b] for a, b in pairwise(starts)]
        if kind == AREA and inside(shape, lat, lon):
            best = 0.0, n, None
            break
        far, side = distance(shape, lat, lon)
        if far < farthest and (best is None or far < best[0]):
            best = far, n, side
    return best and (best[0], table(parts["dbf"])(best[1]), best[2])


def street(county, lat, lon, folder):
    """The nearest street with addresses, and the ZIP code on the point's side of it."""
    found = nearest(streets(county, folder), lat, lon, LINE, ZIP)
    if not found:
        return {}
    far, row, side = found
    code = row[f"ZIP{side}"] or row["ZIPL"] or row["ZIPR"]
    return dict(street=row["FULLNAME"] or None if far < STREET else None, zip=code or None)


def near(lat, lon, folder):
    """What the page shows beside the coordinates. A part that isn't known is None."""
    town, county = (nearest(outlines(kind, folder), lat, lon) for kind in ("place", "county"))
    found = dict(town=town and town[1]["NAME"], km=town and round(town[0], 1), county=county and county[1]["NAMELSAD"],
                 state=county and county[1]["STATE_NAME"], code=county and county[1]["STUSPS"], street=None, zip=None)
    if county:
        with suppress(OSError, subprocess.CalledProcessError):            # the rest is worth showing without a street
            found |= street(county[1]["GEOID"], lat, lon, folder)
    return found
