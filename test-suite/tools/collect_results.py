"""Collect a suite run's answers in the grader's format.

    python test-suite/tools/collect_results.py TAG [--stage step5|step6] [--out results.json] [CLIP ...]

Reads $WALK_DATA/us/TSxx_TAG/traffic.json (step 6: the traffic check, v4's verdict) or holdout.json (step 5:
the hold-out check, v3.1's verdict) for every clip and writes one list for grade.py. The answer of a clip is
the verdict's first answer; when the pipeline abstained ("not located") its best candidate is still written,
with that verdict, so the grader can show it in brackets. A clip whose run did not finish is written as
"failed", with the last line of its log, so it cannot be mistaken for an abstention. Coordinates of a correct
answer are a volunteer's site: the output belongs in $WALK_DATA (the default), not in the repository.
"""
import argparse
import datetime as dt
import json
import os
import re
from pathlib import Path

CLIPS = [f"TS{i:02d}" for i in range(1, 11)]


def load(path):
    with open(path) as f:
        return json.load(f)


def iso(t):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def short(verdict):
    """'located', 'located (region)', 'ambiguous', 'not located': the verdict without its explanation."""
    head = verdict.split(":")[0]
    return "located (region)" if head.startswith("located (region") else head.split(" (")[0]


def failed(data, name):
    """Why a clip has no verdict file: the picker's stop message, or the last line of the run's log."""
    log = data / f"{name}.run.log"
    pick = data / f"{name}.pick.log"
    if pick.exists():
        m = re.search(r"only \d+ usable fly-over\(s\)[^\n]*", pick.read_text())
        if m:
            return {"verdict": "not located", "detail": f"not located: the picker found {m.group(0)}"}
    last = log.read_text().strip().splitlines()[-1][:200] if log.exists() else "no log"
    return {"verdict": "failed", "detail": f"failed: {last}"}


def answer(data, name, stage):
    work = data / "us" / name
    if stage == "step6":
        p = work / "traffic.json"
        if not p.exists():
            return failed(data, name)
        T = load(p)
        extra = {"code": T.get("code"), "clock_given": T.get("clock_given", False)}
        cands = T["candidates"]
        if not cands:
            return {"verdict": short(T["verdict"]), "detail": T["verdict"], **extra}
        c = cands[T["answers"][0] if T["answers"] else T["best"]]
        a = c.get("answer") or {"lat": c["lat"], "lon": c["lon"], "rec_start_utc": c["rec_start_refined_utc"]}
        return {"lat": a["lat"], "lon": a["lon"], "start_utc": iso(a["rec_start_utc"]),
                "verdict": short(T["verdict"]), "detail": T["verdict"], "p_family": T.get("p_family"), **extra}
    p = work / "holdout.json"
    if not p.exists():
        return failed(data, name)
    H = load(p)
    cands = H["candidates"]
    if not cands:
        return {"verdict": short(H["verdict"]), "detail": H["verdict"]}
    c = cands[H["finalists"][0]] if H["finalists"] else cands[0]
    return {"lat": c["lat"], "lon": c["lon"], "start_utc": iso(c["rec_start_utc"]),
            "verdict": short(H["verdict"]), "detail": H["verdict"],
            "expected_by_luck": H.get("expected_chance_others")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tag")
    ap.add_argument("clips", nargs="*", default=CLIPS)
    ap.add_argument("--stage", choices=("step5", "step6"), default="step6")
    ap.add_argument("--out")
    a = ap.parse_args()
    data = Path(os.environ["WALK_DATA"])
    out = []
    for c in a.clips:
        r = answer(data, f"{c}_{a.tag}", a.stage)
        out.append({"clip": c, **r})
        print(f"{c}: {r['detail']}")
    path = Path(a.out) if a.out else data / f"results_{a.tag}_{a.stage}.json"
    with open(path, "w") as f:
        json.dump(out, f, indent=1)
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
