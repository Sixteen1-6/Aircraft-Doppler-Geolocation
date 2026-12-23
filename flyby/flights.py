"""The day's flights: where each propeller plane, helicopter and plane of unknown type was, every 4 seconds.

The public archive (adsb.lol) holds what the planes broadcast: every few seconds a position, a ground speed, a track and
a climb rate. Between two such points the plane is put on the smooth curve that has the right place and the right speed
at both ends. Short holes in the reception are bridged when the speeds on both sides agree with the distance between
them, and each track is carried on for a few seconds past its ends. Jets are left out: they roar without a steady note.
What is not known to be a jet, but flies as fast as only jets do, is one too.
"""
import datetime as dt
import gzip
import json
import math

import numba as nb
import numpy as np

from .ground import COLUMNS, ROWS, STEP
from .units import EAST, GEOID, M_LAT, M_LON, NORTH, SOUND, SOUTH, WEST, cos_lat

DT = 4.0                       # s between samples: a plane at 60 m/s moves 240 m, and its curve bends little meanwhile
JOIN, BRIDGE = 45.0, 90.0      # s: holes up to JOIN are always closed, up to BRIDGE if both sides agree
EXTEND = 16.0                  # s: tracks go on straight this long past their first and last point
SHORTEST = 30.0                # s: shorter tracks are left out
TOP_SPEED = 350.0              # m/s: two points further apart are not one flight
JET = 220.0                    # m/s (430 knots): no propeller plane keeps this up for a minute, even with the wind
FOOT, KNOT = 0.3048, 0.514444
MIDNIGHT = 86_400.0
CELL = 8000.0                  # m: the lookup table's cells; planes further than one cell away are never asked for
CELL_ROWS = int((NORTH - SOUTH) * M_LAT / CELL) + 3
CELL_COLUMNS = int((EAST - WEST) * M_LON * math.cos(math.radians(SOUTH)) / CELL) + 3
COLUMNS_SAVED = ["flight", "t", "y", "x", "h", "vy", "vx", "vz", "above", "order"]


def sound_speed(lat, height, date):
    """Speed of sound (m/s) around a plane at `height` m above the sea, from the climate of the lower 48 states: the
    mean temperature at sea level falls from 25 to about 8 degrees C between 25 and 48 degrees north, its yearly swing
    grows from 5 to 16 degrees, warmest around 20 July, and it is 6.5 degrees colder for every 1000 m up."""
    day = dt.date.fromisoformat(date).timetuple().tm_yday
    summer = math.cos(2 * math.pi * (day - 201) / 365.25)
    north = lat - 25.0
    celsius = 25 - 0.73 * north + (5 + 0.5 * north) * summer - 0.0065 * height
    return 331.3 + 0.606 * celsius


