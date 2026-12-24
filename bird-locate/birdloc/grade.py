"""Grade finished runs against known places. This is the only module that reads a truth file.

One run:   grade_run(run_dir, lat, lon)            -> distances, region membership, ranks, log score
All cases: grade_cases(runs_dir, truth_file, ...)  -> the above per case, plus calibration counts and one
           pre-registered permutation test by site cluster (README.md, "Grading").

Baselines are exact on the grid: the uniform-over-land map, and each map scored against the other cases' true
places.
"""
from __future__ import annotations

import functools
import itertools
import json
import math
from pathlib import Path

import numpy as np

from birdloc import report, score
from birdloc.config import DEFAULT, Config
from birdloc.grid import build_grid, haversine_km, week_of

GRADE_SCHEMA = "birdloc.grade/1"


# ---------------------------------------------------------------------------------------------------------------
# small statistics, standard library only


def binom_cdf(k, n, p):
    """P(Bin(n, p) <= k)."""
    if k < 0:
        return 0.0
    if k >= n:
        return 1.0
    return min(1.0, sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(min(k, n) + 1)))


def clopper_pearson(k, n, level=0.95):
    """Exact two-sided interval for a binomial share."""
    if n == 0:
        return 0.0, 1.0
    tail = (1 - level) / 2
    lower = 0.0 if k == 0 else _root(lambda p: 1 - binom_cdf(k - 1, n, p) - tail)   # P(X >= k | p) = tail
    upper = 1.0 if k == n else _root(lambda p: binom_cdf(k, n, p) - tail)           # P(X <= k | p) = tail
    return lower, upper


def _root(f, lo=0.0, hi=1.0):
    flo = f(lo)
    for _ in range(80):
        mid = (lo + hi) / 2
        fm = f(mid)
        if (fm > 0) == (flo > 0):
            lo, flo = mid, fm
        else:
            hi = mid
    return (lo + hi) / 2


def calibration_verdict(k50, k90, n):
    """Flags that can fail: over-confident if too few truths fall in the 90 % regions, too wide if too many fall
    in the 50 % regions. Never says "calibrated"."""
    p_over = binom_cdf(k90, n, 0.9)                     # P(Bin(n, 0.9) <= k90)
    p_wide = 1.0 - binom_cdf(k50 - 1, n, 0.5)           # P(Bin(n, 0.5) >= k50)
    flags = []
    if n and p_over < 0.05:
        flags.append("over-confident")
    if n and p_wide < 0.05:
        flags.append("too wide")
    text = " and ".join(flags) if flags else f"not shown to be miscalibrated (n = {n})"
    return {"n": n, "k50": k50, "k90": k90, "p_over_confident": p_over, "p_too_wide": p_wide,
            "ci50": list(clopper_pearson(k50, n)), "ci90": list(clopper_pearson(k90, n)), "verdict": text}


def clusters(lats, lons, km):
    """Single-linkage clusters of points closer than km. Returns a cluster number per point, numbered in order
    of first appearance."""
    n = len(lats)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(n):
        for j in range(i + 1, n):
            if float(haversine_km(lats[i], lons[i], lats[j], lons[j])) < km:
                parent[find(j)] = find(i)
    names = {}
    return [names.setdefault(find(i), len(names)) for i in range(n)]


def permutation_test(m, cfg=DEFAULT):
    """One-sided test that a map ranks its own cluster's truths better (lower area rank) than other clusters'.

    m[c][c'] = mean area rank of the truths of cluster c' in the maps of cluster c. T = mean of the diagonal;
    p = share of cluster permutations with a mean no larger than T. Exact up to max_exact_clusters, else seeded
    random permutations with +1 in numerator and denominator.
    """
    m = np.asarray(m, dtype=np.float64)
    k = m.shape[0]
    out = {"n_clusters": k, "t_obs": None, "mean_off_diagonal": None, "diagonal_minus_off_diagonal": None,
           "p_value": None, "method": None, "claim": "not testable (fewer than 4 clusters)"}
    if k == 0:
        return out
    t_obs = float(np.trace(m) / k)
    out["t_obs"] = t_obs
    if k > 1:
        off = float((m.sum() - np.trace(m)) / (k * k - k))
        out["mean_off_diagonal"] = off
        out["diagonal_minus_off_diagonal"] = t_obs - off
    if k < 4:
        return out
    rows = np.arange(k)
    eps = 1e-12
    if k <= cfg.max_exact_clusters:
        hits = total = 0
        for perm in itertools.permutations(range(k)):
            total += 1
            hits += m[rows, list(perm)].mean() <= t_obs + eps
        p, method = hits / total, f"exact, {total} permutations"
    else:
        rng = np.random.default_rng(cfg.permutation_seed)
        hits = sum(m[rows, rng.permutation(k)].mean() <= t_obs + eps for _ in range(cfg.n_permutations))
        p = (hits + 1) / (cfg.n_permutations + 1)
        method = f"{cfg.n_permutations} random permutations, seed {cfg.permutation_seed}"
    out.update(p_value=float(p), method=method,
               claim="the cue carries location information (p < 0.05, one-sided)" if p < 0.05
               else "not shown to carry location information (p >= 0.05)")
    return out


