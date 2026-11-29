"""Write a clip's run record (RUN.md) from the run's own logs and outputs.

    python test-suite/tools/run_record.py TAG VERSION [CLIP ...]      # e.g.  run_record.py v4 v4

Writes test-suite/runs/<clip>_pipeline-<VERSION>/RUN.md for every clip. Without clip names it does the six
development clips TS01-TS06; any other clip must be named. The record says whether the clip is development
data, which commit ran each step (as far as the run wrote that down), the command, step timings, what the
picker kept, each search's counts, step 5's verdict (v3.1's rule) and step 6's verdict with its statistics.

What a committed record may hold: what comes from the audio alone (the picker's table, in seconds into the
clip) and aggregate statistics (counts, p-values, Z values). What it must not hold: coordinates, aircraft
registrations or addresses, absolute times, or per-pass data derived from ADS-B at a candidate spot (an aircraft
type together with a time or a distance). So the predicted passes appear as a count and as p-values sorted by
size, nothing else. No log text is copied into the record: the logs hold coordinates, times and aircraft.

It reads no answer key. A clip that has not been graded can have its record committed before grading. TS01-TS06
were graded before v4 was written; their records say "dev run, not blind" in the title.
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
DEV = ("TS01", "TS02", "TS03", "TS04", "TS05", "TS06")      # graded before v4 was written (BLIND.md, "v4")
STEP6_DEBUGGED_ON = ("TS01", "TS02", "TS03")                # BLIND.md, "v4": step 6
PICKER_RULES_FROM = ("TS02", "TS03", "TS04", "TS05", "TS06")    # BLIND.md, "v4": picker rules
CLIPS = list(DEV)                                           # any other clip must be named on the command line


def load(path):
    with open(path) as f:
        return json.load(f)


def text(path):
    return path.read_text() if path.exists() else ""


def num(pattern, s, default="–"):
    m = re.search(pattern, s)
    return m.group(1) if m else default


def stamps(log):
    """[(step, second of the day)] from run.sh's '===== step HH:MM:SS' lines."""
    return [(n, int(h) * 3600 + int(m) * 60 + int(s)) for n, h, m, s in
            re.findall(r"===== (\S+) (\d\d):(\d\d):(\d\d)", log)]


def timings(log):
    """[(step, seconds)] and the total, from run.sh's stamps. The last stamp has no end, so it is not timed."""
    st = stamps(log)
    return [(a[0], (b[1] - a[1]) % 86400) for a, b in pairwise(st)], \
        ((st[-1][1] - st[0][1]) % 86400 if len(st) > 1 else 0)


def clip_date(clip):
    """The clip's UTC date from test-suite/clips.json."""
    C = load(ROOT / "test-suite" / "clips.json")
    return next((c["date_utc"] for c in C["clips"] if c["clip"] == clip and c.get("date_utc")), C["date_utc"])


def status(clip, version, clock):
    """Title and first paragraph. A development clip says so; no other clip is called blind by this tool.
    `clock`: the picker's config holds a given start time (v3.1's clock option)."""
    title = f"# {clip} on pipeline {version}: " + ("audio, UTC date and start time given" if clock else
                                                   "audio and UTC date only")
    given = (("The run itself was given the audio, its UTC date (from `test-suite/clips.json`) and its start time "
              "(v3.1's clock option, the run's `START_UTC` and `CLOCK_TOL`), and no region and no answer-key file. "
              + ("**The start time is the clip's true start from the answer key, so this is a known-start "
                 "development evaluation, not a blind test.** The committed copy of the picker's config leaves the "
                 "given start time out." if clip in DEV else
                 "Where that start time came from is not recorded here.") if clock else
              "The run itself was given only the audio and its UTC date (from `test-suite/clips.json`): no start "
              "time, no region, no answer key.")
             + " This record is written from the run's own logs and outputs and reads no answer.")
    if clip in DEV:
        why = [f"Development run, not blind. {clip} was graded before v4 was written, and the session that wrote "
               "v4 held its answer (`walkthrough/oyster_bay/us/BLIND.md`, \"v4\")."]
        if clip in STEP6_DEBUGGED_ON:
            why.append("Step 6 was debugged on this clip and its outcome chose between variants.")
        if clip in PICKER_RULES_FROM:
            why.append("The picker's rules were written from its grading.")
        return title + " (dev run, not blind)", " ".join(why + [given])
    history = ("TS01-TS10's answers are in git history (`REPO_MAP.md`, \"History decision\"), and "
               if clip <= "TS10" else "")
    return title, (f"Procedurally blind at best: {history}this record cannot show what the session that ran the "
                   "clip had seen. " + given)


