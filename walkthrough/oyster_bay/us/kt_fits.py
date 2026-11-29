"""v3.2 mode K (PLAN_v3.2 §1.2 steps 1-2, PR-5b): which fly-over fits seed a search and serve as hold-outs.

Mode A uses the picker's kept fits only, and needs two of them. Mode K uses every usable fit on its own:
  - the picker's kept fits (config.json's events and hold-outs with a fit; with no config.json, the rows
    candidates.json marks "kept"), first;
  - every other traced, falling detection the picker tried (work/NAME.candidates.json, v3.2 PR-2), whatever its
    residual and afg's "implausible" flags: PLAN_v3.2 PR-5 (no residual cut in K: the residual measures structured
    model error, not junk; sigma already widens a seed's windows and the luck model prices a hold-out). With a
    config.json, candidates.json's kept rows are among these (a hand-written config's events need not be the pick's
    kept fits; a picker-written config's are, and same_pass drops them as duplicates);
  - every one, kept fits included (each is a seed and a hold-out in K, and PR-5 admits a hold-out at n_eff >= 8;
    PR-5b review), passes K's rule (admit_reasons): n_eff >= K_MIN_NEFF (8), and the junk guards: v < K_V_MAX_C x c,
    d not at one of afg fit_linear's bounds, at least MIN_POINTS (25) traced points, finite v, d, f0 and t_cpa_rx;
  - a part that a merged box replaced (status "replaced") is that merged pass, so it is left out;
  - a fit that is the same pass as one already taken (the picker's same_pass: heard closest within SAME_DT, speed
    within SAME_DV) is left out: kept fits first, then candidates.json's rows in the picker's order (strongest
    first, merged boxes after).
candidates.json must belong to the pick that made the folder's state: with no config.json it must be the stopped
pick's ("measured"), and never older than the picker's boxes.json (a pick that failed before writing it leaves an
earlier one behind); otherwise K refuses (read_candidates).
Every admitted fit is both a seed (kt_seed.py: a search of its own) and a hold-out of the others. Hold-outs whose
+-HOLD_TOL windows overlap (heard closer than K_GROUP_GAP = 2 HOLD_TOL) form one group (group_holdouts): one test,
scored as the best of the group, whose luck null shifts the whole group by one shared shift (shift_group). The
evidence itself is PR-5c's (kt_evidence.py).

No I/O at import (like settings.py and modes.py); load_fits reads the fit files it is given.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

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


def in_region(lat, lon, region):
    """Which sites lie inside inputs.json's region [lat_min, lon_min, lat_max, lon_max] (all, with no region)."""
    lat, lon = np.asarray(lat, float), np.asarray(lon, float)
    if region is None:
        return np.ones(lat.shape, bool)
    return (lat >= region[0]) & (lat <= region[2]) & (lon >= region[1]) & (lon <= region[3])


def read_candidates(pick_work, name, from_config):
    """The picker's work/NAME.candidates.json rows ([] when it has none, or the file names another recording).
    Refuses (SystemExit) a file older than work/NAME.boxes.json (left by an earlier pick: this pick failed before
    writing its own), and, with no config.json (from_config False), one that is not the stopped pick's ("measured";
    "picked" means its config.json has gone) or is missing: K would not know the picker's kept fits."""
    pick_work = Path(pick_work)
    cands, boxes = pick_work / f"{name}.candidates.json", pick_work / f"{name}.boxes.json"
    if not cands.exists():
        if from_config:
            return []
        raise SystemExit(f"mode K: no config.json and no {cands}: the picker's kept fits are unknown; run the pick "
                         "again")
    if boxes.exists() and cands.stat().st_mtime_ns < boxes.stat().st_mtime_ns:
        raise SystemExit(f"mode K: {cands} is older than {boxes.name}: it is an earlier pick's (this pick failed "
                         "before writing its own); run the pick again")
    doc = json.loads(cands.read_text())
    if doc.get("name") != name:
        return []
    if not from_config and doc.get("stage") != "measured":
        raise SystemExit(f"mode K: no config.json, but {cands} is at stage {doc.get('stage')!r}, not the stopped "
                         "pick's 'measured'; run the pick again")
    return doc.get("candidates", [])


