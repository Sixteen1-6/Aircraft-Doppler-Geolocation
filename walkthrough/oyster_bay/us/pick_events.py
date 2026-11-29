"""Step 0: measure the fly-overs of a recording automatically, by a fixed rule (no hand-picked boxes).

1. Spectrograms with afg: the default one (tracing and scoring) and one with --local-hz 20 (detection).
2. afg detect --steady 20 on the second; candidate fly-overs in order of detection strength.
   v3: two falling boxes that touch in time (gap <= MERGE_GAP s) are also tried as one box: the detector can
   cut one pass at a box edge (TS01's E2 was cut 5 s after closest approach). The union replaces a kept part
   only if it is usable on its own and fits better than that part (on TS01 it fitted worse, and two junk
   boxes merged into a fake fly-over, so the rule is strict).
3. Each falling candidate (up to MAX_TRY) is traced inside its detect box (afg trace --steady 20 on the
   default spectrogram) and fitted (afg fit). It is kept when the straight-pass fit is a fly-over:
   not flagged implausible, residual <= 1 % of the pitch (doppler-locate: real passes <= 0.5 %, junk
   >= 1.2 %), speed 30-160 m/s, closest distance 150 m-10 km (v3: was 15 km; step 5 only matches planes
   within 10 km, so a farther fly-over can neither be searched nor confirmed), at least 25 traced points.
4. A kept candidate is the same pass as a stronger kept one (another harmonic or tone) when it is heard
   closest within SAME_DT s of it at a speed within SAME_DV of it (v3; v2 dropped anything within 60 s, which
   also drops a second plane passing seconds later).
5. Search events: the strongest kept fly-over and the strongest other one heard within 20 min of it
   (else the second strongest), in time order: the primary search (E1, E2). The rest are hold-outs (H1...).
   v3: up to MAX_SEARCHES pairs of kept fly-overs are searched, the primary first, then by summed detection
   strength; each holds out every other fly-over. Search k >= 2 gets its own config in recordings/<name>/S<k>/.
   Every detection box is listed in the config, for step 3's quiet check.

Writes recordings/<name>/config.json and the event files ($REC_ROOT/<name>/ when REC_ROOT is set).
v3.2 (PR-2, diagnostics only): also work/<name>.candidates.json, next to boxes.json: every box tried (single and
merged), with its box, fit (sigmas included), drop reasons, the share of its frames afg gated in the spectrogram,
the traced and fitted slopes at both ends of its trace, and what became of it. It is written before the "needs two"
stop too, so a recording that finds too few fly-overs can be audited. Nothing else the picker writes or prints
changes; an error in this bookkeeping prints one line on stderr (diagnostics.guarded) and the pick goes on.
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
# Where recordings/<name>/ is written: REC_ROOT keeps re-picks out of the tree (dev/regress.py); default unchanged
REC_ROOT = Path(os.environ["REC_ROOT"]).resolve() if os.environ.get("REC_ROOT") else HERE / "recordings"
MAX_TRY = 25                     # every falling detection up to this many: faint real passes rank low
PARTNER_GAP = 1200.0             # s, v2: the second search fly-over is the strongest within this of the first
MERGE_GAP = 5.0                  # s, v3: touching boxes are also tried as one
SAME_DT, SAME_DV = 8.0, 0.25     # v3: same pass = heard closest within 8 s, speeds within 25 %
D_MAX = 10000.0                  # m, v3: farthest usable fly-over (= step 5's match radius)
MAX_SEARCHES = 6                 # v3: pairs of fly-overs searched
MIN_FLY_MULTI = 5                # v3.1: extra searches only with >= 5 kept fly-overs (each then keeps >= 3
                                 # hold-outs); with fewer, one hold-out per search is too weak


sys.path.insert(0, str(CLI.parent))
import afg_cli
from afg import audio, physics

from diagnostics import candidate_rows, clean, gated_fraction, guarded, read_trace_csv, trace_end_slopes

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


def spectrograms(audio_path, name, work):
    """The picker's afg commands before tracing: the default spectrogram (tracing and scoring), the --local-hz 20
    one (detection), and detect --steady 20 on the second. dev/prepare.py calls this for committed configs, so a
    fresh clone rebuilds exactly what the picker made. Returns (spectrogram, local spectrogram, boxes file)."""
    spec, loc = work / f"{name}.spec.npz", work / f"{name}.local.spec.npz"
    if not spec.exists():
        afg("spectrogram", audio_path, "--out", work / name)
    if not loc.exists():
        afg("spectrogram", audio_path, "--out", work / f"{name}.local", "--local-hz", 20)
    afg("detect", loc, "--steady", 20, "--out", work / f"{name}.boxes.json")
    return spec, loc, work / f"{name}.boxes.json"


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
    rec = REC_ROOT / a.name
    rec.mkdir(parents=True, exist_ok=True)
    spec, _, _ = spectrograms(a.audio, a.name, work)
    with open(work / f"{a.name}.boxes.json") as fh:
        boxes = sorted(json.load(fh), key=lambda e: -e["score_z"])
    with open(work / f"{a.name}.boxes.diag.json") as fh:
        diag = json.load(fh)
    print(f"{len(boxes)} detected boxes (status {diag.get('status')}); trying the {MAX_TRY} strongest falling ones")
    kept = []
    desc = [b for b in boxes if b["trend"] == "descending"][:MAX_TRY]
    falling = [dict(b, tag=f"c{i + 1}") for i, b in enumerate(desc)]
    tried = []                                         # v3.2 PR-2: every box measured, for candidates.json
    replaced_by = {}                                   # v3.2 PR-2: id(kept fit) -> tag of the merged box replacing it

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
            tried.append(candidate(b, None, None, str(e).splitlines()[-1][:400]))
            return None, None
        with open(js) as fh:
            e = json.load(fh)
        f = e["fit"]
        with open(csv) as fh:
            n = sum(1 for ln in fh if ln[:1] not in "#t" and ln.strip())
        why = []
        if e.get("implausible"):
            why.append("implausible")
        if f["rms_hz"] > 0.01 * f["f0"]:
            why.append(f"residual {f['rms_hz'] / f['f0'] * 100:.1f} %")
        if not 30 <= f["v"] <= 160:
            why.append(f"speed {f['v']:.0f} m/s")
        if not 150 <= f["d"] <= D_MAX:
            why.append(f"distance {f['d']:.0f} m")
        if n < 25:
            why.append(f"{n} points")
        e["_csv"], e["_tag"], e["_z"] = str(csv), tag, float(b["score_z"])
        tried.append(candidate(b, e, why))
        return e, why

    def candidate(b, e, why, error=None):
        """v3.2 PR-2: one box tried, for candidates.json. why is the picker's own list (later reasons, such as
        "same pass", are appended to it after this call, so it is read when the file is written). Never raises:
        what fails to build is left out, with the error under "diag_error"."""
        c = {"tag": b.get("tag"), "error": error, "_e": e, "_why": why}
        guarded(f"candidates.json ({b.get('tag')})", describe, c, b, e)
        return c

    def describe(c, b, e):
        try:
            c["box"] = {k: b[k] for k in ("t0", "t1", "core_t0", "core_t1", "fmin", "fmax", "score_z") if k in b}
            c["gated_fraction_box"] = gated_fraction(_load_cached(spec), b["t0"], b["t1"])
            c["gated_fraction_core"] = gated_fraction(_load_cached(spec), b["core_t0"], b["core_t1"])
            if e is not None:
                f = e["fit"]
                kw = {"c": f["c"]} if "c" in f else {}    # the fit's speed of sound; else afg's own default
                c.update(fit=f, implausible=e.get("implausible"), notes=e.get("notes"),
                         residual_share=f["rms_hz"] / f["f0"] if f["f0"] else None)
                t, fr = read_trace_csv(e["_csv"])
                c.update(points=int(t.size), end_slopes=trace_end_slopes(t, fr, lambda x: physics.doppler_linear(
                    x, f["f0"], f["v"], f["d"], f["t_cpa_rx"], **kw)))
        except Exception as err:                       # keep what was built; guarded() prints the error
            c["diag_error"] = f"{type(err).__name__}: {err}"
            raise

    def write_candidates(stage):
        """v3.2 PR-2: work/<name>.candidates.json, every box tried and what became of it (no result depends on it)."""
        out = candidate_rows(tried, kept, replaced_by)
        with open(work / f"{a.name}.candidates.json", "w") as fh:
            json.dump(clean({"name": a.name, "stage": stage, "boxes": len(boxes), "falling": len(desc),
                             "max_try": MAX_TRY, "detect_status": diag.get("status"), "kept": len(kept),
                             "candidates": out}), fh, indent=1)

    def same_pass(f, others):
        return any(abs(f["t_cpa_rx"] - k["fit"]["t_cpa_rx"]) < SAME_DT and
                   abs(f["v"] - k["fit"]["v"]) <= SAME_DV * max(f["v"], k["fit"]["v"]) for k in others)

    def show(b, e, why):
        f = e["fit"]
        print(f"  {b['tag']} box {b['core_t0']:.0f}-{b['core_t1']:.0f} s, z {b['score_z']:.0f}: heard closest "
              f"{f['t_cpa_rx']:.1f} s, {f['v']:.0f} m/s, {f['d']:.0f} m, f0 {f['f0']:.1f} Hz, residual "
              f"{f['rms_hz']:.2f} Hz -> {'KEEP' if not why else 'drop (' + ', '.join(why) + ')'}")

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
            if not parts:
                continue
            m = {"tag": f"{b['tag']}+{o['tag']}", "score_z": max(b["score_z"], o["score_z"]),
                 **{k: min(b[k], o[k]) for k in ("t0", "core_t0", "fmin")},
                 **{k: max(b[k], o[k]) for k in ("t1", "core_t1", "fmax")}}
            e, why = measure(m)
            if e is None:
                continue
            best = min(parts, key=rel)
            if not why and rel(e) >= rel(best):
                why.append(f"fits worse than {best['_tag']} alone ({rel(e) * 100:.2f} vs {rel(best) * 100:.2f} %)")
            if not why and same_pass(e["fit"], [k for k in kept if k not in parts]):
                why.append("same pass as a stronger one")
            show(m, e, why)
            if not why:
                replaced_by.update({id(k): m["tag"] for k in parts})      # v3.2 PR-2 diagnostics only
                kept = [e if k is best else k for k in kept if k is best or k not in parts]
    guarded("candidates.json", write_candidates, "measured")    # v3.2 PR-2: also when the stop below ends the pick
    if len(kept) < 2:
        raise SystemExit(f"only {len(kept)} usable fly-over(s): the search needs two"
                         + (" (v3.1 also with a given clock)" if a.start_utc else ""))
    # v2: the strongest fly-over and the strongest other one within PARTNER_GAP of it (the video's silence
    # rule only covers the time between the two, and a short gap leaves fewer passes to miss); if none is
    # that close, the second strongest
    first = kept[0]
    near = [e for e in kept[1:] if abs(e["fit"]["t_cpa_rx"] - first["fit"]["t_cpa_rx"]) <= PARTNER_GAP]
    second = near[0] if near else kept[1]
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
    if len(kept) < MIN_FLY_MULTI:                      # v3.1: too few fly-overs for extra searches to add evidence
        print(f"{len(kept)} fly-overs (< {MIN_FLY_MULTI}): primary search only")
        pairs = []
    pairs.sort(key=lambda p: -(strength[id(p[0])] + strength[id(p[1])]))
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
                       "note": f"pick_events.py v3: search {k} of the recording {a.name}"}, fh, indent=1)
        searches.append({"dir": f"S{k}", "events": [e["_name"] for e in ev]})
    flyovers = [{"name": e["_name"], "fit": f"{e['_name']}.json", "t": round(e["fit"]["t_cpa_rx"], 1),
                 "z": round(e["_z"], 1)} for e in sorted(kept, key=lambda e: e["fit"]["t_cpa_rx"])]
    cfg = {"name": a.name, **base, "events": ["E1.json", "E2.json"], "holdouts": hol,
           "holdout_s": [h["t"] for h in hol], "flyovers": flyovers, "searches": searches,
           "note": "picked by pick_events.py v3.1 (fixed rule)"}
    cfg = {k: cfg[k] for k in ("name", "date", "rec_len", "spec", "clock", "events", "holdouts", "holdout_s",
                               "flyovers", "searches", "detections", "note") if k in cfg}
    with open(rec / "config.json", "w") as fh:
        json.dump(cfg, fh, indent=1)
    guarded("candidates.json", write_candidates, "picked")      # v3.2 PR-2: with the names E1, H1, ...
    print(f"search events: {[round(e['fit']['t_cpa_rx'], 1) for e in search]} s; hold-outs: {cfg['holdout_s']} s")
    for s_ in searches[1:]:
        print(f"search {s_['dir']}: {' + '.join(s_['events'])}")
    print(f"wrote {rec / 'config.json'}")


if __name__ == "__main__":
    main()
