"""Dev harness: run the dev clips in every mode, blind, then grade them from a truth file kept outside git.

The clips and modes are in dev/clips.json (truth-free): Oyster Bay hand-picked (recordings/oyster_bay) and
automatic (recordings/oyster_bay_auto), and TS01-TS06, each with no start time (mode A, "none") and with the start
given to tau = 3, 15 and 60 s. 60 s only means something once v3.2's mode C exists; v3.1 just widens its clock
filter. The start a clock mode gives is set by its "start" in clips.json, from DEV_TRUTH's start T: tau3 gives T
(as the TS02-TS06 known-start dev runs did), tau15 gives T + 10 s (a fixed offset inside the tolerance), tau60 gives
T floored to the minute (offset 0 to -59 s). run.json records the offset given (seconds, never the time). Every
run is blind:
- the pipeline (run.sh, unchanged) runs on a COPY of the recording under DEV_OUT, outside git, without its answer
  key, with ANSWER_KEY pointing at a file that does not exist, and with DEV_TRUTH, ANSWER_KEY_FILE and the clock
  and spectrogram overrides removed from its environment;
- a clock mode adds "clock": {rec_start_utc, tol_s} to the copy's config.json and every S<k>/config.json, the same
  entry pick_events.py --start-utc writes (the start comes from DEV_TRUTH, so clock modes need it);
- the reports' MathJax and map tiles, and the terrain tiles, come from one DEV_CACHE that every run shares;
- TS01 and TS04 have no committed v3.1 pick: pick_events.py re-picks them from test-suite/clips/TS0x.flac into
  REC_ROOT = DEV_OUT/picks (outside the tree), once, with no clock (the clock does not change the picker's choice);
- committed recordings get their spectrograms and boxes from dev/prepare.py (the picker's own afg commands).

Grading comes afterwards, from DEV_TRUTH: a JSON file outside the repository, {clip id: entry}, entry =
  {"lat": deg, "lon": deg, "rec_start_utc": UTC s, "pair": [hex1, hex2], "heard": [{"t": s, "type": str, "v": m/s,
   "d": m}, ...]}
(pair: the planes of the primary search's E1 and E2, in that order; heard: every pass audible in the recording,
t = closest approach in recording seconds). Per run, into DEV_OUT/metrics.json:
- picker recall: heard passes with a kept fit within HOLD_TOL = 15 s (the pipeline's own match rule); precision:
  kept fits with a heard pass within 15 s;
- where the true pair got to: step 2 kept, step 3 kept, coarse rank, fine rank (traced-curve-consistent
  hypotheses), step 5 candidate, finalist;
- verdict, finalist count, E[others], error (km) and clock error (s) of the reported answer.
A step 5 that finds no finalist ("VERDICT: not located: no candidate reproduces the traced curves") writes no
holdout.json; that is a verdict (status done, 0 finalists), not a failure.
DEV_OUT/summary.txt is the full table (it stays in DEV_OUT: with a logged finalist start, its clock error gives the
true start back); DEV_OUT/summary_pr.txt holds only what may be committed or pasted into a PR: verdict, finalist
count, E[others] and error distance.
Without DEV_TRUTH the harness still runs mode A and reports verdicts only. DEV_TRUTH and DEV_OUT are refused if they
resolve inside the repository, and DEV_TRUTH is refused if it holds a clip id outside the dev set.
dev/golden.py's hashes of every output are written to DEV_OUT/golden.json at the end.

    DEV_OUT=/outside/dev-out WALK_DATA=/path/with/adsb [DEV_TRUTH=/outside/truth.json] \\
        python dev/regress.py [--clips TS02,TS03] [--modes none,tau3] [--force] [--rebuild] [--grade-only] [--list]

WALK_DATA (or FLYLOC_DATA) is the folder that already holds the ADS-B day (adsb/...), the region cache and the type
table; runs read it and write their own outputs to DEV_OUT/runs/<clip>/<mode>/. DEV_CACHE (default DEV_OUT/cache)
holds the terrain tiles, map tiles and MathJax every run shares. A finished run (done or stopped) is not repeated
unless --force, which also re-picks TS01/TS04; a failed one (perhaps a passing fetch failure) is run again on the
next invocation. --rebuild makes dev/prepare.py rebuild the spectrograms instead of reusing work/'s.
dev/determinism.sh runs the matrix twice (PYTHONHASHSEED 1 and 2) and compares the golden hashes.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
US = HERE.parent
REPO = US.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(US))

# HOLD_TOL (s): a heard pass and a kept fit are the same pass within this (step 5's match rule). Both come from
# settings.py, which does no I/O (v3.2 PR-3; common.py is not imported: it reads a config at import)
from settings import CONUS, HOLD_TOL

WRONG_KM = 5.0                     # PLAN_v3.2.md: a "located" farther off than this is a confident wrong answer
# Never passed to a dev run: the custody variables, and every override of what v3.1 reads by default
STRIP_ENV = ("DEV_TRUTH", "ANSWER_KEY_FILE", "ANSWER_KEY", "START_UTC", "CLOCK_TOL", "SPEC", "RECORDING",
             "SCORE_STEADY", "REC_ROOT", "EVENT_EXEMPT_S", "INPUTS", "INPUTS_MODE",
             "KC_DECOY",                 # v3.2: no K/C run (or decoy run) here
             "STEP4_PRUNE")              # PR #16: changes the fine pass's pairs (STEP4_MODE / _WORKERS pass through)
STRIP_PREFIX = ("QUIET_", "HEARD_")    # with EVENT_EXEMPT_S, the names of common.frozen_overrides()


def load_clips(path=HERE / "clips.json"):
    d = json.loads(Path(path).read_text())
    return d["clips"], d["modes"]


# ---- custody ------------------------------------------------------------------------------------------------

def inside_repo(path):
    p = Path(path).expanduser().resolve()
    return p == REPO or REPO in p.parents


def refuse_inside(path, what):
    if inside_repo(path):
        raise SystemExit(f"regress: {what} resolves inside the repository ({Path(path).expanduser().resolve()}); "
                         "keep it outside git")
    return Path(path).expanduser().resolve()


def _utc(x):
    if isinstance(x, (int, float)):
        return float(x)
    import numpy as np
    return np.datetime64(str(x).rstrip("Z"), "ms").astype("int64") / 1000.0


def load_truth(path, ids):
    """DEV_TRUTH, checked: outside the repository, dev clips only, every entry with a site and a start time."""
    p = refuse_inside(path, "DEV_TRUTH")
    d = json.loads(p.read_text())
    if not isinstance(d, dict):
        raise SystemExit("regress: DEV_TRUTH must be a JSON object {clip id: entry}")
    extra = sorted(set(d) - set(ids))
    if extra:
        raise SystemExit(f"regress: DEV_TRUTH holds clip ids outside the dev set ({', '.join(extra)}); refusing. "
                         "It may hold only the clips of dev/clips.json")
    out = {}
    for k, e in d.items():
        miss = [f for f in ("lat", "lon", "rec_start_utc") if f not in e]
        if miss:
            raise SystemExit(f"regress: DEV_TRUTH {k} lacks {', '.join(miss)}")
        out[k] = dict(e, lat=float(e["lat"]), lon=float(e["lon"]), rec_start_utc=_utc(e["rec_start_utc"]),
                      pair=[str(x) for x in e.get("pair", [])], heard=list(e.get("heard", [])))
    return out


def clean_env(extra):
    env = {k: v for k, v in os.environ.items() if k not in STRIP_ENV and not k.startswith(STRIP_PREFIX)}
    env.update({k: str(v) for k, v in extra.items()})
    return env


# ---- recordings ---------------------------------------------------------------------------------------------

def copy_recording(src, dst):
    """The picker's files only: no answer key, no old results."""
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("answer_key.json", "results*", "__pycache__"))
    return dst


