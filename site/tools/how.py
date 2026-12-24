"""Build the walkthrough's data files, site/how/data/, from one real run of the Oyster Bay example.

    WALK_DATA=... python site/tools/how.py SPEC.npz [PART ...]

SPEC.npz: `afg_cli.py spectrogram audio/oyster_bay.webm --out ob` (afg's default settings). WALK_DATA: the folder with
the day's flights (step 1) and us/oyster_bay, what steps 2 to 5 left for recordings/oyster_bay.
PART: pictures, planes, day, us, spots, quiet, luck. All of them when none is named: 3 minutes, 5 GB.

Every picture is plain 8-bit grey, one level per pixel; the page gives it its colours, and pictures.json says which
time, pitch and loudness a pixel stands for. No aircraft is named by more than its type.
"""
import gzip
import json
import os
import sys
from pathlib import Path

import numpy as np
from day import albers  # site/tools/day.py: the US map's projection
from local import BOX, LAT0, LON0, OB, START, curve, east_north  # site/tools/local.py: the local map's scale
from local import PLANES as TRACED
from PIL import Image
from scipy.ndimage import gaussian_filter1d, map_coordinates, uniform_filter1d

SITE = Path(__file__).resolve().parents[1]
REPO = SITE.parent
US = REPO / "walkthrough" / "oyster_bay" / "us"
AFG = REPO / "audio-flyover-geolocation" / "skills" / "en" / "audio-flyover-geolocation" / "scripts"
OUT = SITE / "how" / "data"
RUN = Path(os.environ.get("WALK_DATA") or os.environ.get("FLYOVER_DATA") or US / "data") / "us" / "oyster_bay"
sys.path[:0] = [str(US), str(REPO / "flyover-locate"), str(AFG)]

C = 343.0                                     # m/s, the program's speed of sound
MIC = (0.0, 0.0, 5.0)                         # m: the answer, a little above the sea
PLANES = [*TRACED, ("aa61d2", None, "Piper PA-30", 1407.9)]     # its trace, traced curve, type, s when heard closest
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
        f, t, flat, raw = z["f"], z["t"], z["W"], z["Pdb"]
    clean = remove_steady(flat, float(t[1] - t[0]), STEADY)
    axes = {}

    k, band = rows(f, FMIN, FMAX, 2)
    a = hour(raw, t, k)
    lo, hi = (float(np.round(v)) for v in np.percentile(a, [1, 99.7]))
    axes["hour-raw.webp"] = picture("hour-raw.webp", grey(a, lo, hi), (0, 3600), band, 60, db=[lo, hi], gamma=1)
    for name, b in (("hour-flat.webp", flat), ("hour-clean.webp", clean)):
        axes[name] = picture(name, grey(hour(b, t, k), 1.5, 8, 0.7), (0, 3600), band, 40, db=[1.5, 8], gamma=0.7)

    k, band = rows(f, 18, 600, 4)                        # the first plane has the clearer ladder of harmonics
    j, span = window(t, PLANES[0][3], 120, 2)
    a = uniform_filter1d(shrink(clean[np.ix_(k, j)], 4, 2), 3, axis=1)
    axes["wide.webp"] = picture("wide.webp", grey(a, 1.2, 10, 0.7), span, band, db=[1.2, 10], gamma=0.7)

    for i, (plane, low) in enumerate(zip(PLANES, (60, 60, 50)), 1):
        k, band = rows(f, low, low + 140, 1)
        j, span = window(t, plane[3], 120, 2)
        for name, a in ((f"crop{i}.webp", flat), (f"crop{i}-clean.webp", clean)):
            db = np.clip(shrink(a[np.ix_(k, j)], 1, 2), 0, 30)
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


# ---- the search --------------------------------------------------------------------------------------------------

def run_files():
    """What steps 3 to 5 left behind: the spots, their scores, the last check, how the search was run."""
    pairs, coarse = (dict(np.load(RUN / n)) for n in ("pairs_checked.npz", "coarse.npz"))
    return pairs, coarse, *(json.loads((RUN / n).read_text()) for n in ("holdout.json", "limit.json"))


