"""Step 0: measure the fly-overs of a recording automatically, by a fixed rule (no hand-picked boxes).

1. Spectrograms with afg: the default one (tracing and scoring) and one with --local-hz 20 (detection).
2. afg detect --steady 20 on the second; candidate fly-overs in order of detection strength.
   v3: two falling boxes that touch in time (gap <= MERGE_GAP s) are also tried as one box: the detector can
   cut one pass at a box edge (TS01's E2 was cut 5 s after closest approach). The union replaces a kept part
   only if it is usable on its own and fits better than that part (on TS01 it fitted worse, and two junk
   boxes merged into a fake fly-over, so the rule is strict).
3. Each falling candidate (up to MAX_TRY) is traced inside its detect box (afg trace --steady 20 on the
   default spectrogram) and fitted (afg fit). It is kept when the straight-pass fit is a fly-over:
   no afg "implausible" warning other than its speed warning (v4: a speed up to 160 m/s only lowers the
   grade), residual <= RES_B (2 %) of the pitch (grade A <= RES_A, 1 %; doppler-locate: real passes <= 0.5 %,
   junk >= 1.2 %), speed 30-160 m/s, closest distance 150 m-10 km (v3: was 15 km; step 5 only matches planes
   within 10 km, so a farther fly-over can neither be searched nor confirmed), at least 25 traced points.
   Grades: see v4 below.
4. A kept candidate is the same pass as a stronger kept one (another harmonic or tone) when it is heard
   closest within SAME_DT s of it at a speed within SAME_DV of it (v3; v2 dropped anything within 60 s, which
   also drops a second plane passing seconds later).
5. Search events: the best-ranked kept fly-over (v4: grade A before B, then detection strength) and the
   best-ranked other one heard 60 s (MIN_GAP, v4) to 20 min from it (else the best-ranked one at least 60 s
   from it, else the second-ranked), in time order: the primary search (E1, E2). The rest are hold-outs (H1...).
   v3: up to MAX_SEARCHES (3) pairs of kept fly-overs are searched, the primary first, then (v4) pairs at least
   MIN_GAP apart by summed rank (the two places in that ranking added; summed detection strength only breaks
   ties); each holds out every other fly-over. Search k >= 2 gets its own config in recordings/<name>/S<k>/.
   Every detection box is listed in the config, for step 3's quiet check.

v4. These rules were written after the graded TS02-TS06 runs of v3.1 (BLIND.md), which showed the picker, not the
search, losing the true pair: real passes dropped at 1.2-1.4 % residual or as "implausible" at 154 m/s, passes
split over two or three boxes, and too few fly-overs to search. So TS01-TS06 are development data for this
picker; RES_B and the 150-160 m/s band in particular were set with those cases in view. Step 6 now tests every
candidate against all the traffic the archive predicts there, so a doubtful fly-over costs search time instead
of risking a wrong answer, and the picker can keep more:
- grade A: the v3 rule (residual <= 1 %, no afg warning). Grade B: residual up to RES_B (2 %); or a fitted
  speed above afg's 150 m/s warning level but inside the picker's own 160 m/s limit (a King Air cruises near
  150, and so does a misfit); or a union of touching boxes none of whose parts was usable alone. Grade A
  fly-overs are ranked ahead of grade B ones. (A stronger grade B fly-over can still absorb a weaker grade A
  one as "the same pass", and the primary partner must be 60 s to 20 min from the first, so a grade B partner
  inside that window is preferred to a grade A one outside it.)
- searches: MAX_SEARCHES (3) pairs, the primary pair (rule 5) first, then the pairs of best-ranked fly-overs. One wrong
  or untracked fly-over among the best still leaves a pair of real ones. (v3.1 searched extra pairs only with
  five or more fly-overs, because its verdict needed several hold-outs per search; step 6 does not.)
- the extra searches' pairs are at least MIN_GAP (60 s) apart, and the primary pair too whenever some kept
  fly-over is that far from the first: step 2 allows the gap to be off by 12 s, so two fly-overs a few seconds
  apart say almost nothing through their timing, and their ridges overlap.

Writes recordings/<name>/config.json and the event files.
    python pick_events.py AUDIO --name NAME --date YYYY-MM-DD
"""
import argparse
import contextlib
import io
import json
import os
import shutil
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
CLI = REPO / "audio-flyover-geolocation/skills/en/audio-flyover-geolocation/scripts/afg_cli.py"
MAX_TRY = 25                     # every falling detection up to this many: faint real passes rank low
PARTNER_GAP = 1200.0             # s, v2: the second search fly-over is the strongest within this of the first
MERGE_GAP = 5.0                  # s, v3: touching boxes are also tried as one
SAME_DT, SAME_DV = 8.0, 0.25     # v3: same pass = heard closest within 8 s, speeds within 25 %
D_MAX = 10000.0                  # m, v3: farthest usable fly-over (= step 5's match radius)
MAX_SEARCHES = 3                 # pairs of fly-overs searched (v3: 6; v4: 3, each search takes ~10 min)
MIN_GAP = 60.0                   # s, v4: a search pair's fly-overs are at least this far apart (5 x GAP_TOL)
MIN_FLY_MULTI = 5                # v3.1: extra searches only with this many kept fly-overs (= common.py); unused in v4
RES_A, RES_B = 0.01, 0.02        # v4: residual / pitch for grade A (the v3 rule) and grade B fly-overs
V_RANGE = (30.0, 160.0)          # m/s, speeds of a usable fly-over


