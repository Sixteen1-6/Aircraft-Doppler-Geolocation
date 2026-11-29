"""How often does an aircraft pass near a US location in an hour? Real data only.

Flights: the flyloc cache of the adsb.lol day 2026-09-08 (every aircraft over the continental US).
Places : every 2020 census tract (population centre, weighted by population; and internal point,
         weighted by land area).
For each tract and each 10-minute bin of the UTC day: the smallest slant distance to any airborne
aircraft of each class. Hours are six consecutive bins.

Usage: python jet-feasibility/pass_odds/pass_odds.py [OUT_DIR]      (default $FLYOVER_DATA/work/pass-odds)
       python jet-feasibility/pass_odds/summarize.py [OUT_DIR]      (writes summary.json)
"""

import contextlib
import json
import math
import os
import sys
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

REPO = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("FLYOVER_DATA") or Path.home() / "flyover-data")
os.environ.setdefault("FLYLOC_DATA", str(DATA))
sys.path.insert(0, str(REPO / "flyover-locate"))
from flyloc import adsb  # noqa: E402

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else DATA / "work" / "pass-odds"
OUT.mkdir(parents=True, exist_ok=True)
DATE = "2026-09-08"
CONUS = (24.0, -125.0, 50.0, -66.0)  # lat_min, lon_min, lat_max, lon_max
CACHE = adsb.cache_path(DATE, CONUS)  # flyloc's extract of the adsb.lol day for the continental US
FT, KT = 0.3048, 0.514444
RE = 6371000.0
GEOID_N = -30.0
CLASSES = ("prop", "unknown", "rotor", "jet")
DT = {"prop": 5.0, "unknown": 5.0, "rotor": 5.0, "jet": 2.5}
AGL_MAX = 6500.0
RMAX = 6000.0
NBIN = 144
UA = {"User-Agent": "Mozilla/5.0 (research script)"}
t00 = time.time()


def log(*a):
    print(f"[{time.time() - t00:6.0f}s]", *a, flush=True)


# ---------------------------------------------------------------- terrain (AWS Terrarium, zoom 7)
class Terrain:
    Z = 7

    def __init__(self):
        self.dir = OUT / "terrain"
        self.dir.mkdir(exist_ok=True)
        self.cache = {}

    def _xy(self, lat, lon):
        n = 2**self.Z
        x = (np.asarray(lon, float) + 180.0) / 360.0 * n
        lr = np.radians(np.asarray(lat, float))
        return x, (1.0 - np.log(np.tan(lr) + 1 / np.cos(lr)) / math.pi) / 2.0 * n

    def _tile(self, key):
        if key not in self.cache:
            p = self.dir / f"{self.Z}_{key[0]}_{key[1]}.png"
            if not p.exists():
                url = f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{self.Z}/{key[0]}/{key[1]}.png"
                p.write_bytes(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read())
            import matplotlib.image as mi

            a = np.round(mi.imread(p)[..., :3] * 255.0)
            self.cache[key] = (a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768).astype(np.float32)
        return self.cache[key]

    def prefetch(self, box):
        x, y = self._xy([box[2], box[0]], [box[1], box[3]])
        keys = [(i, j) for i in range(int(x[0]), int(x[1]) + 1) for j in range(int(y[0]), int(y[1]) + 1)]
        with ThreadPoolExecutor(12) as ex:
            list(ex.map(self._tile, keys))
        # one mosaic for fast vector sampling
        self.x0, self.y0 = int(x[0]), int(y[0])
        nx, ny = int(x[1]) - self.x0 + 1, int(y[1]) - self.y0 + 1
        self.mos = np.zeros((ny * 256, nx * 256), np.float32)
        for i, j in keys:
            self.mos[(j - self.y0) * 256 : (j - self.y0 + 1) * 256, (i - self.x0) * 256 : (i - self.x0 + 1) * 256] = (
                self.cache[(i, j)]
            )
        self.cache.clear()
        return len(keys)

    def sample(self, lat, lon):
        x, y = self._xy(lat, lon)
        px = np.clip(((x - self.x0) * 256).astype(np.int64), 0, self.mos.shape[1] - 1)
        py = np.clip(((y - self.y0) * 256).astype(np.int64), 0, self.mos.shape[0] - 1)
        return np.maximum(self.mos[py, px], 0.0)


def ecef(lat, lon, h):
    la, lo = np.radians(lat), np.radians(lon)
    r = RE + h
    return np.stack([r * np.cos(la) * np.cos(lo), r * np.cos(la) * np.sin(lo), r * np.sin(la)], axis=-1)


# ---------------------------------------------------------------- places (census tracts)
def fetch(url, name):
    p = OUT / name
    if not p.exists():
        log("download", url)
        p.write_bytes(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180).read())
    return p


