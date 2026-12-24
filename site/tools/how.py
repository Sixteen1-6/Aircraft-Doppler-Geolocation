"""Build the walkthrough's older data files, site/how/data/, from the Oyster Bay example: the traces of its first three
planes, the flights around the microphone and a day of flights over the US. What the search saw comes from search.py.

    WALK_DATA=... python site/tools/how.py SPEC.npz [PART ...]

SPEC.npz: `afg_cli.py spectrogram audio/oyster_bay.webm --out ob` (afg's default settings). WALK_DATA: the folder with
the day's flights (step 1 of walkthrough/oyster_bay/us). PART: pictures, planes, day, us; without one, all of them.

Every picture is plain 8-bit grey, one level per pixel; the page gives it its colours, and pictures.json says which
time, pitch and loudness a pixel stands for. No aircraft is named by more than its type.
"""
import csv
import gzip
import json
import os
import sys
from pathlib import Path

import numpy as np
from day import albers  # site/tools/day.py: the US map's projection
from local import BOX, LAT0, LON0, east_north  # site/tools/local.py: the local map's scale
from PIL import Image
from scipy.ndimage import gaussian_filter1d, map_coordinates, uniform_filter1d

SITE = Path(__file__).resolve().parents[1]
REPO = SITE.parent
OB = REPO / "walkthrough" / "oyster_bay"
US = OB / "us"
AFG = REPO / "audio-flyover-geolocation" / "skills" / "en" / "audio-flyover-geolocation" / "scripts"
OUT = SITE / "how" / "data"
sys.path[:0] = [str(US), str(REPO / "flyover-locate"), str(AFG)]

C = 343.0                                     # m/s, the program's speed of sound
START = 1788898650.0                          # the recording's start, UTC
MIC = (0.0, 0.0, 5.0)                         # m: the answer, a little above the sea
# a plane's trace, its curve as traced in the picture, its type, and when it was closest (s)
PLANES = [("a1dfeb", "E1.csv", "Pilatus PC-12", 2155.7), ("ace391", "E2.csv", "King Air 350", 3078.6),
          ("aa61d2", None, "Piper Twin Comanche", 1407.9)]
KINDS = {"jet": "jet", "prop": "propeller", "rotor": "helicopter", "unknown": "unknown"}
FMIN, FMAX = 60.0, 210.0                      # Hz: the band of the hour's picture
COLUMN = 1.8                                  # s, one column of the hour's picture
STEADY = 20.0                                 # s: a tone held longer than about half of this is steady (afg)


def save(name, data):
    p = OUT / name
    p.write_text(json.dumps(data, separators=(",", ":")))
    print(name, p.stat().st_size)


# ---- pictures ----------------------------------------------------------------------------------------------------

def grey(a, lo, hi, gamma=1.0):
    """Loudness (dB) as levels 0 to 255: lo and below is 0, hi and above 255."""
    return np.round(np.clip((a - lo) / (hi - lo), 0, 1) ** gamma * 255).astype(np.uint8)


def picture(name, levels, t, f, quality=70, **more):
    """One WebP, high pitch at the top, and its axes: the outer edges in s and Hz."""
    p = OUT / name
    how = {"lossless": True, "quality": 100} if more.get("exact") else {"quality": quality}
    Image.fromarray(levels[::-1]).save(p, method=6, **how)
    print(name, levels.shape[::-1], p.stat().st_size)
    return {"w": levels.shape[1], "h": levels.shape[0], "t": [round(v, 3) for v in t], "f": [round(v, 3) for v in f],
            **more}


