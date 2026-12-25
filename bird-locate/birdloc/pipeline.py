"""One recording from audio to result: identify -> range -> score -> files.

`locate` is given an audio file and, in the main mode, its date. It takes no place, no truth and no case
metadata, and it never opens the truth file: grading is a separate command (grade.py).

The range step has two sources: the range model (default) and checklist frequencies from GBIF (`gbif`, date
known only). Everything before and after the range step is shared.
"""
from __future__ import annotations

import time
import traceback
from pathlib import Path

import numpy as np

from birdloc import identify, paths, rangemodel, report, score
from birdloc.config import GBIF_DEFAULT
from birdloc.grid import grid_for, week_of

RANGE_SOURCES = ("geomodel", "gbif")


def _input_block(audio_path, date, facts=None):
    return {
        "case_id": None,
        "audio_file": report.audio_name(audio_path),
        "audio_sha256": (facts or {}).get("audio_sha256"),
        "duration_s": (facts or {}).get("duration_s"),
        "date": date,
        "week": week_of(date) if date else None,
        "mode": "date_known" if date else "date_unknown",
    }


def locate(audio_path, date, out_dir, cfg, detections=None, allow_download=False, make_map=True,
           config_modified=False, log=print, range_source="geomodel", gbif_client=None, workers=None):
    """Run the whole method on one recording and write the outputs into out_dir. Returns the result dict.

    A failure is written as a result with status "failed" and the exact error text, then returned.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        if range_source not in RANGE_SOURCES:
            raise ValueError(f"unknown range source: {range_source}")
        if range_source == "gbif" and not date:
            raise ValueError("the gbif range source needs the date: it is not built for date-unknown mode")
        result = _locate(Path(audio_path), date, out_dir, cfg, detections, allow_download, make_map,
                         config_modified, log, range_source, gbif_client, workers)
    except Exception as exc:
        # no machine path in result.json: the data folder, the home folder and the audio's folder are scrubbed
        # from the message (the full traceback stays in error.txt)
        error = paths.scrub(f"{type(exc).__name__}: {exc}", folders=[Path(audio_path).parent])
        log(f"FAILED  {error}")
        with open(out_dir / "error.txt", "w", encoding="utf-8") as fh:
            fh.write(traceback.format_exc())
        try:
            block = _input_block(audio_path, date)
        except ValueError:
            block = {"case_id": None, "audio_file": report.audio_name(audio_path), "date": date}
        result = report.failed_result(cfg, error, block, config_modified)
        if range_source != "geomodel":
            result["range_source"] = {"name": range_source}
    report.write_json(out_dir / "result.json", result)
    return result


def _locate(audio_path, date, out_dir, cfg, detections, allow_download, make_map, config_modified, log,
            range_source="geomodel", gbif_client=None, workers=None):
    t_start = time.time()
    timing = {}
    week = week_of(date) if date else None
    if not audio_path.is_file():
        raise FileNotFoundError(f"no such audio file: {audio_path.name}")
    facts = {"audio_sha256": identify.file_sha256(audio_path)}

    # 1. identify -------------------------------------------------------------------------------------------
    t0 = time.time()
    det_file = out_dir / "detections.csv"
    if detections is None:
        facts.update(identify.run(audio_path, out_dir, cfg, allow_download, workers))
        reused = False
    else:
        facts.update(identify.audio_facts(audio_path))
        identify.write_detections(det_file, identify.read_detections(detections))
        reused = True
    rows = identify.read_detections(det_file)        # always scored from the file as written
    species = identify.summarise(rows, cfg)
    timing["identify"] = round(time.time() - t0, 2)
    log(f"identify  {timing['identify']:.1f} s  {len(rows)} window detections, {len(species)} classes"
        + ("  (detections reused)" if reused else ""))

    # 2. range ----------------------------------------------------------------------------------------------
    t0 = time.time()
    grid = grid_for(cfg)
    if range_source == "gbif":
        return _locate_gbif(out_dir, cfg, audio_path.name, date, facts, species, grid, timing, t_start, reused,
                            make_map, config_modified, log, gbif_client)
    geo_labels, geo_path = rangemodel.load_labels(cfg, allow_download)
    joins = rangemodel.join([s["label"] for s in species], geo_labels)
    joined = {s["label"]: j for s, j in zip(species, joins)}
    cand = score.candidates(species, joined, cfg)
    weeks = [week] if week else list(range(1, cfg.n_weeks + 1))
    r, range_stats = rangemodel.compute(grid, [joined[lab][0] for lab in cand], weeks, cfg, geo_path,
                                        len(geo_labels))
    timing["range"] = round(time.time() - t0, 2)
    log(f"range     {timing['range']:.1f} s  {len(cand)} classes x {len(weeks)} week(s) x {grid.n_cells} cells")

    models = {**rangemodel.versions(), "acoustic_file": facts.get("acoustic_file"), "geo_file": geo_path.name,
              "geo_threads": cfg.geo_threads, "detections_reused": reused}
    return assemble(out_dir, cfg, audio_path.name, date, facts, species, joined, cand, r, grid, timing, t_start,
                    models, range_stats, make_map, config_modified, log)


def _locate_gbif(out_dir, cfg, audio_file, date, facts, species, grid, timing, t_start, reused, make_map,
                 config_modified, log, client=None, gcfg=GBIF_DEFAULT):
    """The range step from GBIF checklist frequencies of the date's month, then the shared scoring and files."""
    from birdloc import gbif  # lazy: the default source never needs it

    t0 = time.time()
    month = int(date[5:7])
    by_label = {s["label"]: s for s in species}
    cand = score.frequency_candidates(species, cfg)
    client = client or gbif.Client(gcfg)
    f, info, stats = gbif.frequencies(client, [(lab, by_label[lab]["scientific_name"]) for lab in cand], month,
                                      grid, gcfg)
    timing["range"] = round(time.time() - t0, 2)
    log(f"range     {timing['range']:.1f} s  gbif: {len(cand)} classes, month {month}, {stats['requests']} requests, "
        f"{stats['cached']} answers from the cache")
    models = {**rangemodel.versions(), "acoustic_file": facts.get("acoustic_file"), "geo_file": None,
              "geo_threads": None, "detections_reused": reused}
    joined = {s["label"]: (None, info[s["label"]]["how"] if s["label"] in info else "none") for s in species}
    return assemble(out_dir, cfg, audio_file, date, facts, species, joined, cand, f, grid, timing, t_start, models,
                    stats, make_map, config_modified, log,
                    scorer=lambda: score.score_frequency(species, info, cand, f, grid.area_km2, grid.lat, grid.lon,
                                                         cfg, gcfg),
                    range_source=gbif.source_block(gcfg, {"month": month, "names": info}))


