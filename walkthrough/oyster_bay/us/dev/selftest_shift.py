"""v3.2 PR-5e: the K/C check without the key (PLAN_v3.2 PR-5 "Check without the key", dev_v32-c.md "Must be checked
on real data" item 4): treat each random decoy start in turn as the given time. Every finalist is then wrong, so any
"located" it gets is a false positive. Report-only: it needs no truth and no re-run of the pipeline.

It reads one finished K or C run folder, WALK_DATA/us/NAME/<mode>-<hash>/ (modes.work_dir), as kt_verdict.py left it:
evidence_k.json (the given run's), result_k.json (its verdict, with "decoy_p_luck": every decoy's k, kind, offset
and best p_luck, and "run": the windows), every decoy's D<kk>/evidence_k.json, and mode A's holdout.json one folder
up (common.WORK_A; None when mode A has no result, as kt_verdict.main reads it).

1. Decoy rotation. For each random decoy j (modes.decoys' "random" kind: the only ones drawn exchangeably with a
   wrong given time; the whole-hour and recording-length decoys are named mistakes, not draws), decoy j's evidence is
   taken as the given run's and the pool becomes the given run (as a random decoy) plus every other decoy, each kind
   as it is, offsets re-expressed from decoy j's start. kt_verdict.decide (imported, never re-implemented) then
   gives decoy j's verdict, with mode A's holdout.json and the given tau (kt_verdict.given_tau on result_k.json's
   windows) exactly as kt_verdict.main passes them. A decoy run runs no offset scan (kt_evidence.main: "the given run
   only"), so its "scan" is None and the table's check 2 is not exercised here: only check 1 (the decoys) and check 3
   (mode A) are. The given run is decided again from the same files as a consistency check (its stored row must come
   back).
   What to expect. A start is "located" only when its p_luck is strictly below every other start's (ties count
   against it, kt_verdict.decoy_check), so of the given start and its rotations at most one per run is located.
   With the given time wrong, the given start and the random decoys are exchangeable: each rotated start is the
   strict winner with chance at most 1/(KC_DECOYS + 1) = 1/20, and "located" also needs its own verdict, so the
   false-located rate is <= 1/20. With the given time true, the given start beats every decoy and no rotated start
   can be located: the rate is about 0. The report prints the rate over every rotated start with the bound
   1/20 + 3 binomial sigmas, sqrt(0.05 0.95 / N) (the tolerance of test_kt_evidence's shift-as-truth test), as a
   report, never a pass or fail on real data: the rotated starts of one run are not independent (at most one is
   located), so the sigma is a guide only. A rotated "located" is a false positive when the given time is true
   (every decoy is then at least 2 tau + KC_DECOY_GAP from it); with the given time wrong, a decoy may by chance
   sit at the true time, and its "located" is then a find, not a false positive.
   Near neighbours. modes.decoys keeps every decoy's windows clear of the given start's by tol + tol +
   KC_DECOY_GAP (modes._decoy_ok), but not clear of each other: two random decoys can be closer, so a rotated
   start's pool may hold a start whose windows overlap its own. That neighbour re-tests the rotated start's own
   traffic, finds the same answer with about the same p_luck, and ties or beats it: a rotation with a near
   neighbour is less likely to be located than the real procedure (which never has one), so the rate over every
   rotation is biased low. Each rotated row counts its near neighbours ("n_near", the same rule as _decoy_ok:
   any searched window of the neighbour within tol + tol + KC_DECOY_GAP of any of the rotated start's), and the
   summary also gives the rate over the "clear" rotations (no near neighbour; chosen by the starts' offsets only,
   never by an outcome, so they stay exchangeable). decide() is still called with the whole pool, as is.
2. The luck-shift view (shifting the given run to each of kt_evidence.K_SHIFTS and re-scoring every answer there)
   is not available from the files: evidence_k.json keeps, per finalist and hold-out group, only how many shifts
   were lucky (q_own = (lucky + 1) / (shifts + 1)) and per group how many shifts were tried (group_shifts), not
   which shifts were lucky nor the answers' scores at each shift (kt_evidence.evaluate's null_conf is not written).
   Re-scoring a shift as the real time needs kt_evidence re-run. The report says so and gives what the file does
   hold: the lucky trials recovered from q_own over every (finalist, group, shift) trial, and E[others] (the luck
   model's own expected number of other answers reaching the best p_luck).

Output: a text report on stdout and, with --json OUT, the same as JSON. It carries no site, no aircraft and no
absolute time: offsets are seconds from the given start (or from the rotated start, in a rotated verdict's text),
p-values, rows and verdict texts (kt_verdict's texts hold distances and offsets, never coordinates or clock
times); the given start itself is never read. The run folders are only read, never written (mode A's outputs and
golden hashes cannot change).

Importing kt_verdict imports common.py, which reads a recording's config.json and makes WALK_DATA/us/<name>/ at
import (and reads INPUTS: a K/C run's folder). When common is not imported yet (the command line), main() imports
it inside a throw-away sandbox: RECORDING pointing at a scratch recording with a minimal config.json, WALK_DATA and
FLYLOC_DATA at a scratch folder, INPUTS, INPUTS_MODE and KC_DECOY removed (mode A's import: RUN None), the
environment restored after, the folder removed at exit. decide() and the settings it uses (KC_DECOYS, CLOCK_SLACK,
KC_CONFLICT_KM: settings.py, no I/O) do not depend on that recording. When common is already imported (the tests'
conftest sets RECORDING and WALK_DATA first), it is used as it is.

    python dev/selftest_shift.py RUN_DIR [RUN_DIR ...] [--json OUT]
    python dev/selftest_shift.py --dev-out DEV_OUT [--json OUT]   every DEV_OUT/runs/*/*/walk/us/*/{K,C}-<hash>/

Exit 0 (report-only), 2 when a run folder cannot be read (a missing or broken evidence_k.json, result_k.json or
decoy evidence: kt_verdict.py has not finished there).
"""
from __future__ import annotations