# ---------------------------------------------------------------------------------------------------------------
# one run


def _cfg_of(result):
    fields = {k: (tuple(v) if isinstance(v, list) else v) for k, v in result["config"].items()}
    return Config(**fields)


@functools.lru_cache(maxsize=4)
def _prior_estimate(step, lattice, outline_file, radius_km):
    """The best single guess with no audio at all: the point estimate of the uniform-over-land map."""
    grid = build_grid(step, lattice, outline_file, radius_km)
    cell, _ = score.point_estimate(grid.prior, grid.lat, grid.lon, np.ones(grid.n_cells, dtype=bool),
                                   Config(earth_radius_km=radius_km))
    return cell


def load_run(run_dir):
    """(result, cfg, grid, posterior). A failed run has no posterior: the prior is returned in its place, since
    a run that produced nothing has said nothing about the place."""
    run_dir = Path(run_dir)
    result = report.read_json(run_dir / "result.json")
    cfg = _cfg_of(result)
    grid = build_grid(cfg.grid_step_deg, cfg.lattice, cfg.outline_file, cfg.earth_radius_km)
    if result["status"] != "ok":
        return result, cfg, grid, grid.prior.copy()
    if result["grid"]["n_cells"] != grid.n_cells or result["grid"]["outline_sha256"] != grid.outline_sha256:
        raise ValueError(f"{run_dir.name}: the run's grid is not the grid this code builds")
    p = np.load(run_dir / result["files"]["posterior"])
    return result, cfg, grid, p


def grade_run(run_dir, lat, lon, date=None):
    """Grade one run against a known place (and, for a date-unknown run, a known date)."""
    result, cfg, grid, p = load_run(run_dir)
    ok = result["status"] == "ok"
    cell, snap = grid.locate_cell(lat, lon)
    stats = score.rank_stats(p, grid.area_km2, cell, cfg)
    prior = grid.prior
    prior_cell = _prior_estimate(cfg.grid_step_deg, cfg.lattice, cfg.outline_file, cfg.earth_radius_km)
    if ok:
        best_lat, best_lon = result["best"]["lat"], result["best"]["lon"]
    else:
        best_lat, best_lon = float(grid.lat[prior_cell]), float(grid.lon[prior_cell])
    out = {
        "case_id": result.get("input", {}).get("case_id"),
        "status": result["status"],
        "error": result.get("error"),
        "mode": result.get("input", {}).get("mode"),
        "verdict": result.get("verdict"),
        "n_species_used": result.get("n_species_used"),
        "truth": {"lat": round(lat, 4), "lon": round(lon, 4), "cell_index": cell, "snap_km": round(snap, 1),
                  "truth_outside_grid": snap > 0, "outside_search_area": snap > cfg.snap_flag_km},
        "error_km": round(float(haversine_km(lat, lon, best_lat, best_lon)), 1),
        "baseline_error_km": round(float(haversine_km(lat, lon, grid.lat[prior_cell], grid.lon[prior_cell])), 1),
        "inside": {f"{round(lv * 100)}": bool(stats["m_denser"] < lv) for lv in cfg.region_levels},
        "regions": result.get("regions"),
        "u": round(stats["u"], 4),
        "area_rank": round(stats["a"], 4),
        "percentile": round(100 * stats["a"], 2),
        "cells_denser": stats["n_cells_denser"],
        "cells_tied": stats["n_cells_tied"],
        "n_cells": grid.n_cells,
        "p_true_cell": float(f"{p[cell]:.6g}"),
        "log_score_bits": round(math.log2(p[cell] / prior[cell]), 3),
        "week": None,
        "species_at_truth": None,
    }
    if ok and result["files"].get("range_used"):
        r_used = np.load(Path(run_dir) / result["files"]["range_used"]).astype(np.float64)
        used = [s for s in result["species"] if s["status"] == "used"]
        source = result.get("range_source") or {}
        if source.get("name") == "gbif":      # range_used holds checklist frequencies, not range scores
            floor = source["config"]["in_range_freq"]
            out["species_at_truth"] = [
                {"label": s["label"], "q": s["q"], "f": float(f"{r_used[cell, k]:.4g}"),
                 "in_range": bool(r_used[cell, k] >= floor)} for k, s in enumerate(used)]
        else:
            out["species_at_truth"] = [
                {"label": s["label"], "q": s["q"], "rt": round(float(score.soft_mask(r_used[cell, k], cfg)), 3)}
                for k, s in enumerate(used)]
    if ok and result["weeks"] is not None and date:
        true_week = week_of(date)
        wk = result["weeks"]
        best = wk["best_week"]
        out["week"] = {
            "true_week": true_week, "best_week": best, "verdict": wk["verdict"],
            "error_weeks": None if best is None
            else int(score.circular_week_distance(best, true_week, cfg.n_weeks)),
            "in_set90": true_week in wk["set90_weeks"],
            "p_true_week": wk["posterior"][true_week - 1],
        }
    return out