def configs(rec):
    return [rec / "config.json"] + sorted(rec.glob("S*/config.json"))


def set_clock(rec, start=None, tol=None):
    """Mode A: no clock entry. A clock mode: clock = {rec_start_utc, tol_s} in config.json and every S<k>/config.json
    (pick_events.py --start-utc writes the same entry, plus the given text)."""
    for p in configs(rec):
        cfg = json.loads(p.read_text())
        cfg.pop("clock", None)
        if start is not None:
            cfg["clock"] = {"rec_start_utc": float(start), "tol_s": float(tol)}
        p.write_text(json.dumps(cfg, indent=1))


def kept_fits(rec):
    """(name, heard-closest time in s) of every fly-over the picker kept, as step 5's flyovers() lists them."""
    cfg = json.loads((rec / "config.json").read_text())
    if cfg.get("flyovers"):
        return [(f["name"], float(f["t"])) for f in cfg["flyovers"]]
    out = []
    for p in cfg["events"]:
        e = json.loads((rec / p).read_text())
        out.append((p.rsplit(".", 1)[0], float(e["fit"]["t_cpa_rx"])))
    hol = cfg.get("holdouts") or [{"t": float(x)} for x in cfg.get("holdout_s", [])]
    out += [((h.get("fit") or f"H{k + 1}").rsplit(".", 1)[0], float(h["t"])) for k, h in enumerate(hol)]
    return out


