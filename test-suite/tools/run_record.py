"""Write a clip's run record (RUN.md) from the run's own logs and outputs, safe to commit.

    python test-suite/tools/run_record.py TAG VERSION [CLIP ...]      # e.g.  run_record.py v4 v4

Writes test-suite/runs/<clip>_pipeline-<VERSION>/RUN.md for every clip: the code version, the command, step
timings, what the picker kept, each search's counts, step 5's verdict (v3.1's rule) and step 6's verdict with the
passes it tested. Redacted as REPO_MAP.md asks: no coordinates, no aircraft registrations or addresses (types
only), no absolute times (seconds into the clip only). It reads no answer key, so it can be written, and
committed, before grading.
"""
import argparse
import json
import os
import re
import subprocess
from itertools import pairwise
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REC = ROOT / "walkthrough/oyster_bay/us/recordings"
CLIPS = [f"TS{i:02d}" for i in range(1, 11)]


def load(path):
    with open(path) as f:
        return json.load(f)


def text(path):
    return path.read_text() if path.exists() else ""


def num(pattern, s, default="–"):
    m = re.search(pattern, s)
    return m.group(1) if m else default


def timings(log):
    """[(step, seconds)] from run.sh's '===== step HH:MM:SS' stamps."""
    st = [(n, int(h) * 3600 + int(m) * 60 + int(s)) for n, h, m, s in
          re.findall(r"===== (\S+) (\d\d):(\d\d):(\d\d)", log)]
    return [(a[0], (b[1] - a[1]) % 86400) for a, b in pairwise(st)], \
        ((st[-1][1] - st[0][1]) % 86400 if len(st) > 1 else 0)


def ac_type(label):
    """'N123AB C172' -> 'C172'; an address alone -> 'unknown type'."""
    parts = label.split()
    return parts[-1] if len(parts) > 1 else "unknown type"


