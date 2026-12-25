"""A day of flights over the lower 48 states, packed small: about 100 MB instead of the archive's 2 to 4 GB.

A packed day holds every aircraft of the archive's day over the lower 48, and every point of each one that isn't known
to be a jet, exactly as the archive has it. Nothing is rounded and nothing is worked out from the points, so a packed
day never goes out of date when the search changes. Jets keep their row (address, registration, type) but not their
points: they roar without a steady note, and no search uses them.

    fetch(date)            the day's packed file, downloaded into flight-data/days/ if it isn't there yet
    unpack(file, cache)    write the region cache that adsb.extract makes from the archive, without the jets' points
    pack(cache, file, date, table)    make a packed day out of a region cache, and check that it gives the same points

The file is a plain zip of xz streams (Python's own zipfile and lzma read it):

    about.json      what this is, its licence and where it comes from
    aircraft.json   one list per column (icao, reg, type, desc, cat), and "length": how many points each one has
    time.xz ...     one stream per column of POINTS, all aircraft one after the other
    odd.json        the few values that aren't whole steps: [column, point, value]

A column is kept as whole steps (time in 0.01 s, places in 0.000001 degrees, heights in ft, speeds in 0.1 kt, tracks in
0.1 degrees, climbs in ft/min), as the difference to the point before. For places it is the difference to where the
plane's speed and track would have put it. Each difference is written as one byte per digit (base 256), all lowest
digits first, then all second digits and so on, which xz can squeeze best.
"""
from __future__ import annotations

import json
import lzma
import os
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from flyloc import adsb, data_root, net

# The one place that says where the packed days are: one release per year, one file per day.
HOME = "https://github.com/Sixteen1-6/Aircraft-Doppler-Geolocation"
FOLDER = Path(__file__).resolve().parents[2] / "flight-data" / "days"      # in this checkout; git ignores it
BOX = (24.0, -125.0, 50.0, -66.0)      # lat, lon, lat, lon: the lower 48 states, the box every search reads
FORMAT = 1
POINTS = {"time": 100, "lat": 1_000_000, "lon": 1_000_000, "baro": 1, "geom": 1, "speed": 10, "track": 10, "climb": 1,
          "flags": 1}                  # the region cache's columns in their order, and how many steps make up one unit
UNKNOWN = ("baro", "geom", "speed", "track", "climb")                      # may be missing (NaN); a bit each in "gaps"
AIRCRAFT = ("icao", "reg", "type", "desc", "cat")
XZ = [{"id": lzma.FILTER_LZMA2, "preset": 0, "mode": lzma.MODE_NORMAL, "mf": lzma.MF_HC3, "nice_len": 16, "depth": 4,
       "dict_size": 1 << 20, "lc": 0, "lp": 0, "pb": 0}]       # within 1% of the smallest, four times as fast

# Sine and cosine of a track in 0.1 degrees, in 1/4096, and 1/cosine of a latitude in 0.01 degrees, in 1/1024. Whole
# numbers, so that every computer predicts the same place and the differences add up to the same point.
_TRACK = np.radians(np.arange(4096) / 10)
SIN, COS = np.rint(np.sin(_TRACK) * 4096).astype(np.int64), np.rint(np.cos(_TRACK) * 4096).astype(np.int64)
SECANT = np.rint(1024 / np.cos(np.radians(np.arange(9000) / 100))).astype(np.int64)


def tag(date):
    return f"flights-{date[:4]}"


def url(date):
    return f"{HOME}/releases/download/{tag(date)}/{date}.zip"


def _places(date):
    """Where the day's file can be on this computer: in the checkout, or where that can't be written to, with the
    other downloads."""
    return FOLDER / f"{date}.zip", data_root() / "flight-data" / f"{date}.zip"


def find(date):
    """The day's packed file if it is on this computer already, else None."""
    return next((p for p in _places(date) if p.exists()), None)


def fetch(date):
    """The day's packed file, downloaded if it isn't here yet. Raises net.NotFound when this repository has no such
    day, another OSError when the download fails."""
    here, elsewhere = _places(date)
    if not find(date):
        try:
            here.parent.mkdir(parents=True, exist_ok=True)
            writable = os.access(here.parent, os.W_OK)
        except OSError:
            writable = False
        net.download(url(date), here if writable else elsewhere)
    return find(date)


# ------------------------------------------------------------------------------------------------- numbers to bytes

