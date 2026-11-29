"""v3.2 mode K (PLAN_v3.2 §1.2 steps 1-2, PR-5b): which fly-over fits seed a search and serve as hold-outs.

Mode A uses the picker's kept fits only, and needs two of them. Mode K uses every usable fit on its own:
  - the picker's kept fits (config.json's events and hold-outs with a fit; with no config.json, the rows
    candidates.json marks "kept"), by the picker's own rule;
  - every other traced, falling detection the picker tried (work/NAME.candidates.json, v3.2 PR-2), admitted by K's
    rule (admit_reasons), whatever its residual and afg's "implausible" flags: PLAN_v3.2 PR-5 (no residual cut in K:
    the residual measures structured model error, not junk; sigma already widens a seed's windows and the luck model
    prices a hold-out). K's rule: n_eff >= K_MIN_NEFF (8), and the junk guards: v < K_V_MAX_C x c, d not at one of
    afg fit_linear's bounds, at least MIN_POINTS (25) traced points, finite v, d, f0 and t_cpa_rx;
  - a fit that is the same pass as one already taken (the picker's same_pass: heard closest within SAME_DT, speed
    within SAME_DV) is left out: kept fits first, then candidates.json's rows in the picker's order (strongest
    first, merged boxes after).
Every admitted fit is both a seed (kt_seed.py: a search of its own) and a hold-out of the others. Hold-outs whose
+-HOLD_TOL windows overlap (heard closer than K_GROUP_GAP = 2 HOLD_TOL) form one group (group_holdouts): one test,
scored as the best of the group, whose luck null shifts the whole group by one shared shift (shift_group). The
evidence itself is PR-5c's.

No I/O at import (like settings.py and modes.py); load_fits reads the fit files it is given.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from settings import FIT_BOUND_REL, FIT_D_BOUNDS, K_GROUP_GAP, K_MIN_NEFF, K_V_MAX_C, MIN_POINTS, C


def admit_reasons(fit, points, c=C):
    """Why a fit is not admitted in mode K (an empty list admits it). fit: afg fit's "fit" dict; points: the number of
    traced points (the picker's count, candidates.json "points"). The residual and afg's implausible flags are not
    read (PLAN_v3.2 PR-5)."""
    why = []
    vals = [fit.get(k) for k in ("v", "d", "f0", "t_cpa_rx")]
    if not all(isinstance(x, (int, float)) and math.isfinite(x) for x in vals):
        return ["not finite"]
    n_eff = fit.get("n_eff")
    if not (isinstance(n_eff, (int, float)) and math.isfinite(n_eff) and n_eff >= K_MIN_NEFF):
        why.append(f"n_eff {n_eff if n_eff is None else f'{n_eff:.1f}'} < {K_MIN_NEFF:g}")
    if not fit["v"] < K_V_MAX_C * c:
        why.append(f"speed {fit['v']:.0f} m/s >= {K_V_MAX_C:g} c")
    lo, hi = FIT_D_BOUNDS
    if fit["d"] <= lo * (1 + FIT_BOUND_REL) or fit["d"] >= hi * (1 - FIT_BOUND_REL):
        why.append(f"distance {fit['d']:.0f} m at the fit's bound")
    if points is None or points < MIN_POINTS:
        why.append(f"{points} points")
    return why


def _count_points(csv):
    with open(csv) as fh:
        return sum(1 for ln in fh if ln[:1] not in "#t" and ln.strip())


def _fit_entry(name, source, fit_json, trace_csv, points=None, tag=None):
    """One usable fit: its afg fit file's constraints (the search windows afg fit wrote, as for mode A's events) and
    fit, with where its trace is."""
    e = json.loads(Path(fit_json).read_text())
    c = dict(e["constraints"])
    c["half_span_s"] = e.get("half_span_s", 60.0)
    c["name"] = name
    return {"name": name, "source": source, "tag": tag, "fit_json": str(fit_json), "trace_csv": str(trace_csv),
            "points": _count_points(trace_csv) if points is None else int(points), "constraints": c,
            "fit": e["fit"]}


def load_fits(cfg, rec, pick_work, name, same_pass=None):
    """The fits mode K uses, in order: (fits, dropped). cfg/rec: the recording's config and folder (config.json's
    events and its hold-outs with a fit file are the picker's kept fits; a hold-out with a time only has no fit and
    is skipped); pick_work: the picker's work folder (REPO/work), which holds NAME.candidates.json and each tried
    box's NAME.<tag>.json / .csv. With no events in cfg (mode K's base, modes.k_base: the picker stopped), the rows
    candidates.json marks "kept" are the kept fits. same_pass: the picker's rule (pick_events.same_pass, the
    default). dropped: [{"tag", "why"}] for every candidates.json row not taken."""
    if same_pass is None:
        from pick_events import same_pass
    rec, pick_work = Path(rec), Path(pick_work)
    fits, dropped = [], []
    for path in cfg.get("events", []):
        e = json.loads((rec / path).read_text())
        fits.append(_fit_entry(e.get("name", Path(path).stem), "kept", rec / path,
                               (rec / path).parent / e["trace_csv"]))
    for h in cfg.get("holdouts") or []:
        if h.get("fit"):
            e = json.loads((rec / h["fit"]).read_text())
            fits.append(_fit_entry(e.get("name", Path(h["fit"]).stem), "kept", rec / h["fit"],
                                   (rec / h["fit"]).parent / e["trace_csv"]))
    from_config = bool(fits)
    cands = pick_work / f"{name}.candidates.json"
    rows = []
    if cands.exists():
        doc = json.loads(cands.read_text())
        if doc.get("name") == name:
            rows = doc.get("candidates", [])
    for r in rows:                                  # the picker's kept fits first, when config.json has none
        if r.get("status") == "kept" and not from_config:
            fits.append(_fit_entry(r.get("name") or r["tag"], "kept", pick_work / f"{name}.{r['tag']}.json",
                                   pick_work / f"{name}.{r['tag']}.csv", r.get("points"), r["tag"]))
    for r in rows:
        if r.get("status") == "kept":
            continue
        tag = r.get("tag")
        if r.get("status") == "failed" or not r.get("fit"):
            dropped.append({"tag": tag, "why": ["no fit"]})
            continue
        why = admit_reasons(r["fit"], r.get("points"))
        if not why and same_pass(r["fit"], fits):
            why = ["same pass as one already taken"]
        fj, fc = pick_work / f"{name}.{tag}.json", pick_work / f"{name}.{tag}.csv"
        if not why and not (fj.exists() and fc.exists()):
            why = ["fit or trace file missing"]
        if why:
            dropped.append({"tag": tag, "why": why})
            continue
        fits.append(_fit_entry(tag, "admitted", fj, fc, r.get("points"), tag))
    return fits, dropped


def group_holdouts(fits, gap=K_GROUP_GAP):
    """Groups of fits heard within gap s of the next one (chained: their +-HOLD_TOL windows overlap), in time order:
    [[index into fits, ...], ...]. Each group is one hold-out test (PLAN_v3.2 §1.2 step 2)."""
    order = sorted(range(len(fits)), key=lambda i: fits[i]["fit"]["t_cpa_rx"])
    groups = []
    for i in order:
        t = fits[i]["fit"]["t_cpa_rx"]
        if groups and t - fits[groups[-1][-1]]["fit"]["t_cpa_rx"] <= gap:
            groups[-1].append(i)
        else:
            groups.append([i])
    return groups


def shift_group(times, shift):
    """The luck null's times for one group: every member moved by the same shift (PLAN_v3.2 §1.2 step 2: one shared
    shift, so a group never counts as several independent tests)."""
    return [float(t) + float(shift) for t in times]