def record(data, clip, tag, version, renamed=None):
    name = f"{clip}_{tag}"
    work, rec = data / "us" / name, REC / name
    L = {k: text(data / f"{name}.{k}.log") for k in ("run", "pick", "pairs", "quiet", "score", "holdout", "traffic")}
    tj = work / "traffic.json"
    code = load(tj).get("code", "unknown") if tj.exists() else "unknown"
    out = [f"# {clip} on pipeline {version}: audio and UTC date only", ""]
    out += ["The pipeline was given the audio file and its UTC date (from `test-suite/clips.json`). No start time, no "
            "region, no answer key. This record is written from the run's own logs and outputs and reads no answer.",
            "", f"- Code: commit `{(renamed or {}).get(code, code)}` (branch `timestampaudioclipeval`), run from a "
            "clean checkout of that commit"
            + (f" (the run recorded it as `{code}`: the same files, before the branch's commit messages were edited)."
               if code in (renamed or {}) else "."),
            "- Command (through `test-suite/tools/run_suite.sh`, which strips start-time and key variables from the "
            "environment):",
            "  ```bash",
            f"  REPORTS=0 walkthrough/oyster_bay/us/run.sh {name} test-suite/clips/{clip}.flac 2024-04-06",
            "  ```", ""]
    steps, total = timings(L["run"])
    if steps:
        out += ["## Step timings", "", "| Step | Time |", "| --- | --- |"]
        out += [f"| {n} | {s // 60} min {s % 60:02d} s |" for n, s in steps]
        out += [f"| **total** | **{total // 60} min {total % 60:02d} s** |", ""]
        if len(steps) < 6:
            out += ["(Only the steps of the last invocation are timed; steps finished earlier were skipped.)", ""]
    if not (rec / "config.json").exists():
        out += ["## Picker", "", "The picker stopped: " + num(r"(only \d+ usable fly-over\(s\)[^\n]*)", L["pick"],
                                                             "no config was written") + ".", "",
                "## VERDICT", "", "not located (nothing was searched)", ""]
        return "\n".join(out)
    cfg = load(rec / "config.json")
    fly = cfg.get("flyovers", [])
    n_box = num(r"(\d+) detected boxes", L["pick"])
    out += ["## Picker", "", f"{n_box} detection boxes; **{len(fly)} fly-overs kept**.", "",
            "| Fly-over | Heard closest (s into the clip) | Grade | Fitted speed | Fitted distance |",
            "| --- | --- | --- | --- | --- |"]
    for f in fly:
        ft = load(rec / f["fit"])["fit"]
        out.append(f"| {f['name']} | {f['t']:.0f} | {f.get('grade', 'A')} | {ft['v']:.0f} m/s | {ft['d']:.0f} m |")
    out += ["", "## Searches", "",
            "| Search | Flight pairs (step 2) | of which strips | Quiet check survivors | Spots scored | "
            "Hypotheses | Reproduce the traced curves |", "| --- | --- | --- | --- | --- | --- | --- |"]
    for si, s in enumerate(cfg.get("searches") or [{"dir": "", "events": ["E1", "E2"]}]):
        pre = f"{name}.{s['dir']}." if s["dir"] else f"{name}."
        lp, lq, ls = (text(data / f"{pre}{k}.log") for k in ("pairs", "quiet", "score"))
        label = f"{si + 1}: {' + '.join(s['events'])}"
        n_pairs, n_quiet = num(r"(\d+) flight pairs survive", lp), num(r"quiet check: (\d+) of", lq)
        if not ls:
            out.append(f"| {label} | {n_pairs} | | {n_quiet} | search failed or was skipped | | |")
            continue
        n_strip, n_spots = num(r"of which (\d+) near-parallel", lp, "0"), num(r"(\d+) spots", ls)
        n_hyp, n_ok = num(r"of (\d+) hypotheses reproduce", ls), num(r"(\d+) of \d+ hypotheses reproduce", ls)
        out.append(f"| {label} | {n_pairs} | {n_strip} | {n_quiet} | {n_spots} | {n_hyp} | {n_ok} |")
    out.append("")
    if (work / "holdout.json").exists():
        H = load(work / "holdout.json")
        out += ["## Step 5: hold-out check (v3.1's rule, kept as a cross-check)", "",
                f"{len(H['candidates'])} finalists, {len(H.get('finalists', []))} named by the rule. "
                f"**{H['verdict']}**", ""]
    else:
        out += ["## Step 5: hold-out check", "", "No candidate reproduced the traced curves; step 5 wrote nothing.", ""]
    out += ["## Step 6: traffic check (v4's verdict)", ""]
    if not (work / "traffic.json").exists():
        out += ["Step 6 did not finish: " + (L["traffic"].strip().splitlines() or ["no log"])[-1][:160], "",
                "## VERDICT", "", "failed", ""]
        return "\n".join(out)
    T = load(work / "traffic.json")
    cands = T.get("candidates", [])
    if cands:
        nl, sc = T["null"], T["self_check"]
        c = cands[T["answers"][0] if T["answers"] else T["best"]]
        out += [f"- {len(cands)} candidates from all searches, {T['n_answers']} distinct answers.",
                f"- Null of the best candidate's family (best Z of any of its candidates in {nl['blocks']} other "
                f"blocks of clock shifts): median "
                f"{nl['median']:.1f}, {100 - 1.0 / len(T.get('families', [1])):g} % {nl['q_alpha']:.1f}, max "
                f"{nl['max']:.1f}.",
                f"- Best candidate: search {'+'.join(c['search_events'])}, audio rank {c['audio_rank']}; "
                f"{sum(q['confirmed'] for q in c['passes'])} of {c['n_tests']} predicted passes found; "
                f"Z {T['Z_best']:.1f}, **family-wise p {T['p_family']:.4f}** over "
                f"{len(T.get('families', [1]))} families of candidates (without each candidate's best pass: Z2 "
                f"{T['Z2_best']:.1f}, p {T['p_family_without_best_pass']:.4f}).",
                f"- Self-check: {sc['with_own_shift_p_le_0.05']} of {sc['answers_away_from_best']} other answers "
                f"look lucky at their own clock ({sc.get('allowed', '?')} allowed)."]
        if c.get("refit"):
            rf = c["refit"]
            out.append(f"- Final fit over {rf['curves']} curves: spot moved {rf['moved_m']:.0f} m, start time "
                       f"{rf['rec_start_utc'] - c['rec_start_utc']:+.2f} s from step 4's.")
        out += ["", "Predicted passes at the best candidate (aircraft by type only):", "",
                "| Heard closest (s into the clip) | Type | Distance | Pitch found | p | Found |",
                "| --- | --- | --- | --- | --- | --- |"]
        out += [f"| {q['heard_s']:.0f} | {ac_type(q['plane'])} | {q['dist_m'] / 1000:.1f} km | {q['f0']:.0f} Hz | "
                f"{q['p']:.1e} | {'yes' if q['confirmed'] else ''} |" for q in c["passes"]]
        out.append("")
    out += ["## VERDICT", "", f"VERDICT: {T['verdict']}", "",
            "## Committed with this record", "",
            f"`walkthrough/oyster_bay/us/recordings/{name}/` (the picker's fly-over fits, traces and configs). Not "
            "committed: the result file with the answer's coordinates and start time, logs, gradings, slide decks, "
            "trace reports, maps and spectrograms (kept outside git).", ""]
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tag")
    ap.add_argument("version")
    ap.add_argument("clips", nargs="*", default=CLIPS)
    ap.add_argument("--renamed", action="append", default=[], metavar="OLD=NEW",
                    help="a commit the run recorded under a hash that was later rewritten (same tree)")
    a = ap.parse_args()
    renamed = dict(x.split("=", 1) for x in a.renamed)
    data = Path(os.environ["WALK_DATA"])
    for clip in a.clips:
        if not (data / f"{clip}_{a.tag}.run.log").exists():
            print(f"{clip}: no run log")
            continue
        d = ROOT / "test-suite" / "runs" / f"{clip}_pipeline-{a.version}"
        d.mkdir(parents=True, exist_ok=True)
        (d / "RUN.md").write_text(record(data, clip, a.tag, a.version, renamed))
        print(d / "RUN.md")
    subprocess.run(["git", "-C", str(ROOT), "status", "--short", "test-suite/runs"], check=False)


if __name__ == "__main__":
    main()