def untried_falling(pick_work, name):
    """The falling boxes the picker never traced (it tries the MAX_TRY strongest): none of them is a seed or a
    hold-out (PLAN §1.2 step 2 asks for every traced, falling detection; tracing the rest is a K-only picker change
    for a later PR). {"falling", "tried", "untried", "max_try"}, or None without the picker's files."""
    pick_work = Path(pick_work)
    cands, boxes = pick_work / f"{name}.candidates.json", pick_work / f"{name}.boxes.json"
    if not (cands.exists() and boxes.exists()):
        return None
    doc = json.loads(cands.read_text())
    n = sum(b.get("trend") == "descending" for b in json.loads(boxes.read_text()))
    tried = int(doc.get("falling", n))
    return {"falling": int(n), "tried": tried, "untried": int(n) - tried, "max_try": doc.get("max_try")}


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
    box's NAME.<tag>.json / .csv (read_candidates checks it is this pick's). With no events in cfg (mode K's base,
    modes.k_base: the picker stopped), the rows candidates.json marks "kept" are the kept fits; with a config.json
    they are tried like the other rows. Every fit passes admit_reasons, kept ones too. same_pass: the picker's rule
    (pick_events.same_pass, the default). dropped: [{"tag", "source", "why"}] for every kept fit and candidates.json
    row not taken (source "kept" or "candidate")."""
    if same_pass is None:
        from pick_events import same_pass
    rec, pick_work = Path(rec), Path(pick_work)
    fits, dropped = [], []

    def take(label, source, fj, fc, points=None, tag=None, fit=None):
        """Admit one fit (K's rule, then same_pass against the fits taken so far); dropped rows say why."""
        have = Path(fj).exists() and Path(fc).exists()
        if fit is None and have:
            fit = json.loads(Path(fj).read_text())["fit"]
        if points is None and have:
            points = _count_points(fc)
        why = admit_reasons(fit, points) if fit is not None else []
        if fit is not None and not why and same_pass(fit, fits):
            why = ["same pass as one already taken"]
        if not why and not have:
            why = ["fit or trace file missing"]
        if why:
            dropped.append({"tag": tag or label, "source": "kept" if source == "kept" else "candidate", "why": why})
            return
        fits.append(_fit_entry(label, source, fj, fc, points, tag))

    kept_cfg = []
    for path in list(cfg.get("events", [])) + [h["fit"] for h in cfg.get("holdouts") or [] if h.get("fit")]:
        e = json.loads((rec / path).read_text())
        kept_cfg.append((e.get("name", Path(path).stem), rec / path, (rec / path).parent / e["trace_csv"]))
    from_config = bool(kept_cfg)
    rows = read_candidates(pick_work, name, from_config)
    for n, fj, fc in kept_cfg:                      # the picker's kept fits first
        take(n, "kept", fj, fc)
    if not from_config:                             # no config.json: candidates.json's kept rows are the kept fits
        for r in rows:
            if r.get("status") == "kept":
                take(r.get("name") or r["tag"], "kept", pick_work / f"{name}.{r['tag']}.json",
                     pick_work / f"{name}.{r['tag']}.csv", r.get("points"), r["tag"], r.get("fit"))
    for r in rows:
        if r.get("status") == "kept" and not from_config:
            continue
        tag = r.get("tag")
        if r.get("status") == "failed" or not r.get("fit"):
            dropped.append({"tag": tag, "source": "candidate", "why": ["no fit"]})
            continue
        if r.get("status") == "replaced":           # a part of a merged box: the merged pass stands for it
            dropped.append({"tag": tag, "source": "candidate", "why": [f"replaced by {r.get('replaced_by')}"]})
            continue
        take(tag, "admitted", pick_work / f"{name}.{tag}.json", pick_work / f"{name}.{tag}.csv", r.get("points"), tag,
             r["fit"])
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