def stamp(code, renamed):
    """A recorded code stamp in words. run.sh marks a modified tree with '-dirty', step 6 with '+uncommitted'."""
    m = re.fullmatch(r"(.+?)(\+uncommitted|-dirty)?", code)
    base, dirty = m.group(1), bool(m.group(2))
    if base == "unknown":
        return "code version not recorded"
    s = f"commit `{renamed.get(base, base)}`"
    if base in renamed:
        s += f" (the run recorded it as `{base}`: the same files, before the branch's commit messages were edited)"
    return s + (", with uncommitted changes to tracked files" if dirty else "")


def step_outputs(work, rec, searches):
    """[(step name as run.sh logs it, the file that step writes)]; step 1 has no file of its own to look for, and
    the spectrograms (spec, spec_local: made only when a config already existed) are listed only when known."""
    out = [("pick", rec / "config.json"), ("spec", None), ("spec_local", None), ("extract", None),
           ("pairs", work / "pairs.npz"),
           ("quiet", work / "pairs_quiet.npz"), ("score", work / "ranked.json")]
    for s in searches:
        if s["dir"]:
            out += [(f"{s['dir']}.pairs", work / s["dir"] / "pairs.npz"),
                    (f"{s['dir']}.quiet", work / s["dir"] / "pairs_quiet.npz"),
                    (f"{s['dir']}.score", work / s["dir"] / "ranked.json")]
    return out + [("holdout", work / "holdout.json"), ("traffic", work / "traffic.json")]


def provenance(data, name, steps, logged, renamed):
    """{what is known about the code: [steps]}, in step order. run.sh writes <step>.code when a step starts, and
    the file outlives later invocations; step 6 also stamps its own output, which is trusted over the file.
    `logged` holds the steps that the run log (the last invocation through run_suite.sh) stamps."""
    groups = {}
    for step, outp in steps:
        code = text(data / f"{name}.{step}.code").strip()
        if step == "traffic" and outp.exists():
            own = load(outp).get("code", "unknown")
            code = own if own != "unknown" else code
        if step in ("spec", "spec_local") and not code and step not in logged:
            continue                                         # not made by run.sh in any recorded invocation
        made = outp is None or outp.exists()
        if code:
            how = stamp(code, renamed)
        elif step in logged:
            how = "run in the logged invocation; commit not recorded (`run.sh` did not write it down then)"
        elif not made:
            how = "not run"
        elif outp is None:
            how = "commit not recorded"
        else:
            how = "reused from an earlier invocation of this tag (commit not recorded)" + (
                "; the picker's config already existed" if step == "pick" else "")
        if not made and how != "not run":
            how += "; the step left no output (it failed, was stopped or is still running)"
        groups.setdefault(how, []).append(step)
    return groups


