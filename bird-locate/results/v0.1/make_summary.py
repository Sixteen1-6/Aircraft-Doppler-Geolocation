"""Build summary.json and the figures of this folder from the graded v0.1 runs, and print the per-case tables.

Run after `grade-cases`, from the bird-locate/ folder:

    PYTHONPATH=. python results/v0.1/make_summary.py RUNS_ROOT GRADES_ROOT > tables.md

The per-case tables of summary.md are that output, pasted in; the text around them was written by hand.

RUNS_ROOT holds date_known/<id>/ and date_unknown/<id>/ (result.json, posterior.npy); GRADES_ROOT holds
date_known/grade.json and date_unknown/grade.json as written by `python -m birdloc grade-cases`. The true places
are taken from those grade files, so this script opens no truth file and changes no score: it only tabulates,
adds the case-level null (each map against the other cases' places), the month check for the date-unknown mode,
the species comparison, and the figures.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

from birdloc import cases as cases_mod
from birdloc import grade, report, score
from birdloc.grid import haversine_km, load_outline

HERE = Path(__file__).resolve().parent
MODES = ("date_known", "date_unknown")
MODE_TITLE = {"date_known": "audio and date (main mode)", "date_unknown": "audio only, date not given (extra mode)"}
PLACE = {  # short labels for tables and figures; written after grading
    "BL01": "Nashville TN", "BL02": "Blythe Ferry TN", "BL03": "Ithaca NY", "BL04": "Rector PA",
    "BL05": "Savannah GA", "BL06": "Lowell MI", "BL07": "Quivira KS", "BL08": "Topeka KS", "BL09": "Tucson AZ",
    "BL10": "Jackson Co. CO", "BL11": "Moraga CA", "BL12": "Anderson Lake WA", "BL13": "Hoh Rainforest WA",
    "BL14": "Tallgrass Prairie OK",
}
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

# colours: one sequential hue for the maps, two categorical hues and neutrals for the rest
BLUES = ["#eef4fd", "#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]
BLUE, ORANGE = "#2a78d6", "#eb6834"
INK, MUTED, GRIDLINE, SURFACE, NEUTRAL = "#0b0b0b", "#898781", "#e1e0d9", "#fcfcfb", "#c3c2b7"


def _best(result, grid, cfg):
    if result["status"] == "ok":
        return result["best"]["lat"], result["best"]["lon"]
    cell = grade._prior_estimate(cfg.grid_step_deg, cfg.lattice, cfg.outline_file, cfg.earth_radius_km)
    return float(grid.lat[cell]), float(grid.lon[cell])


def cross_tables(run_dirs, truths):
    """dist[i][j], rank[i][j], in50[i][j], in90[i][j]: case j's true place judged on case i's map."""
    n = len(run_dirs)
    dist, rank = np.empty((n, n)), np.empty((n, n))
    in50, in90 = np.zeros((n, n), dtype=bool), np.zeros((n, n), dtype=bool)
    for i, run_dir in enumerate(run_dirs):
        result, cfg, grid, p = grade.load_run(run_dir)
        blat, blon = _best(result, grid, cfg)
        for j, t in enumerate(truths):
            cell, _ = grid.locate_cell(t["lat"], t["lon"])
            stats = score.rank_stats(p, grid.area_km2, cell, cfg)
            dist[i, j] = float(haversine_km(t["lat"], t["lon"], blat, blon))
            rank[i, j] = stats["a"]
            in50[i, j] = stats["m_denser"] < 0.5
            in90[i, j] = stats["m_denser"] < 0.9
    return dist, rank, in50, in90


def species_comparison(case, result):
    """Accepted species against the source's list, by exact scientific or common name. For information only."""
    listed = [s.replace(" (focal)", "").strip() for s in case.get("species_listed", [])]
    rows = result.get("species") or []
    by_name = {}
    for r in rows:
        by_name[r["scientific_name"].lower()] = r
        by_name[r["common_name"].lower()] = r
    used = [r for r in rows if r["status"] == "used"]
    found_used, found_other, missing = [], [], []
    for name in listed:
        r = by_name.get(name.lower())
        if r is None:
            missing.append(name)
        elif r["status"] == "used":
            found_used.append(name)
        else:
            found_other.append(f"{name} ({r['status']})")
    listed_keys = {x.lower() for x in listed}
    extra = [r["common_name"] for r in used
             if r["scientific_name"].lower() not in listed_keys and r["common_name"].lower() not in listed_keys]
    return {"n_listed": len(listed), "n_used": len(used), "listed_and_used": found_used,
            "listed_detected_not_used": found_other, "listed_not_detected": missing, "used_not_listed": extra,
            "used": [r["common_name"] for r in used]}