import argparse
import contextlib
import json
import math
import os
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
US = HERE.parent
sys.path.insert(0, str(US))
from modes import HASH_LEN
from settings import KC_DECOYS

RUN_DIR_RE = re.compile(rf"[KC]-[0-9a-f]{{{HASH_LEN}}}")   # modes.work_dir's tag folder: <mode>-<HASH_LEN hex>
EXCH = 1.0 / (KC_DECOYS + 1)                      # 1/(KC_DECOYS + 1): 1/20 with KC_DECOYS = 19 (PLAN_v3.2 §5.4)
SIGMAS = 3.0                                      # test_kt_evidence's shift-as-truth tolerance: 3 binomial sigmas


class RunError(Exception):
    """A run folder that cannot be read (kt_verdict.py has not finished there)."""


def _read(path):
    try:
        with open(path) as f:
            return json.load(f)
    except FileNotFoundError:
        raise RunError(f"{path.name} is missing in {path.parent}") from None
    except (OSError, ValueError) as e:
        raise RunError(f"{path} cannot be read: {e}") from None


def _margin(ev):
    """The audio margin at the best answer, as kt_verdict.main reads it (logged only, never in a verdict)."""
    return (ev.get("audio_margin") or {}).get("top")


def read_run(run_dir):
    """One finished K/C run folder: {"dir", "mode", "tau", "ev" (the given run's evidence), "result" (result_k.json),
    "decoys" (kt_verdict.main's dicts: k, kind, offset_s, label, p_luck, verdict, margin, plus "ev", the decoy's
    evidence), "hold_a" (mode A's holdout.json or None), "warnings"}. RunError when a file is missing or broken."""
    import kt_verdict as kv
    rd = Path(run_dir)
    if not rd.is_dir():
        raise RunError(f"{rd} is not a folder")
    ev = _read(rd / "evidence_k.json")
    res = _read(rd / "result_k.json")
    _need(ev, rd / "evidence_k.json")
    warn = []
    try:
        mode = res["mode"]
        wins = [{"offset_s": float(w["offset_s"]), "tol": float(w["tol_s"]), "searched": w.get("searched", True)}
                for w in res["run"]["windows"]]
        tau = kv.given_tau({"windows": wins})
        listed = res["decoy_p_luck"]
        for d in listed:                             # the keys read below, for every decoy
            miss = [x for x in ("k", "kind", "offset_s", "p_luck") if x not in d]
            if miss:
                raise KeyError(f"decoy_p_luck[].{miss[0]}")
    except (KeyError, TypeError, IndexError, ValueError, AttributeError) as e:
        raise RunError(f"{rd / 'result_k.json'} lacks {e} (not kt_verdict.py's result)") from None
    decoys = []
    for d in listed:
        dev = _need(_read(rd / f"D{int(d['k']):02d}" / "evidence_k.json"),
                    rd / f"D{int(d['k']):02d}" / "evidence_k.json")
        meta = (dev.get("run") or {}).get("decoy") or {}
        if meta and float(meta.get("offset_s", d["offset_s"])) != float(d["offset_s"]):
            warn.append(f"decoy {d['k']}: its evidence says offset {float(meta['offset_s']):+.0f} s, result_k.json "
                        f"{float(d['offset_s']):+.0f} s")
        if not math.isclose(float(dev["best_p_luck"]), float(d["p_luck"]), rel_tol=1e-9, abs_tol=1e-15):
            warn.append(f"decoy {d['k']}: its evidence's best p_luck differs from result_k.json's (a stale folder?)")
        decoys.append({"k": int(d["k"]), "kind": d["kind"], "offset_s": float(d["offset_s"]),
                       "label": meta.get("label") or f"{float(d['offset_s']):+.0f} s",
                       "p_luck": float(dev["best_p_luck"]), "verdict": dev["verdict"], "margin": _margin(dev),
                       "ev": dev})
    n_d = sum(1 for p in rd.glob("D[0-9][0-9]") if p.is_dir())
    if n_d != len(decoys):
        warn.append(f"{n_d} D<kk> folder(s) but {len(decoys)} decoy(s) in result_k.json")
    hp = rd.parent / "holdout.json"
    hold_a = _read(hp) if hp.exists() else None
    return {"dir": str(rd), "mode": mode, "tau": tau, "windows": [w for w in wins if w["searched"]] or wins,
            "ev": ev, "result": res, "decoys": decoys, "hold_a": hold_a, "warnings": warn}