def load_places():
    box = (24.0, -125.0, 50.0, -66.0)
    notes = {}
    # population centres (2020 census), weighted by population
    p = fetch(
        "https://www2.census.gov/geo/docs/reference/cenpop2020/tract/CenPop2020_Mean_TR.txt", "CenPop2020_Mean_TR.txt"
    )
    rows = p.read_text(encoding="utf-8-sig", errors="replace").strip().splitlines()
    hdr = [h.strip() for h in rows[0].split(",")]
    ix = {h: i for i, h in enumerate(hdr)}
    A = []
    for ln in rows[1:]:
        c = ln.split(",")
        with contextlib.suppress(Exception):
            A.append(
                (c[ix["STATEFP"]], float(c[ix["LATITUDE"]]), float(c[ix["LONGITUDE"]]), float(c[ix["POPULATION"]]))
            )
    st = np.array([a[0] for a in A])
    pop = np.array([a[1:] for a in A], float)
    keep = (
        ~np.isin(st, ["02", "15", "72"])
        & (pop[:, 0] > box[0])
        & (pop[:, 0] < box[2])
        & (pop[:, 1] > box[1])
        & (pop[:, 1] < box[3])
    )
    pop = pop[keep]
    notes["pop_tracts"] = int(len(pop))
    notes["pop_total"] = float(pop[:, 2].sum())
    # internal points with land area (2020 gazetteer), weighted by land area
    p = fetch(
        "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2020_Gazetteer/2020_Gaz_tracts_national.zip",
        "2020_Gaz_tracts_national.zip",
    )
    with zipfile.ZipFile(p) as zf:
        txt = zf.read(zf.namelist()[0]).decode("utf-8-sig", errors="replace")
    rows = txt.strip().splitlines()
    hdr = [h.strip() for h in rows[0].split("\t")]
    ix = {h: i for i, h in enumerate(hdr)}
    B = []
    for ln in rows[1:]:
        c = [x.strip() for x in ln.split("\t")]
        with contextlib.suppress(Exception):
            B.append((c[ix["GEOID"]][:2], float(c[ix["INTPTLAT"]]), float(c[ix["INTPTLONG"]]), float(c[ix["ALAND"]])))
    st = np.array([b[0] for b in B])
    area = np.array([b[1:] for b in B], float)
    keep = (
        ~np.isin(st, ["02", "15", "72"])
        & (area[:, 0] > box[0])
        & (area[:, 0] < box[2])
        & (area[:, 1] > box[1])
        & (area[:, 1] < box[3])
        & (area[:, 2] > 0)
    )
    area = area[keep]
    notes["area_tracts"] = int(len(area))
    notes["area_total_km2"] = float(area[:, 2].sum() / 1e6)
    return pop, area, notes


# ---------------------------------------------------------------- flights (streamed from the cache)
def heights_ell(p):
    baro, geom = p[:, 3].astype(float), p[:, 4].astype(float)
    both = np.isfinite(baro) & np.isfinite(geom)
    if both.sum() >= 3:
        off = float(np.median(geom[both] - baro[both]))
        return np.where(np.isfinite(geom), geom, baro + off) * FT
    if np.isfinite(geom).any():
        return geom * FT
    return baro * FT + GEOID_N


def stream_flights():
    with np.load(CACHE, allow_pickle=False) as f:
        meta = {k: f[k] for k in f.files if k != "pts"}
    table = adsb.type_table()
    cls = np.array([adsb.classify(str(t), str(c), table) for t, c in zip(meta["type"], meta["cat"])])
    start, length = meta["start"], meta["length"]
    assert np.all(np.diff(start) >= 0) and np.all(start[1:] == start[:-1] + length[:-1]), "flights not contiguous"
    zf = zipfile.ZipFile(CACHE)
    fh = zf.open("pts.npy")
    ver = np.lib.format.read_magic(fh)
    shape, fortran, dtype = (
        np.lib.format.read_array_header_1_0(fh) if ver == (1, 0) else np.lib.format.read_array_header_2_0(fh)
    )
    assert not fortran
    log("pts", shape, dtype)
    rowb = dtype.itemsize * shape[1]
    k, n = 0, len(start)
    while k < n:
        k2, rows = k, 0
        while k2 < n and (rows == 0 or rows + length[k2] <= 2_000_000):
            rows += int(length[k2])
            k2 += 1
        buf = fh.read(rows * rowb)
        blk = np.frombuffer(buf, dtype=dtype).reshape(rows, shape[1])
        o = 0
        for j in range(k, k2):
            yield j, cls[j], blk[o : o + int(length[j])]
            o += int(length[j])
        k = k2
    return


