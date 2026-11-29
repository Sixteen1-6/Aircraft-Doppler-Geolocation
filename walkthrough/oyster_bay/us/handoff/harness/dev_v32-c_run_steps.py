"""PR-5c (dev/v32-c) variant: every fit also has n_eff 50 (K/C admit fits at n_eff >= 8; mode A never reads it). With
INPUTS (mode C) also kt_evidence.py after step 5 (the heard test stubbed out:
no spectrogram here), KC_DECOY runs a decoy (step 2, the step 4 stand-in, step 5, kt_evidence), and KC_VERDICT=1 runs
only kt_verdict.py. Otherwise as below.
Synthetic steps 2 and 5: a fake ADS-B day and a fake recording, then step2_pairs.main() and step5_holdout.main().
    python run_steps.py US_DIR OUT_DIR
Writes OUT_DIR/{step2.log, step5.log} and leaves WALK_DATA=OUT_DIR/walk (pairs.npz, holdout.json, diag files).
PR-4c variant (dev/v311-hagl): HAGL_ALT=<m> lifts the whole synthetic world (every plane, the microphone) by that
many metres of ellipsoidal height; HAGL_GROUND=<m> gives step 2 a flat terrain of that elevation above sea level
(default: the world's own ground, ALT + 10 m ellipsoidal = ALT + 40 m above sea level with GEOID_N = -30),
HAGL_GROUND=real uses the real tiles (network). A base without step2_pairs.Terrain ignores HAGL_GROUND.
PR-4d variant (dev/v311-heights): HEIGHTS_BARO picks which samples lose their geometric height (baro only):
'' none (v3.1's harness); 'all' every sample of every plane; 'mixed' the four fly-over planes from 60 s before
their first closest approach on, and a random half of the traffic's samples; 'sparse' the four fly-over planes
have geom up to 60 s before their first closest approach and baro after it, both on 2 samples only (no offset);
'sparse_mid' (PR-4d review fix) the same, but baro only within 60 s of it and geom again after. HEIGHTS_OFF_FT (default 100) is geom - baro in ft (choice; 100 is v3.1's harness)."""
import contextlib
import io
import json
import os
import sys
from pathlib import Path

import numpy as np

US, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
OUT.mkdir(parents=True, exist_ok=True)
REC = OUT / "rec" / "synth"
REC.mkdir(parents=True, exist_ok=True)
os.environ["RECORDING"] = str(REC)
os.environ["WALK_DATA"] = str(OUT / "walk")
os.environ["FLYLOC_DATA"] = str(OUT / "flyloc")
for k in ("ANSWER_KEY", "SPEC", "DEV_TRUTH"):
    os.environ.pop(k, None)
sys.path[:0] = [str(US)]
sys.path.insert(0, str(US.parents[2] / "flyover-locate"))
sys.path.insert(0, str(US.parents[2] / "audio-flyover-geolocation/skills/en/audio-flyover-geolocation/scripts"))

from afg.geo import geodetic_to_ecef  # noqa: E402
from afg.physics import doppler_from_track  # noqa: E402
from flyloc import geo  # noqa: E402

LAT, LON, C = 38.2, -97.4, 343.0
REC0 = float(np.datetime64("2024-04-06T15:00:00", "s").astype("int64"))
REC_LEN = 2400.0
DT = 2.0
rng = np.random.default_rng(3)
ALT = float(os.environ.get("HAGL_ALT", "0"))
GROUND = os.environ.get("HAGL_GROUND", str(ALT + 40.0))
BARO = os.environ.get("HEIGHTS_BARO", "")
OFF_FT = float(os.environ.get("HEIGHTS_OFF_FT", "100"))
rng_b = np.random.default_rng(11)                        # its own generator: the traffic's draws stay v3.1's


def straight(t_cpa_heard, v, trk_deg, r_side, h, t_span=900.0, vz_after=0.0):
    """A straight pass heard closest at t_cpa_heard (recording s): samples (t, lat, lon, h, gs, trk, vz)."""
    d = np.hypot(r_side, h)
    t_emit = REC0 + t_cpa_heard - d / C
    t = np.arange(t_emit - t_span, t_emit + t_span, DT)
    th = np.radians(trk_deg)
    u = np.array([np.sin(th), np.cos(th)])
    nrm = np.array([-u[1], u[0]])
    s = v * (t - t_emit)
    e = s * u[0] + r_side * nrm[0]
    n = s * u[1] + r_side * nrm[1]
    hh = h + np.where(t > t_emit, vz_after * (t - t_emit), 0.0)
    lat, lon = geo.offset(np.full(t.size, LAT), np.full(t.size, LON), e, n)
    vz = np.where(t > t_emit, vz_after, 0.0)
    return t, lat, lon, hh, np.full(t.size, v), np.full(t.size, trk_deg % 360), vz