def away(lat, lon):
    """km from the microphone, along the ground."""
    from flyloc import geo
    a, b = geo.ecef(np.array([lat, LAT0], float), np.array([lon, LON0], float), np.zeros(2))
    return float(2 * 6371 * np.arcsin(np.linalg.norm(a - b) / 2 / 6371e3))


def on_map(lat, lon):
    x, y = albers(np.atleast_1d(lat), np.atleast_1d(lon))
    return [round(float(x[0]), 1), round(float(y[0]), 1)]


def fast_enough():
    """Step 2's first cut: propeller flights, and the ones that at some moment fly as each measured curve asks."""
    import step2_pairs as step2

    from common import PAIR_CLASSES, day_samples, events, load_cache
    z, kinds = load_cache()
    s = day_samples(z, kinds, PAIR_CLASSES)
    n = {"flights": len(s["src"]), "moments": len(s["t"])}
    for name, e in zip(("plane1", "plane2"), events()[0]):
        i = step2.pick(s, e, s["hagl"], step2.prefilter(s, e))[0]
        n[f"{name}_flights"], n[f"{name}_moments"] = int(np.count_nonzero(np.bincount(s["fid"][i]))), len(i)
    return n


def spots(_):
    from common import TOP_PAIRS, load_cache
    pairs, coarse, last, limit = run_files()
    kept = np.flatnonzero(pairs["quiet_violations"] == 0)
    score = np.full(len(pairs["lat"]), -np.inf)
    score[kept] = coarse["pair_score"]
    x, y = albers(pairs["lat"], pairs["lon"])
    hour0 = (pairs["rec0"] - midnight()) / 3600
    table = [[round(float(a), 1), round(float(b), 1), int(k), round(float(v), 2) if np.isfinite(v) else None,
              round(float(h), 2)] for a, b, k, v, h in zip(x, y, pairs["quiet_violations"] == 0, score, hour0)]
    top = []
    for i, r in enumerate(last["candidates"]):
        (x0, y0), km = on_map(r["lat"], r["lon"]), away(r["lat"], r["lon"])
        top.append({"rank": i + 1, "x": x0, "y": y0, "score": round(r["total"], 2),
                    "each": [round(v, 2) for v in r["events"]], "first_score": round(r["coarse"], 2),
                    "third": bool(r["holdout_confirmed"]), "km": round(km, 2) if km < 1 else round(km),
                    "start": round((r["rec_start_utc"] - midnight()) / 3600, 3), "final": i in last["finalists"]})
    z, _ = load_cache()
    counts = {"aircraft": len(z["icao"]), "positions": len(z["pts"]), **fast_enough(),
              "nearby_checked": int(limit["searches"][""]["pairs"]["n"]), "spots": len(table),
              "one_plane_twice": int((pairs["row_a"] == pairs["row_b"]).sum()), "left_quiet": len(kept),
              "places_tried": len(coarse["score"]), "scored": int(np.isfinite(score).sum()),
              "refined": min(TOP_PAIRS, len(kept)), "third_checked": len(top),
              "third_fits": sum(t["third"] for t in top), "final": len(last["finalists"]), "verdict": last["verdict"]}
    truth = min(range(len(table)), key=lambda i: away(pairs["lat"][i], pairs["lon"][i]))
    save("spots.json", {"spots": table, "truth": truth, "top": top, "counts": counts})
    print(counts)
    print("the true spot is number", int((score > score[truth]).sum()) + 1, "by the first score", score[truth])


# ---- quiet: planes nobody heard ----------------------------------------------------------------------------------

NAMES = {"A119": "Agusta A119", "ALTO": "Direct Fly Alto", "B350": "King Air 350", "B429": "Bell 429",
         "B505": "Bell 505", "BN2P": "Islander", "C152": "Cessna 152", "C172": "Cessna 172", "C182": "Cessna 182",
         "C208": "Cessna Caravan", "DH8D": "Dash 8", "H60": "UH-60 Black Hawk", "P28A": "Piper PA-28",
         "PA30": "Piper PA-30", "PC12": "Pilatus PC-12", "R22": "Robinson R22", "R44": "Robinson R44",
         "S22T": "Cirrus SR22T", "SR20": "Cirrus SR20", "SR22": "Cirrus SR22", "TEX2": "T-6 Texan II"}