def self_check_line(sc, names):
    """The null's self-check in words. Older traffic.json files lack rate, expected, informative, per_search, and
    the per-search alarm (a "leak" and an "allowed" at 1 - 0.01 / searches in each per_search entry); those before
    the tiled null also lack "level" (then 99 % pooled) and the count at the floor ("floor", and "floor_count",
    "floor_expected", "floor_allowed" in each per_search entry)."""
    n, lucky, allowed = sc["answers_away_from_best"], sc["with_own_shift_p_le_0.05"], sc.get("allowed")
    rate = sc.get("rate", 0.05)
    leak = sc.get("leak", lucky > allowed if allowed is not None else None)
    fl = sc.get("floor")
    s = (f"- Self-check of the null: {lucky} of {n} answers away from the best look lucky at their own clock "
         f"(own-shift p of 0.05 or less). About {sc.get('expected', rate * n):.1f} expected by luck "
         + ("(the sum of each answer's exact chance" if fl else "at a rate of ")
         + (f", {100 * rate:.2f} % on average)" if fl else f"{100 * rate:.2f} %")
         + f", {'?' if allowed is None else allowed} allowed"
         + (f" at {100 * sc['level']:g} %" if sc.get("level") else "")
         + (f"; {fl['count']} at the floor of their own p (own tile above every other tile it keeps), about "
            f"{fl['expected']:.1f} expected, {fl['allowed']} allowed"
            + (", **over its bound**" if fl.get("leak") else "") if fl else "") + ": ")
    s += ("outcome not recorded." if leak is None else "**passed**." if not leak else
          "**failed** (the null is leaking: wrong answers favour their own clock, so the family-wise p above is "
          "likely too small).")
    if sc.get("informative") is False:
        s += (" The check is weak on this run: with this few answers it would catch a leak of twice the nominal "
              "rate less than half the time.")
    per = sc.get("per_search") or []
    if per and any("leak" in p for p in per):              # step 6 with the per-search alarm
        lvl = sc.get("per_search_level")
        s += (" By search, each against its own bound" + (f" at {100 * lvl:.2f} %" if lvl else "")
              + " (part of the check: one search over its bound fails it" + (
                  f"; the pooled count alone {'failed' if sc['leak_pooled'] else 'passed'}"
                  if "leak_pooled" in sc else "") + "): " + "; ".join(
                f"{names.get(p['search'], p['search'])}: {p['lucky']} of {p['n']} ({p['allowed']} allowed"
                + (f"; at the floor {p['floor_count']}, {p['floor_allowed']} allowed" if "floor_count" in p else "")
                + (", **over its bound**" if p.get("leak") else "") + ")" for p in per) + ".")
    elif per:
        s += " By search (reported only, not part of the check): " + "; ".join(
            f"{names.get(p['search'], p['search'])}: {p['lucky']} of {p['n']} ({p['allowed']} allowed)"
            for p in per) + "."
    return s


