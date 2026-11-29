"""Old step 3 main (dev/harness) vs new main_v2 on synthetic flights: every output array and the log must match."""
import contextlib, io, os, sys, tempfile
from pathlib import Path
US = Path("/home/oaydas/Aircraft-Geolocation/Aircraft-Doppler-Geolocation/walkthrough/oyster_bay/us")
tmp = Path(tempfile.mkdtemp())
sys.path[:0] = [str(US / "tests"), str(US), str(Path(__file__).parent)]
import conftest  # noqa  (fixture recording, temp WALK_DATA, no network)
import numpy as np
import common
from flyloc import geo

rng = np.random.default_rng(7)
T0 = 1.7e9
lat0, lon0 = 35.0, -100.0
rows, pts = [], []
for k in range(60):                                  # straight passes near the spot grid, 4 s ADS-B, knots/feet
    t = T0 + rng.uniform(-600, 2400) + np.arange(0, 900, rng.uniform(1, 6))
    hd = rng.uniform(0, 2 * np.pi); v = rng.uniform(30, 90)
    e0, n0 = rng.uniform(-8000, 8000, 2)
    s = (t - t.mean()) * v
    e, n = e0 + s * np.sin(hd), n0 + s * np.cos(hd)
    lat = lat0 + n / 111320.0; lon = lon0 + e / (111320.0 * np.cos(np.radians(lat0)))
    alt = rng.uniform(500, 3000) / 0.3048 + 0 * t
    p = np.column_stack([t, lat, lon, alt, alt + 50, np.full(len(t), v / 0.514444), np.full(len(t), np.degrees(hd) % 360),
                         np.zeros(len(t)), np.full(len(t), 3)])
    pts.append(p); rows.append(len(p))
start = np.concatenate([[0], np.cumsum(rows)[:-1]])
z = {"start": start, "length": np.array(rows), "pts": np.concatenate(pts),
     "reg": np.array([f"R{k}" for k in range(60)]), "icao": np.array([f"{k:06x}" for k in range(60)]),
     "type": np.array(["C172"] * 60), "cat": np.array(["A1"] * 60)}
cls = np.array((["prop"] * 40) + (["rotor"] * 10) + (["unknown"] * 5) + (["jet"] * 5))

class FakeTerrain:
    def prefetch(self, lat, lon): pass
    def sample(self, lat, lon): return 10.0 + 0.0 * np.asarray(lat, float)

n = 400
P = {"lat": lat0 + rng.uniform(-0.05, 0.05, n), "lon": lon0 + rng.uniform(-0.06, 0.06, n),
     "t_a": T0 + 600 + rng.uniform(-30, 30, n), "d_a": rng.uniform(300, 3000, n),
     "row_a": rng.integers(0, 60, n), "row_b": rng.integers(0, 60, n), "score": rng.normal(size=n)}
np.savez(common.WORK / "pairs.npz", **P)

def run(mod, fn):
    mod.load_cache = lambda: (z, cls); mod.Terrain = FakeTerrain
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        getattr(mod, fn)()
    res = {f: dict(np.load(common.WORK / f)) for f in ("pairs_checked.npz", "pairs_quiet.npz")}
    log = "\n".join(l for l in out.getvalue().splitlines() if "(" not in l or "quiet stretches" in l)  # drop timings
    return res, out.getvalue()

import step3_old, step3_quiet
a, la = run(step3_old, "main")
b, lb = run(step3_quiet, "main")                     # default QUIET_MODE=v2 -> main_v2
strip = lambda s: [__import__("re").sub(r"\(\d+ s\)", "", l) for l in s.splitlines()]
assert strip(la) == strip(lb), (la, lb)
for f in a:
    assert list(a[f]) == list(b[f]), f
    for k in a[f]:
        x, y = a[f][k], b[f][k]
        assert x.dtype == y.dtype and x.shape == y.shape and x.tobytes() == y.tobytes(), (f, k)
print("identical:", {f: len(a[f]["lat"]) for f in a}, "violations>0:", int((a["pairs_checked.npz"]["quiet_violations"] > 0).sum()))
print(lb)