class Sky:
    """The day's planes that make a steady tone (no jets), and the program's test of whether one is heard at a spot."""

    def __init__(self):
        import step3_quiet as step3

        import quiet_heard
        from common import EVENT_EXEMPT_S, GEOID_N, GUARD, QUIET_R, REC_LEN, events, load_cache, quiet_intervals
        self.qh, self.len, self.geoid, self.limit = quiet_heard, REC_LEN, GEOID_N, QUIET_R
        self.evs = events()[0]
        self.still = quiet_intervals(self.evs)
        self.flights, self.tree, _ = step3.load_tracks()
        self.map, self.how = step3.load_map(), step3.heard_settings()
        self.z, self.kinds = load_cache()
        t = self.map.t0 + self.map.dt * np.arange(len(self.map.ok))
        self.free = ~quiet_heard.inside(t, quiet_heard.event_spans(self.evs, GUARD)) & (t >= 0) & (t <= REC_LEN)
        self.exempt = EVENT_EXEMPT_S

    def near(self, lat, lon, elev, start, when, skip=(), radius=None):
        """Every pass of a plane that makes a tone within its limit (or `radius`) of a spot, heard within `when`."""
        from flyloc import geo
        mic = geo.ecef(np.array([lat]), np.array([lon]), np.array([elev + self.geoid + 2.0]))[0]
        idx = self.tree.query_ball_point(mic, (radius or max(self.limit.values())) + 100)
        got = self.qh.check_spot(self.flights, idx, mic, self.qh.enu_axes(lat, lon), start, self.len, self.map, when,
                                 self.free, self.how, {}, None, radius)
        out = []
        for a in got:
            if a["row"] in skip:
                continue
            c = min(a["passes"], key=lambda c: c["r"])
            kind, code = KINDS[str(self.kinds[a["row"]])], str(self.z["type"][a["row"]])
            out.append({"kind": kind, "type": NAMES.get(code, code or None), "d": round(c["r"]), "t": round(c["heard"]),
                        "heard": c["verdict"], "z": round(float(c["z"]), 1) if np.isfinite(c["z"]) else None,
                        "track": self.track(c["piece"], lat, lon, elev, start, c["heard"])})
        return out

    def track(self, piece, lat, lon, elev, start, heard, half=90.0):
        """[s into the recording, east, north, height above the spot (m)] around the moment it is closest."""
        f = self.flights
        a, b = f.first[piece], f.first[piece + 1]
        t = f.t[a:b] - start
        i = np.flatnonzero(np.abs(t - heard) <= half + 10)[::2]
        la, lo, h = lla(f.X[a:b][i])
        return np.round(np.c_[t[i], (lo - lon) * 111320 * np.cos(np.radians(lat)), (la - lat) * 110950,
                              h - (elev + self.geoid)]).astype(int).tolist()


def lla(X):
    """Latitude, longitude and height above the ellipsoid of ECEF positions (Bowring's formula)."""
    a, e2 = 6378137.0, 6.69437999014e-3
    b = a * np.sqrt(1 - e2)
    r = np.hypot(X[:, 0], X[:, 1])
    u = np.arctan2(X[:, 2] * a, r * b)
    lat = np.arctan2(X[:, 2] + e2 / (1 - e2) * b * np.sin(u) ** 3, r - e2 * a * np.cos(u) ** 3)
    return (np.degrees(lat), np.degrees(np.arctan2(X[:, 1], X[:, 0])),
            r / np.cos(lat) - a / np.sqrt(1 - e2 * np.sin(lat) ** 2))