def assemble(out_dir, cfg, audio_file, date, facts, species, joined, cand, r, grid, timing, t_start, models,
             range_stats, make_map=True, config_modified=False, log=print, scorer=None, range_source=None):
    """Score, write the output files and build the result. Needs no model: everything it uses is passed in.

    scorer: a function returning the score dict, for a range source other than the range model (then joined,
    cand and r are not used here); range_source: that source's own block for the result.
    """
    out_dir = Path(out_dir)
    week = week_of(date) if date else None
    # 3. score ----------------------------------------------------------------------------------------------
    t0 = time.time()
    if scorer is None:
        res = score.score(species, joined, cand, r, grid.area_km2, grid.lat, grid.lon, cfg, date_known=bool(week))
    else:
        res = scorer()
    timing["score"] = round(time.time() - t0, 2)
    log(f"score     {timing['score']:.1f} s  {len(res['used_labels'])} species used")

    # 4. files ----------------------------------------------------------------------------------------------
    t0 = time.time()
    best_i = res["best"]["cell_index"]
    best = {
        "lat": round(float(grid.lat[best_i]), 4), "lon": round(float(grid.lon[best_i]), 4),
        "cell_index": best_i, "p_cell": float(f"{res['best']['p_cell']:.6g}"),
        "expected_error_km": round(res["best"]["expected_error_km"], 1),
        "week": res["weeks"]["best_week"] if res["weeks"] else None,
    }
    files = {"detections": "detections.csv", "species": "species.csv", "regions": "regions.geojson",
             "posterior": "posterior.npy", "range_used": None, "map": None}
    report.write_species(out_dir / files["species"], res["species"])
    report.write_regions(out_dir / files["regions"], grid, res["regions"])
    np.save(out_dir / files["posterior"], res["p_cells"])
    if week:
        files["range_used"] = "range_used.npy"
        # range scores fit float16; checklist frequencies go down to 1e-7 and need float32
        np.save(out_dir / files["range_used"], res["r_used"][0].astype(np.float16 if scorer is None else np.float32))
    mode = f"date {date} (week {week})" if week else "date not given"
    if make_map:
        files["map"] = "map.png"
        report.plot_map(out_dir / files["map"], grid, res["p_cells"], res["regions"], best,
                        f"{audio_file}, {mode}: {res['verdict'].replace('_', ' ')}, "
                        f"{len(res['used_labels'])} species used")
    timing["report"] = round(time.time() - t0, 2)
    timing["total"] = round(time.time() - t_start, 2)

    commit, dirty = report.code_commit()
    wk = res["weeks"]
    result = {
        "schema": report.RESULT_SCHEMA,
        "status": "ok",
        "error": None,
        "tool": {"version": cfg.version, "code_commit": commit, "code_dirty": dirty,
                 "config_sha256": cfg.sha256(), "config_modified": config_modified},
        "config": cfg.as_dict(),
        "models": models,
        "input": _input_block(audio_file, date, facts),
        "grid": {"step_deg": grid.step, "lattice": grid.lattice, "n_cells": grid.n_cells,
                 "area_km2": round(grid.total_area_km2), "outline_file": grid.outline_file,
                 "outline_sha256": grid.outline_sha256},
        "n_classes_detected": len(species),
        "n_species_used": len(res["used_labels"]),
        "trust": {"E0": round(res["e0"], 4), "E_ctrl": round(res["e_ctrl"], 4), "alpha": round(res["alpha"], 4),
                  "S_q": None if res["s_q"] is None else round(res["s_q"], 4)},
        "verdict": res["verdict"],
        "verdict_reason": res["verdict_reason"],
        "conflict": {"min_out_of_range": res["conflict"]["min_out_of_range"],
                     "bound": round(res["conflict"]["bound"], 3), "flagged": res["conflict"]["flagged"]},
        "best": best,
        "regions": {k: {"mass": round(v["mass"], 4), "area_km2": round(v["area_km2"]),
                        "share_of_conus": round(v["share_of_conus"], 4), "n_cells": v["n_cells"]}
                    for k, v in res["regions"].items()},
        "weeks": None if wk is None else {
            "verdict": wk["verdict"], "best_week": wk["best_week"],
            "expected_error_weeks": None if wk["expected_error_weeks"] is None
            else round(wk["expected_error_weeks"], 2),
            "set90_weeks": wk["set90_weeks"], "set90_mass": round(wk["set90_mass"], 4),
            "posterior": [float(f"{x:.6g}") for x in wk["posterior"]],
            "months": [round(float(x), 4) for x in wk["months"]],
        },
        "range_stats": range_stats,
        "timing_s": timing,
        "files": files,
        "species": report.species_rows(res["species"]),
        "created_utc": report.now_utc(),
    }
    if range_source is not None:
        result["range_source"] = range_source
    log(f"verdict   {result['verdict']}: {result['verdict_reason']}")
    log(f"best cell {best['lat']:.2f}, {best['lon']:.2f}; "
        + "; ".join(f"{k} % region {v['area_km2']:,} km² ({100 * v['share_of_conus']:.1f} % of CONUS)"
                    for k, v in result["regions"].items()))
    if wk is not None:
        log(f"time of year: {wk['verdict']}"
            + (f", best week {wk['best_week']} of {cfg.n_weeks}" if wk["best_week"] else ""))
    return result