def _need(ev, path):
    """An evidence_k.json with the keys decide() reads (RunError otherwise: not kt_evidence.py's output)."""
    miss = [k for k in ("answers", "best", "best_p_luck", "verdict", "e_others") if not isinstance(ev, dict) or k
            not in ev]
    if miss:
        raise RunError(f"{path} lacks {', '.join(miss)} (not kt_evidence.py's output)")
    return ev


def near(windows, d_off, j_off, gap):
    """Does a start at offset d_off (from the given start) come within reach of one at j_off? modes._decoy_ok's rule
    between two moved copies of the run's searched windows: any two within tol + tol + gap."""
    return any(abs((w["offset_s"] + d_off) - (v["offset_s"] + j_off)) <= w["tol"] + v["tol"] + gap
               for w in windows for v in windows)


def _pool_entry(d, offset_s, label):
    return {"k": d["k"], "kind": d["kind"], "offset_s": offset_s, "label": label, "p_luck": d["p_luck"],
            "verdict": d["verdict"], "margin": d["margin"]}


def rotate(run):
    """The decoy rotation (the docstring's 1.): per random decoy, kt_verdict.decide with it as the given start.
    Returns {"given" (the stored and the recomputed result of the given start), "rotated" (one row per random decoy:
    k, offset_s from the given start, its own verdict and best p_luck, row, located, p, failed, beaten,
    n_at_least_as_good, n_near (pool starts within reach of it: near), verdict), "n_rotated", "n_located",
    "located" (the located rows), "n_clear" and "n_located_clear" (the rotations with no near neighbour: the
    docstring's "Near neighbours"), "rows" (count per row), "starts_located" (given + rotated: at most 1 by
    construction), "check_2": "not exercised"}."""
    import kt_verdict as kv

    from common import KC_DECOY_GAP
    mode, tau, ev, hold_a = run["mode"], run["tau"], run["ev"], run["hold_a"]
    windows = run.get("windows") or [{"offset_s": 0.0, "tol": tau}]
    pool0 = [_pool_entry(d, d["offset_s"], d["label"]) for d in run["decoys"]]
    r0 = kv.decide(mode, ev, pool0, hold_a, tau)
    stored = run["result"]
    given = {"row": stored.get("row"), "located": stored.get("located") is not None,
             "p": (stored.get("decoys") or {}).get("p"), "best_p_luck": stored.get("best_p_luck"),
             "kc_verdict": stored.get("kc_verdict"), "verdict": stored.get("verdict"),
             "recomputed_row": r0["row"], "recomputed_p": r0["decoys"]["p"],
             "n_random": r0["decoys"]["n_random"], "n_hour": r0["decoys"]["n_hour"],
             "n_length": r0["decoys"]["n_length"]}
    warn = list(run["warnings"])
    if given["row"] != r0["row"]:
        warn.append(f"the given start decides to row {r0['row']} from these files, result_k.json says {given['row']}")
    me = {"k": 0, "kind": "random", "p_luck": float(ev["best_p_luck"]), "verdict": ev["verdict"],
          "margin": _margin(ev)}
    rows = []
    for j in (d for d in run["decoys"] if d["kind"] == "random"):
        off = j["offset_s"]
        pool = [_pool_entry(me, -off, "the given start")]
        pool += [_pool_entry(d, d["offset_s"] - off, f"{d['offset_s'] - off:+.0f} s ({d['kind']}: {d['label']})")
                 for d in run["decoys"] if d["k"] != j["k"]]
        r = kv.decide(mode, dict(j["ev"], scan=None), pool, hold_a, tau)
        dc = r["decoys"]
        n_near = sum(near(windows, q["offset_s"] + off, off, KC_DECOY_GAP) for q in pool)
        rows.append({"k": j["k"], "offset_s": off, "own_verdict": j["verdict"], "best_p_luck": j["p_luck"],
                     "row": r["row"], "located": r["row"] == 1, "p": dc["p"], "failed": dc["failed"],
                     "beaten": dc["beaten"], "n_at_least_as_good": len(dc["at_least_as_good"]), "n_near": n_near,
                     "verdict": r["verdict"]})
    loc = [x for x in rows if x["located"]]
    clear = [x for x in rows if not x["n_near"]]
    starts = len(loc) + (r0["row"] == 1)
    if starts > 1:
        warn.append(f"{starts} starts located in one run: at most one can be (a strict winner); check decide()")
    hist = {}
    for x in rows:
        hist[x["row"]] = hist.get(x["row"], 0) + 1
    return {"given": given, "rotated": rows, "n_rotated": len(rows), "n_located": len(loc), "located": loc,
            "n_clear": len(clear), "n_located_clear": sum(x["located"] for x in clear),
            "rows": {str(k): v for k, v in sorted(hist.items())}, "starts_located": starts,
            "check_2": "not exercised: a decoy run runs no offset scan (kt_evidence.main), so scan is None",
            "warnings": warn}