def rows(f, lo, hi, n):
    """The bins between two pitches, a multiple of n of them, and the outer edges of that band."""
    k = np.flatnonzero((f >= lo) & (f <= hi))
    k = k[:len(k) // n * n]
    half = (f[1] - f[0]) / 2
    return k, (f[k[0]] - half, f[k[-1]] + half)


def shrink(a, n, m):
    """Means over n rows and m columns."""
    return a.reshape(len(a) // n, n, -1, m).mean((1, 3))


def hour(a, t, k):
    """The whole hour at COLUMN s a column and two bins a row; the frames (0.2 s apart) go to the column they are in."""
    col = (t / COLUMN).astype(int)
    first = np.r_[0, np.flatnonzero(np.diff(col)) + 1]
    s = np.add.reduceat(a[k], first, axis=1) / np.diff(np.r_[first, len(col)])
    return shrink(s, 2, 1)


def window(t, middle, half, n):
    """The frames within half s of a moment, a multiple of n of them, and the outer edges of that stretch."""
    hop = t[1] - t[0]
    j0 = int(round((middle - half - t[0]) / hop + 0.5))
    j = np.arange(j0, j0 + int(round(2 * half / hop)) // n * n)
    return j, (t[j[0]] - hop / 2, t[j[-1]] + hop / 2)


def pictures(spec):
    from afg.audio import remove_steady
    with np.load(spec) as z:
        f, t, flat = z["f"], z["t"], z["W"]
    clean = remove_steady(flat, float(t[1] - t[0]), STEADY)
    k, band = rows(f, FMIN, FMAX, 2)
    axes = {"hour-clean.webp": picture("hour-clean.webp", grey(hour(clean, t, k), 1.5, 8, 0.7), (0, 3600), band, 40,
                                       db=[1.5, 8], gamma=0.7)}
    for i, (plane, low) in enumerate(zip(PLANES, (60, 60, 50)), 1):
        k, band = rows(f, low, low + 140, 1)
        j, span = window(t, plane[3], 120, 2)
        db = np.clip(shrink(clean[np.ix_(k, j)], 1, 2), 0, 30)
        name = f"crop{i}-clean.webp"
        axes[name] = picture(name, (np.round(db * 2) * 4).astype(np.uint8), span, band, exact=True, per_db=8)
    save("pictures.json", axes)


# ---- the planes that were heard, and the sky around them -----------------------------------------------------------

def flight(hexid, middle, half=300.0, step=4.0):
    """[seconds into the recording, east, north, height above the sea (m)] of a plane, every `step` s. Between two
    broadcasts (up to 20 s apart) it follows their speed and heading; a 2 s blur takes out the jitter."""
    d = json.loads(gzip.decompress((OB / "adsb" / f"trace_full_{hexid}.json.gz").read_bytes()))
    pts = []
    for p in d["trace"]:
        t = d["timestamp"] + p[0] - START
        alt = p[10] if len(p) > 10 and p[10] is not None else p[3]
        if abs(t - middle) < half + 60 and isinstance(alt, (int, float)) and None not in (p[4], p[5]):
            speed, way = p[4] * 0.514444, np.radians(p[5])
            # above the sea, which lies 32 m below the surface GPS heights count from
            pts.append((t, *east_north(p[1], p[2]), alt * 0.3048 + 32,
                        speed * np.sin(way), speed * np.cos(way), (p[7] or 0) * 0.00508))
    a = np.array(pts)
    s = np.arange(max(a[0, 0], middle - half - 10), min(a[-1, 0], middle + half + 10), 1.0)
    i = np.clip(np.searchsorted(a[:, 0], s, "right") - 1, 0, len(a) - 2)
    h = a[i + 1, 0] - a[i, 0]
    u, h = ((s - a[i, 0]) / h)[:, None], h[:, None]
    x = ((2 * u**3 - 3 * u**2 + 1) * a[i, 1:4] + (u**3 - 2 * u**2 + u) * h * a[i, 4:7]
         + (3 * u**2 - 2 * u**3) * a[i + 1, 1:4] + (u**3 - u**2) * h * a[i + 1, 4:7])
    x = gaussian_filter1d(x, 2, axis=0, mode="nearest")
    keep = np.arange(8, len(s) - 8, int(step))
    return np.c_[s, x][keep]


def curve(name):
    """A plane's pitch as it was traced in the picture: [s, Hz], every fourth point."""
    with open(US / "recordings" / "oyster_bay" / name) as f:
        rows = list(csv.DictReader(line for line in f if not line.startswith("#")))
    return [[round(float(r["t"]), 1), round(float(r["f"]), 2)] for r in rows][::4]


def heard(track, mic=MIC, dt=0.5):
    """What a microphone hears of a flight: arrival times, pitch over the plane's own pitch, distances."""
    s = np.arange(track[0, 0], track[-1, 0], dt)
    p = np.stack([np.interp(s, track[:, 0], track[:, k]) for k in (1, 2, 3)], 1) - np.array(mic)
    r = np.linalg.norm(p, axis=1)
    n = int(4 / dt)                                      # differences over 4 s, a step of the track
    t = s + r / C
    return (t[n:] + t[:-n]) / 2, (s[n:] - s[:-n]) / (t[n:] - t[:-n]), s, r


def faint(spec, t, ratio, middle, half=80.0, reach=1.5, clear=7.0):
    """The third plane's pitch, second by second, read off the scorer's picture: the brightest pitch within `reach` Hz
    of the line its real flight draws, kept where it is at least `clear` dB above the background over 2 s."""
    with np.load(spec) as z:
        f, frames, pic = z["f"], z["t"], z["W"]
    df, hop = f[1] - f[0], frames[1] - frames[0]
    q = np.arange(middle - half, middle + half, hop)
    g = np.interp(q, t, ratio)

    def along(pitch, off):
        return map_coordinates(pic, [(pitch * g + off - f[0]) / df, (q - frames[0]) / hop], order=1)
    pitches = np.arange(75, 95, 0.05)
    f0 = pitches[np.argmax([np.clip(along(p, 0), 0, 30).mean() for p in pitches])]
    off = np.arange(-reach, reach + 0.01, 0.125)
    strip = uniform_filter1d(np.array([along(f0, o) for o in off]), 11, axis=1)
    best, level = off[strip.argmax(0)], strip.max(0)
    dots = [[round(float(q[i]), 1), round(float(f0 * g[i] + best[i]), 2)]
            for i in range(5, len(q) - 5, 5) if level[i] >= clear and abs(best[i]) < reach]
    return [a for i, a in enumerate(dots)                                   # a dot on its own is noise
            if any(abs(a[0] - b[0]) < 1.5 for b in dots[max(0, i - 1):i] + dots[i + 1:i + 2])]


def midnight():
    """The start of the day, UTC, in s since 1970."""
    from common import DATE
    return float(np.datetime64(DATE, "s").astype(np.int64))


def day():
    """The day's extract (step 1) and each aircraft's kind, by the program's own rule."""
    from common import CONUS, DATE

    from flyloc import adsb
    z = adsb.read_cache(adsb.cache_path(DATE, CONUS))
    table = adsb.type_table()
    return z, np.array([adsb.classify(str(a), str(b), table) for a, b in zip(z["type"], z["cat"])])


def pieces(p, gap):
    """A flight's positions in time order, split where the plane was not seen for `gap` s."""
    p = p[np.argsort(p[:, 0], kind="stable")]
    return np.split(p, np.flatnonzero(np.diff(p[:, 0]) > gap) + 1)


def neighbours(z, kinds, reach=25e3, every=15.0):
    """Every other aircraft within `reach` of the microphone during the hour: anonymous tracks."""
    three = {p[0] for p in PLANES}
    out = []
    lat, lon = reach / 110950 * 1.5, reach / 84000 * 1.5
    for k, (i, n) in enumerate(zip(z["start"], z["length"])):
        p = z["pts"][i:i + n]
        near = (np.abs(p[:, 1] - LAT0) < lat) & (np.abs(p[:, 2] - LON0) < lon) & (np.abs(p[:, 0] - START - 1800) < 1860)
        if not near.any() or str(z["icao"][k]) in three:
            continue
        for q in pieces(p[near], 60.0):
            t = q[:, 0] - START
            x, y = east_north(q[:, 1], q[:, 2])
            feet = np.where(np.isfinite(q[:, 4]), q[:, 4], q[:, 3])
            ok = np.isfinite(feet)
            if ok.sum() < 2 or t[-1] - t[0] < 30:
                continue
            s = np.unique(np.r_[np.arange(max(0, t[0]), min(3600, t[-1]), every), min(3600, t[-1])])
            x, y, h = (np.interp(s, t[ok], v[ok]) for v in (x, y, feet * 0.3048 + 32))
            r = np.sqrt(x**2 + y**2 + h**2)
            inside = np.hypot(x, y) <= reach
            if not inside.any():
                continue
            a, b = np.flatnonzero(inside)[[0, -1]]
            cut = slice(max(0, a - 1), b + 2, max(1, int(np.ceil((b - a) / 57))))
            j = int(np.argmin(r))
            out.append({"kind": KINDS[kinds[k]], "t": round(float(s[j] + r[j] / C)), "d": round(float(r[j])),
                        "track": np.round(np.c_[s, x, y, h][cut]).astype(int).tolist()})
    return sorted(out, key=lambda v: v["d"])


def planes(spec):
    out = []
    for hexid, traced, name, middle in PLANES:
        track = flight(hexid, middle)
        t, ratio, s, r = heard(track)
        dots = curve(traced) if traced else faint(spec, t, ratio, middle)
        f0 = float(np.median([f / np.interp(x, t, ratio) for x, f in dots]))
        off = [f - f0 * np.interp(x, t, ratio) for x, f in dots]
        j = int(np.argmin(r))
        v = np.linalg.norm(np.diff(track[:, 1:3], axis=0), axis=1) / np.diff(track[:, 0])
        out.append({"name": name, "closest": middle, "f0": round(f0, 1), "d": round(float(r[j])),
                    "left": round(float(s[j]), 1), "speed": round(float(np.interp(s[j], track[:-1, 0], v)), 1),
                    "height": round(float(np.interp(s[j], track[:, 0], track[:, 3]))),
                    "track": [[round(float(a), 1), *(round(float(b)) for b in p)] for a, *p in track], "heard": dots})
        print(name, "heard closest at", round(float(s[j] + r[j] / C), 1), "s,", len(dots), "dots, median miss",
              round(float(np.median(np.abs(off))), 2), "Hz")
    land = json.loads((SITE / "data" / "local.json").read_text())["land"]
    others = neighbours(*day())
    save("planes.json", {"origin": [LAT0, LON0], "box": BOX, "c": C, "planes": out, "others": others, "land": land})
    print(len(others), "other aircraft:", {k: sum(o["kind"] == k for o in others) for k in KINDS.values()})


# ---- a day of flights over the US --------------------------------------------------------------------------------

STEP, SLOT = 240, 600                         # s: between two positions of the time-lapse, between two counts
UNSEEN, SHORT = 600.0, 720.0                  # s: a gap that ends a flight, the shortest flight shown
PX = 6                                        # steps of a position to one unit of the 975 x 610 map
ROOM = 590_000                                # bytes for flights.bin
FORMAT = ("Little-endian, one flight after another, by time of the first position. uint8 kind (index into kinds), "
          "uint16 step of the first position, uint16 number of positions, int16 x and int16 y of the first position, "
          "then for each further position int8 dx and int8 dy. x and y are in 1/6 of a unit of the 975 x 610 map, "
          "a position every 240 s from midnight UTC.")


def flown(p, zero):
    """A flight's positions every STEP s, on the US map in steps of 1/PX, as (first step, whole numbers [x, y]); split
    where it seems to jump further than FORMAT can say (over 400 m/s: a wrong position)."""
    t = p[:, 0] - zero
    late, early = (t[0] >= 120), (t[-1] < 86400 - 120)    # already flying at midnight, or still flying at the next one
    k = np.arange(int(np.ceil(t[0] / STEP)) if late else 0, (int(t[-1] // STEP) if early else 86400 // STEP) + 1)
    x, y = albers(np.interp(k * STEP, t, p[:, 1]), np.interp(k * STEP, t, p[:, 2]))
    xy = np.round(np.c_[x, y] * PX).astype(int)
    cut = np.flatnonzero(np.abs(np.diff(xy, axis=0)).max(1) > 127) + 1
    return [(int(a[0]), b) for a, b in zip(np.split(k, cut), np.split(xy, cut)) if len(a) * STEP >= SHORT]


def packed(kind, first, xy):
    """One flight as FORMAT says."""
    head = np.array([(kind, first, len(xy), *xy[0])], "u1,<u2,<u2,<i2,<i2").tobytes()
    return head + np.diff(xy, axis=0).astype(np.int8).tobytes()


def timelapse(_):
    from common import DATE
    z, kinds = day()
    zero = midnight()
    names = list(KINDS)
    air = np.zeros((len(names), 86400 // SLOT + 1), int)
    flights = []
    for k, (i, n) in enumerate(zip(z["start"], z["length"])):
        kind = names.index(kinds[k])
        for p in pieces(z["pts"][i:i + n, :3], UNSEEN):
            a, b = p[0, 0] - zero, p[-1, 0] - zero
            u, v = int(np.ceil(a / SLOT - 0.5)), int(np.floor(b / SLOT - 0.5))
            if v >= u:                                   # in the air at the middle of these slots
                air[kind, u] += 1
                air[kind, v + 1] -= 1
            if b - a >= SHORT:
                flights += [(first, packed(kind, first, xy)) for first, xy in flown(p, zero)]
    total, size = len(flights), sum(len(f) for _, f in flights)
    share = min(1.0, ROOM / size)
    pick = np.random.default_rng(7).random(total) < share
    shown = sorted((f for f, yes in zip(flights, pick) if yes), key=lambda f: f[0])
    out = OUT / "flights.bin"
    out.write_bytes(b"".join(f for _, f in shown))
    air = np.cumsum(air, axis=1)[:, :-1]
    data = {"date": DATE, "midnight": f"{DATE}T00:00:00Z", "step": STEP, "px": PX, "size": [975, 610],
            "aircraft": len(z["icao"]), "positions": len(z["pts"]), "flights": total, "shown": len(shown),
            "sample": round(len(shown) / total, 4), "kinds": list(KINDS.values()),
            "aircraft_by_kind": {v: int((kinds == k).sum()) for k, v in KINDS.items()},
            "air": {"step": SLOT, **{v: air[i].tolist() for i, v in enumerate(KINDS.values())}}, "format": FORMAT}
    save("day.json", data)
    print("flights.bin", out.stat().st_size, "of", size, "bytes;", len(shown), "of", total, "flights; most in the air:",
          int(air.sum(0).max()), "at", round((int(air.sum(0).argmax()) + 0.5) * SLOT / 3600, 2), "h UTC")


def outlines(_):
    """The US map's outline and state lines, as the landing page has them."""
    save("us.json", json.loads((SITE / "data" / "us.json").read_text()))


PARTS = {"pictures": pictures, "planes": planes, "day": timelapse, "us": outlines}


def main():
    if len(sys.argv) < 2 or set(sys.argv[2:]) - set(PARTS):
        raise SystemExit(__doc__)
    spec, *parts = sys.argv[1:]
    os.environ["SPEC"] = str(Path(spec).resolve())           # the program's own steps read it too
    OUT.mkdir(parents=True, exist_ok=True)
    for name in parts or PARTS:
        PARTS[name](spec)


if __name__ == "__main__":
    main()
