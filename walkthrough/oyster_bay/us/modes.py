"""v3.2 (PLAN_v3.2 §1, PR-5a): what a given start time selects, and the clock windows mode C searches over.

A run with no inputs.json is mode A: v3.1.1, unchanged, and nothing in this module is reached. An inputs.json (named
by the INPUTS environment variable, never copied into config.json) states what is known about the recording's start:

    {"start_utc": "2024-01-01T12:00:00Z" or epoch seconds,     required
     "tol_s": tau,                                             required, s, how far the start may be off
     "alternatives": [{"offset_s": s, "why": "text", "tol_s": s}],   optional; tol_s optional (default: tau)
     "region": [lat_min, lon_min, lat_max, lon_max] or null,   optional (K/C only; used from PR-5c)
     "source": "text"}                                         optional: where the time came from

Unknown keys are refused, at the top level and in an alternative. An alternative is another start the true one may
be: the given start + offset_s, for a known kind of mistake (a whole-hour time-zone or DST slip, a file's end time
taken as its start; hour_set() and stamp_minus_length() write them). Its own tol_s, when given, is how far that
start may be off; without one it is tau.

Mode selection (PLAN_v3.2 §1, "Mode boundaries"), by each start's own tolerance:
    tau <= K_MAX_TOL (15 s, inclusive)       K   a known time (built in PR-5b)
    K_MAX_TOL < tau <= C_MAX_TOL (3600 s)    C   v3.1's pair search over the union of the clock windows
    tau > C_MAX_TOL                          A   (and no window of its own: mode A covers it)
Mode A always runs too (run.sh runs it first or reuses it): the K/C verdict (PR-5c) is read alongside A's. The given
start and its alternatives are grouped by the mode their tolerance selects: one K run over the K windows, one C run
over the C windows. With tau > 3600 s the given start is A's alone, and only the alternatives with their own
tol_s <= 3600 s run (as K or C by that tol_s).

K/C outputs go to WALK_DATA/us/NAME/<mode>-<hash>/ (work_dir), with their own VERSION (KC_VERSION, "v3.2"), so they
never overwrite mode A's files and mode A keeps v3.1.1. The hash is over the normalised inputs (input_hash): the
same inputs reuse a folder, other inputs get another. It is unsalted, a local folder name only: WALK_DATA is outside
git, and the folder names must not be committed (a blind run's start could be recovered from them).

This module does no I/O at import (like settings.py), so common.py, the steps and the tests can import it.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path

from settings import C_MAX_TOL, CLOCK_SLACK, K_MAX_TOL, KC_VERSION, C

TOP_KEYS = {"start_utc", "tol_s", "alternatives", "region", "source"}
ALT_KEYS = {"offset_s", "why", "tol_s"}
ISO = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?Z?$")   # UTC only: no +hh:mm offsets
HASH_LEN = 12                            # hex digits of the inputs' SHA-256 in a folder name (choice: 48 bits keep
                                         # the folders of one recording apart; a clash is also caught by
                                         # check_inputs_file, which compares the stored inputs)


class InputsError(ValueError):
    """An inputs.json that does not follow the schema (the message says which key and why)."""


# ---- the schema ---------------------------------------------------------------------------------------------------

def _number(x, where, lo=None):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        raise InputsError(f"{where}: a finite number is needed, not {x!r}")
    if lo is not None and x < lo:
        raise InputsError(f"{where}: must be >= {lo:g}, not {x!r}")
    return float(x)


def parse_start(x):
    """The start as epoch seconds (UTC): epoch seconds as given, or an ISO time in UTC (trailing Z optional,
    'T' between date and time, no other offset), read as the picker reads --start-utc."""
    if isinstance(x, str):
        if not ISO.match(x):
            raise InputsError(f"start_utc: {x!r} is not an ISO UTC time such as 2024-01-01T12:00:00Z (no offsets)")
        import numpy as np
        return float(np.datetime64(x.rstrip("Z"), "ms").astype("int64")) / 1000.0
    return _number(x, "start_utc")


def validate(raw):
    """The normalised inputs (start as epoch s, every optional key filled), or InputsError."""
    if not isinstance(raw, dict):
        raise InputsError("inputs.json must hold one JSON object")
    extra = sorted(set(raw) - TOP_KEYS)
    if extra:
        raise InputsError(f"unknown key(s) {extra}; allowed: {sorted(TOP_KEYS)}")
    for k in ("start_utc", "tol_s"):
        if k not in raw:
            raise InputsError(f"{k} is required")
    out = {"start_utc": parse_start(raw["start_utc"]), "tol_s": _number(raw["tol_s"], "tol_s", 0.0)}
    alts = raw.get("alternatives")
    if alts is None:
        alts = []
    if not isinstance(alts, list):
        raise InputsError("alternatives: a list of {offset_s, why[, tol_s]} is needed")
    out["alternatives"] = []
    for i, a in enumerate(alts):
        where = f"alternatives[{i}]"
        if not isinstance(a, dict):
            raise InputsError(f"{where}: an object is needed")
        extra = sorted(set(a) - ALT_KEYS)
        if extra:
            raise InputsError(f"{where}: unknown key(s) {extra}; allowed: {sorted(ALT_KEYS)}")
        if "offset_s" not in a:
            raise InputsError(f"{where}: offset_s is required")
        why = a.get("why", "")
        if not isinstance(why, str):
            raise InputsError(f"{where}.why: text is needed")
        alt = {"offset_s": _number(a["offset_s"], f"{where}.offset_s"), "why": why}
        if a.get("tol_s") is not None:
            alt["tol_s"] = _number(a["tol_s"], f"{where}.tol_s", 0.0)
        out["alternatives"].append(alt)
    reg = raw.get("region")
    if reg is not None:
        if not isinstance(reg, list) or len(reg) != 4:
            raise InputsError("region: [lat_min, lon_min, lat_max, lon_max] or null is needed")
        la0, lo0, la1, lo1 = (_number(v, f"region[{k}]") for k, v in enumerate(reg))
        if not (-90 <= la0 < la1 <= 90 and -180 <= lo0 < lo1 <= 180):
            raise InputsError(f"region: {reg} is not lat_min < lat_max in -90..90, lon_min < lon_max in -180..180")
        reg = [la0, lo0, la1, lo1]
    out["region"] = reg
    src = raw.get("source", "")
    if not isinstance(src, str):
        raise InputsError("source: text is needed")
    out["source"] = src
    return out


def load(path):
    """validate() of the JSON file at path."""
    try:
        raw = json.loads(Path(path).read_text())
    except json.JSONDecodeError as e:
        raise InputsError(f"{path}: not JSON ({e})") from None
    return validate(raw)


def input_hash(inp):
    """SHA-256 (first HASH_LEN hex digits) of the normalised inputs, keys sorted: the same inputs, written in any
    order or with the start as ISO or epoch, give the same hash."""
    blob = json.dumps(inp, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(blob.encode()).hexdigest()[:HASH_LEN]


# ---- modes and runs -----------------------------------------------------------------------------------------------

def mode_of(tol):
    """The mode one start's tolerance selects (PLAN_v3.2 §1): K up to K_MAX_TOL inclusive, C up to C_MAX_TOL
    inclusive, A beyond."""
    if tol <= K_MAX_TOL:
        return "K"
    if tol <= C_MAX_TOL:
        return "C"
    return "A"


def windows(inp):
    """Every start the inputs name, as dicts {start, tol, offset_s, label, mode}: the given one first, then each
    alternative (given start + offset_s, its own tol_s or tau)."""
    out = [{"start": inp["start_utc"], "tol": inp["tol_s"], "offset_s": 0.0, "label": "given",
            "mode": mode_of(inp["tol_s"])}]
    for a in inp["alternatives"]:
        tol = a.get("tol_s", inp["tol_s"])
        out.append({"start": inp["start_utc"] + a["offset_s"], "tol": tol, "offset_s": a["offset_s"],
                    "label": f"{a['offset_s']:+g} s" + (f" ({a['why']})" if a["why"] else ""), "mode": mode_of(tol)})
    return out


def plan(inp):
    """What the inputs select: {"primary": the given start's mode, "hash", "runs": [{"mode", "tag", "windows"}],
    "notes": [...]}. Mode A is never listed: it always runs. Windows whose tolerance selects A are dropped (A
    covers them), with a note. Runs come K first, then C."""
    h = input_hash(inp)
    ws = windows(inp)
    notes = []
    if ws[0]["mode"] == "A":
        notes.append(f"tol_s {inp['tol_s']:g} s > {C_MAX_TOL:g} s: mode A only for the given start; "
                     f"{len(ws) - 1} alternative(s) run by their own tolerance")
    for w in ws[1:]:
        if w["mode"] == "A":
            notes.append(f"alternative {w['label']}: tol {w['tol']:g} s > {C_MAX_TOL:g} s, left to mode A")
    runs = []
    for m in ("K", "C"):
        sel = [w for w in ws if w["mode"] == m]
        if sel:
            runs.append({"mode": m, "tag": f"{m}-{h}", "windows": sel})
    return {"primary": ws[0]["mode"], "hash": h, "runs": runs, "notes": notes}


def select_run(inp, mode=None):
    """The one run a step serves: the run of the given mode ("K" or "C"), or the only run when mode is None.
    InputsError when there is none, or several and no mode."""
    p = plan(inp)
    runs = p["runs"]
    if mode:
        runs = [r for r in runs if r["mode"] == mode.upper()]
    if not runs:
        raise InputsError(f"no {mode or 'K/C'} run in these inputs (they select {p['primary']}"
                          + ("" if p["runs"] else ", and no alternative selects K or C") + ")")
    if len(runs) > 1:
        raise InputsError("these inputs select a K run and a C run: set INPUTS_MODE=K or INPUTS_MODE=C")
    return dict(runs[0], hash=p["hash"], inputs=inp, version=KC_VERSION)


# ---- the alternative sets (PLAN_v3.2 §1, "Inputs and the mode each selects") --------------------------------------

def hour_set(dst=True, local_as_utc=True, pst=False):
    """Whole-hour alternatives for a possible time-zone or DST mistake, as {"offset_s", "why"} to add to the given
    start. Convention (the blind protocol's, PLAN_v3.2 §4): a mistake makes given = true + error, so the alternative
    that undoes it is offset = -error.
      dst           error +-1 h                          -> offsets -3600, +3600
      local_as_utc  CONUS daylight time (UTC-4 .. UTC-7) written as UTC: given = true - k h, k = 4..7
                                                         -> offsets +4 .. +7 h
      pst           Pacific standard time (UTC-8) written as UTC         -> offset +8 h
    (The plan's table lists these mistakes as -4..-7 h and -8 h: the error, given - true.)"""
    out = []
    if dst:
        out += [{"offset_s": -3600.0, "why": "DST, 1 h ahead"}, {"offset_s": 3600.0, "why": "DST, 1 h behind"}]
    if local_as_utc:
        out += [{"offset_s": k * 3600.0, "why": f"local time (UTC-{k}) read as UTC"} for k in (4, 5, 6, 7)]
    if pst:
        out.append({"offset_s": 8 * 3600.0, "why": "PST (UTC-8) read as UTC"})
    return out


def stamp_minus_length(rec_len):
    """The file time stamp is often the end of the recording: the start is the stamp minus the length."""
    return [{"offset_s": -float(rec_len), "why": "stamp is the end of the recording"}]


def expand(*sets):
    """The product of alternative sets, offsets added (each set also contributes 'no offset'), without the given
    start itself and without repeats (the first why kept). E.g. expand(stamp_minus_length(L), hour_set()) gives
    {stamp, stamp - L} x the hour set, less the stamp."""
    combos = [(0.0, [])]
    for s in sets:
        combos = [(o + a["offset_s"], w + [a["why"]]) for o, w in combos for a in [{"offset_s": 0.0, "why": ""}, *s]]
    out, seen = [], set()
    for o, w in combos:
        if o == 0.0 or o in seen:
            continue
        seen.add(o)
        out.append({"offset_s": o, "why": "; ".join(x for x in w if x)})
    return out


# ---- mode C's clock windows ---------------------------------------------------------------------------------------

def clock_windows(run):
    """The run's windows as (start, tol) pairs, the given start first."""
    return tuple((w["start"], w["tol"]) for w in run["windows"])


def heard_in_windows(t, e, wins):
    """Step 2's prefilter clock test over the union of windows: v3.1's single-clock test (step2_pairs.prefilter,
    `if CLOCK:`) for each (start, tol), OR'ed. One window gives v3.1's mask exactly."""
    import numpy as np
    m = np.zeros(np.shape(t), bool)
    for start, tol in wins:
        t_heard = start + e["t_rec"]
        pad = tol + e.get("t_tol", 5.0) + CLOCK_SLACK
        m |= (t >= t_heard - pad - e["d_max"] / C) & (t <= t_heard + pad - e["d_min"] / C)
    return m


def pair_in_windows(ta, dA, e1, tb, dB, e2, half, wins):
    """Step 2's pair clock test over the union of windows: the pair is kept when both planes' implied clocks fit
    one window (one recording has one clock), each as v3.1's single-clock test (step2_pairs.main, `if CLOCK:`)."""
    import numpy as np
    ok = np.zeros(np.shape(ta), bool)
    for start, tol in wins:
        w = np.ones(np.shape(ta), bool)
        for t_, d_, e in ((ta, dA, e1), (tb, dB, e2)):
            off = t_ + d_ / C - e["t_rec"] - start
            w &= np.abs(off) <= tol + e.get("t_tol", 5.0) + CLOCK_SLACK + 2 * half / C
        ok |= w
    return ok


def merged_clocks(wins):
    """Overlapping windows merged: [(lo, hi)] of start times, sorted, disjoint. Step 4's scorer takes one clock per
    candidate (afg score_point's cfg["clock"] = (start, tol)): a merged span [lo, hi] is the clock
    ((lo + hi) / 2, (hi - lo) / 2), which for one window is (start, tol)."""
    spans = sorted((s - t, s + t) for s, t in wins)
    out = []
    for lo, hi in spans:
        if out and lo <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], hi))
        else:
            out.append((lo, hi))
    return out


