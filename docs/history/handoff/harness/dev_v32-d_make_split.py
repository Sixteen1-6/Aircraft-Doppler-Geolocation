"""PR-5d check: a copy of the simulate seed 7 pick (REPO/work/SRC.*, REC_SRC) named DST, whose boxes.json has the first
pass's box cut in two across closest approach (12 s hole; each part's frequency range from the picker's trace), so
kt_measure sees a pass split in two boxes. The picker's config and candidates.json are copied (names changed).
    python dev_v32-d_make_split.py REPO SRC REC_SRC DST REC_DST TRUTH"""
import json, shutil, sys
from pathlib import Path
import numpy as np
repo, src, rsrc, dst, rdst, truth = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]), sys.argv[4], Path(sys.argv[5]), json.loads(Path(sys.argv[6]).read_text())
w = repo / "work"
for p in w.glob(f"{src}.*"):
    if not p.name.endswith((".boxes.json", ".candidates.json")):
        shutil.copy(p, w / p.name.replace(src, dst, 1))
shutil.rmtree(rdst, ignore_errors=True)
shutil.copytree(rsrc, rdst)
cfg = json.loads((rdst / "config.json").read_text())
cfg.update(name=dst, spec=f"work/{dst}.spec.npz")
(rdst / "config.json").write_text(json.dumps(cfg, indent=1))
boxes = json.loads((w / f"{src}.boxes.json").read_text())
tc, gap = truth["events"][0]["t_cpa_rec_s"], 12.0
desc = sorted([b for b in boxes if b["trend"] == "descending"], key=lambda e: -e["score_z"])
tag = f"c{desc.index(next(b for b in desc if b['t0'] < tc < b['t1'])) + 1}"
b = next(b for b in boxes if b["t0"] < tc < b["t1"])
t, f = np.loadtxt(w / f"{src}.{tag}.csv", delimiter=",", skiprows=2, usecols=(0, 1)).T
def rng(sel):
    lo, hi = np.percentile(f[sel], 2), np.percentile(f[sel], 98)
    pad = max(4.0, 0.06 * hi)
    return float(lo - pad), float(hi + pad)
lo, hi = rng(t < tc - gap / 2)
A = dict(b, t1=tc - gap / 2 + 3, core_t1=tc - gap / 2, fmin=lo, fmax=hi)
lo, hi = rng(t > tc + gap / 2)
B = dict(b, t0=tc + gap / 2 - 3, core_t0=tc + gap / 2, fmin=lo, fmax=hi, score_z=b["score_z"] - 1)
new = [x for x in boxes if x is not b] + [A, B]
(w / f"{dst}.boxes.json").write_text(json.dumps(new, indent=1))
c = json.loads((w / f"{src}.candidates.json").read_text())
c["name"] = dst
(w / f"{dst}.candidates.json").write_text(json.dumps(c, indent=1))
print("split", tag, "into", [(round(x["t0"]), round(x["t1"]), round(x["fmin"]), round(x["fmax"])) for x in (A, B)])