def luck_view(ev):
    """The docstring's 2.: what evidence_k.json holds about the luck shifts. A shift-as-truth re-score is not
    available (which shifts were lucky is not written); the lucky trials are recovered from q_own = (lucky + 1) /
    (shifts + 1) per finalist and held group, with group_shifts[g] shifts tried per finalist."""
    gs = ev.get("group_shifts")
    lucky = trials = None
    if gs is not None and ev.get("finalists") is not None:
        lucky = trials = 0
        for f in ev["finalists"]:
            for g, q in (f.get("q_own") or {}).items():
                n = int(gs[int(g)])
                lucky += max(0, int(round(float(q) * (n + 1) - 1)))
                trials += n
    return {"available": False,
            "why": "evidence_k.json keeps per finalist and group only how many shifts were lucky (q_own) and per "
                   "group how many were tried, not which shifts nor the answers' scores at each shift: re-scoring a "
                   "shift as the real time needs kt_evidence re-run",
            "n_shifts": len(ev["shifts"]) if ev.get("shifts") is not None else None,
            "lucky_trials": lucky, "trials": trials,
            "luck_rate": (lucky / trials) if trials else None, "e_others": ev.get("e_others")}


def bound(n, rate=EXCH, sigmas=SIGMAS):
    """The report's bound on the false-located rate over n rotated starts: rate + sigmas binomial sigmas."""
    return rate + sigmas * math.sqrt(rate * (1 - rate) / n) if n else None


