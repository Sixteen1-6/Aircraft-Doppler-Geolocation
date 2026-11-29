"""Collect a suite run's answers in the grader's format.

    python test-suite/tools/collect_results.py TAG [--stage step5|step6] [--out results.json] [CLIP ...]

Reads $WALK_DATA/us/TSxx_TAG/traffic.json (step 6: the traffic check, v4's verdict) or holdout.json (step 5:
the hold-out check, v3.1's verdict) for every clip and writes one list for grade.py. Without clip names it
collects the six development clips TS01-TS06; any other clip must be named.

The answer of a clip is the verdict's first answer; when the pipeline abstained ("not located") its best
candidate is still written, with that verdict, so the grader can show it in brackets. An "ambiguous" verdict is
not one answer: "n_answers" says how many answers the verdict names, "answers" lists every one of them, and
"why" lists in fixed words what stands against a plain "located": several_answers, self_check_failed (the null
failed its self-check), p_above_alpha, one_aircraft, and few_null_blocks (only when traffic.json's settings
hold MIN_BLOCKS). A clip whose run did not finish is written as "failed", with the step its run log ends in,
so it cannot be mistaken for an abstention. No log text is copied: the logs hold coordinates, times and
aircraft, and grade.py --json passes "detail" on.

Coordinates of a correct answer are a volunteer's site: the output belongs in $WALK_DATA (the default). A path
inside the repository is refused unless git ignores it.
"""
import argparse
import datetime as dt
import json
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLIPS = [f"TS{i:02d}" for i in range(1, 7)]      # the development clips; any other clip must be named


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
    """Why a clip has no verdict file: the picker's stop message, or the step the run log ends in. No other log
    text is copied (run.sh tails a failing step's log into the run log, and that can hold coordinates)."""
    log = data / f"{name}.run.log"
    pick = data / f"{name}.pick.log"
    if pick.exists():
        m = re.search(r"only \d+ usable fly-over\(s\)[^\n]*", pick.read_text())
        if m:
            return {"verdict": "not located", "detail": f"not located: the picker found {m.group(0)}"}
    if not log.exists():
        return {"verdict": "failed", "detail": "failed: no run log"}
    steps = re.findall(r"===== (\S+) \d\d:\d\d:\d\d", log.read_text())
    last = f"the run log ends in step {steps[-1]}" if steps else "the run log names no step"
    return {"verdict": "failed", "detail": f"failed: {last} (see $WALK_DATA/{name}.*.log)"}


def why_not_located(T):
    """What stands against a plain "located", from the numbers step 6 stored (not from the verdict's text)."""
    sc, st = T.get("self_check") or {}, T.get("settings") or {}
    leak = sc.get("leak")
    if leak is None and sc.get("allowed") is not None:              # older files store the bound, not the flag
        leak = sc["with_own_shift_p_le_0.05"] > sc["allowed"]
    why = []
    if len(T.get("answers", [])) > 1:
        why.append("several_answers")
    if leak:
        why.append("self_check_failed")
    if T.get("p_family") is not None and T["p_family"] > st.get("ALPHA", 0.01):
        why.append("p_above_alpha")
    if "MIN_BLOCKS" in st and T.get("null", {}).get("blocks", st["MIN_BLOCKS"]) < st["MIN_BLOCKS"]:
        why.append("few_null_blocks")
    if T.get("rests_on_one_aircraft"):
        why.append("one_aircraft")
    return why


def place(c):
    """A step 6 candidate's answer: the final fit when there is one, else step 4's spot with the refined clock."""
    a = c.get("answer") or {"lat": c["lat"], "lon": c["lon"], "rec_start_utc": c["rec_start_refined_utc"]}
    return {"lat": a["lat"], "lon": a["lon"], "start_utc": iso(a["rec_start_utc"])}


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
        fin = T.get("answers") or []
        return {**place(cands[fin[0] if fin else T["best"]]),
                "verdict": short(T["verdict"]), "detail": T["verdict"], "p_family": T.get("p_family"),
                "n_answers": len(fin), "answers": [place(cands[i]) for i in fin], "why": why_not_located(T),
                **extra}
    p = work / "holdout.json"
    if not p.exists():
        return failed(data, name)
    H = load(p)
    cands = H["candidates"]
    if not cands:
        return {"verdict": short(H["verdict"]), "detail": H["verdict"]}
    c = cands[H["finalists"][0]] if H["finalists"] else cands[0]
    return {"lat": c["lat"], "lon": c["lon"], "start_utc": iso(c["rec_start_utc"]),
            "verdict": short(H["verdict"]), "detail": H["verdict"], "n_answers": len(H["finalists"]),
            "expected_by_luck": H.get("expected_chance_others")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tag")
    ap.add_argument("clips", nargs="*", default=CLIPS,
                    help="default: the development clips TS01-TS06; any other clip must be named")
    ap.add_argument("--stage", choices=("step5", "step6"), default="step6")
    ap.add_argument("--out",
                    help="default: $WALK_DATA/results_TAG_STAGE.json; refused inside the repository unless git-ignored")
    a = ap.parse_args()
    data = Path(os.environ["WALK_DATA"])
    path = Path(a.out) if a.out else data / f"results_{a.tag}_{a.stage}.json"
    if ROOT in path.resolve().parents and subprocess.run(
            ["git", "-C", str(ROOT), "check-ignore", "-q", str(path.resolve())], check=False).returncode != 0:
        ap.error(f"{path} is inside the repository and not git-ignored: this file holds answer coordinates and "
                 "start times. Write it under $WALK_DATA or another folder outside git.")
    out = []
    for c in a.clips:
        r = answer(data, f"{c}_{a.tag}", a.stage)
        out.append({"clip": c, **r})
        print(f"{c}: {r['detail']}")
    with open(path, "w") as f:
        json.dump(out, f, indent=1)
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