@nb.njit(cache=True, nogil=True, error_model="numpy")
def _tidy(p, out):
    """One aircraft's points in order of time. out: time, lat, lon, GPS height (m), speeds east, north, up (m/s).
    p holds the archive's columns: time, lat, lon, pressure and GPS altitude (ft), ground speed (kt), track, climb
    (ft/min). Returns how many points are usable."""
    order = np.argsort(p[:, 0].copy(), kind="mergesort")
    # GPS height minus pressure altitude, to use for the points that have only the latter
    both = np.isfinite(p[:, 3]) & np.isfinite(p[:, 4])
    offset = np.median(p[:, 4][both] - p[:, 3][both]) * FOOT if both.sum() >= 3 else GEOID
    m, last = 0, -1e18
    for i in order:
        t = p[i, 0]
        h = p[i, 4] * FOOT if np.isfinite(p[i, 4]) else p[i, 3] * FOOT + offset
        if t - last < 0.05 or not np.isfinite(h):
            continue
        v, track = p[i, 5] * KNOT, math.radians(p[i, 6])
        out[m] = (t, p[i, 1], p[i, 2], h, v * math.sin(track), v * math.cos(track), p[i, 7] * FOOT / 60)
        last = t
        m += 1
    for i in range(m):                       # speeds that were not sent: from the points before and after
        flat, climb = np.isfinite(out[i, 4]) and np.isfinite(out[i, 5]), np.isfinite(out[i, 6])
        if flat and climb:
            continue
        a = i - 1 if i > 0 and out[i, 0] - out[i - 1, 0] < JOIN else i
        b = i + 1 if i < m - 1 and out[i + 1, 0] - out[i, 0] < JOIN else i
        gap = out[b, 0] - out[a, 0]
        if a == b:
            if not climb:
                out[i, 6] = 0.0
            continue
        if not flat:
            out[i, 4] = (out[b, 2] - out[a, 2]) * M_LON * math.cos(math.radians(out[i, 1])) / gap
            out[i, 5] = (out[b, 1] - out[a, 1]) * M_LAT / gap
        if not climb:
            out[i, 6] = (out[b, 3] - out[a, 3]) / gap if gap > 6 else 0.0
    k = 0
    for i in range(m):
        if np.isfinite(out[i, 4]) and np.isfinite(out[i, 5]):
            out[k] = out[i]
            k += 1
    return k


@nb.njit(cache=True, nogil=True)
def _joined(p, i):
    """Does the plane fly on from point i to point i + 1, or is this another flight?"""
    gap = p[i + 1, 0] - p[i, 0]
    if gap > BRIDGE:
        return False
    east = (p[i + 1, 2] - p[i, 2]) * M_LON * math.cos(math.radians(p[i, 1])) / gap
    north = (p[i + 1, 1] - p[i, 1]) * M_LAT / gap
    speed = math.hypot(east, north)
    if speed > TOP_SPEED:
        return False
    if gap <= JOIN:
        return True
    off = math.hypot(east - 0.5 * (p[i, 4] + p[i + 1, 4]), north - 0.5 * (p[i, 5] + p[i + 1, 5]))
    turn = math.hypot(p[i, 4] - p[i + 1, 4], p[i, 5] - p[i + 1, 5])
    return off < 0.12 * speed + 2 and turn < 0.6 * speed


@nb.njit(cache=True, nogil=True)
def _sample(p, q, j, t, out):
    """The plane at time t on a track piece that ends at point j: time, lat, lon, height, speeds east, north, up. The
    search for the two points around t starts at point q; returns the point found."""
    while q + 1 < j and p[q + 1, 0] <= t:
        q += 1
    cl = math.cos(math.radians(p[q, 1]))
    span = p[q + 1, 0] - p[q, 0]
    s = (t - p[q, 0]) / span
    out[0] = t
    if s < 0 or s > 1:                       # past an end: straight on
        r = q if s < 0 else q + 1
        after = t - p[r, 0]
        out[1] = p[r, 1] + p[r, 5] * after / M_LAT
        out[2] = p[r, 2] + p[r, 4] * after / (M_LON * cl)
        out[3] = p[r, 3] + p[r, 6] * after
        out[4:7] = p[r, 4:7]
        return q
    a = s * s * (3 - 2 * s)                  # cubic with the right place and speed at both ends
    b, c = s * (1 - s) ** 2, s * s * (s - 1)
    out[1] = (1 - a) * p[q, 1] + a * p[q + 1, 1] + (b * p[q, 5] + c * p[q + 1, 5]) * span / M_LAT
    out[2] = (1 - a) * p[q, 2] + a * p[q + 1, 2] + (b * p[q, 4] + c * p[q + 1, 4]) * span / (M_LON * cl)
    for u in range(3, 7):
        out[u] = p[q, u] * (1 - s) + p[q + 1, u] * s
    return q


