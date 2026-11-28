"""ADS-B history from adsb.lol (open data, ODbL 1.0: https://www.adsb.lol/docs/open-data/historical/).

fetch:   download one UTC day's release (two ~2 GB tar parts) from github.com/adsblol/globe_history_<year>.
extract: stream the tar, keep only trace points inside a bounding box, cache them as a small .npz.
load:    turn the cache into per-flight 1 s tracks (ECEF position + velocity) with prop/jet labels.
"""
from __future__ import annotations

import gzip
import hashlib
import io
import itertools
import json
import os
import re
import tarfile
import time
import urllib.error
import urllib.request
import zlib
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field

import numpy as np

from flyloc import data_root, geo
from flyloc.doppler import Track

TYPES_URL = "https://raw.githubusercontent.com/wiedehopf/tar1090-db/master/db/icao_aircraft_types2.js"
UA = {"User-Agent": "flyover-locate/0.1"}


def tag_for(date, variant="prod"):
    y, m, d = date.split("-")
    return f"globe_history_{y}", f"v{y}.{m}.{d}-planes-readsb-{variant}-0"


def day_dir(date, variant="prod"):
    return data_root() / "adsb" / tag_for(date, variant)[1]


# ---------------------------------------------------------------- download

def _direct_assets(repo, tag):
    """The day's archive parts without the GitHub API (blocked on some networks): <tag>.tar.aa, .ab, ... (or a
    single <tag>.tar) at the release's plain download URL, probed with HEAD until one is missing."""
    base = f"https://github.com/adsblol/{repo}/releases/download/{tag}/"

    def size(name):
        try:
            req = urllib.request.Request(base + name, headers=UA, method="HEAD")
            with urllib.request.urlopen(req, timeout=60) as r:
                return int(r.headers["Content-Length"])
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            raise

    out = []
    for a, b in itertools.product("abcdefghij", "abcdefghijklmnopqrstuvwxyz"):     # .aa, .ab, ...
        name = f"{tag}.tar.{a}{b}"
        n = size(name)
        if n is None:
            break
        out.append({"name": name, "size": n, "browser_download_url": base + name})
    if not out and (n := size(f"{tag}.tar")) is not None:
        out.append({"name": f"{tag}.tar", "size": n, "browser_download_url": base + f"{tag}.tar"})
    return out