def circuit(t_first, t_second, v, r_side, h):
    """Out and back on one line: heard closest twice (two range minima on one piece)."""
    a = straight(t_first, v, 90.0, r_side, h, t_span=0.5 * (t_second - t_first))
    t_mid = a[0][-1]
    b = straight(t_second, v, 270.0, -r_side, h, t_span=0.5 * (t_second - t_first))
    keep = b[0] > t_mid
    return tuple(np.concatenate([x, y[keep]]) for x, y in zip(a, b))


planes = [  # (icao, type, cat, samples)
    ("a1", "C172", "A1", straight(600.0, 60.0, 90.0, 1500.0, 300.0)),                  # E1
    ("b2", "PA28", "A1", straight(1500.0, 70.0, 0.0, -1800.0, 600.0)),                 # E2
    ("c3", "C182", "A1", straight(1000.0, 50.0, 45.0, 2000.0, 400.0, vz_after=-2.5)),  # H1, descends after CPA
    ("d4", "SR22", "A1", circuit(300.0, 2100.0, 55.0, 2500.0, 500.0)),                 # flies past twice
]
for k in range(25):                                     # traffic around, some of it fast enough for E1/E2
    de, dn = rng.uniform(-30000, 30000, 2)
    t0 = rng.uniform(-1800, 4000)
    t, la, lo, hh, gs, trk, vz = straight(t0, rng.uniform(40, 90), rng.uniform(0, 360), rng.uniform(-8000, 8000),
                                          rng.uniform(300, 1500), t_span=rng.uniform(300, 1500))
    la2, lo2 = geo.offset(la, lo, np.full(la.size, de), np.full(la.size, dn))
    planes.append((f"x{k:02d}", "C172", "A1", (t, la2, lo2, hh, gs, trk, vz)))

start, length, pts = [], [], []
for _, _, _, (t, la, lo, hh, gs, trk, vz) in planes:
    p = np.full((t.size, 9), np.nan)
    p[:, 0], p[:, 1], p[:, 2] = t, la, lo
    p[:, 4] = (hh + ALT) / geo.FT                                # geometric height, ft (ellipsoidal)
    p[:, 3] = p[:, 4] - OFF_FT                           # baro, ft
    k = len(start)
    if BARO == "all":
        p[:, 4] = np.nan
    elif BARO == "mixed":
        p[(t > t[0] + 900.0 - 60.0) if k < 4 else (rng_b.random(t.size) < 0.5), 4] = np.nan
    elif BARO == "sparse" and k < 4:
        late = t > t[0] + 900.0 - 60.0
        p[late, 4] = np.nan                              # geometric only up to 60 s before the closest approach,
        p[~late & (np.arange(t.size) >= 2), 3] = np.nan   # baro only after it: 2 samples with both, no offset
    elif BARO == "sparse_mid" and k < 4:
        mid = np.abs(t - (t[0] + 900.0)) < 60.0
        p[mid, 4] = np.nan                               # baro only within 60 s of the closest approach (120 s),
        p[~mid & (np.arange(t.size) >= 2), 3] = np.nan    # geometric only elsewhere: 2 samples with both
    p[:, 5] = gs / geo.KT
    p[:, 6] = trk
    p[:, 7] = vz / 0.00508                               # ft/min
    p[:, 8] = 0
    start.append(sum(length))
    length.append(t.size)
    pts.append(p)
Z = {"start": np.array(start), "length": np.array(length), "pts": np.concatenate(pts),
     "icao": np.array([p[0] for p in planes]), "reg": np.array([f"N{k}" for k in range(len(planes))]),
     "type": np.array([p[1] for p in planes]), "cat": np.array([p[2] for p in planes]),
     "desc": np.array(["" for _ in planes])}
CLS = np.array(["prop"] * len(planes))

# the recording: each fly-over's trace is its plane's real Doppler at the site
obs = geodetic_to_ecef(LAT, LON, ALT + 10.0 + 2.0)


def trace_of(i, f0, t_heard, half=70.0):
    t, la, lo, hh, gs, trk, vz = planes[i][3]
    X = geodetic_to_ecef(la, lo, hh + ALT)
    dX = np.gradient(X, t, axis=0)
    t_rx, ratio, r_ = doppler_from_track(t, X, dX, obs, 1.0, C)
    tt = np.arange(t_heard - half, t_heard + half, 0.2)
    ff = f0 * np.interp(tt + REC0, t_rx, ratio) + rng.normal(0, 0.15, tt.size)
    return tt, ff