def _squeeze(x):
    """Differences as bytes, lowest digit of all of them first, compressed. Signs go into the lowest bit."""
    x = ((x << 1) ^ (x >> 63)).astype("<u4")
    digits = max(1, (int(x.max(initial=0)).bit_length() + 7) // 8)
    planes = x.view(np.uint8).reshape(-1, 4)[:, :digits].T
    return lzma.compress(planes.tobytes(), lzma.FORMAT_XZ, filters=XZ)


def _spread(raw, n):
    """_squeeze's differences back from its bytes."""
    planes = np.frombuffer(lzma.decompress(raw), np.uint8).reshape(-1, n) if n else np.empty((1, 0), np.uint8)
    x = planes[0].astype(np.uint32)
    for digit in range(1, len(planes)):
        x |= planes[digit].astype(np.uint32) << np.uint32(8 * digit)
    return (x >> np.uint32(1)).astype(np.int32) ^ -(x & np.uint32(1)).astype(np.int32)


def _step(time, speed, along):
    """How far each point should be from the one before, going by both points' speeds along a direction (1/4096 of
    0.1 kt), in 0.000001 degrees of latitude. After a long pause it is only a guess, so pauses count 100 s at most."""
    v = speed.astype(np.int64) * along
    v[1:] += v[:-1].copy()
    pause = np.clip(np.diff(time, prepend=time[:1]), 0, 10_000)
    return (v * pause * 607) >> 30     # 607 / 2**18: half the sum, times 0.0514 m/s and 0.01 s, over 0.111 m a step


def _east(step, lat):
    """The same distance in steps of longitude at this latitude (0.000001 degrees)."""
    return (step * SECANT[np.clip(np.abs(lat) // 10_000, 0, 8999)]) >> 10


# --------------------------------------------------------------------------------------------------- pack and unpack

def _known_jets(types, table):
    """Aircraft whose type is a jet. One without a known type stays in, whatever it calls itself."""
    shapes = [table.get(str(t), "") for t in types]
    return np.array([len(s) == 3 and s[0] not in "HG" and s[2] == "J" for s in shapes], bool)


def pack(cache, dst, date, table, workers=4):
    """Pack a region cache (adsb.extract's, of BOX) into dst. table: aircraft type -> its three letters
    (adsb.type_table()). The file is read back and compared with the cache before it gets its name."""
    z = adsb.read_cache(cache)
    if tuple(z["box"]) != BOX:
        raise ValueError(f"{cache} covers {tuple(z['box'])}, not the lower 48 states")
    length = np.where(_known_jets(z["type"], table), 0, z["length"])
    rows = np.flatnonzero(length)
    points = np.concatenate([z["pts"][z["start"][k]:z["start"][k] + length[k]] for k in rows] or [np.empty((0, 9))])
    n = len(points)
    whole, odd, gaps = {}, [], np.zeros(n, np.int64)
    midnight = int(np.datetime64(date, "s").astype(np.int64))
    for c, (name, steps) in enumerate(POINTS.items()):
        v = points[:, c]
        missing = np.isnan(v)
        if name in UNKNOWN:
            gaps |= missing.astype(np.int64) << UNKNOWN.index(name)
        elif missing.any():
            raise ValueError(f"{cache}: a point without {name}")
        k = np.rint(np.where(missing, 0, v) * steps).astype(np.int64)
        if name == "track":
            k %= 3600
        wrong = np.flatnonzero(~missing & (k / steps != v))
        odd += [[name, int(i), float(v[i])] for i in wrong]
        last = np.maximum.accumulate(np.where(missing, 0, np.arange(n)))      # a gap repeats the value before it
        whole[name] = (k - (midnight * steps if name == "time" else 0))[last]
    turn = np.diff(whole["track"], prepend=0)
    step = {name: _step(whole["time"], whole["speed"], along[whole["track"] % 4096])
            for name, along in (("lat", COS), ("lon", SIN))}
    streams = {
        "time": np.diff(whole["time"], prepend=0),
        "lat": np.diff(whole["lat"], prepend=0) - step["lat"],
        "lon": np.diff(whole["lon"], prepend=0) - _east(step["lon"], whole["lat"]),
        "baro": np.diff(whole["baro"], prepend=0),
        "geom": np.diff(whole["geom"] - whole["baro"], prepend=0),
        "speed": np.diff(whole["speed"], prepend=0),
        "track": (turn + 1800) % 3600 - 1800,
        "climb": np.diff(whole["climb"], prepend=0),
        "flags": whole["flags"], "gaps": gaps}
    about = {
        "what": f"Aircraft over the lower 48 US states on {date} (UTC), without the points of known jets",
        "source": f"adsb.lol, {adsb.tag_for(date)[1]}", "url": "https://www.adsb.lol/docs/open-data/historical/",
        "licence": "Open Database License (ODbL) 1.0, https://opendatacommons.org/licenses/odbl/1-0/",
        "changes": "cut to the box, points on the ground and points of known jets left out",
        "format": FORMAT, "date": date, "box": BOX, "points": n, "aircraft": len(length), "with_points": len(rows)}
    who = {k: [str(v) for v in z[k]] for k in AIRCRAFT} | {"length": length.tolist()}
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(f"{dst.name}.{os.getpid()}.tmp")
    with ThreadPoolExecutor(workers) as ex:
        squeezed = dict(zip(streams, ex.map(_squeeze, streams.values())))
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as f:
        f.writestr("about.json", json.dumps(about, indent=1))
        for name, obj in (("aircraft.json", who), ("odd.json", odd)):
            f.writestr(name, json.dumps(obj), zipfile.ZIP_DEFLATED, 9)
        for name, raw in squeezed.items():
            f.writestr(f"{name}.xz", raw)
    _, back = read(tmp, workers)
    if not np.array_equal(back, points, equal_nan=True):
        raise RuntimeError(f"{tmp} doesn't give back the points of {cache}")
    os.replace(tmp, dst)
    return about


def read(file, workers=4):
    """A packed day: its aircraft as arrays by name (with start and length, as in a region cache), and all points."""
    with zipfile.ZipFile(file) as f:
        about = json.loads(f.read("about.json"))
        if about["format"] != FORMAT:
            raise ValueError(f"{file} is in format {about['format']}; this version of the program reads {FORMAT}")
        who, odd = json.loads(f.read("aircraft.json")), json.loads(f.read("odd.json"))
        raw = {name: f.read(f"{name}.xz") for name in (*POINTS, "gaps")}
    n, midnight = about["points"], int(np.datetime64(about["date"], "s").astype(np.int64))
    points = np.empty((n, len(POINTS)))
    with ThreadPoolExecutor(workers) as ex:                    # lzma lets the other threads work
        streams = {name: ex.submit(_spread, raw.pop(name), n) for name in sorted(raw, key=lambda k: -len(raw[k]))}

        def total(name, first=0):                              # the differences added up
            return np.cumsum(streams.pop(name).result() + first, dtype=np.int32)

        def place(name, along):
            step = _step(whole["time"], whole["speed"], along[whole["track"] % 4096])
            return total(name, step if name == "lat" else _east(step, whole["lat"]))

        whole = {name: total(name) for name in ("time", "speed", "track", "baro", "climb")}
        whole["track"] %= 3600
        whole["geom"] = total("geom") + whole["baro"]
        whole["lat"] = place("lat", COS)
        whole["lon"] = place("lon", SIN)
        whole["flags"], gaps = streams.pop("flags").result(), streams.pop("gaps").result()

        def column(c):
            name, steps = list(POINTS.items())[c]
            points[:, c] = whole.pop(name)                     # in place: a copy of each column would need 1 GB more
            if name == "time":
                points[:, c] += midnight * steps
            points[:, c] /= steps
            if name in UNKNOWN:
                points[(gaps >> UNKNOWN.index(name)) & 1 == 1, c] = np.nan

        list(ex.map(column, range(len(POINTS))))
    for name, i, v in odd:
        points[i, list(POINTS).index(name)] = v
    length = np.array(who["length"], np.int64)
    out = {k: np.array(who[k], str) for k in AIRCRAFT}
    return dict(out, box=np.array(about["box"]), length=length, start=np.cumsum(length) - length), points


def unpack(file, cache):
    """Write the region cache of a packed day, laid out as adsb.extract writes it. "without" names what it lacks."""
    who, points = read(file)
    cache = Path(cache)
    cache.parent.mkdir(parents=True, exist_ok=True)
    tmp = cache.with_name(f"{cache.stem}.{os.getpid()}_tmp.npz")
    np.savez(tmp, **who, without=np.array("jet"), pts=points)
    os.replace(tmp, cache)
    return cache
