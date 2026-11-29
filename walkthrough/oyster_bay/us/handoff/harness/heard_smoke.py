import os, sys
from pathlib import Path
US = Path("/home/oaydas/Aircraft-Geolocation/Aircraft-Doppler-Geolocation/walkthrough/oyster_bay/us")
sys.path[:0] = [str(US / "tests"), str(US), str(Path(__file__).parent)]
import conftest  # noqa
os.environ["QUIET_WORKERS"] = "2"; os.environ["HEARD_Z"] = "5.0"
import numpy as np
import common
exec(open("v2_same.py").read().split("n = 400")[0].split("import common\n", 1)[1])   # same synthetic flights
z["pts"][z["start"][50]: z["start"][50] + z["length"][50], 5] = 420.0     # an unknown at 216 m/s: left out
n = 60
P = {"lat": lat0 + rng.uniform(-0.05, 0.05, n), "lon": lon0 + rng.uniform(-0.06, 0.06, n),
     "t_a": T0 + 600 + rng.uniform(-30, 30, n), "d_a": rng.uniform(300, 3000, n),
     "row_a": rng.integers(0, 60, n), "row_b": rng.integers(0, 60, n)}
np.savez(common.WORK / "pairs.npz", **P)
f = 18.0 + 0.244140625 * np.arange(1200); t = 0.5 + 0.2 * np.arange(int(2400 / 0.2) - 4)
W = (10 * np.log10(rng.standard_exponential((len(f), len(t)), dtype=np.float32) / np.log(2.0) + 1e-9)).astype(np.float32)
spec = common.WORK / "spec.npz"; np.savez(spec, W=W, f=f, t=t)
import step3_quiet as s3
s3.SPEC = spec; s3.load_cache = lambda: (z, cls); s3.Terrain = FakeTerrain; s3.adsb.type_table = lambda: {}
import importlib; s3.QUIET_WORKERS = 2
s3.main_heard()
R = dict(np.load(common.WORK / "pairs_checked.npz"))
print(sorted(R)); print(R["quiet_overrides"][0]); print(R["n_passes"].sum(), R["n_unheard"].sum(), R["n_masked"].sum())
print([d for d in R["quiet_detail"] if "passes" in d][:2])
