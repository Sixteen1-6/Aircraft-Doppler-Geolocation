"""The search area: a regular lat/lon grid over CONUS land, with cell areas.

A cell is in the grid when any point of a lattice x lattice sample lattice inside it is on land (inside the
committed outline). Its area is the exact area of the lat/lon rectangle times the share of sample points on
land, and the range model is evaluated at the mean of those land points. This keeps harbour, beach and island
cells, which a "cell centre on land" rule drops.
"""
from __future__ import annotations

import dataclasses
import functools
import hashlib
import json
import math

import numpy as np

from birdloc import paths
from birdloc.config import DEFAULT


@dataclasses.dataclass(frozen=True)
class Grid:
    step: float
    lattice: int
    lat0: float                 # south edge of row 0
    lon0: float                 # west edge of column 0
    n_rows: int
    n_cols: int
    row: np.ndarray             # per cell: row and column in the full rectangle
    col: np.ndarray
    lat: np.ndarray             # per cell: evaluation point (mean of the land sample points)
    lon: np.ndarray
    land_fraction: np.ndarray
    area_km2: np.ndarray        # land area of the cell
    index: np.ndarray           # (n_rows, n_cols) -> cell number, -1 where the cell is not in the grid
    outline_file: str
    outline_sha256: str

    @property
    def n_cells(self):
        return int(self.lat.size)

    @property
    def total_area_km2(self):
        return float(self.area_km2.sum())

    @property
    def prior(self):
        return self.area_km2 / self.area_km2.sum()

    def cell_of(self, lat, lon):
        """Number of the grid cell containing the point, or -1."""
        r = math.floor((lat - self.lat0) / self.step)
        c = math.floor((lon - self.lon0) / self.step)
        if 0 <= r < self.n_rows and 0 <= c < self.n_cols:
            return int(self.index[r, c])
        return -1

    def locate_cell(self, lat, lon):
        """(cell, snap_km): the containing cell with 0.0, else the nearest cell and the distance to it."""
        i = self.cell_of(lat, lon)
        if i >= 0:
            return i, 0.0
        d = haversine_km(lat, lon, self.lat, self.lon)
        i = int(np.argmin(d))
        return i, float(d[i])

    def bounds(self, i):
        """(south, west, north, east) of cell i."""
        s = self.lat0 + self.step * int(self.row[i])
        w = self.lon0 + self.step * int(self.col[i])
        return s, w, s + self.step, w + self.step


def haversine_km(lat1, lon1, lat2, lon2, radius_km=DEFAULT.earth_radius_km):
    """Great-circle distance in km; inputs in degrees, NumPy broadcasting."""
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp = p2 - p1
    dl = np.radians(lon2) - np.radians(lon1)
    h = np.sin(dp / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * radius_km * np.arcsin(np.sqrt(np.clip(h, 0.0, 1.0)))


def rect_area_km2(lat_s, lat_n, dlon_deg, radius_km=DEFAULT.earth_radius_km):
    """Exact area of a lat/lon rectangle on the sphere."""
    return radius_km ** 2 * np.radians(dlon_deg) * (np.sin(np.radians(lat_n)) - np.sin(np.radians(lat_s)))


def load_outline(path=None):
    """(rings, sha256): every ring of the outline as an (n, 2) array of lon, lat."""
    path = path or paths.DATA_DIR / DEFAULT.outline_file
    raw = path.read_bytes()
    doc = json.loads(raw.decode("utf-8"))
    rings = [np.asarray(ring, dtype=np.float64) for poly in doc["geometry"]["coordinates"] for ring in poly]
    return rings, hashlib.sha256(raw).hexdigest()


def points_on_land(lats, lons, rings):
    """Even-odd test of every (lat, lon) pair of the product lats x lons against all rings together.

    Returns a boolean array (len(lats), len(lons)). Holes work because a hole's ring adds a second crossing.
    """
    x1 = np.concatenate([r[:-1, 0] for r in rings])
    y1 = np.concatenate([r[:-1, 1] for r in rings])
    x2 = np.concatenate([r[1:, 0] for r in rings])
    y2 = np.concatenate([r[1:, 1] for r in rings])
    lons = np.asarray(lons, dtype=np.float64)
    out = np.zeros((len(lats), lons.size), dtype=bool)
    for k, y in enumerate(np.asarray(lats, dtype=np.float64)):
        hit = (y1 > y) != (y2 > y)
        if not hit.any():
            continue
        xc = np.sort(x1[hit] + (y - y1[hit]) * (x2[hit] - x1[hit]) / (y2[hit] - y1[hit]))
        out[k] = (xc.size - np.searchsorted(xc, lons, side="right")) % 2 == 1
    return out


def point_on_land(lat, lon, rings=None):
    rings = rings if rings is not None else load_outline()[0]
    return bool(points_on_land([lat], [lon], rings)[0, 0])


@functools.lru_cache(maxsize=4)
def build_grid(step=DEFAULT.grid_step_deg, lattice=DEFAULT.lattice, outline_file=DEFAULT.outline_file,
               radius_km=DEFAULT.earth_radius_km):
    rings, sha = load_outline(paths.DATA_DIR / outline_file)
    allpts = np.concatenate(rings)
    lon0 = math.floor(allpts[:, 0].min() / step) * step
    lat0 = math.floor(allpts[:, 1].min() / step) * step
    n_cols = math.ceil((allpts[:, 0].max() - lon0) / step)
    n_rows = math.ceil((allpts[:, 1].max() - lat0) / step)
    off = (np.arange(lattice) + 0.5) / lattice * step
    sub_lat = (lat0 + step * np.arange(n_rows)[:, None] + off[None, :]).ravel()
    sub_lon = (lon0 + step * np.arange(n_cols)[:, None] + off[None, :]).ravel()
    land = points_on_land(sub_lat, sub_lon, rings)
    land4 = land.reshape(n_rows, lattice, n_cols, lattice)
    count = land4.sum(axis=(1, 3))
    safe = np.maximum(count, 1)
    lat_mean = (land4 * sub_lat.reshape(n_rows, lattice, 1, 1)).sum(axis=(1, 3)) / safe
    lon_mean = (land4 * sub_lon.reshape(1, 1, n_cols, lattice)).sum(axis=(1, 3)) / safe
    row, col = np.nonzero(count)
    frac = count[row, col] / lattice ** 2
    lat_s = lat0 + step * row
    area = rect_area_km2(lat_s, lat_s + step, step, radius_km) * frac
    index = np.full((n_rows, n_cols), -1, dtype=np.int64)
    index[row, col] = np.arange(row.size)
    arrays = dict(row=row, col=col, lat=lat_mean[row, col], lon=lon_mean[row, col], land_fraction=frac,
                  area_km2=area, index=index)
    for a in arrays.values():
        a.setflags(write=False)
    return Grid(step=step, lattice=lattice, lat0=lat0, lon0=lon0, n_rows=n_rows, n_cols=n_cols,
                outline_file=outline_file, outline_sha256=sha, **arrays)


def grid_for(cfg):
    return build_grid(cfg.grid_step_deg, cfg.lattice, cfg.outline_file, cfg.earth_radius_km)


def week_of(date_text):
    """The range model's 48-week year: four weeks per month, the fourth takes the rest of the month."""
    year, month, day = (int(x) for x in date_text.split("-"))
    if not (1 <= month <= 12 and 1 <= day <= 31):
        raise ValueError(f"not a date: {date_text}")
    del year
    return (month - 1) * 4 + min(4, (day - 1) // 7 + 1)