def event(name, i, f0, t_heard, v, d, k_lo, k_hi, scale=1.0):
    tt, ff = trace_of(i, f0, t_heard)
    ff = ff * scale
    with open(REC / f"{name}.csv", "w") as fh:
        fh.write("# synth\nt,f\n" + "".join(f"{a:.3f},{b:.4f}\n" for a, b in zip(tt, ff)))
    e = {"name": name, "trace_csv": f"{name}.csv", "half_span_s": 60.0,
         "constraints": {"t_rec": t_heard, "t_tol": 5.0, "v_min": v * 0.8, "v_max": v * 1.2, "k_min": k_lo,
                         "k_max": k_hi, "d_min": d * 0.5, "d_max": d * 1.6, "f0": f0},
         "fit": {"t_cpa_rx": t_heard, "v": v, "d": d, "f0": f0, "rms_hz": 0.25, "n_eff": 50.0}}
    (REC / f"{name}.json").write_text(json.dumps(e, indent=1))


event("E1", 0, 120.0, 600.0, 60.0, 1530.0, 1.5, 3.5)
event("E2", 1, 140.0, 1500.0, 70.0, 1900.0, 1.6, 3.6)
event("H1", 2, 100.0, 1000.0, 66.0, 2040.0, 0.8, 2.0)          # fitted speed 66 >= 1.25 x 50: the speed gate opens
event("H2", 3, 90.0, 300.0, 55.0, 2550.0, 0.8, 2.0)
cfg = {"name": "synth", "date": "2024-04-06", "rec_len": REC_LEN, "spec": "work/synth.spec.npz",
       "events": ["E1.json", "E2.json"],
       "holdouts": [{"t": 300.0, "fit": "H2.json"}, {"t": 1000.0, "fit": "H1.json"}], "holdout_s": [300.0, 1000.0],
       "flyovers": [{"name": n, "fit": f"{n}.json", "t": t, "z": 10.0} for n, t in
                    (("H2", 300.0), ("E1", 600.0), ("H1", 1000.0), ("E2", 1500.0))],
       "searches": [{"dir": "", "events": ["E1", "E2"]}], "detections": []}
(REC / "config.json").write_text(json.dumps(cfg, indent=1))

import common  # noqa: E402

common.load_cache = lambda: (Z, CLS)
import step2_pairs  # noqa: E402
import step5_holdout  # noqa: E402

step2_pairs.load_cache = step5_holdout.load_cache = common.load_cache
if GROUND != "real" and hasattr(step2_pairs, "Terrain"):
    class Flat:
        def prefetch(self, lat, lon, keep=True):
            return 1

        def sample(self, lat, lon, keep=True):
            return np.full(np.shape(lat), float(GROUND))
    step2_pairs.Terrain = Flat
print("base" if not hasattr(step2_pairs, "Terrain") else f"ground {GROUND}", "alt", ALT, file=sys.stderr)
if os.environ.get("KC_VERDICT"):
    import kt_verdict  # noqa: E402
    with open(OUT / "verdict.log", "w") as fh, contextlib.redirect_stdout(fh):
        kt_verdict.main([])
    raise SystemExit(0)
with open(OUT / "step2.log", "w") as fh, contextlib.redirect_stdout(fh):
    step2_pairs.main()
pairs = np.load(common.WORK / "pairs.npz")
print("pairs:", len(pairs["lat"]), file=sys.stderr)
# ranked.json: the true spot first, then wrong spots (a step 4 stand-in)
ranked = []
for k, (dla, dlo, dt0) in enumerate([(0, 0, 0.0), (0.02, 0.0, 3.0), (0.0, 0.03, -6.0), (-0.03, 0.02, 40.0),
                                     (0.05, -0.05, 120.0), (0.001, 0.002, 1.0)]):
    ranked.append({"lat": LAT + dla, "lon": LON + dlo, "elev": 10.0 + ALT, "rec_start_utc": REC0 + dt0,
                   "hex1": "a1", "hex2": f"b{k}", "flight1": "N0 C172", "flight2": f"N{k} PA28",
                   "trace_check": {"consistent": True}, "total": 10.0 - k})
(common.WORK / "ranked.json").write_text(json.dumps(ranked))
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    step5_holdout.main()
(OUT / "step5.log").write_text(buf.getvalue())
if os.environ.get("INPUTS"):
    import kt_evidence  # noqa: E402
    kt_evidence.load_cache = common.load_cache
    kt_evidence.load_heard = lambda: None
    kt_evidence.heard_tests = lambda specs, heard=None, workers=None: [[] for _ in specs]
    with open(OUT / "evidence.log", "w") as fh, contextlib.redirect_stdout(fh):
        kt_evidence.main()