def cross_ranks(run_dirs, truths):
    """a[i][j] = area rank of case j's true place in case i's map (0 = best, 0.5 = no information)."""
    cells = None
    a = np.empty((len(run_dirs), len(truths)), dtype=np.float64)
    for i, run_dir in enumerate(run_dirs):
        _, cfg, grid, p = load_run(run_dir)
        if cells is None:
            cells = [grid.locate_cell(t["lat"], t["lon"])[0] for t in truths]
        for j, cell in enumerate(cells):
            a[i, j] = score.rank_stats(p, grid.area_km2, cell, cfg)["a"]
    return a


def q_band_table(grades, cfg=DEFAULT):
    """Share of used species that are in range at the true place, by trust band. Reported after the fact and
    never fed back into the method."""
    q_accept = cfg.q_max * cfg.accept_fraction / (cfg.accept_fraction + 1.0)
    edges = [q_accept, 0.6, 0.8, cfg.q_max + 1e-9]
    rows = []
    for lo, hi in itertools.pairwise(edges):
        pool = [s for g in grades for s in (g["species_at_truth"] or []) if lo <= s["q"] < hi]
        n_in = sum(s["in_range"] if "in_range" in s else s["rt"] >= cfg.in_range for s in pool)
        rows.append({"q_from": round(lo, 3), "q_to": round(min(hi, cfg.q_max), 3), "n_species": len(pool),
                     "n_in_range": n_in, "share_in_range": round(n_in / len(pool), 3) if pool else None})
    return rows


# ---------------------------------------------------------------------------------------------------------------
# all cases


def read_truth(truth_file):
    with open(truth_file, encoding="utf-8") as fh:
        doc = json.load(fh)
    return doc["truth"]