def build(runs_root, grades_root):
    manifest = cases_mod.load_cases()
    ids = [c["id"] for c in manifest]
    by_id = {c["id"]: c for c in manifest}
    out = {"schema": "birdloc.summary/1", "created_utc": report.now_utc(), "version": "0.1", "n_cases": len(ids),
           "cases": {i: {"place": PLACE[i], "date": by_id[i]["date"], "duration_s": by_id[i]["duration_s"],
                         "source_id": by_id[i]["source_id"]} for i in ids},
           "modes": {}}
    for mode in MODES:
        doc = report.read_json(Path(grades_root) / mode / "grade.json")
        g_by = {g["case_id"]: g for g in doc["cases"]}
        assert list(g_by) == ids, (mode, list(g_by))
        run_dirs = [Path(runs_root) / mode / i for i in ids]
        truths = [g_by[i]["truth"] for i in ids]
        cl = np.array([g_by[i]["cluster"] for i in ids])
        dist, rank, in50, in90 = cross_tables(run_dirs, truths)
        other = cl[:, None] != cl[None, :]
        rows = []
        for k, i in enumerate(ids):
            g = g_by[i]
            result = report.read_json(run_dirs[k] / "result.json")
            o = other[k]
            row = {
                "id": i, "place": PLACE[i], "date": by_id[i]["date"], "status": g["status"], "error": g["error"],
                "verdict": g["verdict"], "verdict_reason": result.get("verdict_reason"),
                "n_classes_detected": result.get("n_classes_detected"), "n_species_used": g["n_species_used"],
                "best": result.get("best"), "truth": g["truth"], "cluster": int(g["cluster"]),
                "error_km": g["error_km"], "uniform_error_km": g["baseline_error_km"],
                "null_error_km_median": round(float(np.median(dist[k, o])), 1),
                "inside_50": g["inside"]["50"], "inside_90": g["inside"]["90"],
                "share_50": None if not g["regions"] else g["regions"]["50"]["share_of_conus"],
                "share_90": None if not g["regions"] else g["regions"]["90"]["share_of_conus"],
                "area_km2_50": None if not g["regions"] else g["regions"]["50"]["area_km2"],
                "area_km2_90": None if not g["regions"] else g["regions"]["90"]["area_km2"],
                "percentile": g["percentile"], "null_percentile_mean": round(100 * float(rank[k, o].mean()), 2),
                "cells_denser": g["cells_denser"], "log_score_bits": g["log_score_bits"], "u": g["u"],
                "timing_s": result.get("timing_s"), "week": g["week"], "month": None,
                "n_other_places": int(o.sum()),
                "n_other_places_closer_to_best_cell": int((dist[k, o] < dist[k, k]).sum()),
                "n_other_places_ranked_at_least_as_well": int((rank[k, o] <= rank[k, k]).sum()),
                "null_errors_km": [round(float(x), 1) for x in dist[k, o]],
            }
            if mode == "date_unknown" and result.get("weeks"):
                months = result["weeks"]["months"]
                true_month = int(by_id[i]["date"][5:7])
                order = sorted(range(12), key=lambda m: -months[m])
                row["month"] = {"true_month": true_month, "best_month": order[0] + 1,
                                "best_is_true": order[0] + 1 == true_month,
                                "p_true_month": months[true_month - 1], "p_best_month": months[order[0]],
                                "rank_of_true_month": order.index(true_month - 1) + 1,
                                "week_verdict": result["weeks"]["verdict"], "months": months}
            if mode == "date_known":
                row["species_vs_source"] = species_comparison(by_id[i], result)
            rows.append(row)
        n = len(rows)
        s = doc["summary"]
        own_err = np.array([r["error_km"] for r in rows])
        agg = {
            "n_cases": n, "n_failed": s["n_failed"],
            "verdicts": {v: sum(r["verdict"] == v for r in rows) for v in sorted({str(r["verdict"]) for r in rows})},
            "median_error_km": round(float(np.median(own_err)), 1),
            "mean_error_km": round(float(own_err.mean()), 1),
            "uniform_median_error_km": s["median_baseline_error_km"],
            "null_median_error_km": round(float(np.median(dist[other])), 1),
            "null_mean_error_km": round(float(dist[other].mean()), 1),
            "n_closer_than_uniform": s["n_closer_than_baseline"],
            "n_closer_than_own_null_median": int(sum(r["error_km"] < r["null_error_km_median"] for r in rows)),
            "n_no_other_place_closer": sum(r["n_other_places_closer_to_best_cell"] == 0 for r in rows),
            "n_no_other_place_ranked_as_well": sum(r["n_other_places_ranked_at_least_as_well"] == 0 for r in rows),
            "mean_other_places_ranked_at_least_as_well": round(float(np.mean(
                [r["n_other_places_ranked_at_least_as_well"] for r in rows])), 2),
            "n_within_250_km": int((own_err <= 250).sum()), "n_within_500_km": int((own_err <= 500).sum()),
            "null_share_within_250_km": round(float((dist[other] <= 250).mean()), 3),
            "null_share_within_500_km": round(float((dist[other] <= 500).mean()), 3),
            "inside_50": s["inside_50_all"], "inside_90": s["inside_90_all"],
            "null_share_inside_50": round(float(in50[other].mean()), 3),
            "null_share_inside_90": round(float(in90[other].mean()), 3),
            "median_share_50": round(float(np.median([r["share_50"] for r in rows if r["share_50"] is not None])), 4),
            "median_share_90": round(float(np.median([r["share_90"] for r in rows if r["share_90"] is not None])), 4),
            "mean_percentile": round(100 * s["mean_area_rank"], 2),
            "median_percentile": round(float(np.median([r["percentile"] for r in rows])), 2),
            "null_mean_percentile": round(100 * float(rank[other].mean()), 2),
            "mean_log_score_bits": s["mean_log_score_bits"],
            "calibration_one_case_per_cluster": s["calibration_one_case_per_cluster"],
            "skill_test": s["skill_test"], "clusters": s["clusters"], "by_verdict": s["by_verdict"],
            "q_bands": s["q_bands"], "weeks": s["weeks"], "paired_with_date_known": s["paired_with_date_known"],
            "timing_s_total": {k: round(float(sum((r["timing_s"] or {}).get(k, 0.0) for r in rows)), 1)
                               for k in ("identify", "range", "score", "report", "total")},
        }
        if mode == "date_unknown":
            mrows = [r["month"] for r in rows if r["month"]]
            agg["months"] = {
                "n_cases": len(mrows), "n_best_month_is_true": sum(m["best_is_true"] for m in mrows),
                "n_true_month_in_top_3": sum(m["rank_of_true_month"] <= 3 for m in mrows),
                "mean_p_true_month": round(float(np.mean([m["p_true_month"] for m in mrows])), 4),
                "uniform_p_month": round(1 / 12, 4),
                "n_week_verdict_usable": sum(m["week_verdict"] != "no_usable_date_cue" for m in mrows),
            }
        out["modes"][mode] = {"aggregate": agg, "cases": rows}
    return out