def scorer_clocks(wins):
    """Step 4's clocks for mode C (PLAN_v3.2 §1.3): one per merged span, (centre, half-width + CLOCK_SLACK); for one
    window that is (start, tau + CLOCK_SLACK)."""
    return [(0.5 * (lo + hi), 0.5 * (hi - lo) + CLOCK_SLACK) for lo, hi in merged_clocks(wins)]


def nearest_clock(starts, clocks):
    """For each implied start, the index of the scorer clock it lies in, or else the nearest one (step 2 lets a pair
    through with t_tol and a strip's spread beyond tau, so its start may sit just outside)."""
    import numpy as np
    s = np.asarray(starts, float)[:, None]
    c = np.array([x[0] for x in clocks])[None, :]
    tol = np.array([x[1] for x in clocks])[None, :]
    return np.argmin(np.maximum(np.abs(s - c) - tol, 0.0) + 1e-9 * np.abs(s - c), axis=1)


def window_of(rec_start, run):
    """Step 5's finalist clock test over the union (v3.1's `if CLOCK:` per window, tol + CLOCK_SLACK): the index of
    the window the start falls in (the nearest one when several do), or None."""
    best = None
    for i, w in enumerate(run["windows"]):
        d = abs(rec_start - w["start"])
        if d <= w["tol"] + CLOCK_SLACK and (best is None or d < best[0]):
            best = (d, i)
    return None if best is None else best[1]


