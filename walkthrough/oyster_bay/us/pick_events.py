"""Step 0: measure the fly-overs of a recording automatically, by a fixed rule (no hand-picked boxes).

1. Spectrograms with afg: the default one (tracing and scoring) and one with --local-hz 20 (detection).
2. afg detect --steady 20 on the second; candidate fly-overs in order of detection strength.
3. Each falling candidate (up to MAX_TRY) is traced inside its detect box (afg trace --steady 20 on the
   default spectrogram) and fitted (afg fit). It is kept when the straight-pass fit is a fly-over:
   not flagged implausible, residual <= 1 % of the pitch (doppler-locate: real passes <= 0.5 %, junk
   >= 1.2 %), speed 30-160 m/s, closest distance 150 m-15 km, at least 25 traced points.
4. A kept candidate within 60 s (heard closest) of a stronger kept one is the same pass (another
   harmonic or tone) and is dropped.
5. The two strongest kept fly-overs are the search events, in time order; the rest are hold-outs
   (their heard-closest times).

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


sys.path.insert(0, str(CLI.parent))
import afg_cli  # noqa: E402
from afg import audio  # noqa: E402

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
    boxes = sorted(json.load(open(work / f"{a.name}.boxes.json")), key=lambda e: -e["score_z"])
    diag = json.load(open(work / f"{a.name}.boxes.diag.json"))
    print(f"{len(boxes)} detected boxes (status {diag.get('status')}); trying the {MAX_TRY} strongest falling ones")
    kept = []
    for i, b in enumerate([b for b in boxes if b["trend"] == "descending"][:MAX_TRY]):
        tag = f"c{i + 1}"
        csv, js = work / f"{a.name}.{tag}.csv", work / f"{a.name}.{tag}.json"
        try:
            afg("trace", spec, "--steady", 20, "--out", csv, "--t0", b["t0"], "--t1", b["t1"], "--fmin", b["fmin"],
                "--fmax", b["fmax"])
            afg("fit", csv, "--out", js, "--name", tag)
        except RuntimeError as e:
            print(f"  {tag} {b['core_t0']:.0f}-{b['core_t1']:.0f} s: {str(e).splitlines()[-1][:120]}")
            continue
        e = json.load(open(js))
        f = e["fit"]
        n = sum(1 for ln in open(csv) if ln[:1] not in "#t" and ln.strip())
        why = []
        if e.get("implausible"):
            why.append("implausible")
        if f["rms_hz"] > 0.01 * f["f0"]:
            why.append(f"residual {f['rms_hz'] / f['f0'] * 100:.1f} %")
        if not 30 <= f["v"] <= 160:
            why.append(f"speed {f['v']:.0f} m/s")
        if not 150 <= f["d"] <= 15000:
            why.append(f"distance {f['d']:.0f} m")
        if n < 25:
            why.append(f"{n} points")
        if not why and any(abs(f["t_cpa_rx"] - k["fit"]["t_cpa_rx"]) < 60 for k in kept):
            why.append("same pass as a stronger one")
        print(f"  {tag} box {b['core_t0']:.0f}-{b['core_t1']:.0f} s, z {b['score_z']:.0f}: heard closest "
              f"{f['t_cpa_rx']:.1f} s, {f['v']:.0f} m/s, {f['d']:.0f} m, f0 {f['f0']:.1f} Hz, residual "
              f"{f['rms_hz']:.2f} Hz -> {'KEEP' if not why else 'drop (' + ', '.join(why) + ')'}")
        if not why:
            e["_csv"], e["_tag"] = str(csv), tag
            kept.append(e)
    if len(kept) < 2:
        raise SystemExit(f"only {len(kept)} usable fly-over(s): two are needed to search without a known clock")
    search = sorted(kept[:2], key=lambda e: e["fit"]["t_cpa_rx"])
    for k, e in enumerate(search, 1):
        shutil.copy(e["_csv"], rec / f"E{k}.csv")
        e = {x: v for x, v in e.items() if not x.startswith("_")}
        e["trace_csv"], e["name"] = f"E{k}.csv", f"E{k}"
        json.dump(e, open(rec / f"E{k}.json", "w"), indent=1)
    with np.load(spec) as z:
        dur = float(z["duration"])
    cfg = {"name": a.name, "date": a.date, "rec_len": round(dur, 1), "spec": os.path.relpath(spec, REPO),
           "events": ["E1.json", "E2.json"], "holdout_s": [round(e["fit"]["t_cpa_rx"], 1) for e in kept[2:]],
           "note": "picked by pick_events.py (fixed rule)"}
    json.dump(cfg, open(rec / "config.json", "w"), indent=1)
    print(f"search events: {[round(e['fit']['t_cpa_rx'], 1) for e in search]} s; hold-outs: {cfg['holdout_s']} s")
    print(f"wrote {rec / 'config.json'}")


if __name__ == "__main__":
    main()
