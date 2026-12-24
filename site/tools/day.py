"""Build the front page's pictures and numbers, site/data/, from one real run on the Oyster Bay recording.

    python site/tools/day.py DATA [PART ...]

DATA: the folder of `./locate --data`, after tools/search.py has run on it: that keeps the whole search in DATA/how.
PART, all of them when none is named:

    places    places.webp: every place at which two planes or more fit the sound at the same start
    sound     sound.webp: the hour as the program sees it
    numbers   day.json: what each step of the search left, from the walkthrough's places.json
    tracks    tracks.webp: every flight of that day, the jets too. So it needs the day's whole archive
              (adsb.extract with archive=True): the packed days leave them out

The pictures are white, more or less see-through, so the page gives them their colours. The maps are in the Albers
projection of us-atlas' states-albers-10m.json (975 x 610), so points and outlines share one plane. They only show how
many flights or places lie on a pixel: no single aircraft can be picked out.
"""
import ast
import json
import os
import pickle
import sys
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image

SITE = Path(__file__).resolve().parents[1]
OUT = SITE / "data"
sys.path[:0] = [str(SITE.parent), str(SITE.parent / "flyover-locate")]
DATE = "2026-09-08"
W, H, ZOOM = 975, 610, 2


def albers(lat, lon):
    """d3.geoAlbers at scale 1300, moved to (487.5, 305): the projection us-atlas uses for the lower 48 states."""
    p0, p1 = np.radians(29.5), np.radians(45.5)
    n = (np.sin(p0) + np.sin(p1)) / 2
    c = np.cos(p0) ** 2 + 2 * n * np.sin(p0)
    r0 = np.sqrt(c) / n

    def raw(la, lo):
        r = np.sqrt(np.maximum(c - 2 * n * np.sin(la), 0)) / n
        return r * np.sin(n * lo), r0 - r * np.cos(n * lo)

    x, y = raw(np.radians(lat), np.radians(np.asarray(lon) + 96))
    x0, y0 = raw(np.radians(38.7), np.radians(-0.6))
    return 487.5 + 1300 * (x - x0), 305 - 1300 * (y - y0)


def white(name, clear, quality=60):
    """A white picture, see-through where `clear` is 0 and solid where it is 1. The first row is the top one."""
    rgba = np.full((*clear.shape, 4), 255, np.uint8)
    rgba[..., 3] = np.round(np.clip(clear, 0, 1) * 255)
    Image.fromarray(rgba).save(OUT / name, quality=quality, alpha_quality=quality, method=6)
    print(name, clear.shape[::-1], (OUT / name).stat().st_size)


def count(lat, lon, zoom):
    """How many of these positions lie on each pixel of the US map."""
    x, y = albers(np.asarray(lat, float), np.asarray(lon, float))
    i, j = np.floor(x * zoom), np.floor(y * zoom)
    w, h = round(W * zoom), round(H * zoom)
    ok = (i >= 0) & (i < w) & (j >= 0) & (j < h)
    return np.bincount((j[ok] * w + i[ok]).astype(np.int64), minlength=w * h).reshape(h, w)


# ---- the parts ------------------------------------------------------------------------------------------------------

def places(kept):
    from flyby import units
    _, found, _, _ = pickle.loads((kept / "search.pickle").read_bytes())
    v = np.log1p(count(*units.to_degrees(found.y, found.x), 1.2))
    white("places.webp", v / np.log1p(25))
    print(len(found.y), "places")


def sound(kept):
    """1.5 s a column, 1 % of pitch a row, 36 to 850 Hz, every octave equally high."""
    picture, _ = pickle.loads((kept / "picture.pickle").read_bytes())
    n = len(picture) // 3 * 3
    v = picture[:n, :632].reshape(n // 3, 3, 316, 2).mean((1, 3))
    v /= 1.4826 * np.median(np.abs(v - np.median(v)))          # in standard deviations of the noise
    white("sound.webp", np.clip((v - .8) / 6.5, 0, 1).T[::-1] ** .85)


def numbers(_):
    run = json.loads((SITE / "how" / "data" / "places.json").read_text())
    counts, answer = run["counts"], run["answer"]
    data = {"date": DATE, "aircraft": counts["aircraft"], "agree": counts["agree"],
            "answer": {k: answer[k] for k in ("outcome", "off", "east", "north", "start", "luck")},
            "places": [[x, y, points] for x, y, points, *_ in run["places"]]}         # on the map, the best first
    (OUT / "day.json").write_text(json.dumps(data, separators=(",", ":")))
    print("day.json", (OUT / "day.json").stat().st_size, {k: v for k, v in data.items() if k != "places"},
          len(data["places"]), "places")


def points(cache, chunk=4_000_000):
    """The day's positions, a slice of rows at a time: the whole array can be larger than memory."""
    with zipfile.ZipFile(cache) as z, z.open("pts.npy") as f:
        version = np.lib.format.read_magic(f)
        head = f.read(int.from_bytes(f.read(2 if version[0] == 1 else 4), "little"))
        meta = ast.literal_eval(head.decode("latin1"))
        dtype, (rows, cols) = np.dtype(meta["descr"]), meta["shape"]
        assert not meta["fortran_order"]
        for i in range(0, rows, chunk):
            n = min(chunk, rows - i)
            yield np.frombuffer(f.read(n * cols * dtype.itemsize), dtype).reshape(n, cols)


def tracks(_):
    from flyby import units
    from flyloc import adsb
    cache = adsb.cache_path(DATE, (units.SOUTH, units.WEST, units.NORTH, units.EAST))
    with np.load(cache, allow_pickle=False) as z:
        if "without" in z:
            sys.exit(f"{cache} was made from a packed day, which has no jets")
    v = np.log1p(sum(count(p[:, 1], p[:, 2], ZOOM) for p in points(cache)))
    white("tracks.webp", v / np.percentile(v[v > 0], 99.5))


PARTS = {"places": places, "sound": sound, "numbers": numbers, "tracks": tracks}


def main():
    if len(sys.argv) < 2 or set(sys.argv[2:]) - set(PARTS):
        raise SystemExit(__doc__)
    data, parts = Path(sys.argv[1]).resolve(), sys.argv[2:]
    os.environ["FLYLOC_DATA"] = str(data)
    for name in parts or PARTS:
        PARTS[name](data / "how")


if __name__ == "__main__":
    main()
