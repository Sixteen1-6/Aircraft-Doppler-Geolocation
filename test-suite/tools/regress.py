"""Regression test of the whole pipeline on the real recordings: every step's output, every data point.

    python test-suite/tools/regress.py snapshot TAG [CLIP ...]     # record a finished run
    python test-suite/tools/regress.py check TAG [CLIP ...]        # compare a run with its recorded snapshot

Without clip names it takes the six development clips TS01-TS06; any other clip must be named.

A snapshot is a fingerprint of everything a run wrote in $WALK_DATA/us/<clip>_<TAG>/ and of the picker's
output in recordings/<clip>_<TAG>/: for the picker, every fly-over's fit; for each search, every flight pair
of step 2, the survivors of step 3, the score of every spot and every pair of step 4 and every ranked
hypothesis; step 5's verdict and every finalist's evidence; step 6's verdict and every candidate's scores.
Each table is recorded as its row count, a SHA-256 of all its values, the sums of its score columns and their
row-order sums (each value times its row number, so rows that swap places show up). One changed number anywhere
changes the hash. A snapshot holds row counts, hashes, sums, verdict texts and step 6's p, Z and self-check
numbers; it holds no coordinates, aircraft or times and can be committed (test-suite/regression/<clip>_<TAG>.json).

To test a code change: run the clip again under a new tag (test-suite/tools/run_suite.sh NEWTAG TS01), then
    python test-suite/tools/regress.py check NEWTAG TS01 --against v4
`check` walks the steps in the pipeline's order (picker, then per search steps 2, 3, 4, then step 5, then step 6)
and names the first thing that differs. When a table's hash differs but its row count, its sums and its
row-order sums agree to 1e-6, it says "rounding" (another machine or library version), not a change of result.

Limits of that rounding test. Columns that say where, when or which aircraft, and text columns (a fly-over's
name and grade, aircraft addresses), have no sums. A table made only of such columns (the picker's detection
boxes) is reported as changed whenever its hash differs. In a table that also has score columns, a change in
those columns alone, with every score sum unchanged, would be called rounding; `check` lists every such table
and says how many of its columns it could not compare.
A snapshot taken before the row-order sums existed cannot show a change of row order; `check` says so on that
table.

The steps are written to give the same output for the same input (step 5's random shifts have a fixed seed).
The tree holds no record yet of a clip run twice from scratch on one commit that confirms equal hashes.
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
CLIPS = [f"TS{i:02d}" for i in range(1, 7)]      # the development clips; any other clip must be named
# columns that say where or when: they are hashed like every other, but their sums are not written down (a table
# with one row would otherwise give a candidate's position away)
PRIVATE = {"lat", "lon", "elev", "rec_start_utc", "t_a", "t_b", "rec0", "heard_s", "strip_e", "strip_n", "box"}


def load(path):
    with open(path) as f:
        return json.load(f)


def by_row(a):
    """Sum of every value times its row number (from 1): unlike a plain sum, it changes when rows swap places."""
    if a.ndim == 0 or a.size == 0:
        return 0.0
    w = np.arange(1, a.shape[0] + 1, dtype=np.float64).reshape((-1,) + (1,) * (a.ndim - 1))
    return float((np.where(np.isfinite(a), a, 0.0) * w).sum())


def table(arrays):
    """Fingerprint of a table given as {column: array}: rows, a hash of every value, each column's sum and its
    row-order sum. Columns in PRIVATE and text columns get neither sum; their number is written down."""
    h = hashlib.sha256()
    sums, order = {}, {}
    n = 0
    for k in sorted(arrays):
        a = np.asarray(arrays[k])
        n = max(n, a.shape[0] if a.ndim else 1)
        if a.dtype.kind in "fc":
            a = np.ascontiguousarray(a, np.float64)
            fin = a[np.isfinite(a)]
            if k not in PRIVATE:
                sums[k] = float(fin.sum()) if fin.size else 0.0
                order[k] = by_row(a)
        elif a.dtype.kind in "iub":
            a = np.ascontiguousarray(a, np.int64)
            if k not in PRIVATE and not k.startswith("row_"):
                sums[k] = float(a.sum())
                order[k] = by_row(a.astype(np.float64))
        else:
            a = np.array([str(x) for x in a.ravel()])
        h.update(k.encode())
        h.update(a.tobytes())
    return {"rows": int(n), "sha256": h.hexdigest(), "sums": sums, "order_sums": order,
            "columns_without_sums": len(arrays) - len(sums)}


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
        # fields that step 6 gained after the first v4 snapshots; none says where, when or which aircraft. They are
        # written only when the run has them, so a run without them still matches a snapshot without them, and a
        # run with them shows up against an older snapshot as "missing in the snapshot" under step 6 only.
        sc = T.get("self_check") or {}
        keep = {k: sc[k] for k in ("answers_away_from_best", "with_own_shift_p_le_0.05", "allowed", "leak", "rate",
                                   "expected", "informative", "per_search", "leak_pooled", "per_search_level",
                                   "level", "floor")
                if k in sc}
        if set(keep) - {"answers_away_from_best", "with_own_shift_p_le_0.05", "allowed", "leak"}:
            st["6 traffic"]["self_check"] = keep
        # the count of passes overlapping an own stretch: n_overlap_skipped (left out, older step 6) or n_overlap
        # (tested on their clear part, with the own-stretch mask); and the own planes' passes not tested
        for key in ("n_overlap_skipped", "n_overlap", "n_own_plane_skipped"):
            if any(key in c for c in T.get("candidates", [])):
                st["6 traffic"][key] = int(sum(c.get(key, 0) for c in T["candidates"]))
        if T.get("step3_selection"):
            st["6 traffic"]["step3_selection"] = {f"search {q['search']}": {"quiet_share": float(q["quiet_share"]),
                                                                            "bound": float(q["bound"]),
                                                                            **({"veto_share": q["veto_share"]}
                                                                               if "veto_share" in q else {})}
                                                  for q in T["step3_selection"]}
        if T.get("step3_veto"):                              # how step 6 matched candidates to step 3's pairs
            st["6 traffic"]["step3_veto"] = dict(T["step3_veto"])
        if "tiles" in T.get("null", {}):                     # the tiled null's layout
            st["6 traffic"]["null_tiles"] = {k: T["null"][k] for k in ("tiles", "tile_shifts", "suppress_tiles",
                                                                       "kept")}
    return fp


def near(x, y):
    return abs(x - y) <= 1e-6 * max(1.0, abs(x))


def compare_tables(a, b, path):
    """Two fingerprints of one table (a: the new run, b: the snapshot) whose hashes differ."""
    if a["rows"] != b.get("rows"):
        return [(path, "changed", f"rows {b.get('rows')} -> {a['rows']}")]
    sa, sb = a["sums"], b.get("sums", {})
    off = [f"{k}: sum {sb[k]:.6g} -> {sa[k]:.6g}" for k in sa if k in sb and not near(sa[k], sb[k])]
    off += [f"{k}: column only in the {'new run' if k in sa else 'snapshot'}" for k in sorted(set(sa) ^ set(sb))]
    if off:
        return [(path, "changed", "; ".join(off))]
    if not sa:
        return [(path, "changed", "values differ; this table has no sums, so rounding cannot be told from a change")]
    blind = a.get("columns_without_sums", 0)
    rest = (f"; {blind} column(s) without sums (positions, times, aircraft or names) are not compared"
            if blind else "")
    oa, ob = a.get("order_sums"), b.get("order_sums")
    if oa is None or ob is None:
        return [(path, "rounding", "same counts and sums; row order not checked (the snapshot has no row-order "
                                   "sums)" + rest)]
    moved = [k for k in oa if k not in ob or not near(oa[k], ob[k])]
    if moved:
        return [(path, "changed", "same counts and sums, but rows are in another order or values moved between "
                                  "rows: " + ", ".join(moved))]
    return [(path, "rounding", "same counts, sums and row-order sums" + rest)]


def keys_in_order(a, b):
    """The keys of a in their order, with each key that only b has put after the key it follows in b."""
    ks, kb = list(a), list(b)
    for i, k in enumerate(kb):
        if k not in a:
            prev = next((q for q in reversed(kb[:i]) if q in ks), None)
            ks.insert(ks.index(prev) + 1 if prev is not None else 0, k)
    return ks


def compare(a, b, path=""):
    """Differences between two fingerprints (a: the new run, b: the snapshot), as (where, kind, detail), in the
    order the fingerprint was built: the pipeline's order. kind is 'changed' or 'rounding'."""
    out = []
    if isinstance(a, dict) and set(a) >= {"rows", "sha256", "sums"} and isinstance(b, dict):
        return out if a["sha256"] == b.get("sha256") else compare_tables(a, b, path)
    if isinstance(a, dict) and isinstance(b, dict):
        for k in keys_in_order(a, b):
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
            print(f"{clip}: PASS  identical up to rounding in {len(diffs)} place(s)")
            for where, _kind, detail in diffs:
                print(f"         {where}: {detail}")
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
