"""One table row per clip of a suite run, safe to commit: no coordinates, aircraft or absolute times.

    python test-suite/tools/run_table.py TAG [--graded GRADED.json ...] [--out TABLE.md] [CLIP ...]

Reads each clip's own outputs in $WALK_DATA (the picker's config, the logs, holdout.json, traffic.json) and,
when given, the graded tables that grade.py --json wrote (errors only). Prints a Markdown table: what the picker
kept, what was searched, the two verdicts (step 5's hold-out rule and step 6's traffic check) and how long the
run took. Aircraft are counted, never named.
"""
import argparse
import json
import os
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
REC = HERE.parents[1] / "walkthrough/oyster_bay/us/recordings"
CLIPS = [f"TS{i:02d}" for i in range(1, 11)]


def load(path):
    with open(path) as f:
        return json.load(f)


def err(g):
    """A graded entry as text: the distance (in brackets when the pipeline abstained) and the clock error."""
    if not g or g.get("error_km") is None:
        return "–", "–"
    d = g["error_km"]
    txt = f"{d * 1000:.0f} m" if d < 10 else f"{d:,.0f} km"
    clock = f"{g['clock_error_s']:+.1f} s" if g.get("clock_error_s") is not None else "–"
    return (f"[{txt}]", f"[{clock}]") if g.get("abstained") else (txt, clock)


def minutes(log):
    """Wall time of the run from run.sh's own step stamps (first to last), in minutes."""
    t = [int(h) * 3600 + int(m) * 60 + int(s) for h, m, s in re.findall(r"===== .*?(\d\d):(\d\d):(\d\d)", log)]
    if len(t) < 2:
        return None
    return ((t[-1] - t[0]) % 86400) / 60


def row(data, clip, tag, graded):
    name = f"{clip}_{tag}"
    work = data / "us" / name
    out = {"clip": clip}
    cfg_p = REC / name / "config.json"
    if not cfg_p.exists():
        log = (data / f"{name}.pick.log").read_text() if (data / f"{name}.pick.log").exists() else ""
        m = re.search(r"only (\d+) usable fly-over", log)
        out["flyovers"] = f"{m.group(1)} (picker stops)" if m else "–"
        return out
    cfg = load(cfg_p)
    fly = cfg.get("flyovers", [])
    grades = "".join(sorted(f.get("grade", "A") for f in fly))
    out["flyovers"] = f"{len(fly)} ({grades})" if fly else "2"
    out["searches"] = len(cfg.get("searches") or [1])
    plog = data / f"{name}.pairs.log"
    if plog.exists():
        m = re.search(r"(\d+) flight pairs survive", plog.read_text())
        out["pairs"] = f"{int(m.group(1)):,}" if m else "–"
    if (work / "holdout.json").exists():
        H = load(work / "holdout.json")
        out["v5"] = H["verdict"].split(":")[0]
    if (work / "traffic.json").exists():
        T = load(work / "traffic.json")
        out["v6"] = T["verdict"].split(":")[0]
        out["cands"] = len(T.get("candidates", []))
        if T.get("candidates"):
            c = T["candidates"][T["answers"][0] if T["answers"] else T["best"]]
            out["found"] = f"{sum(q['confirmed'] for q in c['passes'])} of {c['n_tests']}"
            out["p_fw"] = f"{T['p_family']:.4f}"
            out["search"] = "+".join(c["search_events"])
            out["rank"] = c["audio_rank"]
        out["code"] = T.get("code", "")
    rlog = data / f"{name}.run.log"
    if rlog.exists():
        m = minutes(rlog.read_text())
        out["min"] = f"{m:.0f}" if m is not None else "–"
    for k, g in graded.items():
        out[f"err_{k}"], out[f"clock_{k}"] = err(g.get(clip))
        if g.get(clip):
            out["difficulty"] = g[clip].get("difficulty", "")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tag")
    ap.add_argument("clips", nargs="*", default=CLIPS)
    ap.add_argument("--graded", action="append", default=[],
                    help="NAME=FILE, a table written by grade.py --json (e.g. step6=graded6.json); may repeat")
    ap.add_argument("--out")
    a = ap.parse_args()
    data = Path(os.environ["WALK_DATA"])
    graded = {}
    for g in a.graded:
        k, p = g.split("=", 1)
        graded[k] = {x["clip"]: x for x in load(p)}
    cols = [("clip", "Clip"), ("difficulty", "Key's label"), ("flyovers", "Fly-overs kept (grades)"),
            ("searches", "Searches"), ("pairs", "Flight pairs, primary search"), ("cands", "Candidates in step 6"),
            ("v5", "Step 5 verdict (v3.1 rule)")]
    cols += [(f"err_{k}", f"error ({k})") for k in graded if k != "step6"]
    cols += [("v6", "Step 6 verdict (v4)"), ("found", "Other aircraft found"), ("p_fw", "Family-wise p")]
    if "step6" in graded:
        cols += [("err_step6", "Error"), ("clock_step6", "Start-time error")]
    cols += [("search", "Answer's search"), ("rank", "its audio rank"), ("min", "Run, min")]
    rows = [row(data, c, a.tag, graded) for c in a.clips]
    cols = [(k, h) for k, h in cols if any(r.get(k) not in (None, "") for r in rows)]
    lines = ["| " + " | ".join(h for _, h in cols) + " |", "|" + " --- |" * len(cols)]
    lines += ["| " + " | ".join(str(r.get(k, "–")) for k, _ in cols) + " |" for r in rows]
    text = "\n".join(lines)
    print(text)
    if a.out:
        Path(a.out).write_text(text + "\n")


if __name__ == "__main__":
    main()