def last_line(path):
    try:
        lines = [ln.strip() for ln in Path(path).read_text(errors="replace").splitlines() if ln.strip()]
    except OSError:
        return ""
    return lines[-1] if lines else ""


# ---- grading ------------------------------------------------------------------------------------------------

def haversine_km(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * 6371.0088 * math.asin(min(1.0, math.sqrt(a)))


def picker_scores(kept_t, heard_t, tol=HOLD_TOL):
    """Recall (heard passes with a kept fit within tol) and precision (kept fits with a heard pass within tol)."""
    hit_h = [any(abs(k - h) <= tol for k in kept_t) for h in heard_t]
    hit_k = [any(abs(k - h) <= tol for h in heard_t) for k in kept_t]
    return {"heard": len(heard_t), "kept": len(kept_t),
            "recall": sum(hit_h) / len(hit_h) if hit_h else None,
            "precision": sum(hit_k) / len(hit_k) if hit_k else None,
            "missed_t": [h for h, ok in zip(heard_t, hit_h) if not ok],
            "unmatched_kept_t": [k for k, ok in zip(kept_t, hit_k) if not ok]}


def _consistent(ranked):
    return [r for r in ranked if r["trace_check"]["consistent"] is not False]


def pair_stage(work, icao, pair):
    """Where the true pair (E1's plane, E2's plane) got to in the primary search, as step 4's grading reports it."""
    import numpy as np
    out = {"step2": None, "step3": None, "coarse_rank": None, "n_scored": None, "fine_rank": None,
           "step5_candidate": None, "finalist": None, "order": "as given"}
    if len(pair) != 2:
        return out

    icao = np.char.lower(np.asarray(icao).astype(str))       # ICAO addresses compared without case, everywhere
    pair = [str(x).lower() for x in pair]
    same = lambda r: [str(r["hex1"]).lower(), str(r["hex2"]).lower()] == list(pair)

    def rows(path, p):
        if not path.exists():
            return None
        with np.load(path) as Q:
            return np.flatnonzero((icao[Q["row_a"]] == p[0]) & (icao[Q["row_b"]] == p[1]))

    in2 = rows(work / "pairs.npz", pair)
    if in2 is not None and not in2.size and rows(work / "pairs.npz", pair[::-1]).size:
        pair, out["order"] = pair[::-1], "reversed"       # the key's order is E2, E1: grade the pair either way
        in2 = rows(work / "pairs.npz", pair)
    in3 = rows(work / "pairs_quiet.npz", pair)
    out["step2"] = None if in2 is None else bool(in2.size)
    out["step3"] = None if in3 is None else bool(in3.size)
    if in3 is not None and in3.size and (work / "coarse.npz").exists():
        with np.load(work / "coarse.npz") as Z:
            order = Z["order"]
        out["coarse_rank"], out["n_scored"] = int(np.flatnonzero(order == in3[0])[0]) + 1, int(order.size)
    if (work / "ranked.json").exists():
        cons = _consistent(json.loads((work / "ranked.json").read_text()))
        fin = [i for i, r in enumerate(cons) if same(r)]
        out["fine_rank"] = fin[0] + 1 if fin else None
    if (work / "holdout.json").exists():
        H = json.loads((work / "holdout.json").read_text())
        cands = H.get("candidates", [])
        idx = [i for i, r in enumerate(cands) if same(r)]
        out["step5_candidate"] = bool(idx)
        out["finalist"] = any(i in H.get("finalists", []) for i in idx)
    return out


NO_FINALIST = "VERDICT: not located: no candidate reproduces the traced curves"   # step5_holdout.py, early return


def outcome(work, log=None):
    """Verdict, finalists and E[others] from step 5's holdout.json (None when step 5 did not finish). Step 5 writes
    no holdout.json when no search has a finalist: then its log's VERDICT line is the verdict, with 0 finalists."""
    p = work / "holdout.json"
    if not p.exists():
        try:
            text = Path(log).read_text(errors="replace") if log else ""
        except OSError:
            text = ""
        lines = text.splitlines()
        if NO_FINALIST in lines and "Traceback" not in text:
            return {"verdict": NO_FINALIST[len("VERDICT: "):], "n_finalists": 0, "e_others": None,
                    "best_p_luck": None, "finalists": [], "n_candidates": 0}
        return None
    H = json.loads(p.read_text())
    fin = [H["candidates"][i] for i in H.get("finalists", [])]
    return {"verdict": H["verdict"], "n_finalists": len(fin), "e_others": H.get("expected_chance_others"),
            "best_p_luck": H.get("best_p_luck"), "finalists": fin, "n_candidates": len(H.get("candidates", []))}


def grade_run(man, truth, icao):
    """metrics.json entry of one run. Never holds a site or an aircraft: distances, ranks and rates only."""
    rd = Path(man["dir"])
    work = rd / "walk" / "us" / man["name"]
    m = {k: man.get(k) for k in ("clip", "mode", "tol_s", "given_offset_s", "status", "verdict", "seconds",
                                 "reports_ok")}
    o = outcome(work, rd / "walk" / f"{man['name']}.holdout.log") if man.get("status") == "done" else None
    if o:
        m.update(n_finalists=o["n_finalists"], e_others=o["e_others"], best_p_luck=o["best_p_luck"],
                 n_candidates=o["n_candidates"])
    if truth is None:
        return m
    rec = rd / "rec" / man["name"]
    if (rec / "config.json").exists():
        m["picker"] = picker_scores([t for _, t in kept_fits(rec)], [float(h["t"]) for h in truth.get("heard", [])])
    if o and o["finalists"]:
        a = o["finalists"][0]
        m["error_km"] = haversine_km(truth["lat"], truth["lon"], a["lat"], a["lon"])
        m["clock_err_s"] = float(a["rec_start_utc"]) - truth["rec_start_utc"]
        m["located_wrong"] = o["verdict"].startswith("located") and m["error_km"] > WRONG_KM
    if (work / "ranked.json").exists():
        cons = _consistent(json.loads((work / "ranked.json").read_text()))
        if cons:
            m["top_audio_error_km"] = haversine_km(truth["lat"], truth["lon"], cons[0]["lat"], cons[0]["lon"])
    if icao is not None and truth.get("pair"):
        m["true_pair"] = pair_stage(work, icao, truth["pair"])
    return m


def region_icao(data, date):
    """ICAO addresses of the day's region cache (only that array is read)."""
    import numpy as np
    os.environ["FLYLOC_DATA"] = str(data)
    sys.path.insert(0, str(REPO / "flyover-locate"))
    from flyloc import adsb
    p = adsb.cache_path(date, CONUS)
    if not p.exists():
        return None
    with np.load(p, allow_pickle=False) as z:
        return z["icao"]


def summary_pr_lines(metrics):
    """What may be committed or pasted into a PR (PLAN_v3.2.md, PR-1 "Effect"): per run, the verdict, the finalist
    count, E[others] and the error distance. Nothing else: no clock error, ranks or picker scores."""
    head = f"{'clip':16s} {'mode':6s} {'fin':>3s} {'E[oth]':>6s} {'err km':>8s} verdict"
    out = [head, "-" * len(head)]
    f = lambda x, fmt: (fmt % x) if isinstance(x, (int, float)) and x is not None else "-"
    for m in metrics:
        out.append(f"{m['clip']:16s} {m['mode']:6s} {f(m.get('n_finalists'), '%d'):>3s} "
                   f"{f(m.get('e_others'), '%.3f'):>6s} {f(m.get('error_km'), '%.2f'):>8s} "
                   f"{(m.get('verdict') or m.get('status') or '')[:70]}")
    return out


def summary_lines(metrics):
    """The full table (no sites, aircraft or times, but clock errors and ranks): it stays in DEV_OUT. A clock error
    next to a logged finalist start gives the true start back, so a PR gets summary_pr_lines instead."""
    head = f"{'clip':16s} {'mode':6s} {'fin':>3s} {'E[oth]':>6s} {'err km':>8s} {'clk s':>6s} {'rec':>4s} " \
           f"{'prec':>4s} {'true pair (s2 s3 coarse fine F)':32s} verdict"
    out = [head, "-" * len(head)]
    f = lambda x, fmt: (fmt % x) if isinstance(x, (int, float)) and x is not None else "-"
    for m in metrics:
        tp = m.get("true_pair") or {}
        yn = lambda x: "-" if x is None else ("y" if x else "n")
        stage = (f"{yn(tp.get('step2'))} {yn(tp.get('step3'))} {f(tp.get('coarse_rank'), '%d')} "
                 f"{f(tp.get('fine_rank'), '%d')} {yn(tp.get('finalist'))}") if tp else "-"
        pk = m.get("picker") or {}
        out.append(f"{m['clip']:16s} {m['mode']:6s} {f(m.get('n_finalists'), '%d'):>3s} "
                   f"{f(m.get('e_others'), '%.3f'):>6s} {f(m.get('error_km'), '%.2f'):>8s} "
                   f"{f(m.get('clock_err_s'), '%+.1f'):>6s} {f(pk.get('recall'), '%.2f'):>4s} "
                   f"{f(pk.get('precision'), '%.2f'):>4s} {stage:32s} "
                   f"{(m.get('verdict') or m.get('status') or '')[:70]}")
    return out


# ---- running ------------------------------------------------------------------------------------------------

def _link(target, link):
    target.mkdir(parents=True, exist_ok=True)
    link.parent.mkdir(parents=True, exist_ok=True)
    if not link.exists():
        link.symlink_to(target, target_is_directory=True)


def prepare_clip(clip, c, dev_out, py, rebuild=False):
    """dev/prepare.py for a committed recording: its spectrograms and boxes in work/, checked against the config
    (rebuild: the spectrograms too, not only when missing). The log names each spectrogram's SHA-256."""
    log = dev_out / "prepare" / f"{clip}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "w") as fh:
        rc = subprocess.run([py, "-u", str(HERE / "prepare.py"), clip, *(["--rebuild"] if rebuild else [])], cwd=US,
                            env=clean_env({}), stdout=fh, stderr=subprocess.STDOUT).returncode
    return rc == 0, log


def pin_type_table(data):
    """The aircraft type table in flyloc's data folder, fetched now if missing (not by the first run that needs it,
    partway through the matrix), and its SHA-256 printed; golden.json records it too."""
    p = Path(data) / "icao_aircraft_types2.json"
    if not p.exists():
        print(f"  type table missing in {data}: fetching it before the runs", flush=True)
        old = os.environ.get("FLYLOC_DATA")
        try:
            os.environ["FLYLOC_DATA"] = str(data)
            sys.path.insert(0, str(REPO / "flyover-locate"))
            from flyloc import adsb
            adsb.type_table()
        except Exception as e:                          # the runs fetch it themselves (or fail and say so)
            print(f"  could not fetch the type table ({type(e).__name__}: {e}); a run will try again", flush=True)
            return None
        finally:
            os.environ.pop("FLYLOC_DATA") if old is None else os.environ.__setitem__("FLYLOC_DATA", old)
    from golden import sha256_file
    sha = sha256_file(p)
    print(f"  type table {p.name}: sha256 {sha[:16]}", flush=True)
    return sha


def repick(clip, c, dev_out, py, force=False):
    """pick_events.py into DEV_OUT/picks (REC_ROOT), once per DEV_OUT (again with force). Returns (recording folder
    or None, reason)."""
    root = dev_out / "picks"
    rec = root / c["pick"]
    if force and rec.exists():
        shutil.rmtree(rec)
    if (rec / "config.json").exists():
        return rec, None
    root.mkdir(parents=True, exist_ok=True)
    log = root / f"{c['pick']}.pick.log"
    print(f"  re-picking {clip} as {c['pick']} (log {log})", flush=True)
    with open(log, "w") as fh:
        subprocess.run([py, "-u", str(US / "pick_events.py"), str(REPO / c["audio"]), "--name", c["pick"], "--date",
                        c["date"]], cwd=US, env=clean_env({"REC_ROOT": root}), stdout=fh, stderr=subprocess.STDOUT)
    if (rec / "config.json").exists():
        return rec, None
    return None, last_line(log) or "the picker wrote no config"


FINISHED = ("done", "stopped")      # not repeated without --force; "failed" (maybe a passing fetch) is retried


def finished(dev_out, clip, mode, also=()):
    """The finished run's manifest (status in FINISHED or also), or None."""
    p = dev_out / "runs" / clip / mode / "run.json"
    man = json.loads(p.read_text()) if p.exists() else None
    return man if man and man.get("status") in (*FINISHED, *also) else None


START_RULES = ("exact", "offset", "floor_minute")


def given_start(true_start, mode):
    """(start given to a clock mode, its offset from the truth in s) by the mode's "start" rule in clips.json."""
    rule = mode.get("start", "exact")
    if rule == "exact":
        given = float(true_start)
    elif rule == "offset":
        given = float(true_start) + float(mode["offset_s"])
    elif rule == "floor_minute":
        given = math.floor(float(true_start) / 60.0) * 60.0
    else:
        raise SystemExit(f"regress: clips.json mode start rule {rule!r} is not one of {', '.join(START_RULES)}")
    if abs(given - true_start) > float(mode["tol_s"]):
        raise SystemExit(f"regress: a {rule} start is {given - true_start:+.1f} s off, outside tol_s {mode['tol_s']}")
    return given, round(given - float(true_start), 3)


def run_one(clip, mode, c, tol, src, pick_reason, start, dev_out, data, cache, py, force, offset=None):
    """One blind run.sh run on a copy; returns its manifest (also written to its run.json). start: the start the
    clock mode gives (offset: how far that is from the truth, s)."""
    rd = dev_out / "runs" / clip / mode
    mpath = rd / "run.json"
    if not force and (man := finished(dev_out, clip, mode)):
        return man
    if rd.exists():
        shutil.rmtree(rd)
    rd.mkdir(parents=True)
    name = c.get("recording") or c["pick"]
    man = {"clip": clip, "mode": mode, "tol_s": tol, "name": name, "dir": str(rd), "date": c["date"],
           "audio": str(REPO / c["audio"]), "data": str(data), "cache": str(cache), "python": py,
           "spec": None, "status": None, "verdict": None, "seconds": None, "reports_ok": None,
           "given_offset_s": offset if tol is not None else None}
    if tol is not None and start is None:
        man.update(status="skipped", verdict="skipped: a clock mode needs the start time from DEV_TRUTH")
    elif src is None:
        man.update(status="stopped", verdict=f"picker stopped: {pick_reason}")
    if man["status"]:
        mpath.write_text(json.dumps(man, indent=1))
        return man
    rec = copy_recording(src, rd / "rec" / name)
    set_clock(rec, start if tol is not None else None, tol)
    cfg = json.loads((rec / "config.json").read_text())
    man["spec"] = str(REPO / cfg["spec"]) if cfg.get("spec") else None
    walk = rd / "walk"
    # terrain tiles: one cache for every run, as WALK_DATA/terrain (v3.2 PR-3, where common.Terrain caches them)
    # and as each WORK/terrain (v3.1's folder, which common.Terrain still reads first)
    _link(cache / "terrain", walk / "terrain")
    for sub in ["", *[p.parent.name for p in configs(rec)[1:]]]:
        _link(cache / "terrain", walk / "us" / name / sub / "terrain")
    _link(cache / "tiles", walk / "tiles")
    _link(cache / "vendor", walk / "vendor")                     # the reports' MathJax: fetched once, not per run
    no_key = rd / "no-answer-key.json"                           # must not exist: steps 4-5 then stay blind
    env = clean_env({"WALK_DATA": walk, "FLYLOC_DATA": data, "REC_ROOT": rd / "rec", "ANSWER_KEY": no_key,
                     "PYTHON": py, "PYTHONUNBUFFERED": "1"})
    t0 = time.time()
    with open(rd / "run.log", "w") as fh:
        rc = subprocess.run(["bash", str(US / "run.sh"), name, str(REPO / c["audio"]), c["date"]], cwd=US, env=env,
                            stdout=fh, stderr=subprocess.STDOUT).returncode
    if no_key.exists():
        raise SystemExit(f"regress: {no_key} appeared during the run: the run was not blind")
    man["seconds"] = round(time.time() - t0, 1)
    o = outcome(walk / "us" / name, walk / f"{name}.holdout.log")
    if o:
        man.update(status="done", verdict=o["verdict"], reports_ok=rc == 0)
    else:
        steps = [ln.split()[1] for ln in (rd / "run.log").read_text(errors="replace").splitlines()
                 if ln.startswith("===== ") and len(ln.split()) > 1]
        man.update(status="failed", verdict=f"failed at {steps[-1] if steps else 'start'} (exit {rc})")
    mpath.write_text(json.dumps(man, indent=1))
    return man


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--clips", help="comma-separated clip ids (default: all of dev/clips.json)")
    ap.add_argument("--modes", help="comma-separated modes (default: all)")
    ap.add_argument("--force", action="store_true", help="run again even when a run finished, and re-pick")
    ap.add_argument("--rebuild", action="store_true", help="dev/prepare.py rebuilds the spectrograms in work/")
    ap.add_argument("--grade-only", action="store_true", help="grade the runs already in DEV_OUT")
    ap.add_argument("--list", action="store_true", help="print the runs that would be made, and stop")
    ap.add_argument("--no-golden", action="store_true", help="do not write DEV_OUT/golden.json")
    a = ap.parse_args(argv)
    clips, modes = load_clips()
    sel_c = a.clips.split(",") if a.clips else list(clips)
    sel_m = a.modes.split(",") if a.modes else list(modes)
    bad = [x for x in sel_c if x not in clips] + [x for x in sel_m if x not in modes]
    if bad:
        ap.error(f"not in dev/clips.json: {', '.join(bad)}")
    if not os.environ.get("DEV_OUT"):
        ap.error("set DEV_OUT to a folder outside the repository")
    dev_out = refuse_inside(os.environ["DEV_OUT"], "DEV_OUT")
    cache = refuse_inside(os.environ.get("DEV_CACHE") or dev_out / "cache", "DEV_CACHE")
    truth_path = os.environ.get("DEV_TRUTH")
    truth = load_truth(truth_path, clips) if truth_path else None    # checked now, before hours of runs
    if a.list:
        for c in sel_c:
            for m in sel_m:
                need = modes[m]["tol_s"] is not None and not (truth and c in truth)
                print(f"{c:16s} {m:6s} {'(skipped: no start time without DEV_TRUTH)' if need else ''}")
        return 0
    # v3.2 PR-3: FLYOVER_DATA last, as common.data_dir and run.sh fall back to it
    data = os.environ.get("FLYLOC_DATA") or os.environ.get("WALK_DATA") or os.environ.get("FLYOVER_DATA")
    if not data:
        ap.error("set WALK_DATA (or FLYLOC_DATA or FLYOVER_DATA) to the folder that holds the ADS-B day and its "
                 "region cache")
    data = Path(data).expanduser().resolve()
    py = os.environ.get("PYTHON") or sys.executable
    dev_out.mkdir(parents=True, exist_ok=True)
    if not a.grade_only:
        pin_type_table(data)
    mans = []
    for clip in sel_c:
        c = clips[clip]
        if a.grade_only:
            mans += [json.loads((dev_out / "runs" / clip / m / "run.json").read_text()) for m in sel_m
                     if (dev_out / "runs" / clip / m / "run.json").exists()]
            continue
        src, reason = None, None
        also = () if truth else ("skipped",)           # without DEV_TRUTH a clock mode stays skipped: finished
        if not a.force and all(finished(dev_out, clip, m, also) for m in sel_m):
            pass                                        # every run of this clip is finished: nothing to prepare
        elif c.get("recording"):
            src = US / "recordings" / c["recording"]
            ok, log = prepare_clip(clip, c, dev_out, py, a.rebuild)
            if not ok:                                  # carry on: the run records what that changes
                print(f"  {clip}: dev/prepare.py failed or found a difference from the committed config "
                      f"({last_line(log)[:120]}); see {log}", flush=True)
        else:
            src, reason = repick(clip, c, dev_out, py, a.force)
        for m in sel_m:
            tol = modes[m]["tol_s"]
            start = offset = None
            if tol is not None and truth and clip in truth:
                start, offset = given_start(truth[clip]["rec_start_utc"], modes[m])
            print(f"===== {clip} {m} {time.strftime('%H:%M:%S')}", flush=True)
            man = run_one(clip, m, c, tol, src, reason, start, dev_out, data, cache, py, a.force, offset)
            print(f"  {man['status']}: {man['verdict']}" + (f" ({man['seconds']:.0f} s)" if man["seconds"] else ""),
                  flush=True)
            mans.append(man)
    truth = load_truth(truth_path, clips) if truth_path else None
    icao = {}
    metrics = []
    for man in mans:
        t = truth.get(man["clip"]) if truth else None
        if t is not None and man["date"] not in icao:
            icao[man["date"]] = region_icao(data, man["date"])
        metrics.append(grade_run(man, t, icao.get(man["date"])))
    (dev_out / "metrics.json").write_text(json.dumps({"graded": truth is not None, "hold_tol_s": HOLD_TOL,
                                                      "runs": metrics}, indent=1))
    lines = summary_lines(metrics)
    (dev_out / "summary.txt").write_text("\n".join(lines) + "\n")
    (dev_out / "summary_pr.txt").write_text("\n".join(summary_pr_lines(metrics)) + "\n")
    print("\n" + "\n".join(lines))
    print(f"\nfor a PR: {dev_out / 'summary_pr.txt'} (summary.txt and metrics.json stay in DEV_OUT)")
    print(f"\nmetrics: {dev_out / 'metrics.json'}" + ("" if truth else " (no DEV_TRUTH: verdicts only)"))
    if not a.no_golden and not a.grade_only:
        from golden import record_dev_out
        g = record_dev_out(dev_out)
        (dev_out / "golden.json").write_text(json.dumps(g, indent=1, sort_keys=True))
        print(f"golden hashes: {dev_out / 'golden.json'} ({len(g['runs'])} runs)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