# ---- the K/C work folder --------------------------------------------------------------------------------------------

def work_dir(data, name, tag):
    """WALK_DATA/us/<recording>/<tag>/<search>: a search's config name is "<recording>/S<k>", so its K/C folder sits
    under the recording's tag folder, as mode A's S<k>/ sits under the recording's folder."""
    top, *rest = Path(name).parts
    return Path(data) / "us" / top / tag / Path(*rest) if rest else Path(data) / "us" / top / tag


def check_inputs_file(work, inp):
    """work/inputs.json holds the normalised inputs that made the folder: written on first use, compared after (a
    hash clash, or a hand-edited file, stops the step)."""
    p = Path(work) / "inputs.json"
    if p.exists():
        old = json.loads(p.read_text())
        if old != json.loads(json.dumps(inp)):
            raise SystemExit(f"{p} holds other inputs than INPUTS: remove the folder or use other inputs")
    else:
        p.write_text(json.dumps(inp, indent=1, sort_keys=True) + "\n")


def pr5c_hook(run, hyps):
    """TODO(PLAN_v3.2 PR-5c): K/C's step 5 additions belong here, after the finalists and before the verdict:
    the extra hold-outs (every traced, falling detection v3.1's keep rule drops, grouped by overlapping +-HOLD_TOL
    windows, with the shared-shift null), the heard test at finalists (quiet_heard.py, PR-1b's role), per-finalist
    q, decoy start times, the offset scan, the region filter and the K/C verdict read alongside mode A's (§1.4).
    PR-5a: mode C keeps v3.1.1's kept set and v3.1.1's verdict rule over the C finalists; this hook only says so.
    Returns the finalists unchanged."""
    print(f"mode {run['mode']} ({KC_VERSION}): the verdict below is v3.1.1's rule over the {run['mode']} finalists; "
          f"extra hold-outs, decoys and the K/C verdict come in PR-5c")
    return hyps


