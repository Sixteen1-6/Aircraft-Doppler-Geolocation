"""Ground height anywhere in the US from the free AWS terrain tiles (Terrarium PNG, ~250 m cells at zoom 9).

Without this, the fit in step 3 could move the microphone up or down by a kilometre to make a wrong
pair fit, which is physically impossible: a microphone sits on the ground.
"""
import math
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from common import WORK

ZOOM = 9
URL = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
GEOID = -30.0          # geoid height near the eastern US (m); turns sea-level heights into GPS heights
_cache = {}


def _xy(lat, lon):
    n = 2 ** ZOOM
    x = (np.asarray(lon) + 180.0) / 360.0 * n
    lr = np.radians(np.asarray(lat))
    y = (1.0 - np.log(np.tan(lr) + 1 / np.cos(lr)) / math.pi) / 2.0 * n
    return x, y


def _tile(tx, ty):
    key = (int(tx), int(ty))
    if key in _cache:
        return _cache[key]
    p = WORK / "terrain" / f"{ZOOM}_{key[0]}_{key[1]}.png"
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        raw = urllib.request.urlopen(URL.format(z=ZOOM, x=key[0], y=key[1]), timeout=60).read()
        p.write_bytes(raw)
    import matplotlib.image as mi
    a = np.round(mi.imread(p)[..., :3] * 255.0)
    _cache[key] = a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768
    return _cache[key]


def prefetch(lats, lons):
    x, y = _xy(lats, lons)
    keys = sorted({(int(a), int(b)) for a, b in zip(np.floor(x), np.floor(y))})
    with ThreadPoolExecutor(16) as ex:
        list(ex.map(lambda k: _tile(*k), keys))
    return len(keys)


def ground(lat, lon):
    """Ground height above sea level (m), nearest cell."""
    x, y = _xy(lat, lon)
    tx, ty = np.floor(x), np.floor(y)
    px = np.clip(((x - tx) * 256).astype(int), 0, 255)
    py = np.clip(((y - ty) * 256).astype(int), 0, 255)
    out = np.empty(np.shape(x))
    for i, (a, b, c, d) in enumerate(zip(np.ravel(tx), np.ravel(ty), np.ravel(px), np.ravel(py))):
        out.flat[i] = _tile(a, b)[d, c]
    return out