def quiet(_):
    sky = Sky()
    pairs = run_files()[0]
    n = pairs["quiet_violations"]
    lost = np.flatnonzero(n > 0)
    words = np.array([(["", ""] + w.split())[-2:] for w in pairs["first_violator"]])     # type code, kind
    km = np.array([away(a, b) for a, b in zip(pairs["lat"], pairs["lon"])])

    def look(i):
        return sky.near(pairs["lat"][i], pairs["lon"][i], pairs["elev"][i], pairs["rec0"][i], sky.still,
                        (pairs["row_a"][i], pairs["row_b"][i]))

    def pick(why, order, want):
        """The first spot in this order whose plane is within its limit and left no line in the recording."""
        for i in order[:40]:
            planes_ = look(i)
            good = [p for p in planes_ if p["heard"] == "unheard" and want(p)]
            if good:
                p = min(good, key=lambda p: p["d"])
                x, y = on_map(pairs["lat"][i], pairs["lon"][i])
                return {"why": why, "x": x, "y": y, "lat": round(float(pairs["lat"][i]), 2),
                        "lon": round(float(pairs["lon"][i]), 2), "km": round(km[i]), "flights": int(n[i]),
                        "start": round((pairs["rec0"][i] - midnight()) / 3600, 2), "plane": p,
                        "others": [q for q in planes_ if q is not p]}
        raise SystemExit(f"no example for: {why}")

    one = np.random.default_rng(7).permutation(lost[n[lost] == 1])                # dropped for a single plane
    code, sort = words[one].T
    shown = [
        pick("nearest to the microphone", lost[np.argsort(km[lost])], lambda p: True),
        pick("a helicopter", one[sort == "rotor"], lambda p: p["kind"] == "helicopter" and p["d"] < 1500),
        pick("a trainer", one[code == "TEX2"], lambda p: p["type"] == NAMES["TEX2"] and p["d"] < 1500),
        pick("an airliner with propellers", one[code == "DH8D"],
             lambda p: p["type"] == NAMES["DH8D"] and p["d"] < 2500),
        pick("just inside the limit", one[code != "DH8D"], lambda p: 2900 < p["d"] <= 3000 and p["type"]),
        pick("the most planes", lost[np.argsort(-n[lost], kind="stable")], lambda p: True),
    ]
    true = sky.near(LAT0, LON0, 2.0, START, [(0.0, sky.len)], radius=10e3)
    save("quiet.json", {
        "quiet": [[round(a, 1), round(b, 1)] for a, b in sky.still],
        "limit": {KINDS[k]: v for k, v in sky.limit.items()}, "spots": len(n), "dropped": len(lost),
        "by": {KINDS[k]: int((words[lost, 1] == k).sum()) for k in ("prop", "rotor", "unknown")},
        "examples": shown, "true": true,
        "rule": "Between the two planes of the search nothing was picked out of the recording, so that stretch counts "
                "as quiet. A spot is dropped when a propeller plane or an aircraft of unknown type would have been "
                "heard there within 3 km, or a helicopter within 2.5 km, during the quiet stretch. Jets don't count. "
                "The rule looks only at the time and the distance. 'heard' and 'z' come from a second test that is not "
                "part of the search: how many steps of noise the recording stands out along the line this plane would "
                "have drawn (5 or more is heard)."})
    for e in shown:
        print(e["why"], e["lat"], e["lon"], e["flights"], {k: v for k, v in e["plane"].items() if k != "track"})
    for p in true:
        print("true spot:", {k: v for k, v in p.items() if k != "track"})


# ---- luck --------------------------------------------------------------------------------------------------------