def grade_cases(runs_dir, truth_file, out_dir, dates=None, paired_runs_dir=None, maps=False, cfg=DEFAULT):
    """Grade every run folder under runs_dir (one per case id, in manifest order when `dates` is given).

    dates: {case_id: "YYYY-MM-DD"} from the case manifest; gives the manifest order and the true week.
    A run folder with no truth entry is an error, not a skip.
    """
    runs_dir, out_dir = Path(runs_dir), Path(out_dir)
    truth = read_truth(truth_file)
    found = sorted(d.name for d in runs_dir.iterdir() if (d / "result.json").is_file())
    ids = [i for i in (dates or {}) if i in found] + [i for i in found if i not in (dates or {})]
    if not ids:
        raise ValueError(f"no run folders with a result.json under {runs_dir.name}")
    missing = [i for i in ids if i not in truth]
    if missing:
        raise KeyError(f"no truth for case(s): {', '.join(missing)}")
    out_dir.mkdir(parents=True, exist_ok=True)

    grades = []
    for i in ids:
        g = grade_run(runs_dir / i, truth[i]["lat"], truth[i]["lon"], (dates or {}).get(i))
        g["case_id"] = i
        grades.append(g)
        if maps and g["status"] == "ok":
            result, _, grid, p = load_run(runs_dir / i)
            regions = {}
            for level in cfg.region_levels:
                mask, mass, area = score.region(p, grid.area_km2, level, cfg)
                regions[f"{round(level * 100)}"] = {"mask": mask, "mass": mass, "area_km2": area,
                                                    "share_of_conus": area / grid.total_area_km2}
            report.plot_map(out_dir / f"{i}_graded.png", grid, p, regions, result["best"],
                            f"{i}: {result['verdict'].replace('_', ' ')}, error {g['error_km']:.0f} km, "
                            f"true place at area rank {g['percentile']:.2f} %",
                            truth=(truth[i]["lat"], truth[i]["lon"]))

    lats = [truth[i]["lat"] for i in ids]
    lons = [truth[i]["lon"] for i in ids]
    cl = clusters(lats, lons, cfg.cluster_km)
    for g, c in zip(grades, cl):
        g["cluster"] = c
    k = max(cl) + 1
    a = cross_ranks([runs_dir / i for i in ids], [truth[i] for i in ids])
    cl_arr = np.array(cl)
    m = np.array([[a[np.ix_(cl_arr == c, cl_arr == d)].mean() for d in range(k)] for c in range(k)])
    test = permutation_test(m, cfg)

    firsts = [cl.index(c) for c in range(k)]            # one case per cluster: the first in manifest order
    k50 = sum(grades[j]["inside"]["50"] for j in firsts)
    k90 = sum(grades[j]["inside"]["90"] for j in firsts)
    by_verdict = {}
    for g in grades:
        key = g["verdict"] if g["status"] == "ok" else "failed"
        b = by_verdict.setdefault(key, {"n": 0, "inside_50": 0, "inside_90": 0, "error_km": [], "area_rank": []})
        b["n"] += 1
        b["inside_50"] += g["inside"]["50"]
        b["inside_90"] += g["inside"]["90"]
        b["error_km"].append(g["error_km"])
        b["area_rank"].append(g["area_rank"])
    for b in by_verdict.values():
        b["median_error_km"] = float(np.median(b.pop("error_km")))
        b["mean_area_rank"] = round(float(np.mean(b.pop("area_rank"))), 4)

    n = len(grades)
    summary = {
        "n_cases": n,
        "n_failed": sum(g["status"] != "ok" for g in grades),
        "abstention_rate": round(sum(g["status"] == "ok" and g["verdict"] != "region" for g in grades) / n, 4),
        "outside_search_area": [g["case_id"] for g in grades if g["truth"]["outside_search_area"]],
        "median_error_km": float(np.median([g["error_km"] for g in grades])),
        "median_baseline_error_km": float(np.median([g["baseline_error_km"] for g in grades])),
        "n_closer_than_baseline": sum(g["error_km"] < g["baseline_error_km"] for g in grades),
        "mean_area_rank": round(float(np.mean([g["area_rank"] for g in grades])), 4),
        "mean_log_score_bits": round(float(np.mean([g["log_score_bits"] for g in grades])), 3),
        "u_values": [g["u"] for g in grades],
        "inside_50_all": sum(g["inside"]["50"] for g in grades),
        "inside_90_all": sum(g["inside"]["90"] for g in grades),
        "by_verdict": by_verdict,
        "clusters": {"n": k, "link_km": cfg.cluster_km, "first_case_per_cluster": [ids[j] for j in firsts]},
        "calibration_one_case_per_cluster": calibration_verdict(k50, k90, k),
        "skill_test": test,
        "cluster_matrix": [[round(float(x), 4) for x in row] for row in m],
        "q_bands": q_band_table(grades, cfg),
        "weeks": None,
        "paired_with_date_known": None,
    }
    wk = [g["week"] for g in grades if g["week"] is not None]
    if wk:
        errs = [w["error_weeks"] for w in wk if w["error_weeks"] is not None]
        summary["weeks"] = {
            "n_cases": len(wk), "n_with_best_week": len(errs),
            "mean_error_weeks": round(float(np.mean(errs)), 2) if errs else None,
            "uniform_expected_error_weeks": cfg.n_weeks / 4,
            "n_true_week_in_set90": sum(w["in_set90"] for w in wk),
        }
    if paired_runs_dir is not None:
        diffs = []
        for g in grades:
            other = Path(paired_runs_dir) / g["case_id"]
            if (other / "result.json").is_file():
                t = truth[g["case_id"]]
                diffs.append(g["area_rank"] - grade_run(other, t["lat"], t["lon"])["area_rank"])
        summary["paired_with_date_known"] = {
            "n_pairs": len(diffs),
            "mean_change_in_area_rank": round(float(np.mean(diffs)), 4) if diffs else None,
            "n_worse_without_date": sum(d > 0 for d in diffs),
        }
    doc = {"schema": GRADE_SCHEMA, "created_utc": report.now_utc(), "summary": summary, "cases": grades}
    report.write_json(out_dir / "grade.json", doc)
    return doc