def record(data, clip, tag, version, renamed=None, guard=None):
    renamed = renamed or {}
    name = f"{clip}_{tag}"
    work, rec = data / "us" / name, REC / name
    L = {k: text(data / f"{name}.{k}.log") for k in ("run", "pick")}
    cfg = load(rec / "config.json") if (rec / "config.json").exists() else None
    searches = (cfg.get("searches") if cfg else None) or [{"dir": "", "events": ["E1", "E2"]}]
    steps = step_outputs(work, rec, searches)
    logged = [n for n, _ in stamps(L["run"])]
    clock = bool(cfg and cfg.get("clock"))
    title, first = status(clip, version, clock)
    reports = "REPORTS=0 " if "(REPORTS=0" in L["run"] else "REPORTS=1 " if "===== trace" in L["run"] else ""
    out = [title, "", first, "",
           "- Guard: " + (f"as stated by whoever wrote this record, {guard}" if guard else
                          "`run_suite.sh` does not call `test-suite/tools/blind_check.sh`, and no guard run is "
                          "recorded for this run."),
           "- Code, step by step. `run.sh` writes down the commit when a step starts; step 6 also stamps its own "
           "output."]
    out += [f"  - {', '.join(s)}: {how}." for how, s in provenance(data, name, steps, logged, renamed).items()]
    out += ["- Command (`run.sh` itself; the start time and its tolerance are not written here):" if clock else
            "- Command (through `test-suite/tools/run_suite.sh`, which strips start-time and key variables from the "
            "environment):",
            "  ```bash",
            f"  {'START_UTC=... CLOCK_TOL=... ' if clock else ''}{reports}walkthrough/oyster_bay/us/run.sh {name} "
            f"test-suite/clips/{clip}.flac {clip_date(clip)}",
            "  ```", ""]
    timed, total = timings(L["run"])
    if timed:
        out += ["## Step timings", "", "| Step | Time |", "| --- | --- |"]
        out += [f"| {n} | {s // 60} min {s % 60:02d} s |" for n, s in timed]
        out += [f"| **total** | **{total // 60} min {total % 60:02d} s** |", ""]
        tj, rl = work / "traffic.json", data / f"{name}.run.log"
        later6 = tj.exists() and tj.stat().st_mtime > rl.stat().st_mtime + 1
        skipped = [s for s, outp in steps if s not in logged and outp is not None and outp.exists()
                   and not (s == "traffic" and later6)]
        if skipped:
            out += ["Only the last logged invocation is timed. Finished before it, so not timed: "
                    + ", ".join(skipped) + ".", ""]
        if later6:
            out += ["Step 6's output is newer than the run log: step 6 was run after the invocation timed here"
                    + (", so its time above belongs to an earlier run of it." if "traffic" in dict(timed) else
                       ", so it is not timed."), ""]
    stopped = logged[-1] if logged and logged[-1] != "done" else None
    if cfg is None:
        out += ["## Picker", "", "The picker stopped: " + num(r"(only \d+ usable fly-over\(s\)[^\n]*)", L["pick"],
                                                             "no config was written") + ".", "",
                "## VERDICT", "", "not located (nothing was searched)", ""]
        return "\n".join(out)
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
    for si, s in enumerate(searches):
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
        out += ["## Step 5: hold-out check", "", "Step 5 wrote no result.", ""]
    out += ["## Step 6: traffic check (v4's verdict)", ""]
    if not (work / "traffic.json").exists():
        # no line of any log is copied here: the logs hold coordinates, start times and aircraft
        out += [(f"Step 6 wrote no result. The run log ends in step `{stopped}` (it failed, was stopped or is "
                 f"still running); that step's log is `$WALK_DATA/{name}.{stopped}.log`, kept outside git."
                 if stopped else
                 f"Step 6 wrote no result. Its log is `$WALK_DATA/{name}.traffic.log`, kept outside git."), "",
                "## VERDICT", "", "failed: " + (f"step `{stopped}` did not finish" if stopped else "no result"), ""]
        return "\n".join(out)
    T = load(work / "traffic.json")
    cands = T.get("candidates", [])
    if cands:
        nl = T["null"]
        c = cands[T["answers"][0] if T.get("answers") else T["best"]]
        names = {x["search"]: "+".join(x["search_events"]) for x in cands if "search" in x}
        out += [f"- {len(cands)} candidates from all searches, {T['n_answers']} distinct answers.",
                (f"- Null of the best candidate's family (best Z of any of its candidates in each of the "
                 f"{nl['blocks']} other tiles of clock shifts, the candidates' own window being one tile; a tile "
                 f"counts only if it is the highest within {nl['suppress_tiles']} tiles either side, else 0): "
                 f"{nl['kept']} tiles count, " if "tiles" in nl else
                 f"- Null of the best candidate's family (best Z of any of its candidates in {nl['blocks']} other "
                 f"blocks of clock shifts): median {nl['median']:.1f}, ")
                + f"{100 - 1.0 / len(T.get('families', [1])):g} % {nl['q_alpha']:.1f}, max {nl['max']:.1f}.",
                f"- Best candidate: search {'+'.join(c['search_events'])}, audio rank {c['audio_rank']}; "
                f"{sum(q['confirmed'] for q in c['passes'])} of {c['n_tests']} predicted passes found; "
                f"Z {T['Z_best']:.1f}, **family-wise p {T['p_family']:.4f}** over "
                f"{len(T.get('families', [1]))} families of candidates (without each candidate's best pass: Z2 "
                f"{T['Z2_best']:.1f}, p {T['p_family_without_best_pass']:.4f}).",
                "- p-values of the predicted passes, smallest first (no aircraft, time or distance is given "
                "here): " + (", ".join(f"{p:.1e}" for p in sorted(q["p"] for q in c["passes"])) or "none") + "."]
        if c.get("n_overlap") is not None:                   # step 6 with the own-stretch mask
            out.append(f"- At the best candidate, {c['n_overlap']} of its nearest predicted passes have a stretch "
                       "of audio that overlaps one of the candidate's own two search fly-overs. That audio chose "
                       "the candidate, so it is masked at every clock shift alike, and those passes are tested on "
                       "their clear part only. "
                       + (f"{c['n_own_plane_skipped']} pass(es) of the candidate's own two aircraft (usually the "
                          "two fly-overs themselves among them) are not tested: their tracks were fitted together "
                          "with the clock." if c.get("n_own_plane_skipped") is not None else ""))
        elif c.get("n_overlap_skipped") is not None:
            out.append(f"- Left out of the test at the best candidate: {c['n_overlap_skipped']} predicted "
                       "pass(es) whose stretch of audio overlaps one of the candidate's own two search fly-overs "
                       "(usually the two fly-overs themselves among them). That audio chose the candidate, so it "
                       "cannot also count as evidence for it.")
        if T.get("self_check"):
            out.append(self_check_line(T["self_check"], names))
        if T.get("step3_selection") and any("veto_share" in q for q in T["step3_selection"]):
            vt = T.get("step3_veto") or {}
            out.append("- Step 3's selection effect. Step 3 dropped candidates with a nearby aircraft in a quiet "
                       "stretch of the recording. Step 6 applies that check again for each candidate at the centre "
                       "of every tile of clock shifts, from step 3's own samples at the pair's point and clock, and "
                       "each candidate's own-shift p and the self-check count only the tiles it lets through. The "
                       "family test does not, so it can still favour a wrong candidate's own clock, by up to "
                       "1 / (1 - v) per pass step 3 tested, v the share of the candidate's tiles the check removes. "
                       "v by search (median, 90th percentile, max): " + "; ".join(
                           f"{names.get(q['search'], q['search'])}: {q['veto_share']['median']:.2f}, "
                           f"{q['veto_share']['p90']:.2f}, {q['veto_share']['max']:.2f}" if "veto_share" in q else
                           f"{names.get(q['search'], q['search'])}: not applied" for q in T["step3_selection"])
                       + "." + (f" Candidates matched to their step 3 pair: {vt.get('fine_matched', 0)} of step 4's "
                                f"({vt.get('fine_nearest', 0)} by the nearest point, {vt.get('fine_unmatched', 0)} "
                                f"unmatched) and {vt.get('coarse_matched', 0)} of the second family; "
                                f"{vt.get('vetoed_at_shift_0', 0)} wrongly matched (vetoed at their own clock) and "
                                "left unvetoed." if vt else ""))
        elif T.get("step3_selection"):
            out.append("- Step 3's selection effect. Step 3 dropped candidates with a nearby aircraft in a quiet "
                       "stretch of the recording. For a pass that step 3 tested, that raises a surviving wrong "
                       "candidate's chance of a match at its own clock by at most 1 / (1 - quiet share of the "
                       "recording), and evidence that needs k such passes by at most that to the power k. The "
                       "statistic is not corrected for it. By search: " + "; ".join(
                           f"{names.get(q['search'], q['search'])}: at most {q['bound']:.2f} (quiet share "
                           f"{100 * q['quiet_share']:.0f} %)" for q in T["step3_selection"]) + ".")
        if c.get("refit"):
            rf = c["refit"]
            out.append(f"- Final fit over {rf['curves']} curves: spot moved {rf['moved_m']:.0f} m, start time "
                       f"{rf['rec_start_utc'] - c['rec_start_utc']:+.2f} s from step 4's.")
        out.append("")
    out += ["## VERDICT", "", f"VERDICT: {T['verdict']}", "",
            "## Committed with this record", "",
            f"`walkthrough/oyster_bay/us/recordings/{name}/` (the picker's fly-over fits, traces and configs). Not "
            "committed: the result file with the answer's coordinates and start time, the table of predicted "
            "passes, logs, gradings, slide decks, trace reports, maps and spectrograms (kept outside git).", ""]
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tag")
    ap.add_argument("version")
    ap.add_argument("clips", nargs="*", default=CLIPS,
                    help="default: the development clips TS01-TS06; any other clip must be named")
    ap.add_argument("--renamed", action="append", default=[], metavar="OLD=NEW",
                    help="a commit the run recorded under a hash that was later rewritten (same tree)")
    ap.add_argument("--guard", metavar="TEXT",
                    help="what you ran as the guard and what it printed, written into the record as your statement "
                         "(default: the record says that no guard run is recorded)")
    a = ap.parse_args()
    renamed = dict(x.split("=", 1) for x in a.renamed)
    data = Path(os.environ["WALK_DATA"])
    for clip in a.clips:
        if not (data / f"{clip}_{a.tag}.run.log").exists():
            print(f"{clip}: no run log")
            continue
        d = ROOT / "test-suite" / "runs" / f"{clip}_pipeline-{a.version}"
        d.mkdir(parents=True, exist_ok=True)
        (d / "RUN.md").write_text(record(data, clip, a.tag, a.version, renamed, a.guard))
        print(d / "RUN.md")
    subprocess.run(["git", "-C", str(ROOT), "status", "--short", "test-suite/runs"], check=False)


if __name__ == "__main__":
    main()
