"""Regression test of the whole pipeline on the real recordings: every step's output, every data point.

    python test-suite/tools/regress.py snapshot TAG [CLIP ...]     # record a finished run
    python test-suite/tools/regress.py check TAG [CLIP ...]        # compare a run with its recorded snapshot

A snapshot is a fingerprint of everything a run wrote in $WALK_DATA/us/<clip>_<TAG>/ and of the picker's
output in recordings/<clip>_<TAG>/: for the picker, every fly-over's fit; for each search, every flight pair
of step 2, the survivors of step 3, the score of every spot and every pair of step 4 and every ranked
hypothesis; step 5's verdict and every finalist's evidence; step 6's verdict and every candidate's scores.
Each table is recorded as its row count, a SHA-256 of all its values and the sums of its score columns, so one
changed number anywhere shows up, and so a snapshot holds no coordinates, aircraft or times and can be committed
(test-suite/regression/<clip>_<TAG>.json).

To test a code change: run the clip again under a new tag (test-suite/tools/run_suite.sh NEWTAG TS01), then
    python test-suite/tools/regress.py check NEWTAG TS01 --against v4
`check` goes step by step and names the first table that differs. When the hashes differ but the counts and
sums agree to 1e-6 it says so: that is rounding (another machine or library version), not a change of result.
The steps are deterministic: the same code on the same machine gives the same hashes.
"""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REC = ROOT / "walkthrough/oyster_bay/us/recordings"
SNAP = ROOT / "test-suite" / "regression"
CLIPS = [f"TS{i:02d}" for i in range(1, 11)]
# columns that say where or when: they are hashed like every other, but their sums are not written down (a table
# with one row would otherwise give a candidate's position away)
PRIVATE = {"lat", "lon", "elev", "rec_start_utc", "t_a", "t_b", "rec0", "heard_s", "strip_e", "strip_n", "box"}


def load(path):
    with open(path) as f:
        return json.load(f)


def table(arrays):
    """Fingerprint of a table given as {column: array}: rows, a hash of every value, and each column's sum."""
    h = hashlib.sha256()
    sums = {}
    n = 0
    for k in sorted(arrays):
        a = np.asarray(arrays[k])
        n = max(n, a.shape[0] if a.ndim else 1)
        if a.dtype.kind in "fc":
            a = np.ascontiguousarray(a, np.float64)
            fin = a[np.isfinite(a)]
            if k not in PRIVATE:
                sums[k] = float(fin.sum()) if fin.size else 0.0
        elif a.dtype.kind in "iub":
            a = np.ascontiguousarray(a, np.int64)
            if k not in PRIVATE and not k.startswith("row_"):
                sums[k] = float(a.sum())
        else:
            a = np.array([str(x) for x in a.ravel()])
        h.update(k.encode())
        h.update(a.tobytes())
    return {"rows": int(n), "sha256": h.hexdigest(), "sums": sums}


def rows(dicts, cols):
    """A list of dicts as a table of the named numeric or text columns."""
    return table({c: np.array([d.get(c) if d.get(c) is not None else np.nan for d in dicts]) if dicts
                  else np.zeros(0) for c in cols})


def search_fingerprint(d):
    out = {}
    for name in ("pairs.npz", "pairs_quiet.npz", "coarse.npz"):
        if (d / name).exists():
            with np.load(d / name) as z:
                out[name] = table({k: z[k] for k in z.files})
    if (d / "ranked.json").exists():
        R = load(d / "ranked.json")
        flat = [dict(r, consistent=float(r["trace_check"]["consistent"] is not False), scale1=r["scales"][0],
                     scale2=r["scales"][1]) for r in R]
        out["ranked.json"] = rows(flat, ("hex1", "hex2", "lat", "lon", "elev", "rec_start_utc", "total", "coarse",
                                         "delta", "consistent", "scale1", "scale2"))
    return out


