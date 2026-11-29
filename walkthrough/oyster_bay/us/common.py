"""US-wide search for where a recording was made, from its audio.

The only facts given about a recording are its UTC date and its audio. The flight data is every
aircraft adsb.lol saw over the continental US that day. Each recording has a folder
(recordings/<name>/) with config.json (date, length, measured fly-overs, hold-out times) and,
for grading only, answer_key.json. Choose it with RECORDING=<folder>; default oyster_bay.
The settings below are frozen: change them only between tests, never during one.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
AFG = REPO / "audio-flyover-geolocation/skills/en/audio-flyover-geolocation/scripts"
sys.path.insert(0, str(REPO / "flyover-locate"))
sys.path.insert(0, str(AFG))

# Big files stay out of the repository: WALK_DATA holds the adsb.lol day (adsb/<tag>/*.tar.a?) and work files.
DATA = Path(os.environ.get("WALK_DATA", HERE / "data")).resolve()
os.environ.setdefault("FLYLOC_DATA", str(DATA))
REC = Path(os.environ.get("RECORDING", HERE / "recordings" / "oyster_bay")).resolve()


def read_json(path):
    with open(path) as f:
        return json.load(f)


def write_json(path, obj, **kw):
    with open(path, "w") as f:
        json.dump(obj, f, **kw)


def read_trace(path, ncol=2):
    """The first ncol columns (t, f, ...) of an afg trace CSV as a float array; comment and header lines skipped."""
    with open(path) as f:
        rows = [ln.split(",")[:ncol] for ln in f if ln[:1] not in "#t" and ln.strip()]
    return np.array(rows, float)


CFG = read_json(REC / "config.json")
NAME = CFG["name"]
WORK = DATA / "us" / NAME
WORK.mkdir(parents=True, exist_ok=True)
SPEC = Path(os.environ.get("SPEC", REPO / CFG.get("spec", f"work/{NAME}.spec.npz")))   # afg_cli.py spectrogram output
KEY = Path(os.environ.get("ANSWER_KEY", REC / "answer_key.json"))   # grading only; absent while a test is blind

DATE = CFG["date"]                       # given: UTC date of the recording
CONUS = (24.0, -125.0, 50.0, -66.0)      # lat_min, lon_min, lat_max, lon_max
REC_LEN = float(CFG["rec_len"])          # s
C = 343.0
GEOID_N = -30.0                          # geoid height, m (CONUS -8..-50): ADS-B GNSS heights are ellipsoidal

# ---- fixed settings ---------------------------------------------------------------------------------
PAIR_CLASSES = ("prop", "unknown")       # the two fly-overs are propeller tones
GAP_TOL = 12.0                           # s, time between the two fly-overs (fit error + 4 s sampling)
R_MAX = 9500.0                           # m, horizontal reach of a fly-over
MIN_CROSS_DEG = 15.0                     # tracks crossing at less than this give a strip, not a point
ALIGN_TOL = 400.0                        # m, near-parallel pairs: B within this of abeam on A's line (4 s samples)
QUIET_R = {"prop": 3000.0, "unknown": 3000.0, "rotor": 2500.0}   # afg's thresholds; jets make no
GUARD = 25.0                             # prop tone and are not counted (as in dopplertrack and doppler-locate)
NODE_STEP = 400.0                        # m, scoring grid around each pair's crossing point
NODE_HALF = 4                            # +-4 steps = +-1.6 km (9 x 9 nodes)
F_REL = 0.08                             # pitch sweep: straight-line fits miss f0 by up to ~6 % (doppler-locate)
TOP_PAIRS = 100                          # pairs refined by afg's fine pass (v3: 40 -> 100; TS01's true pair was
                                         # coarse rank 37, inside v2's cut by 3)
HOLDOUTS = CFG.get("holdouts") or [{"t": float(x)} for x in CFG.get("holdout_s", [])]   # kept out of the search
HOLDOUT_S = [float(h["t"]) for h in HOLDOUTS]
DETECTIONS = [tuple(map(float, d)) for d in CFG.get("detections", [])]   # every detection box (core span, s)
HOLD_TOL, HOLD_R, HOLD_V = 15.0, 10000.0, (15.0, 120.0)
N_CHECK = 25                             # top distinct pairs per search given the hold-out check (v3: 15 -> 25)
MIN_FLY_MULTI = 5                        # v3.1: extra searches only with >= 5 kept fly-overs (each then keeps
                                         # >= 3 hold-outs); with fewer, one hold-out per search is too weak
CLOCK = CFG.get("clock")                 # v3.1 option: {"rec_start_utc": s, "tol_s": s} when the start is known
CLOCK_SLACK = 4.0                        # s, ADS-B samples are 4 s apart (step 2) / afg's clock refinement
STEP_MAX = 0.25                          # v3: largest engine-pitch step allowed at closest approach (power change)
STEP_GATE_VZ, STEP_GATE_V = 1.5, 1.25    # v3: ...allowed only if ADS-B climb rate changes >= 1.5 m/s across the
                                         # pass, or the fly-over's fitted speed is >= 1.25 x the plane's speed


def events():
    """The two measured fly-overs, as afg_cli's _load_events returns them: search constraints
    (t_rec, v/k/d windows, f0, t_tol), traced ridge points, and the straight-line fit."""
    evs, traces, fits = [], [], []
    for path in CFG["events"]:
        e = read_json(REC / path)
        e["trace_csv"] = str((REC / path).parent / e["trace_csv"])       # v3: event files may sit one level up
        c = dict(e["constraints"])
        c["half_span_s"] = e.get("half_span_s", 60.0)
        c["name"] = e.get("name", path)
        evs.append(c)
        t, f = read_trace(Path(e["trace_csv"])).T
        traces.append((t, f))
        fits.append(e["fit"])
    return evs, traces, fits


HOLD_HALF = 100.0                        # s, audible half-span assumed around a hold-out fly-over
DET_PAD = 30.0                           # s, around every detection box: something tonal was heard there


def quiet_intervals(evs):
    """When the recording is known to hear no plane (v2, the video's rule): only the time BETWEEN the two
    search fly-overs (from the end of the first's traced span to the start of the second's), minus
    +-(HOLD_HALF + GUARD) around every hold-out fly-over and +-DET_PAD around every detection box,
    kept or dropped by the picker. v1 used the whole recording and only the search events; in busy
    airspace the picker misses or misfits real passes, and those vetoed the true spot (blind test 1)."""
    e1, e2 = sorted(evs, key=lambda e: e["t_rec"])[:2]
    lo = e1["t_rec"] + GUARD + e1["half_span_s"]
    hi = e2["t_rec"] - GUARD - e2["half_span_s"]
    busy = [(t - GUARD - HOLD_HALF, t + GUARD + HOLD_HALF) for t in HOLDOUT_S]
    busy += [(a - DET_PAD, b + DET_PAD) for a, b in DETECTIONS]
    out, a = [], lo
    for b0, b1 in sorted(busy):
        if b1 <= a or b0 >= hi:
            continue
        if b0 > a:
            out.append((a, b0))
        a = max(a, b1)
    if a < hi:
        out.append((a, hi))
    return out


# ---- flights ------------------------------------------------------------------------------------------

def heights(p):
    """Ellipsoidal height (m) for raw flyloc points (cols t, lat, lon, baro_ft, geom_ft, gs_kt, trk, vr, flags)."""
    from flyloc import geo
    baro, geom = p[:, 3], p[:, 4]
    both = np.isfinite(baro) & np.isfinite(geom)
    if both.sum() >= 3:
        off = float(np.median(geom[both] - baro[both]))
        return np.where(np.isfinite(geom), geom, baro + off) * geo.FT
    if np.isfinite(geom).any():
        return geom * geo.FT
    return baro * geo.FT + GEOID_N


def _unpacked(folder, build):
    """The arrays of a dict kept as plain .npy files in `folder`, opened memory-mapped (read-only). The first call
    builds them with build() and writes them; later calls, in any step, open them at once and share the pages.
    The values are exactly build()'s. A folder left half-written by a killed run has no 'done' file and is redone."""
    if not (folder / "done").exists():
        arrays = build()
        folder.mkdir(parents=True, exist_ok=True)
        for k, a in arrays.items():
            np.save(folder / f"{k}.npy", a, allow_pickle=False)
        (folder / "done").write_text("ok")
    return {f.stem: np.load(f, mmap_mode="r", allow_pickle=False) for f in sorted(folder.glob("*.npy"))}


def load_cache():
    """The day's US positions and each aircraft's class. v4: the compressed cache is unpacked once per day into
    .npy files beside it; every step used to spend 15-20 s decompressing the same 740 MB."""
    from flyloc import adsb
    path = adsb.cache_path(DATE, CONUS)

    def build():
        with np.load(path, allow_pickle=False) as f:
            return {k: f[k] for k in f.files}        # read each array once (NpzFile decompresses on every access)
    z = _unpacked(path.with_suffix(".unpacked"), build)
    table = adsb.type_table()
    cls = np.array([adsb.classify(str(t), str(c), table) for t, c in zip(z["type"], z["cat"])])
    return z, cls


def resample(z, cls, classes, dt=4.0):
    """Flights of the given classes as samples every dt s (gaps > 45 s split a flight into pieces):
    piece id, time, lat, lon, ellipsoidal height, ground speed, heading. 'src' maps piece -> cache row.
    v4: computed once per day and class set and kept beside the cache (it took 15-20 s in every step)."""
    from flyloc import adsb
    tag = "-".join(sorted(classes)) + f"-{dt:g}s"
    folder = adsb.cache_path(DATE, CONUS).with_suffix(f".resampled-{tag}")
    return dict(_unpacked(folder, lambda: _resample(z, cls, classes, dt)))


def _resample(z, cls, classes, dt):
    from flyloc import geo
    start, length, pts = z["start"], z["length"], z["pts"]
    cols = {k: [] for k in ("fid", "t", "lat", "lon", "h", "gs", "trk")}
    src = []
    for k in np.flatnonzero(np.isin(cls, classes)):
        p = pts[start[k]: start[k] + length[k]]
        p = p[np.argsort(p[:, 0], kind="stable")]
        p = p[np.concatenate([[True], np.diff(p[:, 0]) > 0.05])]
        h = heights(p)
        ok = np.isfinite(h) & np.isfinite(p[:, 5]) & np.isfinite(p[:, 6])
        p, h = p[ok], h[ok]
        if len(p) < 3:
            continue
        for seg in np.split(np.arange(len(p)), np.where(np.diff(p[:, 0]) > 45.0)[0] + 1):
            t = p[seg, 0]
            if t[-1] - t[0] < 30:
                continue
            tq = np.arange(np.ceil(t[0] / dt) * dt, t[-1], dt)
            if len(tq) < 3:
                continue
            trk = np.radians(p[seg, 6])
            cols["fid"].append(np.full(len(tq), len(src), np.int32))
            cols["t"].append(tq)
            cols["lat"].append(np.interp(tq, t, p[seg, 1]))
            cols["lon"].append(np.interp(tq, t, p[seg, 2]))
            cols["h"].append(np.interp(tq, t, h[seg]))
            cols["gs"].append(np.interp(tq, t, p[seg, 5]) * geo.KT)
            cols["trk"].append(np.arctan2(np.interp(tq, t, np.sin(trk)), np.interp(tq, t, np.cos(trk))))
            src.append(k)
    S = {k: np.concatenate(v) for k, v in cols.items()}
    S["src"] = np.array(src)
    return S


def afg_tracks(z, cls, windows, path):
    """Write the cache rows in `windows` ({row: (t0, t1)}) as an afg tracks.npz, so afg's own
    resampling and curve model run on them. Returns {afg fid: (row, t_first, t_last)}."""
    from afg import adsb as aadsb
    from afg.common import FPM, FT, KT
    acc = aadsb._Acc()
    owner = []
    for row, (t0, t1) in sorted(windows.items()):
        p = z["pts"][z["start"][row]: z["start"][row] + z["length"][row]]
        p = p[np.argsort(p[:, 0], kind="stable")]
        p = p[(p[:, 0] >= t0) & (p[:, 0] <= t1)]
        p = p[np.concatenate([[True], np.diff(p[:, 0]) > 0.05])] if len(p) else p
        if len(p) < 3:
            continue
        flags = p[:, 8].astype(int)
        seg = {"t": p[:, 0], "lat": p[:, 1], "lon": p[:, 2], "alt_baro": p[:, 3] * FT, "alt_geom": p[:, 4] * FT,
               "gs": p[:, 5] * KT, "trk": p[:, 6], "vr": p[:, 7] * FPM}
        meta = {"hex": str(z["icao"][row]), "type": str(z["type"][row]), "reg": str(z["reg"][row]),
                "category": str(z["cat"][row]), "desc": str(z["desc"][row]), "cls": str(cls[row]), "src": "flyloc"}
        for s, e in aadsb._segments(seg["t"], ((flags & 2) > 0) | ((flags & 1) > 0), 45.0):
            n0 = len(acc.flights)
            acc.add_segment(dict(meta), {k: v[s:e] for k, v in seg.items()})
            if len(acc.flights) > n0:
                owner.append((int(row), float(seg["t"][s]), float(seg["t"][e - 1])))
    cols, flights = aadsb.finalize(acc, "auto", 1013.25, GEOID_N)
    aadsb.save_tracks(path, cols, flights, {"source": "flyloc cache", "geoid_n": GEOID_N})
    return dict(enumerate(owner))


# ---- terrain (AWS Terrarium tiles, ~250 m at zoom 9) ----------------------------------------------------

class Terrain:
    """Ground height above sea level; .sample(lat, lon) like afg's ElevationModel."""
    ZOOM = 9
    URL = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"

    def __init__(self):
        self.cache = {}
        (WORK / "terrain").mkdir(exist_ok=True)

    def _xy(self, lat, lon):
        n = 2 ** self.ZOOM
        x = (np.asarray(lon, float) + 180.0) / 360.0 * n
        lr = np.radians(np.asarray(lat, float))
        return x, (1.0 - np.log(np.tan(lr) + 1 / np.cos(lr)) / math.pi) / 2.0 * n

    def _tile(self, key):
        if key not in self.cache:
            p = WORK / "terrain" / f"{self.ZOOM}_{key[0]}_{key[1]}.png"
            if not p.exists():
                url = self.URL.format(z=self.ZOOM, x=key[0], y=key[1])
                for attempt in range(4):                       # a dropped connection should not end a run
                    try:
                        data = urllib.request.urlopen(url, timeout=60).read()
                        break
                    except OSError:
                        if attempt == 3:
                            raise
                        time.sleep(2 * (attempt + 1))
                tmp = p.with_suffix(".part")
                tmp.write_bytes(data)
                tmp.replace(p)                                 # never leave a half-written tile in the cache
            import matplotlib.image as mi
            a = np.round(mi.imread(p)[..., :3] * 255.0)
            self.cache[key] = a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768
        return self.cache[key]

    def prefetch(self, lat, lon):
        x, y = self._xy(lat, lon)
        keys = sorted({(int(a), int(b)) for a, b in zip(np.floor(np.ravel(x)), np.floor(np.ravel(y)))})
        with ThreadPoolExecutor(16) as ex:
            list(ex.map(self._tile, keys))

    def sample(self, lat, lon):
        x, y = self._xy(lat, lon)
        tx, ty = np.floor(x).astype(int), np.floor(y).astype(int)
        px = np.clip(((x - tx) * 256).astype(int), 0, 255)
        py = np.clip(((y - ty) * 256).astype(int), 0, 255)
        out = np.array([self._tile((a, b))[d, c] for a, b, c, d in
                        zip(np.ravel(tx), np.ravel(ty), np.ravel(px), np.ravel(py))], float)
        return np.maximum(out, 0.0).reshape(np.shape(x))     # water -> sea level


def dist_m(lat1, lon1, lat2, lon2):
    from flyloc import geo
    return geo.dist_m(lat1, lon1, lat2, lon2)


def truth():
    """The answer key, or None while the test is blind. Read only after the ranking is final."""
    return json.load(open(KEY)) if KEY.exists() else None


def grade(lat, lon):
    """Great-circle distance (m) from the answer, as the grader measures it (dist_m is flat-earth, fine only under
    about 50 km). Only for reporting, after the ranking is final."""
    t = truth()
    p1, p2 = np.radians(t["lat"]), np.radians(lat)
    a = np.sin((p2 - p1) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(np.radians(lon - t["lon"]) / 2) ** 2
    return float(2 * 6371008.8 * np.arcsin(np.sqrt(a)))
