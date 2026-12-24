"""Build summary.json and the figures of this folder from the graded runs, and print the tables of summary.md.

Run after `grade-cases`, from the bird-locate/ folder:

    PYTHONPATH=. python results/v0.1-gbif/make_summary.py RUNS_V01 RUNS_GBIF GRADES_ROOT > tables.md

Three sets of maps of the same 14 cases, date given, are tabulated side by side:

    gbif                RUNS_GBIF/date_known          the locator with `--range gbif`
    default             RUNS_V01/date_known           the locator with the default range model (v0.1, unchanged)
    checklist_baseline  RUNS_GBIF/checklist_baseline  no audio: where the eBird checklists of the case's month are

GRADES_ROOT holds <set>/grade.json for each, as written by `python -m birdloc grade-cases`. The true places are
taken from those grade files, so this script opens no truth file and changes no score. The helpers and the
figure style are those of results/v0.1/make_summary.py, loaded from there.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

from birdloc import cases as cases_mod
from birdloc import report

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("v01_summary", HERE.parent / "v0.1" / "make_summary.py")
v01 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(v01)

SETS = ("gbif", "default", "checklist_baseline")
TITLE = {"gbif": "checklist frequencies (`--range gbif`)", "default": "range model (default, v0.1)",
         "checklist_baseline": "no audio: checklist density"}
SHORT = {"gbif": "gbif", "default": "default", "checklist_baseline": "no audio"}


def rows_for(run_dirs, doc, ids, by_id):
    """Per-case rows and the aggregate for one set of maps, the same way results/v0.1 tabulates them."""
    g_by = {g["case_id"]: g for g in doc["cases"]}
    assert list(g_by) == ids, list(g_by)
    truths = [g_by[i]["truth"] for i in ids]
    cl = np.array([g_by[i]["cluster"] for i in ids])
    dist, rank, in50, in90 = v01.cross_tables(run_dirs, truths)
    other = cl[:, None] != cl[None, :]
    rows = []
    for k, i in enumerate(ids):
        g = g_by[i]
        result = report.read_json(run_dirs[k] / "result.json")
        o = other[k]
        rows.append({
            "id": i, "place": v01.PLACE[i], "date": by_id[i]["date"], "status": g["status"], "error": g["error"],
            "verdict": g["verdict"], "verdict_reason": result.get("verdict_reason"),
            "n_species_used": g["n_species_used"], "best": result.get("best"), "truth": g["truth"],
            "cluster": int(g["cluster"]), "error_km": g["error_km"], "uniform_error_km": g["baseline_error_km"],
            "null_error_km_median": round(float(np.median(dist[k, o])), 1),
            "inside_50": g["inside"]["50"], "inside_90": g["inside"]["90"],
            "share_50": None if not g["regions"] else g["regions"]["50"]["share_of_conus"],
            "share_90": None if not g["regions"] else g["regions"]["90"]["share_of_conus"],
            "percentile": g["percentile"], "null_percentile_mean": round(100 * float(rank[k, o].mean()), 2),
            "cells_denser": g["cells_denser"], "cells_tied": g["cells_tied"], "log_score_bits": g["log_score_bits"],
            "u": g["u"], "timing_s": result.get("timing_s"), "n_other_places": int(o.sum()),
            "n_other_places_closer_to_best_cell": int((dist[k, o] < dist[k, k]).sum()),
            "n_other_places_ranked_at_least_as_well": int((rank[k, o] <= rank[k, k]).sum()),
            "null_errors_km": [round(float(x), 1) for x in dist[k, o]],
            "species_at_truth": g.get("species_at_truth"),
        })
    s = doc["summary"]
    own = np.array([r["error_km"] for r in rows])
    shares50 = [r["share_50"] for r in rows if r["share_50"] is not None]
    shares90 = [r["share_90"] for r in rows if r["share_90"] is not None]
    agg = {
        "n_cases": len(rows), "n_failed": s["n_failed"],
        "verdicts": {v: sum(r["verdict"] == v for r in rows) for v in sorted({str(r["verdict"]) for r in rows})},
        "median_error_km": round(float(np.median(own)), 1), "mean_error_km": round(float(own.mean()), 1),
        "uniform_median_error_km": s["median_baseline_error_km"],
        "null_median_error_km": round(float(np.median(dist[other])), 1),
        "n_closer_than_uniform": s["n_closer_than_baseline"],
        "n_within_250_km": int((own <= 250).sum()), "n_within_500_km": int((own <= 500).sum()),
        "null_share_within_250_km": round(float((dist[other] <= 250).mean()), 3),
        "null_share_within_500_km": round(float((dist[other] <= 500).mean()), 3),
        "inside_50": s["inside_50_all"], "inside_90": s["inside_90_all"],
        "null_share_inside_50": round(float(in50[other].mean()), 3),
        "null_share_inside_90": round(float(in90[other].mean()), 3),
        "median_share_50": round(float(np.median(shares50)), 4),
        "median_share_90": round(float(np.median(shares90)), 4),
        "mean_percentile": round(100 * s["mean_area_rank"], 2),
        "median_percentile": round(float(np.median([r["percentile"] for r in rows])), 2),
        "null_mean_percentile": round(100 * float(rank[other].mean()), 2),
        "mean_log_score_bits": s["mean_log_score_bits"],
        "median_log_score_bits": round(float(np.median([r["log_score_bits"] for r in rows])), 3),
        "calibration_one_case_per_cluster": s["calibration_one_case_per_cluster"], "skill_test": s["skill_test"],
        "clusters": s["clusters"], "by_verdict": s["by_verdict"], "q_bands": s["q_bands"],
        "timing_s_total": {k: round(float(sum((r["timing_s"] or {}).get(k, 0.0) for r in rows)), 1)
                           for k in ("identify", "range", "score", "report", "total")},
    }
    return rows, agg


def names_summary(run_dirs):
    """How the candidate names of all cases were found in the dataset, and what the requests cost."""
    how, unknown, per_case = {}, [], []
    requests = cached = 0
    seconds = 0.0
    for run_dir in run_dirs:
        result = report.read_json(run_dir / "result.json")
        src = result.get("range_source") or {}
        stats = result.get("range_stats") or {}
        requests += stats.get("requests", 0)
        cached += stats.get("cached", 0)
        seconds += stats.get("request_seconds", 0.0)
        names = src.get("names") or {}
        for label, entry in names.items():
            how.setdefault(entry["how"], set()).add(label)
            if entry["how"] == "none":
                unknown.append(label)
        per_case.append({"id": run_dir.name, "month": src.get("month"), "candidates": len(names),
                         "requests": stats.get("requests"), "cached": stats.get("cached"),
                         "checklists_in_search_area": stats.get("checklists_in_search_area"),
                         "thin_cells": stats.get("thin_cells")})
    return {"distinct_names_by_how": {k: len(v) for k, v in sorted(how.items())},
            "names_by_how_other_than_verbatim": {k: sorted(v) for k, v in sorted(how.items()) if k != "verbatim_name"},
            "unknown_to_the_dataset": sorted(set(unknown)), "requests": requests, "answers_from_cache": cached,
            "request_seconds": round(seconds, 1), "per_case": per_case}


def paired(rows_a, rows_b):
    """Case by case, set a against set b."""
    d_rank = [a["percentile"] - b["percentile"] for a, b in zip(rows_a, rows_b)]
    d_err = [a["error_km"] - b["error_km"] for a, b in zip(rows_a, rows_b)]
    d_bits = [a["log_score_bits"] - b["log_score_bits"] for a, b in zip(rows_a, rows_b)]
    return {"n": len(rows_a),
            "n_better_rank": sum(d < 0 for d in d_rank), "n_same_rank": sum(d == 0 for d in d_rank),
            "n_closer": sum(d < 0 for d in d_err), "n_higher_log_score": sum(d > 0 for d in d_bits),
            "mean_rank_difference_points": round(float(np.mean(d_rank)), 2),
            "median_error_difference_km": round(float(np.median(d_err)), 1),
            "mean_log_score_difference_bits": round(float(np.mean(d_bits)), 3)}


def build(runs_v01, runs_gbif, grades_root):
    manifest = cases_mod.load_cases()
    ids = [c["id"] for c in manifest]
    by_id = {c["id"]: c for c in manifest}
    folders = {"gbif": Path(runs_gbif) / "date_known", "default": Path(runs_v01) / "date_known",
               "checklist_baseline": Path(runs_gbif) / "checklist_baseline"}
    out = {"schema": "birdloc.summary/1", "created_utc": report.now_utc(), "version": "0.1-gbif", "mode": "date_known",
           "n_cases": len(ids),
           "cases": {i: {"place": v01.PLACE[i], "date": by_id[i]["date"], "duration_s": by_id[i]["duration_s"]}
                     for i in ids},
           "sets": {}}
    for name in SETS:
        run_dirs = [folders[name] / i for i in ids]
        doc = report.read_json(Path(grades_root) / name / "grade.json")
        rows, agg = rows_for(run_dirs, doc, ids, by_id)
        out["sets"][name] = {"title": TITLE[name], "aggregate": agg, "cases": rows}
    gbif_dirs = [folders["gbif"] / i for i in ids]
    out["gbif_names_and_requests"] = names_summary(gbif_dirs)
    out["species_vs_source"] = {
        i: v01.species_comparison(by_id[i], report.read_json(folders["gbif"] / i / "result.json")) for i in ids}
    sets = out["sets"]
    out["paired"] = {
        "gbif_against_default": paired(sets["gbif"]["cases"], sets["default"]["cases"]),
        "gbif_against_checklist_baseline": paired(sets["gbif"]["cases"], sets["checklist_baseline"]["cases"]),
        "default_against_checklist_baseline": paired(sets["default"]["cases"], sets["checklist_baseline"]["cases"]),
    }
    return out, folders


# ---------------------------------------------------------------------------------------------------------------
# tables


def tables_markdown(doc):
    yn = v01._yn
    sets = doc["sets"]
    lines = ["### Per case: `--range gbif`, audio and date", "",
             "| case | place (for the reader) | date | verdict | species used | best cell to true place, km | "
             "uniform map, km | other places (null), km | in 50 % | in 90 % | 50 % region, share of CONUS | "
             "90 % region, share of CONUS | rank of true cell, % | other places ranked as well | bits |",
             "|" + "---|" * 15]
    for r in sets["gbif"]["cases"]:
        verdict = (r["verdict"] or "FAILED").replace("_", " ")
        lines.append(
            f"| {r['id']} | {r['place']} | {r['date']} | {verdict} | {r['n_species_used'] or 0} | "
            f"{r['error_km']:.0f} | "
            f"{r['uniform_error_km']:.0f} | {r['null_error_km_median']:.0f} | {yn(r['inside_50'])} | "
            f"{yn(r['inside_90'])} | " + ("" if r["share_50"] is None else f"{100 * r['share_50']:.1f} %") + " | "
            + ("" if r["share_90"] is None else f"{100 * r['share_90']:.1f} %") + f" | {r['percentile']:.2f} | "
            f"{r['n_other_places_ranked_at_least_as_well']} of {r['n_other_places']} | {r['log_score_bits']:+.2f} |")
    lines += ["", "### Side by side, per case", "",
              "| case | place | km: gbif | km: default | km: no audio | in 50/90: gbif | default | no audio | "
              "90 % share: gbif | default | no audio | rank %: gbif | default | no audio | bits: gbif | default | "
              "no audio |", "|" + "---|" * 17]
    for k, r in enumerate(sets["gbif"]["cases"]):
        trio = [sets[name]["cases"][k] for name in SETS]
        lines.append(
            f"| {r['id']} | {r['place']} | " + " | ".join(f"{t['error_km']:.0f}" for t in trio) + " | "
            + " | ".join(f"{yn(t['inside_50'])[0]}/{yn(t['inside_90'])[0]}" for t in trio) + " | "
            + " | ".join(f"{100 * t['share_90']:.1f}" for t in trio) + " | "
            + " | ".join(f"{t['percentile']:.2f}" for t in trio) + " | "
            + " | ".join(f"{t['log_score_bits']:+.2f}" for t in trio) + " |")
    lines += ["", "### Side by side, all 14 cases", "", "| | gbif | default | no audio |", "|---|---|---|---|"]

    def row(label, fn):
        lines.append(f"| {label} | " + " | ".join(fn(sets[name]["aggregate"]) for name in SETS) + " |")

    row("Verdicts", lambda a: ", ".join(f"{n} {v.replace('_', ' ')}" for v, n in a["verdicts"].items()))
    row("Median best-cell distance, km", lambda a: f"{a['median_error_km']:.0f}")
    row("... to the other cases' places (null), km", lambda a: f"{a['null_median_error_km']:.0f}")
    row("Closer than the uniform map", lambda a: f"{a['n_closer_than_uniform']} of {a['n_cases']}")
    row("Within 250 km / 500 km", lambda a: f"{a['n_within_250_km']} / {a['n_within_500_km']}")
    row("... null",
        lambda a: f"{100 * a['null_share_within_250_km']:.1f} % / {100 * a['null_share_within_500_km']:.1f} %")
    row("Inside the 50 % region", lambda a: f"{a['inside_50']} of {a['n_cases']}")
    row("... null", lambda a: f"{100 * a['null_share_inside_50']:.1f} %")
    row("Inside the 90 % region", lambda a: f"{a['inside_90']} of {a['n_cases']}")
    row("... null", lambda a: f"{100 * a['null_share_inside_90']:.1f} %")
    row("Median 50 % / 90 % region, share of CONUS",
        lambda a: f"{100 * a['median_share_50']:.1f} % / {100 * a['median_share_90']:.1f} %")
    row("Mean (median) rank of the true cell",
        lambda a: f"{a['mean_percentile']:.1f} % ({a['median_percentile']:.2f} %)")
    row("... null, mean", lambda a: f"{a['null_mean_percentile']:.1f} %")
    row("Mean (median) log score, bits",
        lambda a: f"{a['mean_log_score_bits']:+.2f} ({a['median_log_score_bits']:+.2f})")
    row("Permutation test by site cluster, p",
        lambda a: "n/a" if a["skill_test"]["p_value"] is None else f"{a['skill_test']['p_value']:.4f}")
    row("Calibration, one case per cluster",
        lambda a: (f"{a['calibration_one_case_per_cluster']['k50']} and {a['calibration_one_case_per_cluster']['k90']} "
                   f"of {a['calibration_one_case_per_cluster']['n']} in 50 % and 90 %: "
                   f"{a['calibration_one_case_per_cluster']['verdict']}"))
    lines += ["", "### Case by case", "", "| | better rank of the true cell | closer best cell | higher log score | "
              "mean rank difference, points | mean log-score difference, bits |", "|---|---|---|---|---|---|"]
    for key, label in (("gbif_against_default", "gbif against default"),
                       ("gbif_against_checklist_baseline", "gbif against no audio"),
                       ("default_against_checklist_baseline", "default against no audio")):
        p = doc["paired"][key]
        lines.append(f"| {label} | {p['n_better_rank']} of {p['n']} | {p['n_closer']} of {p['n']} | "
                     f"{p['n_higher_log_score']} of {p['n']} | {p['mean_rank_difference_points']:+.2f} | "
                     f"{p['mean_log_score_difference_bits']:+.2f} |")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------------------------------------------
# figures


def compare_figure(path, doc):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    v01._style(plt)
    marks = {"gbif": dict(marker="o", ms=9, mfc=v01.BLUE, mec=v01.SURFACE, mew=1.2),
             "default": dict(marker="o", ms=8, mfc="none", mec=v01.INK, mew=1.4),
             "checklist_baseline": dict(marker="D", ms=6, mfc=v01.NEUTRAL, mec=v01.MUTED, mew=0.8)}
    panels = (("percentile", "area rank of the true cell, % of CONUS (0 = best; log scale)", True),
              ("error_km", "distance from the best cell to the true place, km", False))
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 6.2), dpi=110, sharey=True)
    ids = [r["id"] for r in doc["sets"]["gbif"]["cases"]]
    for ax, (key, label, log) in zip(axes, panels):
        for name in ("checklist_baseline", "default", "gbif"):
            values = [max(r[key], 0.005) if log else r[key] for r in doc["sets"][name]["cases"]]
            ax.plot(values, range(len(ids)), ls="none", zorder=3 if name == "gbif" else 2, **marks[name])
        if log:
            ax.set_xscale("log")
            ax.set_xlim(0.004, 100)
            ax.axvline(50, color=v01.MUTED, lw=0.8, ls="--")
            ax.annotate("no information", (50, -0.7), ha="right", va="bottom", fontsize=7.5, color=v01.MUTED,
                        xytext=(-3, 0), textcoords="offset points")
            ax.set_xticks([0.01, 0.1, 1, 10, 50])
            ax.set_xticklabels(["0.01", "0.1", "1", "10", "50"])
        else:
            ax.set_xlim(-80, 3400)
        ax.grid(axis="x")
        ax.set_axisbelow(True)
        ax.set_xlabel(label)
        ax.tick_params(length=0)
    axes[0].set_yticks(range(len(ids)))
    axes[0].set_yticklabels([f"{r['id']}  {r['place']}" for r in doc["sets"]["gbif"]["cases"]])
    axes[0].invert_yaxis()
    handles = [Line2D([], [], ls="none", label="checklist frequencies (--range gbif)", **marks["gbif"]),
               Line2D([], [], ls="none", label="range model (default, v0.1)", **marks["default"]),
               Line2D([], [], ls="none", label="no audio: checklist density of the month",
                      **marks["checklist_baseline"])]
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, fontsize=9)
    fig.suptitle("The 14 test cases, audio and date: two range sources and the map that uses no audio", fontsize=11,
                 x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0.05, 1, 0.96))
    fig.savefig(path)
    plt.close(fig)


def main(argv):
    runs_v01, runs_gbif, grades_root = argv[1], argv[2], argv[3]
    doc, folders = build(runs_v01, runs_gbif, grades_root)
    report.write_json(HERE / "summary.json", doc)
    figures = HERE / "figures"
    figures.mkdir(exist_ok=True)
    v01.MODE_TITLE["date_known"] = "audio and date, range source gbif"
    v01.contact_sheet(figures / "maps_gbif.png", {"modes": {"date_known": doc["sets"]["gbif"]}}, "date_known",
                      folders["gbif"].parent)
    compare_figure(figures / "compare_sources.png", doc)
    for name in SETS:
        print(name, json.dumps({k: v for k, v in doc["sets"][name]["aggregate"].items()
                                if not isinstance(v, (dict, list))}), file=sys.stderr)
    print(json.dumps(doc["gbif_names_and_requests"]["distinct_names_by_how"]), file=sys.stderr)
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    print(tables_markdown(doc))      # the tables of summary.md are this output, pasted in
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