def summary_markdown(doc):
    """The grading as a short plain-text table, for reading and for the results folder."""
    s = doc["summary"]
    cal, test = s["calibration_one_case_per_cluster"], s["skill_test"]
    lines = [
        "# Grading",
        "",
        f"- Cases graded: {s['n_cases']} ({s['n_failed']} failed runs, graded as the uniform map). "
        f"Abstention rate: {100 * s['abstention_rate']:.0f} %.",
        f"- Median distance from the best cell to the true place: {s['median_error_km']:.0f} km "
        f"(uniform map: {s['median_baseline_error_km']:.0f} km); closer than the uniform map in "
        f"{s['n_closer_than_baseline']} of {s['n_cases']} cases.",
        f"- True place inside the 50 % region: {s['inside_50_all']} of {s['n_cases']}; inside the 90 % region: "
        f"{s['inside_90_all']} of {s['n_cases']}.",
        f"- Mean area rank of the true place: {100 * s['mean_area_rank']:.1f} % (0 % = best, 50 % = no "
        f"information). Mean log score: {s['mean_log_score_bits']:+.2f} bits against the uniform map.",
        f"- Calibration, one case per site cluster (n = {cal['n']}): {cal['k50']} inside 50 %, {cal['k90']} inside "
        f"90 %: {cal['verdict']}.",
        f"- Skill test by site cluster ({test['n_clusters']} clusters): "
        + (f"own-cluster mean area rank {test['t_obs']:.3f} against {test['mean_off_diagonal']:.3f} for other "
           f"clusters' places, p = {test['p_value']:.4f} ({test['method']}): {test['claim']}."
           if test["p_value"] is not None else test["claim"] + "."),
    ]
    if s["weeks"]:
        w = s["weeks"]
        lines.append(f"- Time of year (date not given): best week named in {w['n_with_best_week']} of "
                     f"{w['n_cases']} cases, mean error "
                     + (f"{w['mean_error_weeks']:.1f}" if w["mean_error_weeks"] is not None else "n/a")
                     + f" weeks (uniform guess: {w['uniform_expected_error_weeks']:.0f} weeks).")
    if s["paired_with_date_known"]:
        p = s["paired_with_date_known"]
        lines.append(f"- Without the date, the area rank of the true place changed by "
                     f"{100 * (p['mean_change_in_area_rank'] or 0):+.2f} points on average over {p['n_pairs']} "
                     f"pairs (worse in {p['n_worse_without_date']}).")
    lines += ["", "| case | status | verdict | species | error km | uniform km | in 50 % | in 90 % | 90 % region, "
              "share of CONUS | area rank % | bits |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for g in doc["cases"]:
        share = g["regions"]["90"]["share_of_conus"] if g.get("regions") else None
        lines.append(
            f"| {g['case_id']} | {g['status']} | {g['verdict'] or ''} | {g['n_species_used'] or 0} | "
            f"{g['error_km']:.0f} | {g['baseline_error_km']:.0f} | {'yes' if g['inside']['50'] else 'no'} | "
            f"{'yes' if g['inside']['90'] else 'no'} | " + (f"{100 * share:.1f} %" if share is not None else "")
            + f" | {g['percentile']:.2f} | {g['log_score_bits']:+.2f} |")
    return "\n".join(lines) + "\n"