sys.path.insert(0, str(CLI.parent))
import afg_cli
from afg import audio

# afg's own commands run in this process; the spectrogram and its steady-tone view are loaded once and
# reused (each trace used to reload ~300 MB per hour of audio and rebuild the view). Results are unchanged.
_load, _steady, _cache = audio.load_spec, audio.steady_view, {}


def _load_cached(path):
    key = ("spec", os.path.abspath(str(path)))
    if key not in _cache:
        _cache[key] = _load(path)
    return _cache[key]


def _steady_cached(spec, steady_s):
    key = ("steady", id(spec), float(steady_s or 0))
    if key not in _cache:
        _cache[key] = _steady(spec, steady_s)
    return _cache[key]


audio.load_spec, audio.steady_view = _load_cached, _steady_cached


def afg(*args):
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()) as err:
            rc = afg_cli.main([str(x) for x in args])
    except SystemExit as e:
        rc = e.code if isinstance(e.code, int) else 1
        err = io.StringIO(str(e.code))
    except Exception as e:                       # a failed trace or fit: report it, try the next candidate
        raise RuntimeError(f"afg {args[0]} failed: {type(e).__name__}: {e}") from None
    if rc:
        raise RuntimeError(f"afg {args[0]} failed: {err.getvalue()[-800:]}")
    return out.getvalue()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("audio")
    ap.add_argument("--name", required=True)
    ap.add_argument("--date", required=True, help="UTC date of the recording (given)")
    ap.add_argument("--start-utc", help="v3.1 option: the recording's known start, ISO UTC "
                                         "(e.g. 2024-01-01T12:00:00.0)")
    ap.add_argument("--clock-tol", type=float, default=3.0, help="s, how far the given start may be off")
    a = ap.parse_args()
    work = REPO / "work"
    work.mkdir(exist_ok=True)
    rec = HERE / "recordings" / a.name
    rec.mkdir(parents=True, exist_ok=True)
    spec, loc = work / f"{a.name}.spec.npz", work / f"{a.name}.local.spec.npz"
    if not spec.exists():
        afg("spectrogram", a.audio, "--out", work / a.name)
    if not loc.exists():
        afg("spectrogram", a.audio, "--out", work / f"{a.name}.local", "--local-hz", 20)
    afg("detect", loc, "--steady", 20, "--out", work / f"{a.name}.boxes.json")
    with open(work / f"{a.name}.boxes.json") as fh:
        boxes = sorted(json.load(fh), key=lambda e: -e["score_z"])
    with open(work / f"{a.name}.boxes.diag.json") as fh:
        diag = json.load(fh)
    print(f"{len(boxes)} detected boxes (status {diag.get('status')}); trying the {MAX_TRY} strongest falling ones")
    kept = []
    desc = [b for b in boxes if b["trend"] == "descending"][:MAX_TRY]
    falling = [dict(b, tag=f"c{i + 1}") for i, b in enumerate(desc)]

    def measure(b):
        """Trace and fit one box; returns (fit json, reasons to drop) or (None, None) if the fit failed."""
        tag = b["tag"]
        csv, js = work / f"{a.name}.{tag}.csv", work / f"{a.name}.{tag}.json"
        try:
            afg("trace", spec, "--steady", 20, "--out", csv, "--t0", b["t0"], "--t1", b["t1"], "--fmin", b["fmin"],
                "--fmax", b["fmax"])
            afg("fit", csv, "--out", js, "--name", tag)
        except RuntimeError as e:
            print(f"  {tag} {b['core_t0']:.0f}-{b['core_t1']:.0f} s: {str(e).splitlines()[-1][:120]}")
            return None, None
        with open(js) as fh:
            e = json.load(fh)
        f = e["fit"]
        with open(csv) as fh:
            n = sum(1 for ln in fh if ln[:1] not in "#t" and ln.strip())
        why = []
        # v4: afg's speed warning (150 m/s) lowers the grade instead of dropping the fly-over; its other reasons
        # (no curvature, poorly constrained speed or distance, too few inliers) still drop it
        warn = e.get("implausible") or []
        fast = [r for r in warn if r.startswith("v=") and f["v"] <= V_RANGE[1]]
        if len(warn) > len(fast):
            why.append("implausible")
        if f["rms_hz"] > RES_B * f["f0"]:
            why.append(f"residual {f['rms_hz'] / f['f0'] * 100:.1f} %")
        if not V_RANGE[0] <= f["v"] <= V_RANGE[1]:
            why.append(f"speed {f['v']:.0f} m/s")
        if not 150 <= f["d"] <= D_MAX:
            why.append(f"distance {f['d']:.0f} m")
        if n < 25:
            why.append(f"{n} points")
        e["_csv"], e["_tag"], e["_z"] = str(csv), tag, float(b["score_z"])
        e["_grade"] = "A" if f["rms_hz"] <= RES_A * f["f0"] and not fast else "B"
        return e, why

    def same_pass(f, others):
        return any(abs(f["t_cpa_rx"] - k["fit"]["t_cpa_rx"]) < SAME_DT and
                   abs(f["v"] - k["fit"]["v"]) <= SAME_DV * max(f["v"], k["fit"]["v"]) for k in others)

    def show(b, e, why):
        f = e["fit"]
        print(f"  {b['tag']} box {b['core_t0']:.0f}-{b['core_t1']:.0f} s, z {b['score_z']:.0f}: heard closest "
              f"{f['t_cpa_rx']:.1f} s, {f['v']:.0f} m/s, {f['d']:.0f} m, f0 {f['f0']:.1f} Hz, residual "
              f"{f['rms_hz']:.2f} Hz -> "
              f"{'KEEP (grade ' + e['_grade'] + ')' if not why else 'drop (' + ', '.join(why) + ')'}")

    for b in falling:
        e, why = measure(b)
        if e is None:
            continue
        if not why and same_pass(e["fit"], kept):
            why.append("same pass as a stronger one")
        show(b, e, why)
        if not why:
            kept.append(e)
    # v3: two touching boxes may be one pass cut at a box edge. Their union replaces a kept part only if it is a
    # usable fly-over on its own and fits better (lower residual as a share of pitch) than that part.
    def rel(e):
        return e["fit"]["rms_hz"] / e["fit"]["f0"]

    for i, b in enumerate(falling):
        for o in falling[i + 1:]:
            if max(b["core_t0"], o["core_t0"]) - min(b["core_t1"], o["core_t1"]) > MERGE_GAP:
                continue
            parts = [k for k in kept if k["_tag"] in (b["tag"], o["tag"])]
            m = {"tag": f"{b['tag']}+{o['tag']}", "score_z": max(b["score_z"], o["score_z"]),
                 **{k: min(b[k], o[k]) for k in ("t0", "core_t0", "fmin")},
                 **{k: max(b[k], o[k]) for k in ("t1", "core_t1", "fmax")}}
            e, why = measure(m)
            if e is None:
                continue
            if not parts:
                # v4: neither part was usable alone (a pass cut at closest approach fits as two odd halves). The
                # union is kept as a grade B fly-over if it is usable on its own.
                e["_grade"] = "B"
                if not why and same_pass(e["fit"], kept):
                    why.append("same pass as a stronger one")
                show(m, e, why)
                if not why:
                    kept.append(e)
                continue
            best = min(parts, key=rel)
            if not why and rel(e) >= rel(best):
                why.append(f"fits worse than {best['_tag']} alone ({rel(e) * 100:.2f} vs {rel(best) * 100:.2f} %)")
            if not why and same_pass(e["fit"], [k for k in kept if k not in parts]):
                why.append("same pass as a stronger one")
            show(m, e, why)
            if not why:
                kept = [e if k is best else k for k in kept if k is best or k not in parts]
    # v4: grade A ahead of grade B; a stable sort keeps the order within each grade, which is detection strength,
    # except that a union kept with no usable part was appended at the end (so it comes after every single-box
    # grade B fly-over and every union that replaced a part) and a union that replaced a part took that part's place
    kept.sort(key=lambda e: e["_grade"])
    if len(kept) < 2:
        raise SystemExit(f"only {len(kept)} usable fly-over(s): two are needed to search without a known clock")
    # v2: the strongest fly-over and the strongest other one within PARTNER_GAP of it (the video's silence
    # rule only covers the time between the two, and a short gap leaves fewer passes to miss); if none is
    # that close, the second strongest
    def gap(x, y):
        return abs(x["fit"]["t_cpa_rx"] - y["fit"]["t_cpa_rx"])

    first = kept[0]
    apart = [e for e in kept[1:] if gap(e, first) >= MIN_GAP]              # v4: not a few seconds from the first
    near = [e for e in apart if gap(e, first) <= PARTNER_GAP]
    second = near[0] if near else (apart[0] if apart else kept[1])
    search = sorted([first, second], key=lambda e: e["fit"]["t_cpa_rx"])
    holdouts = [e for e in kept if e is not first and e is not second]
    for k, e in enumerate(search, 1):
        shutil.copy(e["_csv"], rec / f"E{k}.csv")
        e = {x: v for x, v in e.items() if not x.startswith("_")}
        e["trace_csv"], e["name"] = f"E{k}.csv", f"E{k}"
        with open(rec / f"E{k}.json", "w") as fh:
            json.dump(e, fh, indent=1)
    hol = []
    for k, e in enumerate(holdouts, 1):                 # each hold-out's trace and fit, for step 5's curve check
        shutil.copy(e["_csv"], rec / f"H{k}.csv")
        e["_name"] = f"H{k}"
        e = {x: v for x, v in e.items() if not x.startswith("_")}
        e["trace_csv"], e["name"] = f"H{k}.csv", f"H{k}"
        with open(rec / f"H{k}.json", "w") as fh:
            json.dump(e, fh, indent=1)
        hol.append({"t": round(e["fit"]["t_cpa_rx"], 1), "fit": f"H{k}.json"})
    for k, e in enumerate(search, 1):
        e["_name"] = f"E{k}"
    with np.load(spec) as z:
        dur = float(z["duration"])
    dets = [[round(b["core_t0"], 1), round(b["core_t1"], 1)] for b in boxes]
    base = {"date": a.date, "rec_len": round(dur, 1), "spec": os.path.relpath(spec, REPO), "detections": dets}
    if a.start_utc:                                    # v3.1 option: the start time is given
        t0 = np.datetime64(a.start_utc.rstrip("Z"), "ms").astype("int64") / 1000.0
        base["clock"] = {"rec_start_utc": t0, "tol_s": a.clock_tol, "given": a.start_utc}
        print(f"clock given: recording starts {a.start_utc} UTC +- {a.clock_tol:g} s")

    # v3: more searches, each a pair of kept fly-overs holding out all the others
    strength = {id(e): e["_z"] for e in kept}
    pairs = [(x, y) for i, x in enumerate(kept) for y in kept[i + 1:]]
    pairs = [p for p in pairs if {id(p[0]), id(p[1])} != {id(first), id(second)}]
    # v4: the next pairs in order of rank (grade, then strength), at least MIN_GAP apart
    pairs = [p for p in pairs if gap(*p) >= MIN_GAP]
    rank = {id(e): i for i, e in enumerate(kept)}
    pairs.sort(key=lambda p: (rank[id(p[0])] + rank[id(p[1])], -(strength[id(p[0])] + strength[id(p[1])])))
    searches = [{"dir": "", "events": ["E1", "E2"]}]
    for k, (x, y) in enumerate(pairs[:MAX_SEARCHES - 1], 2):
        ev = sorted([x, y], key=lambda e: e["fit"]["t_cpa_rx"])
        rest = [e for e in kept if e is not x and e is not y]
        sub = rec / f"S{k}"
        sub.mkdir(exist_ok=True)
        h = [{"t": round(e["fit"]["t_cpa_rx"], 1), "fit": f"../{e['_name']}.json"} for e in rest]
        with open(sub / "config.json", "w") as fh:
            json.dump({"name": f"{a.name}/S{k}", **base, "events": [f"../{e['_name']}.json" for e in ev],
                       "holdouts": h, "holdout_s": [x["t"] for x in h],
                       "note": f"pick_events.py v4: search {k} of the recording {a.name}"}, fh, indent=1)
        searches.append({"dir": f"S{k}", "events": [e["_name"] for e in ev]})
    flyovers = [{"name": e["_name"], "fit": f"{e['_name']}.json", "t": round(e["fit"]["t_cpa_rx"], 1),
                 "z": round(e["_z"], 1), "grade": e["_grade"]}
                for e in sorted(kept, key=lambda e: e["fit"]["t_cpa_rx"])]
    cfg = {"name": a.name, **base, "events": ["E1.json", "E2.json"], "holdouts": hol,
           "holdout_s": [h["t"] for h in hol], "flyovers": flyovers, "searches": searches,
           "note": "picked by pick_events.py v4 (fixed rule)"}
    cfg = {k: cfg[k] for k in ("name", "date", "rec_len", "spec", "clock", "events", "holdouts", "holdout_s",
                               "flyovers", "searches", "detections", "note") if k in cfg}
    with open(rec / "config.json", "w") as fh:
        json.dump(cfg, fh, indent=1)
    print(f"search events: {[round(e['fit']['t_cpa_rx'], 1) for e in search]} s; hold-outs: {cfg['holdout_s']} s")
    for s_ in searches[1:]:
        print(f"search {s_['dir']}: {' + '.join(s_['events'])}")
    print(f"wrote {rec / 'config.json'}")


if __name__ == "__main__":
    main()