@nb.njit(cache=True, nogil=True)
def _pieces(p, m, out, first_flight, write):
    """All samples of one aircraft, cut into flights. Returns samples and flights; write=False only counts them."""
    i = n = f = 0
    while i < m:
        j = i
        while j + 1 < m and _joined(p, j):
            j += 1
        if p[j, 0] - p[i, 0] >= SHORTEST and j - i >= 2:
            q = i
            for k in range(math.ceil((p[i, 0] - EXTEND) / DT), math.floor((p[j, 0] + EXTEND) / DT) + 1):
                if write:
                    q = _sample(p, q, j, k * DT, out[n])
                    out[n, 7] = first_flight + f
                n += 1
            f += 1
        i = j + 1
    return n, f


@nb.njit(cache=True, parallel=True)
def _resample(points, start, length, rows, midnight, ground):
    """The samples of the aircraft in `rows`: flight, t, y, x, h, vy, vx, vz, height above ground; and each flight's
    aircraft."""
    count, flights = np.zeros(len(rows) + 1, np.int64), np.zeros(len(rows) + 1, np.int64)
    for u in nb.prange(len(rows)):
        p = points[start[rows[u]]:start[rows[u]] + length[rows[u]]]
        q = np.empty((len(p), 7))
        m = _tidy(p, q) if len(p) >= 3 else 0
        count[u + 1], flights[u + 1] = _pieces(q, m, np.empty((1, 8)), 0, False)
    count, flights = np.cumsum(count), np.cumsum(flights)
    flight, plane = np.empty(count[-1], np.int32), np.empty(flights[-1], np.int32)
    s = np.empty((8, count[-1]), np.float32)
    for u in nb.prange(len(rows)):
        if count[u + 1] == count[u]:
            continue
        p = points[start[rows[u]]:start[rows[u]] + length[rows[u]]]
        q = np.empty((len(p), 7))
        m = _tidy(p, q)
        out = np.empty((count[u + 1] - count[u], 8))
        _pieces(q, m, out, flights[u], True)
        for i in range(len(out)):
            t, lat, lon, h, east, north, up, f = out[i]
            y, x = (lat - SOUTH) * M_LAT, (lon - WEST) * M_LON
            r = int(y / STEP + 0.5)
            c = int(x * cos_lat(r * STEP) / STEP + 0.5)
            inside = y >= 0 and x >= 0 and r < ROWS and c < COLUMNS
            k = count[u] + i
            s[0, k], s[1, k], s[2, k], s[3, k] = t - midnight, y, x, h
            s[4, k], s[5, k], s[6, k] = north, east, up
            s[7, k] = h - (ground[r, c] if inside else 0.0) - GEOID
            flight[k], plane[int(f)] = int(f), rows[u]
    return flight, s, plane


def _without_fast_ones(flight, s, plane):
    """_resample's samples and flights without the aircraft that fly like jets, whatever is known of their type."""
    seconds = np.bincount(plane[flight[np.hypot(s[4], s[5]) > JET]], minlength=plane.max(initial=0) + 1) * DT
    kept = seconds[plane] < 60
    number, keep = np.cumsum(kept, dtype=np.int32) - 1, kept[flight]
    return number[flight[keep]], s[:, keep], plane[kept]


@nb.njit(cache=True)
def cell_of(y, x):
    """Lookup cell of a place."""
    r = min(CELL_ROWS - 1, max(0, int(y / CELL) + 1))
    return r, min(CELL_COLUMNS - 1, max(0, int(x * cos_lat((r - 0.5) * CELL) / CELL) + 1))


@nb.njit(cache=True, parallel=True)
def _cells(y, x, above):
    """Lookup cell number of every sample; those on the ground or too high to be heard come last, in no cell."""
    k = np.empty(len(y), np.int32)
    for i in nb.prange(len(y)):
        r, c = cell_of(y[i], x[i])
        k[i] = r * CELL_COLUMNS + c if 30 < above[i] < 9500 else CELL_ROWS * CELL_COLUMNS
    return k