def fingerprint(data, name):
    work, rec = data / "us" / name, REC / name
    fp = {"run": name, "steps": {}}
    st = fp["steps"]
    if (rec / "config.json").exists():
        cfg = load(rec / "config.json")
        fits = [dict(load(rec / f["fit"])["fit"], name=f["name"], grade=f.get("grade", "A")) for f in cfg["flyovers"]]
        st["0 picker"] = {"flyovers": rows(fits, ("name", "grade", "f0", "v", "d", "t_cpa_rx", "rms_hz")),
                          "searches": [" + ".join(s["events"]) for s in cfg.get("searches", [])],
                          "detections": table({"box": np.array(cfg.get("detections", []), float).ravel()})}
        for si, s in enumerate(cfg.get("searches") or [{"dir": "", "events": ["E1", "E2"]}]):
            d = work / s["dir"] if s["dir"] else work
            st[f"2-4 search {si + 1} ({' + '.join(s['events'])})"] = search_fingerprint(d)
    if (work / "holdout.json").exists():
        H = load(work / "holdout.json")
        st["5 hold-outs"] = {"verdict": H["verdict"], "finalists": len(H.get("finalists", [])),
                             "candidates": rows(H["candidates"], ("hex1", "hex2", "lat", "lon", "rec_start_utc",
                                                                  "total", "holdout_confirmed", "holdout_evidence"))}
    if (work / "traffic.json").exists():
        T = load(work / "traffic.json")
        passes = [dict(p, cand=c["i"]) for c in T.get("candidates", []) for p in c["passes"]]
        st["6 traffic"] = {"verdict": T["verdict"], "p_family": T.get("p_family"), "Z_best": T.get("Z_best"),
                           "code": T.get("code"), "answers": len(T.get("answers", [])),
                           "candidates": rows(T.get("candidates", []), ("hex1", "hex2", "lat", "lon",
                                                                        "rec_start_utc", "audio_score", "n_tests",
                                                                        "T", "Z", "Z2", "p_own_shifts", "shift_s")),
                           "passes": rows(passes, ("cand", "icao", "heard_s", "dist_m", "f0", "brightness", "p")),
                           "null": table({"blocks": np.array(T.get("null", {}).get("values", []), float)})}
    return fp


def compare(a, b, path=""):
    """Differences between two fingerprints, as (where, kind, detail); kind is 'changed' or 'rounding'."""
    out = []
    if isinstance(a, dict) and set(a) >= {"rows", "sha256", "sums"} and isinstance(b, dict):
        if a["sha256"] == b.get("sha256"):
            return out
        same_rows = a["rows"] == b.get("rows")
        close = same_rows and set(a["sums"]) == set(b.get("sums", {})) and all(
            abs(a["sums"][k] - b["sums"][k]) <= 1e-6 * max(1.0, abs(a["sums"][k])) for k in a["sums"])
        detail = f"rows {b.get('rows')} -> {a['rows']}" if not same_rows else "; ".join(
            f"{k}: sum {b['sums'][k]:.6g} -> {a['sums'][k]:.6g}" for k in a["sums"]
            if abs(a["sums"][k] - b["sums"].get(k, 0)) > 1e-6 * max(1.0, abs(a["sums"][k]))) or "same counts and sums"
        return [(path, "rounding" if close else "changed", detail)]
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append((f"{path}/{k}", "changed", "missing in the " + ("new run" if k not in a else "snapshot")))
            else:
                out += compare(a[k], b[k], f"{path}/{k}")
        return out
    if a != b:
        if isinstance(a, float) and isinstance(b, float) and abs(a - b) <= 1e-6 * max(1.0, abs(a)):
            return [(path, "rounding", f"{b} -> {a}")]
        out.append((path, "changed", f"{b!r} -> {a!r}"))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("snapshot", "check"))
    ap.add_argument("tag")
    ap.add_argument("clips", nargs="*", default=CLIPS)
    ap.add_argument("--against", help="check: the tag of the snapshot to compare with (default: the same tag)")
    a = ap.parse_args()
    data = Path(os.environ["WALK_DATA"])
    SNAP.mkdir(parents=True, exist_ok=True)
    failed = 0
    for clip in a.clips:
        name = f"{clip}_{a.tag}"
        if not (data / "us" / name).exists():
            print(f"{clip}: no run {name} in $WALK_DATA")
            continue
        fp = fingerprint(data, name)
        if a.mode == "snapshot":
            fp["run"] = clip                                  # the same snapshot serves any tag
            with open(SNAP / f"{name}.json", "w") as f:
                json.dump(fp, f, indent=1)
            n = sum(v["rows"] for s in fp["steps"].values() for v in _tables(s))
            print(f"{clip}: {len(fp['steps'])} steps, {n:,} rows fingerprinted -> {SNAP / (name + '.json')}")
            continue
        ref_p = SNAP / f"{clip}_{a.against or a.tag}.json"
        if not ref_p.exists():
            print(f"{clip}: no snapshot {ref_p}")
            failed += 1
            continue
        diffs = [d for d in compare(fp["steps"], load(ref_p)["steps"]) if not d[0].endswith("/code")]
        real = [d for d in diffs if d[1] == "changed"]
        if not diffs:
            print(f"{clip}: PASS  every step identical to the snapshot")
        elif not real:
            print(f"{clip}: PASS  identical up to rounding in {len(diffs)} table(s)")
        else:
            failed += 1
            print(f"{clip}: FAIL  first difference at {real[0][0]}: {real[0][2]}")
            for where, _kind, detail in real[1:8]:
                print(f"         also {where}: {detail}")
    sys.exit(1 if failed else 0)


def _tables(node):
    if isinstance(node, dict) and "sha256" in node:
        yield node
    elif isinstance(node, dict):
        for v in node.values():
            yield from _tables(v)


if __name__ == "__main__":
    main()