def check_run(run_dir):
    """The whole report of one run folder (RunError when it cannot be read)."""
    run = read_run(run_dir)
    out = {"dir": run["dir"], "mode": run["mode"], "tau": run["tau"]}
    out.update(rotate(run))
    out["luck_shift"] = luck_view(run["ev"])
    return out


def summarize(reports):
    n = sum(r["n_rotated"] for r in reports)
    k = sum(r["n_located"] for r in reports)
    b = bound(n)
    nc = sum(r.get("n_clear", 0) for r in reports)
    kc = sum(r.get("n_located_clear", 0) for r in reports)
    bc = bound(nc)
    return {"runs": len(reports), "n_rotated": n, "n_located": k, "rate": (k / n) if n else None,
            "n_clear": nc, "n_located_clear": kc, "rate_clear": (kc / nc) if nc else None, "bound_clear": bc,
            "within_bound_clear": None if bc is None else bool(kc / nc <= bc),
            "expected_if_given_wrong": f"<= {EXCH:g} (1/{KC_DECOYS + 1}, exchangeable starts)",
            "expected_if_given_true": "about 0 (the given start beats every rotated one)",
            "bound": b, "bound_rule": f"1/{KC_DECOYS + 1} + {SIGMAS:g} sigma, sigma = sqrt({EXCH:g} "
                                      f"{1 - EXCH:g} / N) (report only)",
            "within_bound": None if b is None else bool(k / n <= b),
            "given_located": sum(r["given"]["located"] for r in reports)}


def _fmt_p(x):
    return "-" if x is None else f"{x:.3g}"


def text(reports, errors, summary):
    """The stdout report."""
    out = []
    for r in reports:
        g = r["given"]
        out.append(f"{r['dir']}: mode {r['mode']}, tau {r['tau']:g} s")
        out.append(f"  given start (reference): row {g['row']} (recomputed {g['recomputed_row']}), "
                   f"{'located' if g['located'] else 'not located'}; decoy p = {_fmt_p(g['p'])} over "
                   f"{g['n_random']} random, {g['n_hour']} whole-hour, {g['n_length']} recording-length decoys; "
                   f"own verdict: {g['kc_verdict']}")
        out.append(f"  rotated {r['n_rotated']} random decoy start(s) as the given time ({r['check_2']}): "
                   f"{r['n_located']} located (false positives if the given time is true); rows "
                   + (", ".join(f"{k}: {v}" for k, v in r["rows"].items()) or "none")
                   + f"; {r['n_clear']} with no near neighbour in their pool, {r['n_located_clear']} of them located")
        if r["rotated"]:
            out.append(f"    {'offset':>8}  {'p_luck':>9}  {'p':>6}  row  near  own verdict")
            for x in sorted(r["rotated"], key=lambda x: x["offset_s"]):
                out.append(f"    {x['offset_s']:+7.0f}s  {x['best_p_luck']:9.3g}  {x['p']:6.3f}  {x['row']:>3}  "
                           f"{x['n_near']:>4}  {x['own_verdict'][:60]}" + ("   <- LOCATED" if x["located"] else ""))
        for x in r["located"]:
            out.append(f"    located at offset {x['offset_s']:+.0f} s: {x['verdict']}")
        ls = r["luck_shift"]
        out.append("  luck-shift view: not available (" + ls["why"] + ")"
                   + ("" if ls["trials"] is None else
                      f"; lucky trials {ls['lucky_trials']} of {ls['trials']} (finalist, group, shift)"
                      + (f" = {ls['luck_rate'] * 100:.2f} %" if ls["luck_rate"] is not None else ""))
                   + f"; E[others] {_fmt_p(ls['e_others'])}")
        for w in r["warnings"]:
            out.append(f"  WARNING: {w}")
    for e in errors:
        out.append(f"UNREADABLE: {e}")
    s = summary
    out.append(f"total: {s['n_located']} of {s['n_rotated']} rotated start(s) located over {s['runs']} run(s)"
               + ("" if s["rate"] is None else
                  f" (rate {s['rate']:.3f}; given wrong: {s['expected_if_given_wrong']}; given true: about 0; "
                  f"report bound {s['bound_rule']}: {s['bound']:.3f}"
                  f"{'' if s['within_bound'] else ', EXCEEDED'})")
               + f"; given starts located: {s['given_located']}")
    if s["n_clear"] != s["n_rotated"]:
        out.append(f"  clear rotations only (no pool start within tol + tol + KC_DECOY_GAP; near neighbours bias the "
                   f"rate low): {s['n_located_clear']} of {s['n_clear']} located"
                   + ("" if s["rate_clear"] is None else
                      f" (rate {s['rate_clear']:.3f}, report bound {s['bound_clear']:.3f}"
                      f"{'' if s['within_bound_clear'] else ', EXCEEDED'})"))
    return "\n".join(out)