def main():
    pop, area, notes = load_places()
    log("places", notes)
    ter = Terrain()
    nt = ter.prefetch((24.0, -125.0, 50.0, -66.0))
    log("terrain tiles", nt, ter.mos.shape)
    Q = np.vstack([pop[:, :2], area[:, :2]])
    qz = ter.sample(Q[:, 0], Q[:, 1])
    QX = ecef(Q[:, 0], Q[:, 1], qz)
    nq = len(Q)

    # ---- pass 1: stream flights, resample, bin
    bins = {(c, b): [] for c in range(4) for b in range(NBIN)}
    nsamp = np.zeros(4, np.int64)
    nfl = np.zeros(4, np.int64)
    day0 = None
    tmin, tmax = np.inf, -np.inf
    for j, c, p in stream_flights():
        if len(p) < 3:
            continue
        p = p[np.argsort(p[:, 0], kind="stable")]
        p = p[np.concatenate([[True], np.diff(p[:, 0]) > 0.05])]
        h = heights_ell(p)
        ok = np.isfinite(h) & np.isfinite(p[:, 1]) & np.isfinite(p[:, 2])
        p, h = p[ok], h[ok]
        if len(p) < 3:
            continue
        t = p[:, 0].astype(float)
        if day0 is None:
            day0 = math.floor(t[0] / 86400.0) * 86400.0 if t[0] > 1e6 else 0.0
            log("time base", day0, "first t", t[0])
        tmin, tmax = min(tmin, t[0]), max(tmax, t[-1])
        ci = CLASSES.index(c) if c in CLASSES else 1
        dt = DT[CLASSES[ci]]
        used = False
        for seg in np.split(np.arange(len(p)), np.where(np.diff(t) > 45.0)[0] + 1):
            ts = t[seg]
            if ts[-1] - ts[0] < 20:
                continue
            tq = np.arange(np.ceil(ts[0] / dt) * dt, ts[-1], dt)
            if len(tq) < 2:
                continue
            la = np.interp(tq, ts, p[seg, 1])
            lo = np.interp(tq, ts, p[seg, 2])
            hm = np.interp(tq, ts, h[seg]) - GEOID_N  # ellipsoidal -> above sea level
            agl = hm - ter.sample(la, lo)
            m = agl <= AGL_MAX
            if not m.any():
                continue
            X = ecef(la[m], lo[m], hm[m]).astype(np.float32)
            b = np.clip(((tq[m] - day0) // 600).astype(np.int64), 0, NBIN - 1)
            for bb in np.unique(b):
                s = b == bb
                bins[(ci, int(bb))].append((X[s], np.full(int(s.sum()), j, np.int32)))
            nsamp[ci] += int(m.sum())
            used = True
        nfl[ci] += used
        if j % 5000 == 0:
            log("flight", j, "samples", nsamp.tolist())
    log(
        "streamed; aircraft with usable samples per class",
        dict(zip(CLASSES, nfl.tolist())),
        "samples",
        nsamp.tolist(),
        "t span h",
        (tmin - day0) / 3600,
        (tmax - day0) / 3600,
    )

    # ---- pass 2: nearest aircraft of each class per place per 10-minute bin
    near = np.full((4, NBIN, nq), 65535, np.uint16)
    # distinct aircraft within 3 km per hour, for prop+unknown+rotor ("tonal") and for jets
    K = 96
    ndist = np.zeros((4, 24, nq), np.uint8)  # 0 prop, 1 prop+unknown, 2 prop+unknown+rotor, 3 jet
    groups = [(0,), (0, 1), (0, 1, 2), (3,)]
    for b in range(NBIN):
        for ci in range(4):
            L = bins[(ci, b)]
            if not L:
                continue
            X = np.concatenate([a for a, _ in L]).astype(np.float64)
            d, _ = cKDTree(X).query(QX, k=1, distance_upper_bound=RMAX)
            near[ci, b] = np.where(np.isfinite(d), np.minimum(d, 65534), 65535).astype(np.uint16)
        if b % 6 == 5:
            hr = b // 6
            for gi, g in enumerate(groups):
                Xs, Fs = [], []
                for bb in range(hr * 6, hr * 6 + 6):
                    for ci in g:
                        for a, f in bins[(ci, bb)]:
                            Xs.append(a)
                            Fs.append(f)
                if not Xs:
                    continue
                X = np.concatenate(Xs).astype(np.float64)
                F = np.concatenate(Fs)
                d, i = cKDTree(X).query(QX, k=K, distance_upper_bound=3000.0)
                hit = np.isfinite(d)
                rows = np.flatnonzero(hit.any(axis=1))
                fid = np.where(hit[rows], F[np.minimum(i[rows], len(F) - 1)], -1)
                fid.sort(axis=1)
                nun = ((fid[:, 1:] != fid[:, :-1]) & (fid[:, 1:] >= 0)).sum(axis=1) + (fid[:, 0] >= 0)
                ndist[gi, hr, rows] = np.minimum(nun, 255)
            log("hour", hr, "done")
            for bb in range(hr * 6, hr * 6 + 6):  # free memory
                for ci in range(4):
                    bins[(ci, bb)] = []
    np.savez_compressed(
        OUT / "near.npz",
        near=near,
        ndist=ndist,
        Q=Q.astype(np.float32),
        qz=qz.astype(np.float32),
        npop=len(pop),
        wpop=pop[:, 2],
        warea=area[:, 2],
    )
    with open(OUT / "run.json", "w") as fh:
        json.dump(
            {
                "notes": notes,
                "aircraft_per_class": dict(zip(CLASSES, nfl.tolist())),
                "samples": nsamp.tolist(),
                "day0": day0,
                "seconds": time.time() - t00,
            },
            fh,
            indent=1,
        )
    log("saved")


if __name__ == "__main__":
    main()
