"""Mode K end to end on kt_world's synthetic world, in this (fresh) interpreter: modes.py kbase (when the picker wrote
no config.json), then kt_seed.main() and kt_score.main() with the cache and a flat terrain stood in (no ADS-B day, no
network). Run by tests/test_kt.py:
    python tests/kt_e2e.py ROOT          (ROOT from kt_world.build)"""
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(sys.argv[1]).resolve()
US = Path(__file__).resolve().parents[1]
os.environ.update(RECORDING=str(ROOT / "recs" / "syn"), WALK_DATA=str(ROOT / "walk"), FLYLOC_DATA=str(ROOT / "flyloc"),
                  INPUTS=str(ROOT / "inputs.json"), SPEC=str(ROOT / "work" / "syn.spec.npz"))
for k in ("ANSWER_KEY", "INPUTS_MODE", "REC_ROOT", "SCORE_STEADY"):
    os.environ.pop(k, None)
if not (ROOT / "recs" / "syn" / "config.json").exists():     # the picker stopped: K's own base config
    r = subprocess.run([sys.executable, "modes.py", "kbase", str(ROOT / "inputs.json"), "--name", "syn", "--date",
                        "2024-01-01", "--spec", str(ROOT / "work" / "syn.spec.npz"), "--boxes",
                        str(ROOT / "work" / "syn.boxes.json"), "--repo", str(ROOT)], cwd=US, capture_output=True,
                       text=True)
    print(r.stdout + r.stderr, end="")
    if r.returncode:
        raise SystemExit(r.returncode)
sys.path[:0] = [str(US), str(US / "tests")]

import kt_world

import common

Z, CLS = kt_world.load_world(ROOT / "world.npz")


class Flat:
    """Flat ground at sea level (Terrain's interface)."""

    def __init__(self, *a, **k):
        pass

    def prefetch(self, lat, lon, keep=True):
        return 1

    def sample(self, lat, lon, keep=True):
        return np.zeros(np.shape(lat))


import kt_score
import kt_seed
import step2_pairs

kt_seed.load_cache = kt_score.load_cache = lambda: (Z, CLS)
step2_pairs.Terrain = kt_score.Terrain = Flat
kt_seed.PICK_WORK = ROOT / "work"
print(f"WORK {common.WORK}")
kt_seed.main()
kt_score.main()