# ---------------------------------------------------------------------------------------------------------------
# tables


def _yn(x):
    return "yes" if x else "no"


def tables_markdown(doc):
    lines = []
    for mode in MODES:
        m = doc["modes"][mode]
        lines += [f"### Per case: {MODE_TITLE[mode]}", ""]
        head = ("| case | place (for the reader) | date | verdict | species used | best cell to true place, km | "
                "uniform map, km | other places (null), km | other places closer | in 50 % | in 90 % | "
                "50 % region, share of CONUS | 90 % region, share of CONUS | rank of true cell, % | "
                "other places ranked as well | bits |")
        if mode == "date_unknown":
            head += " best month | true month | P(true month) |"
        lines += [head, "|" + "---|" * (head.count("|") - 1)]
        for r in m["cases"]:
            verdict = (r["verdict"] or "FAILED").replace("_", " ")
            line = (f"| {r['id']} | {r['place']} | {r['date']} | {verdict} | {r['n_species_used'] or 0} | "
                    f"{r['error_km']:.0f} | {r['uniform_error_km']:.0f} | {r['null_error_km_median']:.0f} | "
                    f"{r['n_other_places_closer_to_best_cell']} of {r['n_other_places']} | "
                    f"{_yn(r['inside_50'])} | {_yn(r['inside_90'])} | "
                    + ("" if r["share_50"] is None else f"{100 * r['share_50']:.1f} %") + " | "
                    + ("" if r["share_90"] is None else f"{100 * r['share_90']:.1f} %")
                    + f" | {r['percentile']:.2f} | {r['n_other_places_ranked_at_least_as_well']} of "
                    f"{r['n_other_places']} | {r['log_score_bits']:+.2f} |")
            if mode == "date_unknown":
                mo = r["month"]
                line += (f" {MONTHS[mo['best_month'] - 1]} ({mo['p_best_month']:.2f}) | "
                         f"{MONTHS[mo['true_month'] - 1]} | {mo['p_true_month']:.2f} |" if mo else " | | |")
            lines.append(line)
        lines.append("")
    lines += ["### Accepted species against the source's list (date-known run; for information only)", "",
              "| case | listed by the source | of those, accepted | of those, detected but not accepted | "
              "of those, not detected | accepted, not on the list |", "|---|---|---|---|---|---|"]
    for r in doc["modes"]["date_known"]["cases"]:
        c = r["species_vs_source"]
        lines.append(f"| {r['id']} | {c['n_listed']} | {len(c['listed_and_used'])} | "
                     f"{len(c['listed_detected_not_used'])} | {len(c['listed_not_detected'])} | "
                     f"{len(c['used_not_listed'])} |")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------------------------------------------
