"""The height of the ground over the lower 48 states, every 500 m.

It comes from the public AWS terrain tiles (zoom 8, about 470 m per pixel): some 950 small pictures, about 70 MB,
downloaded once. How high a plane is above a listener matters most when it passes low and close, so the plain and the
mountains must not be mixed up; hills smaller than the grid don't change a pitch curve that can be measured.
"""
import math

import numba as nb
import numpy as np

from .units import EAR_GPS, EAST, M_LAT, M_LON, NORTH, SOUTH, WEST, cos_lat

URL = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
ZOOM, TILE = 8, 256
STEP = 500.0                   # m between grid points, north and east
ROWS = int((NORTH - SOUTH) * M_LAT / STEP) + 1
COLUMNS = int((EAST - WEST) * M_LON * math.cos(math.radians(SOUTH)) / STEP) + 1


def _pixel(lat, lon):
    """Pixel column and row of places in the tiles' world map (web Mercator)."""
    n = TILE * 2 ** ZOOM
    s = np.radians(lat)
    return (np.asarray(lon) + 180) / 360 * n, (1 - np.log(np.tan(s) + 1 / np.cos(s)) / math.pi) / 2 * n


def _world(folder):
    """All tiles of the area as one picture of heights, and its first column and row. Missing tiles are sea."""
    from PIL import Image

    from flyloc import net

    (c0, c1), (r1, r0) = _pixel(np.array([SOUTH, NORTH]), np.array([WEST, EAST]))
    x0, x1, y0, y1 = (int(v) // TILE for v in (c0, c1, r0, r1))
    tiles = {(x, y): folder / "tiles" / f"{ZOOM}_{x}_{y}.png" for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)}
    net.download_many([(URL.format(z=ZOOM, x=x, y=y), p) for (x, y), p in tiles.items()])
    world = np.zeros(((y1 - y0 + 1) * TILE, (x1 - x0 + 1) * TILE), np.float32)
    for (x, y), p in tiles.items():
        rgb = np.asarray(Image.open(p).convert("RGB"), np.float32)
        r, c = (y - y0) * TILE, (x - x0) * TILE
        world[r:r + TILE, c:c + TILE] = rgb[..., 0] * 256 + rgb[..., 1] + rgb[..., 2] / 256 - 32768
    return np.maximum(world, 0), x0 * TILE, y0 * TILE


def load(data):
    """The grid, metres above the sea: ground[row, column], row 0 in the south, column 0 in the west."""
    folder = data / "flyby" / "ground"
    path = folder / f"ground_{STEP:.0f}m.npy"
    if not path.exists():
        folder.mkdir(parents=True, exist_ok=True)
        print("  ground heights: downloading about 70 MB, once", flush=True)
        world, c0, r0 = _world(folder)
        lat = SOUTH + np.arange(ROWS) * STEP / M_LAT
        grid = np.empty((ROWS, COLUMNS), np.float32)
        for i, la in enumerate(lat):
            lon = WEST + np.arange(COLUMNS) * STEP / (M_LON * math.cos(math.radians(la)))
            c, r = _pixel(la, lon)
            c = np.clip(c.astype(int) - c0, 0, world.shape[1] - 1)
            grid[i] = world[min(max(int(r) - r0, 0), world.shape[0] - 1), c]
        tmp = path.with_suffix(".tmp.npy")
        np.save(tmp, grid)
        tmp.replace(path)
    return np.asarray(np.load(path, mmap_mode="r"))


@nb.njit(cache=True, nogil=True, error_model="numpy")
def ear_height(y, x, ground):
    """GPS height of a microphone at the place (y, x)."""
    r = min(ROWS - 1, max(0, int(round(y / STEP))))
    c = min(COLUMNS - 1, max(0, int(round(x * cos_lat(r * STEP) / STEP))))
    return ground[r, c] + EAR_GPS
