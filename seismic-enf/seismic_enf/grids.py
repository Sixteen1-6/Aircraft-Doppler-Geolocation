"""Which North American grid (synchronous interconnection) a station sits on, from its coordinates.

Deliberately coarse and conservative: stations near a seam between grids are labelled "ambiguous"
and left out, rather than guessed. The agreement check in consensus.py is the real test: a station on
the wrong grid never follows the others.
"""
from __future__ import annotations

GRIDS = ("US-EAST", "US-WEST", "US-TEXAS")
NOMINAL_HZ = 60.0

# (lon, lat) outlines, rough by design
TEXAS_STATE = [(-106.65, 31.9), (-103.06, 32.0), (-103.04, 36.5), (-100.0, 36.5), (-100.0, 34.56),
               (-94.04, 33.55), (-94.04, 31.0), (-93.6, 29.7), (-97.2, 25.9), (-99.2, 26.4),
               (-101.4, 29.8), (-103.2, 29.0), (-104.7, 29.7), (-106.6, 31.8)]
ERCOT_CORE = [(-104.2, 29.6), (-104.2, 31.9), (-102.8, 32.1), (-101.0, 33.5), (-98.0, 34.0),
              (-96.0, 33.6), (-95.3, 33.0), (-95.0, 31.0), (-95.0, 29.3), (-97.2, 26.0),
              (-99.2, 26.4), (-101.4, 29.8), (-103.2, 29.2)]
QUEBEC = [(-79.5, 45.0), (-74.5, 45.0), (-71.0, 45.0), (-64.0, 48.0), (-57.0, 51.5), (-64.0, 60.0),
          (-79.5, 62.5)]
WEST_OF = -105.0     # Western Interconnection west of this (outside Texas)
EAST_OF = -101.0     # Eastern Interconnection east of this (outside Texas and Quebec)
CONUS_BOX = dict(minlat=24.5, maxlat=49.5, minlon=-125.0, maxlon=-66.5)


def _inside(lon, lat, poly):
    c, n = False, len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / (y2 - y1 + 1e-12) + x1:
            c = not c
    return c


def assign_grid(lat, lon):
    if _inside(lon, lat, TEXAS_STATE):
        return "US-TEXAS" if _inside(lon, lat, ERCOT_CORE) else "ambiguous"
    if _inside(lon, lat, QUEBEC):
        return "QUEBEC"
    if lon < WEST_OF:
        return "US-WEST"
    if lon > EAST_OF:
        return "US-EAST"
    return "ambiguous"
