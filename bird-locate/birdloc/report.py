"""Write what a run produced: result.json, species.csv, the regions as GeoJSON and a map PNG."""
from __future__ import annotations

import csv
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from birdloc import paths

RESULT_SCHEMA = "birdloc.result/1"
SPECIES_COLUMNS = ["label", "scientific_name", "common_name", "taxon_group", "n_keep", "n_windows", "cmax", "E", "q",
                   "status", "reason", "range_join", "rbar"]


def now_utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def code_commit():
    """(commit, dirty) of the checkout this code runs from, or (None, None) outside git."""
    try:
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=paths.PROJECT_DIR, capture_output=True, text=True,
                              check=True, timeout=20).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--", "."], cwd=paths.PROJECT_DIR,
                               capture_output=True, text=True, check=True, timeout=20).stdout.strip() != ""
        return head, dirty
    except (OSError, subprocess.SubprocessError):
        return None, None


def write_json(path, doc):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, indent=2, ensure_ascii=False, allow_nan=False)
        fh.write("\n")


def read_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def species_rows(rows):
    """The species table as it goes into result.json (numbers rounded, None kept)."""
    out = []
    for r in rows:
        out.append({
            "label": r["label"], "scientific_name": r["scientific_name"], "common_name": r["common_name"],
            "taxon_group": r["taxon_group"], "n_keep": r["n_keep"], "n_windows": r["n_windows"],
            "cmax": round(r["cmax"], 4), "E": round(r["E"], 4),
            "q": None if r["q"] is None else round(r["q"], 4),
            "status": r["status"], "reason": r["reason"], "range_join": r["range_join"],
            "rbar": None if r["rbar"] is None else float(f"{r['rbar']:.4g}"),
        })
    return out


def write_species(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=SPECIES_COLUMNS, lineterminator="\n")
        w.writeheader()
        for r in species_rows(rows):
            w.writerow({k: ("" if v is None else v) for k, v in r.items()})


def _rectangles(grid, mask):
    """Cells of a region merged into runs along each row: a list of GeoJSON polygon rings."""
    polys = []
    full = np.zeros((grid.n_rows, grid.n_cols), dtype=bool)
    full[grid.row[mask], grid.col[mask]] = True
    for r in range(grid.n_rows):
        cols = np.flatnonzero(full[r])
        if cols.size == 0:
            continue
        breaks = np.flatnonzero(np.diff(cols) > 1)
        starts = np.concatenate([[cols[0]], cols[breaks + 1]])
        ends = np.concatenate([cols[breaks], [cols[-1]]])
        s = round(grid.lat0 + grid.step * r, 4)
        n = round(s + grid.step, 4)
        for c0, c1 in zip(starts, ends):
            w = round(grid.lon0 + grid.step * int(c0), 4)
            e = round(grid.lon0 + grid.step * (int(c1) + 1), 4)
            polys.append([[[w, s], [e, s], [e, n], [w, n], [w, s]]])
    return polys


def write_regions(path, grid, regions):
    features = []
    for level, reg in regions.items():
        features.append({
            "type": "Feature",
            "properties": {
                "level_percent": int(level), "mass": round(reg["mass"], 4), "area_km2": round(reg["area_km2"]),
                "share_of_conus": round(reg["share_of_conus"], 4), "n_cells": reg["n_cells"],
                "note": "whole grid cells; area_km2 counts only the land share of coastal cells",
            },
            "geometry": {"type": "MultiPolygon", "coordinates": _rectangles(grid, reg["mask"])},
        })
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"type": "FeatureCollection", "features": features}, fh, separators=(",", ":"), allow_nan=False)
        fh.write("\n")


def plot_map(path, grid, p_cells, regions, best, title, truth=None):
    """Map of probability per unit area relative to the uniform map, with the 50 % and 90 % regions outlined."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LogNorm

    from birdloc.grid import load_outline

    ratio = (p_cells / grid.area_km2) * grid.total_area_km2          # 1 = the uniform map
    full = np.full((grid.n_rows, grid.n_cols), np.nan)
    full[grid.row, grid.col] = ratio
    extent = [grid.lon0, grid.lon0 + grid.step * grid.n_cols, grid.lat0, grid.lat0 + grid.step * grid.n_rows]
    fig, ax = plt.subplots(figsize=(10.5, 6.0), dpi=110)
    vmax = max(float(np.nanmax(ratio)), 1.01)
    vmin = max(min(float(np.nanmin(ratio)), 0.99), vmax / 1e4)
    im = ax.imshow(full, origin="lower", extent=extent, cmap="viridis", norm=LogNorm(vmin=vmin, vmax=vmax),
                   aspect=1.3, interpolation="nearest")
    for ring in load_outline()[0]:
        ax.plot(ring[:, 0], ring[:, 1], color="0.25", lw=0.5)
    xs = grid.lon0 + grid.step * (np.arange(grid.n_cols) + 0.5)
    ys = grid.lat0 + grid.step * (np.arange(grid.n_rows) + 0.5)
    for level, colour in zip(regions, ("white", "red")):
        inside = np.zeros((grid.n_rows, grid.n_cols))
        inside[grid.row[regions[level]["mask"]], grid.col[regions[level]["mask"]]] = 1.0
        if 0 < inside.sum() < inside.size:
            ax.contour(xs, ys, inside, levels=[0.5], colors=colour, linewidths=1.0)
        ax.plot([], [], color=colour, lw=1.0, label=f"{level} % region: {100 * regions[level]['share_of_conus']:.1f} % "
                                                   "of CONUS")
    ax.plot(best["lon"], best["lat"], marker="o", ms=7, mfc="none", mec="white", mew=1.6, ls="none",
            label="best cell")
    if truth is not None:
        ax.plot(truth[1], truth[0], marker="*", ms=13, mfc="yellow", mec="black", mew=0.8, ls="none",
                label="true place")
    ax.set_xlabel("longitude (degrees)")
    ax.set_ylabel("latitude (degrees)")
    ax.set_title(title, fontsize=10)
    ax.legend(loc="lower left", fontsize=8, framealpha=0.9, facecolor="0.55", labelcolor="white")
    fig.colorbar(im, ax=ax, shrink=0.8, label="probability per km², times the uniform map")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def failed_result(cfg, error, input_block, config_modified=False):
    commit, dirty = code_commit()
    return {
        "schema": RESULT_SCHEMA, "status": "failed", "error": error,
        "tool": {"version": cfg.version, "code_commit": commit, "code_dirty": dirty,
                 "config_sha256": cfg.sha256(), "config_modified": config_modified},
        "config": cfg.as_dict(), "input": input_block, "created_utc": now_utc(),
    }


def audio_name(path):
    return Path(path).name