def describe(run):
    """What holdout.json records about a K/C run: mode, version and windows (labels and tolerances)."""
    return {"mode": run["mode"], "pipeline_version": KC_VERSION, "inputs_hash": run["hash"],
            "windows": [{"label": w["label"], "offset_s": w["offset_s"], "tol_s": w["tol"]} for w in run["windows"]]}


# ---- command line: run.sh asks for the plan --------------------------------------------------------------------------

def main(argv=None):
    """python modes.py plan INPUTS        prints 'RUN <mode> <tag>' per K/C run, notes on stderr (exit 2: invalid)
    python modes.py hours [--pst] [--no-dst] [--no-local] [--stamp-minus-length L]   prints the alternatives (JSON)"""
    import argparse
    import sys
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p1 = sub.add_parser("plan")
    p1.add_argument("inputs")
    p2 = sub.add_parser("hours")
    p2.add_argument("--pst", action="store_true")
    p2.add_argument("--no-dst", action="store_true")
    p2.add_argument("--no-local", action="store_true")
    p2.add_argument("--stamp-minus-length", type=float)
    a = ap.parse_args(argv)
    if a.cmd == "hours":
        sets = [hour_set(dst=not a.no_dst, local_as_utc=not a.no_local, pst=a.pst)]
        if a.stamp_minus_length:
            sets.insert(0, stamp_minus_length(a.stamp_minus_length))
        print(json.dumps(expand(*sets), indent=1))
        return 0
    try:
        p = plan(load(a.inputs))
    except (InputsError, OSError) as e:
        print(f"inputs: {e}", file=sys.stderr)
        return 2
    print(f"inputs: the given start selects mode {p['primary']}; mode A runs too", file=sys.stderr)
    for n in p["notes"]:
        print(f"inputs: {n}", file=sys.stderr)
    for r in p["runs"]:
        print(f"RUN {r['mode']} {r['tag']} {len(r['windows'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