# figures


def _style(plt):
    plt.rcParams.update({
        "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
        "text.color": INK, "axes.labelcolor": INK, "axes.edgecolor": NEUTRAL, "xtick.color": MUTED,
        "ytick.color": MUTED, "xtick.labelcolor": INK, "ytick.labelcolor": INK, "font.size": 9,
        "axes.spines.top": False, "axes.spines.right": False, "grid.color": GRIDLINE, "grid.linewidth": 0.6,
    })


def contact_sheet(path, doc, mode, runs_root):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap, LogNorm
    from matplotlib.lines import Line2D

    _style(plt)
    cmap = LinearSegmentedColormap.from_list("blues", BLUES)
    norm = LogNorm(vmin=0.1, vmax=100.0, clip=True)
    rows = doc["modes"][mode]["cases"]
    fig, axes = plt.subplots(4, 4, figsize=(15.5, 10.2), dpi=100)
    rings = load_outline()[0]
    im = None
    for ax, r in zip(axes.flat, rows):
        result, cfg, grid, p = grade.load_run(Path(runs_root) / mode / r["id"])
        ratio = (p / grid.area_km2) * grid.total_area_km2
        full = np.full((grid.n_rows, grid.n_cols), np.nan)
        full[grid.row, grid.col] = ratio
        extent = [grid.lon0, grid.lon0 + grid.step * grid.n_cols, grid.lat0, grid.lat0 + grid.step * grid.n_rows]
        im = ax.imshow(full, origin="lower", extent=extent, cmap=cmap, norm=norm, aspect=1.3,
                       interpolation="nearest")
        for ring in rings:
            ax.plot(ring[:, 0], ring[:, 1], color=MUTED, lw=0.4)
        xs = grid.lon0 + grid.step * (np.arange(grid.n_cols) + 0.5)
        ys = grid.lat0 + grid.step * (np.arange(grid.n_rows) + 0.5)
        for level, style in ((0.9, ":"), (0.5, "-")):
            mask, _, _ = score.region(p, grid.area_km2, level, cfg)
            inside = np.zeros((grid.n_rows, grid.n_cols))
            inside[grid.row[mask], grid.col[mask]] = 1.0
            if 0 < inside.sum() < inside.size and not (level == 0.9 and mask.all()):
                ax.contour(xs, ys, inside, levels=[0.5], colors=INK, linewidths=0.9, linestyles=style)
        blat, blon = _best(result, grid, cfg)
        ax.plot(blon, blat, marker="o", ms=8, mfc="none", mec=INK, mew=1.5, ls="none")
        ax.plot(r["truth"]["lon"], r["truth"]["lat"], marker="*", ms=14, mfc=ORANGE, mec=SURFACE, mew=0.9, ls="none")
        verdict = "FAILED" if r["status"] != "ok" else ("region" if r["verdict"] == "region" else "no usable cue")
        ax.set_title(f"{r['id']}  {r['place']}, {MONTHS[int(r['date'][5:7]) - 1]}\n{verdict}; {r['error_km']:.0f} km; "
                     f"in 50 %: {_yn(r['inside_50'])}, in 90 %: {_yn(r['inside_90'])}", fontsize=8.5, loc="left")
        ax.set_xticks([])
        ax.set_yticks([])
        for side in ax.spines.values():
            side.set_visible(False)
    for ax in list(axes.flat)[len(rows):]:
        ax.axis("off")
    key = axes.flat[len(rows)]
    handles = [
        Line2D([], [], marker="*", ms=13, mfc=ORANGE, mec=SURFACE, ls="none", label="true place (added after grading)"),
        Line2D([], [], marker="o", ms=8, mfc="none", mec=INK, mew=1.5, ls="none", label="best cell"),
        Line2D([], [], color=INK, lw=0.9, ls="-", label="50 % region"),
        Line2D([], [], color=INK, lw=0.9, ls=":", label="90 % region"),
    ]
    key.legend(handles=handles, loc="upper left", frameon=False, fontsize=9)
    cax = axes.flat[len(rows) + 1].inset_axes([0.05, 0.62, 0.9, 0.08])
    bar = fig.colorbar(im, cax=cax, orientation="horizontal")
    bar.set_label("probability per km², times the uniform map (clipped to 0.1–100)", fontsize=8)
    bar.outline.set_visible(False)
    fig.suptitle(f"bird-locate v0.1, {MODE_TITLE[mode]}: the 14 test maps. Titles give the verdict and the distance "
                 "from the best cell to the true place.", fontsize=11, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(path)
    plt.close(fig)


def null_figure(path, doc):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    _style(plt)
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 6.2), dpi=110, sharey=True)
    for ax, mode in zip(axes, MODES):
        rows = doc["modes"][mode]["cases"]
        for y, r in enumerate(rows):
            ax.plot(r["null_errors_km"], [y] * len(r["null_errors_km"]), marker="o", ms=4.5, mfc=NEUTRAL,
                    mec=SURFACE, mew=0.6, ls="none", zorder=2)
            ax.plot([r["uniform_error_km"]], [y], marker="|", ms=13, mec=INK, mew=1.4, ls="none", zorder=3)
            ax.plot([r["error_km"]], [y], marker="o", ms=9, mfc=BLUE, mec=SURFACE, mew=1.2, ls="none", zorder=4)
            ax.annotate(f"{r['error_km']:.0f}", (r["error_km"], y), xytext=(0, 8), textcoords="offset points",
                        ha="center", fontsize=7.5, color=INK)
        ax.set_yticks(range(len(rows)))
        ax.set_yticklabels([f"{r['id']}  {r['place']}" for r in rows])
        ax.set_xlim(-80, 4600)
        ax.grid(axis="x")
        ax.set_axisbelow(True)
        ax.set_xlabel("distance from the map's best cell, km")
        ax.set_title(MODE_TITLE[mode], fontsize=10, loc="left")
        ax.tick_params(length=0)
    axes[0].invert_yaxis()          # shared axis: once
    handles = [
        Line2D([], [], marker="o", ms=9, mfc=BLUE, mec=SURFACE, ls="none", label="to the recording's own true place"),
        Line2D([], [], marker="o", ms=4.5, mfc=NEUTRAL, mec=SURFACE, ls="none",
               label="to each other case's place (null; other site clusters only)"),
        Line2D([], [], marker="|", ms=13, mec=INK, mew=1.4, ls="none",
               label="uniform map's best cell to the true place (no audio)"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, fontsize=9)
    fig.suptitle("Does a map point at its own place more than at the other cases' places?", fontsize=11, x=0.01,
                 ha="left")
    fig.tight_layout(rect=(0, 0.05, 1, 0.96))
    fig.savefig(path)
    plt.close(fig)


def months_figure(path, doc):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch

    _style(plt)
    rows = doc["modes"]["date_unknown"]["cases"]
    fig, axes = plt.subplots(3, 5, figsize=(14.5, 7.0), dpi=100, sharey=True)
    for ax, r in zip(axes.flat, rows):
        mo = r["month"]
        if not mo:
            ax.set_title(f"{r['id']}  {r['place']}\nno result", fontsize=8.5, loc="left")
            continue
        colours = [ORANGE if k + 1 == mo["true_month"] else BLUE for k in range(12)]
        ax.bar(range(12), mo["months"], color=colours, width=0.72)
        ax.axhline(1 / 12, color=MUTED, lw=0.8, ls="--")
        ax.set_xticks(range(12))
        ax.set_xticklabels([m[0] for m in MONTHS], fontsize=7.5)
        ax.tick_params(length=0)
        ax.grid(axis="y")
        ax.set_axisbelow(True)
        usable = "week named" if mo["week_verdict"] != "no_usable_date_cue" else "tool: no usable date cue"
        ax.set_title(f"{r['id']}  {r['place']}\nP(true month) {mo['p_true_month']:.2f}; {usable}", fontsize=8.5,
                     loc="left")
    for ax in list(axes.flat)[len(rows):]:
        ax.axis("off")
    axes.flat[len(rows)].legend(
        handles=[Patch(color=ORANGE, label="true month"), Patch(color=BLUE, label="other months"),
                 plt.Line2D([], [], color=MUTED, lw=0.8, ls="--", label="uniform (1/12)")],
        loc="upper left", frameon=False, fontsize=9)
    for ax in axes[:, 0]:
        ax.set_ylabel("probability of the month")
    fig.suptitle("bird-locate v0.1, date not given: probability of each month of the year, per case", fontsize=11,
                 x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(path)
    plt.close(fig)


def main(argv):
    runs_root, grades_root = argv[1], argv[2]
    doc = build(runs_root, grades_root)
    report.write_json(HERE / "summary.json", doc)
    figures = HERE / "figures"
    figures.mkdir(exist_ok=True)
    for mode in MODES:
        contact_sheet(figures / f"maps_{mode}.png", doc, mode, runs_root)
    null_figure(figures / "distance_vs_null.png", doc)
    months_figure(figures / "months_date_unknown.png", doc)
    for mode in MODES:
        print(mode, json.dumps({k: v for k, v in doc["modes"][mode]["aggregate"].items()
                                if not isinstance(v, (dict, list))}), file=sys.stderr)
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    print(tables_markdown(doc))      # the per-case tables of summary.md are this output, pasted in
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