def luck(_):
    """Could the third plane fit by luck? Every plane that passes each of the last spots, and how often a wrong moment
    finds one, with the rule of step 5 for a fly-over that has a time but no traced curve."""
    import step5_holdout as step5
    from scipy.spatial import cKDTree

    from common import GEOID_N, HOLD_R, HOLD_TOL, HOLD_V, QUIET_R, REC_LEN, day_samples, ecef_day, load_cache

    from flyloc import geo
    last = run_files()[2]
    z, kinds = load_cache()
    s = dict(day_samples(z, kinds, tuple(QUIET_R)))
    X = ecef_day(s["lat"], s["lon"], s["h"])
    tree = cKDTree(X)
    third = next(f for f in last["flyovers"] if f["fit"] is None)
    known = [f["t"] for f in last["flyovers"] if f is not third]
    shifts = [float(v) for v in step5.SHIFTS if all(abs(third["t"] + v - k) > HOLD_TOL + 5 for k in known)]
    spots_, hits = [], 0
    for i, r in enumerate(last["candidates"]):
        o = geo.ecef(np.array([r["lat"]]), np.array([r["lon"]]), np.array([r["elev"] + GEOID_N + 2.0]))[0]
        idx = np.asarray(tree.query_ball_point(o, HOLD_R), np.int64)
        d = np.linalg.norm(X[idx] - o, axis=1)
        order = np.lexsort((d, s["fid"][idx]))
        near = order[np.r_[True, np.diff(s["fid"][idx][order]) != 0]]                  # each flight where it is closest
        speed, t = s["gs"][idx[near]], s["t"][idx[near]] + d[near] / C - r["rec_start_utc"]
        ok = (speed >= HOLD_V[0]) & (speed <= HOLD_V[1]) & (t >= -3600) & (t <= REC_LEN + 3600)
        t, d = t[ok], d[near][ok]
        wrong = [int(np.any(np.abs(t - third["t"] - v) <= HOLD_TOL)) for v in shifts]
        hits += sum(wrong)
        chance = min(1.0, len(t) / (REC_LEN + 7200) * 2 * HOLD_TOL)
        assert abs(chance - r["holdout_chance_each"]) < 1e-9                            # the program's own number
        by_time = np.argsort(t)
        spots_.append({"rank": i + 1, "xy": on_map(r["lat"], r["lon"]), "km": round(away(r["lat"], r["lon"]), 1),
                       "third": bool(r["holdout_confirmed"]), "chance": round(chance, 4),
                       "planes": [[round(float(t[j])), round(float(d[j]))] for j in by_time], "wrong": wrong})
    tries = len(shifts) * len(spots_)
    save("luck.json", {
        "third": third["t"], "window": HOLD_TOL, "reach": HOLD_R, "from": -3600, "to": REC_LEN + 3600, "spots": spots_,
        "shifts": [round(v, 1) for v in shifts], "tries": tries, "hits": hits,
        "chance": round(last["best_p_luck"], 4), "others": round(last["expected_chance_others"], 2), "bar": 0.05,
        "verdict": last["verdict"],
        "notes": {
            "third": "When the third plane is heard closest, in s. It was kept out of the search.",
            "window": "A plane counts as the third one when it is heard closest within this many s of that moment ...",
            "reach": "... and within this many m of the spot.",
            "spots": "The best 25 spots by sound. planes: every slow enough aircraft without jet engines that came "
                     "within reach, from an hour before to an hour after the recording: when it is heard closest (s) "
                     "and how far away it was (m). third: whether one of them fits. chance: number of planes x 30 s / "
                     "3 hours, the program's estimate that any moment catches one. wrong: 1 where a wrong moment does.",
            "shifts": "The wrong moments: the third plane's time moved by this many s.",
            "tries": "Wrong moments tried, over all 25 spots, and hits: how many caught a plane. Counted for this "
                     "page; in this run the program used the estimate, because the third plane's curve was not traced.",
            "chance": "The estimate averaged over the 25 spots: how often luck alone finds a third plane at one spot.",
            "others": "How many of the other 24 spots should find a third plane by luck alone.",
            "bar": "The program says located only when fewer than this many others are expected, and one spot is "
                   "best."}})
    print(tries, "wrong moments,", hits, "catch a plane:", round(hits / tries, 4), "against", last["best_p_luck"])


PARTS = {"pictures": pictures, "planes": planes, "day": timelapse, "us": outlines, "spots": spots, "quiet": quiet,
         "luck": luck}


def main():
    if len(sys.argv) < 2 or set(sys.argv[2:]) - set(PARTS):
        raise SystemExit(__doc__)
    spec, *parts = sys.argv[1:]
    if set(parts or PARTS) - {"pictures", "us"} and not (RUN / "holdout.json").exists():
        raise SystemExit(f"no finished run in {RUN}: set WALK_DATA, or run steps 1 to 5 first")
    os.environ["SPEC"] = str(Path(spec).resolve())           # the program's own steps read it too
    OUT.mkdir(parents=True, exist_ok=True)
    for name in parts or PARTS:
        PARTS[name](spec)


if __name__ == "__main__":
    main()
