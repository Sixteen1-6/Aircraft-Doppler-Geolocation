"""PR-5d check (from PR-5b's): kt_measure, then mode K on afg simulate's scenario (real afg spectrogram, the picker's real traces and fits).
    python dev_v32-b_k_sim.py US_DIR SIM_DIR PICK_NAME REC_DIR OUT_DIR [TAU] [ERR]
SIM_DIR: afg simulate output (recording.wav, traces/, truth.json); PICK_NAME/REC_DIR: a pick_events.py run on it
(REC_DIR/config.json, REPO/work/PICK_NAME.*). The simulated readsb traces become a flyloc cache; terrain is flat at the
scenario's ground elevation. Runs modes.py kbase if REC_DIR has no config.json, then kt_seed.main and kt_score.main.
Prints, per seed, the true pass's plane and the nearest finalist of it to the true site."""
import gzip
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

US, SIM, NAME, RECD, OUT = (Path(a).resolve() if i != 2 else a for i, a in enumerate(sys.argv[1:6]))
TAU = float(sys.argv[6]) if len(sys.argv) > 6 else 3.0
ERR = float(sys.argv[7]) if len(sys.argv) > 7 else 2.0
REPO = US.parents[2]
truth = json.loads((SIM / "truth.json").read_text())
T0 = float(truth["rec_start_unix"])
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "inputs.json").write_text(json.dumps({"start_utc": T0 + ERR, "tol_s": TAU}))
date = truth["rec_start_utc"][:10]
os.environ.update(RECORDING=str(RECD), WALK_DATA=str(OUT / "walk"), FLYLOC_DATA=str(OUT / "flyloc"),
                  INPUTS=str(OUT / "inputs.json"), SPEC=str(REPO / "work" / f"{NAME}.spec.npz"))
for k in ("ANSWER_KEY", "INPUTS_MODE", "REC_ROOT"):
    os.environ.pop(k, None)
if not (RECD / "config.json").exists():
    r = subprocess.run([sys.executable, "modes.py", "kbase", str(OUT / "inputs.json"), "--name", NAME, "--date", date,
                        "--spec", str(REPO / "work" / f"{NAME}.spec.npz"), "--boxes",
                        str(REPO / "work" / f"{NAME}.boxes.json"), "--repo", str(REPO)], cwd=US, capture_output=True,
                       text=True)
    print(r.stdout + r.stderr)
sys.path[:0] = [str(US)]
import common  # noqa: E402

from flyloc import geo  # noqa: E402

# readsb trace_full -> flyloc cache rows (t, lat, lon, baro_ft, geom_ft, gs_kt, trk, vr, flags)
rows, meta = [], []
for p in sorted((SIM / "traces").glob("*/trace_full_*.json")):
    o = json.loads(gzip.decompress(p.read_bytes()))
    tr = o["trace"]
    a = np.array([[o["timestamp"] + e[0], e[1], e[2], e[3], e[10], e[4], e[5], e[7], e[6]] for e in tr], float)
    rows.append(a)
    meta.append((o["icao"], o["r"], o["t"]))
start = np.cumsum([0] + [len(a) for a in rows[:-1]])
Z = {"start": start, "length": np.array([len(a) for a in rows]), "pts": np.concatenate(rows),
     "icao": np.array([m[0] for m in meta]), "reg": np.array([m[1] for m in meta]),
     "type": np.array([m[2] for m in meta]), "cat": np.array(["A1"] * len(meta)), "desc": np.array([""] * len(meta))}
from afg.simulate import JETS  # noqa: E402

CLS = np.array(["jet" if m[2] in JETS else "prop" for m in meta])
ground = float(truth["observer"]["ground_elev_m"])


class Flat:
    def __init__(self, *a, **k):
        pass

    def prefetch(self, lat, lon, keep=True):
        return 1

    def sample(self, lat, lon, keep=True):
        return np.full(np.shape(lat), ground)


import kt_score  # noqa: E402
import kt_seed  # noqa: E402
import step2_pairs  # noqa: E402

kt_seed.load_cache = kt_score.load_cache = lambda: (Z, CLS)
step2_pairs.Terrain = kt_score.Terrain = Flat
print("classes:", dict(zip(*np.unique(CLS, return_counts=True))))
import kt_measure  # noqa: E402
if os.environ.get("NO_MEASURE") != "1":
    kt_measure.main()
kt_seed.main()
kt_score.main()
ranked = json.loads((common.WORK / "ranked_k.json").read_text())
seeds = json.loads((common.WORK / "seeds_k.json").read_text())
olat, olon = truth["observer"]["lat"], truth["observer"]["lon"]
for f in seeds["fits"]:
    t = f["fit"]["t_cpa_rx"]
    ev = min(truth["events"], key=lambda e: abs(e["t_cpa_rec_s"] - t))
    match = abs(ev["t_cpa_rec_s"] - t) < 15.0
    fin = [r for r in ranked["finalists"] if r["seed"] == f["name"]]
    tf = [r for r in fin if r["hex"] == ev["hex"]] if match else []
    d = sorted(float(geo.dist_m(r["lat"], r["lon"], olat, olon)) for r in tf)
    rank = sorted(fin, key=lambda r: -r["total"])
    pos = next((i + 1 for i, r in enumerate(rank) if match and r["hex"] == ev["hex"]), None)
    print(f"SEED {f['name']} ({f['source']}) t {t:.1f}: true pass {'yes' if match else 'no'}; {len(fin)} finalists; "
          f"true plane finalists {len(tf)}, best rank {pos}, nearest to the site {d[:3]} m")
mk = json.loads(next((common.DATA / "us" / NAME).glob("K-*/measure/measure_k.json")).read_text()) if os.environ.get("NO_MEASURE") != "1" else None
if mk:
    for r in mk["rows"]:
        f = r.get("fit") or {}
        print(f"MEASURE {r['tag']} {r['status']} picker_kept {r.get('picker_kept')} v {f.get('v', 0):.1f} d {f.get('d', 0):.0f} t {f.get('t_cpa_rx', 0):.1f} points {r.get('points')}")
    for j in mk["joins"]:
        print("JOIN", j["after"], j["piece"], j["joined"], j["why"])
for f in seeds["fits"]:
    print(f"FIT {f['name']} {f['source']} tag {f.get('tag')} measured {f.get('measured')} seed {f.get('seed')} v {f['fit']['v']:.1f} d {f['fit']['d']:.0f}")