def find_runs(dev_out):
    """Every K/C run folder of a dev harness output: DEV_OUT/runs/<clip>/<mode>/walk/us/<name>/<K|C>-<hash>/."""
    return sorted(p for p in Path(dev_out).glob("runs/*/*/walk/us/*/*")
                  if p.is_dir() and RUN_DIR_RE.fullmatch(p.name))


@contextlib.contextmanager
def verdict_import():
    """Make `import kt_verdict` safe from the command line (the docstring's last paragraph): when common.py is not
    imported yet, import it with a scratch recording and WALK_DATA (and no INPUTS), then restore the environment.
    The scratch folder lives until the block ends."""
    if "common" in sys.modules:
        yield
        return
    keys = ("RECORDING", "WALK_DATA", "FLYLOC_DATA", "INPUTS", "INPUTS_MODE", "KC_DECOY")
    saved = {k: os.environ.get(k) for k in keys}
    with tempfile.TemporaryDirectory(prefix="selftest-shift-") as tmp:
        rec = Path(tmp) / "rec" / "selftest_shift"
        rec.mkdir(parents=True)
        # a minimal recording (common reads name, date, rec_len at import); its values are never used here (choice)
        (rec / "config.json").write_text(json.dumps({"name": "selftest_shift", "date": "2000-01-01",
                                                     "rec_len": 2400.0}))
        for k in ("INPUTS", "INPUTS_MODE", "KC_DECOY"):
            os.environ.pop(k, None)
        os.environ.update(RECORDING=str(rec), WALK_DATA=str(Path(tmp) / "walk"), FLYLOC_DATA=str(Path(tmp) / "walk"))
        try:
            import kt_verdict  # noqa: F401
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        yield


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("run_dirs", nargs="*", help="finished K/C run folders (WALK_DATA/us/NAME/<K|C>-<hash>/)")
    ap.add_argument("--dev-out", help="every K/C run folder under DEV_OUT/runs/*/*/walk/us/*/")
    ap.add_argument("--json", help="also write the report as JSON here")
    a = ap.parse_args(argv)
    if not a.run_dirs and not a.dev_out:
        ap.error("give RUN_DIR(s) or --dev-out")
    dirs = [Path(d) for d in a.run_dirs] + (find_runs(a.dev_out) if a.dev_out else [])
    reports, errors = [], []
    with verdict_import():
        for d in dirs:
            try:
                reports.append(check_run(d))
            except RunError as e:
                errors.append(str(e))
    summary = summarize(reports)
    if not dirs:
        print(f"no K/C run folder under {a.dev_out}/runs/*/*/walk/us/*/")
    print(text(reports, errors, summary))
    if a.json:
        Path(a.json).write_text(json.dumps({"summary": summary, "runs": reports, "unreadable": errors}, indent=1,
                                           default=float))
    return 2 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