def fetch(date, variant="prod"):
    """Download (or resume) the day's archive parts into day_dir; parts already complete are skipped."""
    repo, tag = tag_for(date, variant)
    try:
        api = f"https://api.github.com/repos/adsblol/{repo}/releases/tags/{tag}"
        req = urllib.request.Request(api, headers={**UA, "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            assets = sorted(json.load(r)["assets"], key=lambda a: a["name"])
    except OSError as e:                                  # urllib's errors are OSErrors: blocked, offline, rate limit
        print(f"  GitHub API unavailable ({e}); using the release's download URLs")
        assets = _direct_assets(repo, tag)
    if not assets:
        raise FileNotFoundError(f"no ADS-B archive for {date}: adsblol/{repo} has no release {tag}")
    out = day_dir(date, variant)
    out.mkdir(parents=True, exist_ok=True)
    for a in assets:
        dst = out / a["name"]
        have = dst.stat().st_size if dst.exists() else 0
        if have == a["size"]:
            print(f"  {a['name']}: already complete")
            continue
        print(f"  {a['name']}: {a['size'] / 1e9:.2f} GB (resuming at {have / 1e9:.2f})")
        rq = urllib.request.Request(a["browser_download_url"], headers={**UA, "Range": f"bytes={have}-"})
        with urllib.request.urlopen(rq, timeout=120) as r, open(dst, "ab") as f:
            t0, done = time.time(), have
            while chunk := r.read(1 << 22):
                f.write(chunk)
                done += len(chunk)
                if time.time() - t0 > 30:
                    print(f"    {done / a['size']:.0%}", flush=True)
                    t0 = time.time()
        if dst.stat().st_size != a["size"]:
            raise OSError(f"{dst} incomplete; rerun fetch to resume")
    return out


def parts(date, variant="prod"):
    d = day_dir(date, variant)
    ps = sorted(p for p in d.glob("*.tar*") if not p.name.endswith(".part"))
    if not ps:
        raise FileNotFoundError(f"no ADS-B archive in {d}; run: flyloc fetch {date}")
    return ps


class _Concat(io.RawIOBase):
    """Read several files back to back as one stream (the split tar parts)."""

    def __init__(self, paths):
        self.paths = list(paths)
        self.f = None

    def readable(self):
        return True

    def readinto(self, b):
        while True:
            if self.f is None:
                if not self.paths:
                    return 0
                self.f = open(self.paths.pop(0), "rb")  # noqa: SIM115 - kept open across reads, closed at its end
            n = self.f.readinto(b)
            if n:
                return n
            self.f.close()
            self.f = None


# ---------------------------------------------------------------- extract

_NAME = re.compile(r"trace_full_(~?[0-9a-f]+)\.json$")


def _filter_batch(args):
    """Worker: decode a batch of trace files, keep airborne points inside the box."""
    blobs, box = args
    lat0, lon0, lat1, lon1 = box
    out = []
    for raw in blobs:
        try:
            if raw[:2] == b"\x1f\x8b":
                raw = gzip.decompress(raw)
            d = json.loads(raw)
        except (EOFError, OSError, ValueError, zlib.error):
            continue            # truncated or corrupt member in the archive: skip it, keep going
        tr = d.get("trace") or []
        ts = d.get("timestamp", 0.0)
        rows, cat = [], None
        for p in tr:
            la, lo = p[1], p[2]
            if la is None or lo is None or not (lat0 <= la <= lat1 and lon0 <= lo <= lon1):
                continue
            alt = p[3]
            flags = p[6] or 0
            if alt == "ground":
                continue
            geom = p[10] if len(p) > 10 else None
            baro = alt
            if flags & 8:          # the altitude field itself is geometric
                geom, baro = alt, None
            det = p[8] if len(p) > 8 else None
            if det and cat is None:
                cat = det.get("category")
            rows.append((ts + p[0], la, lo,
                         np.nan if baro is None else baro, np.nan if geom is None else geom,
                         np.nan if p[4] is None else p[4], np.nan if p[5] is None else p[5],
                         np.nan if p[7] is None else p[7], flags))
        if len(rows) >= 2:
            out.append((d.get("icao", ""), d.get("r") or "", d.get("t") or "", d.get("desc") or "",
                        cat or "", np.array(rows, np.float64)))
    return out


def cache_path(date, box, variant="prod"):
    key = hashlib.sha1(json.dumps([round(x, 4) for x in box]).encode()).hexdigest()[:10]
    return day_dir(date, variant) / f"region_{key}.npz"


def extract(date, box, variant="prod", workers=None):
    """box = (lat_min, lon_min, lat_max, lon_max) already including any margin."""
    dst = cache_path(date, box, variant)
    if dst.exists():
        return dst
    workers = workers or max(1, (os.cpu_count() or 2) - 1)
    stream = io.BufferedReader(_Concat(parts(date, variant)), buffer_size=1 << 22)
    tf = tarfile.open(fileobj=stream, mode="r|")  # noqa: SIM115 - one streaming pass; _Concat closes the parts
    flights, pending, batch = [], [], []
    t0, n = time.time(), 0
    print(f"  scanning {day_dir(date, variant).name} for region {box} with {workers} workers")
    with ProcessPoolExecutor(workers) as ex:
        def drain(limit):
            while len(pending) > limit:
                flights.extend(pending.pop(0).result())
        for m in tf:
            if not _NAME.search(m.name):
                continue
            batch.append(tf.extractfile(m).read())
            n += 1
            if len(batch) >= 400:
                pending.append(ex.submit(_filter_batch, (batch, box)))
                batch = []
                drain(workers * 3)
            if n % 20000 == 0:
                print(f"    {n} aircraft scanned, {len(flights)} in region, {time.time() - t0:.0f}s", flush=True)
        if batch:
            pending.append(ex.submit(_filter_batch, (batch, box)))
        drain(0)
    if not flights:
        raise RuntimeError("no aircraft inside the region")
    lens = np.array([len(f[5]) for f in flights])
    tmp = dst.with_name(dst.stem + "_tmp.npz")
    np.savez_compressed(
        tmp, box=np.array(box), icao=np.array([f[0] for f in flights]), reg=np.array([f[1] for f in flights]),
        type=np.array([f[2] for f in flights]), desc=np.array([f[3] for f in flights]),
        cat=np.array([f[4] for f in flights]), start=np.concatenate([[0], np.cumsum(lens)[:-1]]),
        length=lens, pts=np.concatenate([f[5] for f in flights]))
    tmp.replace(dst)
    print(f"  {n} aircraft scanned, {len(flights)} with points in region -> {dst.name} ({time.time() - t0:.0f}s)")
    return dst


# ---------------------------------------------------------------- classify + load

def type_table():
    p = data_root() / "icao_aircraft_types2.json"
    if not p.exists():
        raw = urllib.request.urlopen(urllib.request.Request(TYPES_URL, headers=UA), timeout=60).read()
        if raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        p.write_bytes(raw)
    return {k: v[1] for k, v in json.loads(p.read_text(encoding="utf-8")).items()}


def classify(type_code, category, table):
    """'prop' (piston/turboprop/electric fixed-wing), 'rotor', 'jet', or 'unknown'."""
    desc = table.get(type_code or "", "")
    if len(desc) == 3:
        if desc[0] in "HG":
            return "rotor"
        return "jet" if desc[2] == "J" else "prop"
    if category == "A7":
        return "rotor"
    if category in ("A3", "A4", "A5", "A6"):
        return "jet"
    return "unknown"


@dataclass
class Flight:
    fid: int
    icao: str
    reg: str
    type: str
    desc: str
    cls: str
    track: Track
    lat: np.ndarray
    lon: np.ndarray
    h: np.ndarray          # ellipsoidal height, m
    speed: np.ndarray      # 3-D speed, m/s
    meta: dict = field(default_factory=dict)

    @property
    def label(self):
        return f"{self.reg or self.icao} {self.type}".strip()


def _hermite(t, x, v, tq):
    """Cubic Hermite through samples (t, x) with derivatives v, evaluated at tq. x, v: (n, 3)."""
    i = np.clip(np.searchsorted(t, tq) - 1, 0, len(t) - 2)
    h = (t[i + 1] - t[i])[:, None]
    s = ((tq - t[i])[:, None]) / h
    h00, h10, h01, h11 = 2 * s**3 - 3 * s**2 + 1, s**3 - 2 * s**2 + s, -2 * s**3 + 3 * s**2, s**3 - s**2
    pos = h00 * x[i] + h10 * h * v[i] + h01 * x[i + 1] + h11 * h * v[i + 1]
    d00, d10, d01, d11 = 6 * s**2 - 6 * s, 3 * s**2 - 4 * s + 1, -6 * s**2 + 6 * s, 3 * s**2 - 2 * s
    vel = (d00 * x[i] + d10 * h * v[i] + d01 * x[i + 1] + d11 * h * v[i + 1]) / h
    return pos, vel


def _segments(pts, max_gap):
    t = pts[:, 0]
    brk = np.where((np.diff(t) > max_gap) | ((pts[1:, 8].astype(int) & 2) > 0))[0] + 1
    return np.split(np.arange(len(t)), brk)


def flights_from_points(items, geoid=-30.0, max_gap=45.0, min_points=3, t_range=None):
    """items: iterable of (icao, reg, type, desc, cls, pts) where pts columns are
    t, lat, lon, alt_baro_ft, alt_geom_ft, gs_kt, track_deg, vrate_fpm, flags."""
    flights = []
    for icao, reg, typ, desc, cls, p in items:
        p = p[np.argsort(p[:, 0], kind="stable")]
        p = p[np.concatenate([[True], np.diff(p[:, 0]) > 0.05])]
        if t_range is not None:
            p = p[(p[:, 0] >= t_range[0] - 120) & (p[:, 0] <= t_range[1] + 120)]
        if len(p) < min_points:
            continue
        baro, geom = p[:, 3], p[:, 4]
        both = np.isfinite(baro) & np.isfinite(geom)
        if both.sum() >= 3:      # GNSS height is WGS84-ellipsoidal; carry it across baro-only points
            off = float(np.median(geom[both] - baro[both]))
            h = np.where(np.isfinite(geom), geom, baro + off) * geo.FT
        elif np.isfinite(geom).any():
            h = np.where(np.isfinite(geom), geom, np.nan) * geo.FT
        else:                    # pressure altitude ~ MSL; geoid undulation turns it into ellipsoidal
            h = baro * geo.FT + geoid
        for seg in _segments(p, max_gap):
            q, hq = p[seg], h[seg]
            ok = np.isfinite(hq)
            q, hq = q[ok], hq[ok]
            if len(q) < min_points or q[-1, 0] - q[0, 0] < 20:
                continue
            t = q[:, 0]
            X = geo.ecef(q[:, 1], q[:, 2], hq)
            e, n, u = geo.enu_basis(q[:, 1], q[:, 2])
            gs, trk, vr = q[:, 5] * geo.KT, np.radians(q[:, 6]), q[:, 7] * geo.FT / 60
            Vfd = np.gradient(X, t, axis=0)
            Vrep = ((gs * np.sin(trk))[:, None] * e + (gs * np.cos(trk))[:, None] * n
                    + np.nan_to_num(vr)[:, None] * u)
            V = np.where(np.isfinite(Vrep).all(axis=1, keepdims=True), Vrep, Vfd)
            tq = np.arange(np.ceil(t[0]), np.floor(t[-1]) + 1)
            if len(tq) < 2:
                continue
            P1, V1 = _hermite(t, X, V, tq)
            flights.append(Flight(len(flights), icao, reg, typ, desc, cls, Track(tq, P1, V1),
                                  np.interp(tq, t, q[:, 1]), np.interp(tq, t, q[:, 2]), np.interp(tq, t, hq),
                                  np.linalg.norm(V1, axis=1),
                                  {"raw_points": int(len(q)), "median_gap_s": float(np.median(np.diff(t)))}))
    return flights


def load(cache, classes=("prop", "rotor", "unknown"), t_range=None, geoid=-30.0, max_gap=45.0):
    """Flights from an extract cache as 1 s ECEF tracks. Each gap > max_gap s starts a new flight piece."""
    with np.load(cache, allow_pickle=False) as z:   # read each array once: npz access re-decompresses
        icao, reg, typ, desc, cat = (z[k] for k in ("icao", "reg", "type", "desc", "cat"))
        start, length, pts = z["start"], z["length"], z["pts"]
    table = type_table()

    def items():
        for k in range(len(icao)):
            cls = classify(str(typ[k]), str(cat[k]), table)
            if cls in classes:
                yield (str(icao[k]), str(reg[k]), str(typ[k]), str(desc[k]), cls,
                       pts[start[k]: start[k] + length[k]])
    return flights_from_points(items(), geoid=geoid, max_gap=max_gap, t_range=t_range)