class Day:
    """A day's flights as arrays, one entry per 4-second sample, in order of flight and time.

    flight, t (s since midnight UTC), y, x (m, units.py), h (GPS height, m), vy, vx, vz (m/s, as if sound had
    343 m/s), above (m above the ground). Per flight: first and end (its samples), plane (its aircraft), kind (its
    engine, engines.py). Per aircraft: icao, registration, type. order, cell_start, cell_t: samples by lookup cell and
    time.
    """

    def __init__(self, folder):
        for name in COLUMNS_SAVED:
            setattr(self, name, np.asarray(np.load(folder / f"{name}.npy", mmap_mode="r")))
        with np.load(folder / "about.npz") as z:
            self.date, self.midnight = str(z["date"]), float(z["midnight"])
            self.plane, self.icao, self.registration, self.type, self.shape = (
                z[k] for k in ("plane", "icao", "registration", "type", "shape"))
            self.cell_start = z["cell_start"]
        self.index()

    def index(self):
        """What follows from the arrays: where each flight begins and ends, and the times in the order of the cells."""
        cut = np.flatnonzero(np.diff(self.flight)) + 1
        self.first, self.end = np.r_[0, cut].astype(np.int64), np.r_[cut, len(self.flight)].astype(np.int64)
        self.cell_t = self.t[self.order]

    def name(self, flight):
        """An aircraft in words: registration and type, as far as known."""
        p = self.plane[flight]
        return " ".join(str(v) for v in (self.registration[p] or self.icao[p], self.type[p]) if v)


def _types(data):
    """ICAO aircraft types: code -> three letters (landplane, number of engines, kind of engine: "L1P")."""
    from flyloc import net
    from flyloc.adsb import TYPES_URL

    path = data / "flyby" / "aircraft_types.json"
    if not path.exists():
        raw = net.read(TYPES_URL)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)
    return {k: v[1] for k, v in json.loads(path.read_text(encoding="utf-8")).items()}


def _build(folder, data, date, ground):
    """The day's arrays from the archive: download, read, put on the 4-second clock, sort."""
    from flyloc import adsb

    box = (SOUTH, WEST, NORTH, EAST)
    archive = adsb.cache_path(date, box)
    if not archive.exists():
        adsb.fetch(date)
        adsb.extract(date, box)
    z = adsb.read_cache(archive)
    shapes = _types(data)
    kind = np.array([adsb.classify(str(t), str(c), shapes) for t, c in zip(z["type"], z["cat"])])
    midnight = dt.datetime.fromisoformat(date + "T00:00:00+00:00").timestamp()
    flight, s, plane = _without_fast_ones(*_resample(z["pts"], z["start"], z["length"], np.flatnonzero(kind != "jet"),
                                                     midnight, ground))
    factor = (SOUND / sound_speed(SOUTH + s[1] / M_LAT, s[3], date)).astype(np.float32)
    s[4:7] *= factor                         # a plane's shift depends on its speed in units of the speed of sound
    cells = _cells(s[1], s[2], s[7])
    order = np.lexsort((s[0], cells)).astype(np.int32)
    tmp = folder.with_name(folder.name + ".tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    for name, a in zip(COLUMNS_SAVED, (flight, *s, order)):
        np.save(tmp / f"{name}.npy", a)
    np.savez(tmp / "about.npz", date=date, midnight=midnight, plane=plane, icao=z["icao"], registration=z["reg"],
             type=z["type"], shape=np.array([shapes.get(str(t), "") for t in z["type"]]),
             cell_start=np.searchsorted(cells[order], np.arange(CELL_ROWS * CELL_COLUMNS + 1)))
    tmp.rename(folder)


def load(data, date, ground):
    """The Day of a date. The first time it downloads the day's archive (2 to 4 GB) and reads it, which takes some
    minutes; after that it takes seconds."""
    folder = data / "flyby" / date
    if not folder.exists():
        _build(folder, data, date, ground)
    return Day(folder)
