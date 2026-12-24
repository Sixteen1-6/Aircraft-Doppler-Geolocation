"""Where to look, if that is known: between two latitudes and two longitudes, or in one state or several.

The states' outlines are the Census Bureau's of 2017, as us-atlas publishes them (states-10m.json). They are simplified:
against finer ones they miss up to 4 km of land at a border, and small islands up to 18 km from the coast. The right
place must never be lost to a drawing, so a state counts for a little more than its outline. That holds all of its land
but the Farallon Islands, 33 km off the outline of California, where only researchers live.
"""
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .ground import STEP
from .units import EAST, M_LAT, M_LON, NORTH, SOUTH, WEST, cos_lat, to_degrees, to_map

STATES = dict(
    AL="Alabama", AR="Arkansas", AZ="Arizona", CA="California", CO="Colorado", CT="Connecticut",
    DC="District of Columbia", DE="Delaware", FL="Florida", GA="Georgia", IA="Iowa", ID="Idaho", IL="Illinois",
    IN="Indiana", KS="Kansas", KY="Kentucky", LA="Louisiana", MA="Massachusetts", MD="Maryland", ME="Maine",
    MI="Michigan", MN="Minnesota", MO="Missouri", MS="Mississippi", MT="Montana", NC="North Carolina",
    ND="North Dakota", NE="Nebraska", NH="New Hampshire", NJ="New Jersey", NM="New Mexico", NV="Nevada", NY="New York",
    OH="Ohio", OK="Oklahoma", OR="Oregon", PA="Pennsylvania", RI="Rhode Island", SC="South Carolina",
    SD="South Dakota", TN="Tennessee", TX="Texas", UT="Utah", VA="Virginia", VT="Vermont", WA="Washington",
    WI="Wisconsin", WV="West Virginia", WY="Wyoming")
OVER, OUT = 5000.0, 25_000.0   # m beyond the outline: into another state, and where no state is (sea, lakes, abroad)
CELL = 0.01                    # degrees: a spot of the picture in which the states are drawn


@dataclass(eq=False)
class Area:
    """A part of the country."""
    name: str                  # in words: "New York"
    holds: Callable            # (y, x) of places on the map -> which of them lie in it
    trust: float = 1.0         # the chance that it holds the right place


def box(south, west, north, east):
    """All places between these degrees, and one spot of the sweep more, because solve.py moves places a little."""
    if south > NORTH or north < SOUTH or west > EAST or east < WEST:
        raise ValueError("the area lies outside the lower 48 states")
    (y0, y1), (x0, x1) = to_map(np.array([south, north]), np.array([west, east]))

    def holds(y, x):
        more = STEP / np.cos(np.radians(SOUTH + y / M_LAT))
        return (y >= y0 - STEP) & (y <= y1 + STEP) & (x >= x0 - more) & (x <= x1 + more)

    return Area("the area", holds)


def states(text):
    """The states named in the text, by two letters or in full, with commas between: "NY" or "New York, CT"."""
    letters = {name.casefold(): code for code, name in STATES.items()} | {code.casefold(): code for code in STATES}
    asked = [" ".join(word.split()) for word in text.split(",")]
    if wrong := [word for word in asked if word.casefold() not in letters]:
        raise ValueError(f"{wrong[0]!r} is none of the lower 48 states: give two letters (NY) or the name (New York)")
    asked = sorted({letters[word.casefold()] for word in asked})
    outlines, inside = _outlines(), np.zeros((round((NORTH - SOUTH) / CELL), round((EAST - WEST) / CELL)), bool)
    rest = [name for code, name in STATES.items() if code not in asked]
    others = _drawn(inside.shape, [line for name in rest for line in outlines[name]])
    for code in asked:
        inside |= _around(_drawn(inside.shape, outlines[STATES[code]]), others)

    def holds(y, x):
        lat, lon = to_degrees(y, x)
        row = np.clip((lat - SOUTH) / CELL, 0, inside.shape[0] - 1).astype(int)
        return inside[row, np.clip((lon - WEST) / CELL, 0, inside.shape[1] - 1).astype(int)]

    return Area(" or ".join(STATES[code] for code in asked), holds)


def part(likely, within):
    """How much of one area lies in the other, by spots every 0.05 degrees. 0 or 1: its edge doesn't run through it."""
    y, x = to_map(*(v.ravel() for v in np.meshgrid(np.arange(SOUTH, NORTH, 0.05), np.arange(WEST, EAST, 0.05))))
    there = within.holds(y, x)
    return float(likely.holds(y[there], x[there]).mean()) if there.any() else 1.0


def _outlines():
    """{name: [outline of each part, points of (lon, lat)]}. The file is TopoJSON: a border that two states share is
    stored once, as small steps from point to point, and an outline names the borders it is made of."""
    file = json.loads(Path(__file__).with_name("states-10m.json").read_text())
    step, origin = file["transform"]["scale"], file["transform"]["translate"]
    borders = [np.cumsum(b, axis=0) * step + origin for b in file["arcs"]]
    out = {}
    for state in file["objects"]["states"]["geometries"]:
        parts = state["arcs"] if state["type"] == "MultiPolygon" else [state["arcs"]]
        out[state["properties"]["name"]] = [
            np.concatenate([borders[i] if i >= 0 else borders[~i][::-1] for i in part[0]]) for part in parts]
    return out


def _drawn(shape, outlines):
    """A picture of the map, row 0 in the south: which cells lie within one of the outlines."""
    from PIL import Image, ImageDraw

    picture = Image.new("1", shape[::-1])
    pen = ImageDraw.Draw(picture)
    for line in outlines:
        pen.polygon([tuple(p) for p in ((line - [WEST, SOUTH]) / CELL - 0.5).tolist()], fill=1, outline=1)
    return np.array(picture)


def _around(state, others):
    """The state with OVER m of the states around it, and OUT m of what belongs to none."""
    from scipy.ndimage import distance_transform_edt

    rows, columns = np.flatnonzero(state.any(1)), np.flatnonzero(state.any(0))
    more = int(OUT / (CELL * M_LAT * 0.6)) + 1                               # cells: enough, also farthest north
    part = (slice(max(0, rows[0] - more), rows[-1] + more), slice(max(0, columns[0] - more), columns[-1] + more))
    north = CELL * M_LAT
    east = CELL * M_LON * cos_lat((rows[0] + rows[-1]) / 2 * north)
    away = distance_transform_edt(~state[part], sampling=(north, east))
    out = np.zeros_like(state)
    out[part] = (away <= OVER) | ((away <= OUT) & ~others[part])
    return out
