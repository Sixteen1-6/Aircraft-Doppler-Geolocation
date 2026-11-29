"""The test cases: fetch and checksum the recordings, run the locator on each, hand the runs to the grader.

cases/cases.json holds what a run may know (where the audio comes from, its checksum, its date, its credit).
cases/truth.json holds the true places and is opened only by grade.py. `run-cases` starts one
`python -m birdloc locate WAV (--date D | --no-date) --out DIR` process per case, so the locator is given the
audio and the date and nothing else. Nothing here ever writes the manifest.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from birdloc import paths, report
from birdloc.config import DEFAULT, GBIF_DEFAULT

CASES_SCHEMA = "birdloc.cases/1"
ID_RE = re.compile(r"[A-Za-z0-9]{1,16}")
EXT_RE = re.compile(r"\.[a-z0-9]{2,5}")


def load_cases(path=None):
    """The manifest's case list, validated. Ids are opaque (no species, no place) and safe as file names."""
    with open(path or paths.CASES_FILE, encoding="utf-8") as fh:
        doc = json.load(fh)
    if doc.get("schema") != CASES_SCHEMA:
        raise ValueError(f"cases file: schema is {doc.get('schema')!r}, expected {CASES_SCHEMA!r}")
    cases = doc["cases"]
    seen = set()
    for c in cases:
        if not ID_RE.fullmatch(c["id"]) or c["id"] in seen:
            raise ValueError(f"cases file: bad or repeated id {c['id']!r}")
        if not EXT_RE.fullmatch(c["ext"]):
            raise ValueError(f"cases file: {c['id']}: bad ext {c['ext']!r}")
        if c["source"]["kind"] not in ("url", "zip_member"):
            raise ValueError(f"cases file: {c['id']}: unknown source kind {c['source']['kind']!r}")
        if "truth" in c or "lat" in c or "lon" in c:
            raise ValueError(f"cases file: {c['id']}: the manifest must not carry the true place")
        clip = c.get("clip_s")
        if clip is not None and (isinstance(clip, bool) or not isinstance(clip, (int, float)) or clip <= 0):
            raise ValueError(f"cases file: {c['id']}: clip_s must be a positive number of seconds")
        seen.add(c["id"])
    return cases


def select(cases, ids):
    if not ids or list(ids) == ["all"]:
        return cases
    by_id = {c["id"]: c for c in cases}
    unknown = [i for i in ids if i not in by_id]
    if unknown:
        raise KeyError(f"no such case id: {', '.join(unknown)}")
    return [by_id[i] for i in ids]


def source_file(case):
    return paths.audio_dir() / f"{case['id']}{case['ext']}"


def wav_file(case):
    return paths.audio_dir() / f"{case['id']}_48k_mono.wav"


def _crc(value):
    return int(value, 16) if isinstance(value, str) else value


def fetch_case(case):
    """Download (or reuse) one recording, check it, and make the 48 kHz mono WAV the locator reads.

    The WAV is written with no metadata: source tags can carry the species and the locality. A case with
    `clip_s` uses only that many seconds from the start of its source file (one case is the first ten minutes
    of a one-hour file); the checksum is always that of the whole source file.
    """
    from birdloc import net
    src, dst = case["source"], source_file(case)
    if src["kind"] == "url":
        how = net.download(src["url"], dst, case.get("bytes"), case["sha256"])
    else:
        how = net.download_zip_member(src["zip_url"], src["member"], dst, _crc(src.get("member_crc32")),
                                      src.get("member_bytes", case.get("bytes")), case["sha256"])
    wav = wav_file(case)
    if not wav.is_file() or how == "downloaded":
        if not shutil.which("ffmpeg"):
            raise net.NotObtained("ffmpeg not found on PATH")
        part = wav.with_name(wav.stem + ".part.wav")
        clip = ["-t", str(case["clip_s"])] if case.get("clip_s") else []
        done = subprocess.run(
            ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-i", str(dst), *clip,
             "-map_metadata", "-1", "-bitexact", "-ac", "1", "-ar", "48000", "-c:a", "pcm_s16le", str(part)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
        if done.returncode != 0 or not part.is_file():
            part.unlink(missing_ok=True)
            raise net.NotObtained(f"ffmpeg could not decode {dst.name}: {done.stderr.strip()[-400:]}")
        part.replace(wav)
    return how


def fetch_cases(ids):
    from birdloc import net
    failed = 0
    for case in select(load_cases(), ids):
        try:
            how = fetch_case(case)
            print(f"{case['id']}: {how}, SHA-256 OK, {wav_file(case).name} ready")
        except net.NotObtained as exc:
            failed += 1
            print(f"{case['id']}: not obtained: {exc}")
        except Exception as exc:          # anything else (a disk error, say) also ends this case only
            failed += 1
            print(f"{case['id']}: not obtained: {type(exc).__name__}: {exc}")
    return 1 if failed else 0


def missing_models(cfg=DEFAULT, range_source="geomodel"):
    """The model folders a locate run will need that hold no model file, as $FLYOVER_DATA/... paths.

    The layout is the one birdnet 1.6.0 writes: <kind>-models/v<version>/ with a labels_raw-* table and an
    onnx/ folder. The range model is not needed by the gbif source.
    """
    root = paths.models_dir()
    specs = [cfg.acoustic_model] + ([cfg.geo_model] if range_source == "geomodel" else [])
    missing = []
    for spec in specs:
        kind, version, backend = spec.split("/")
        folder = root / f"{kind}-models" / f"v{version}"
        if not list((folder / backend).glob("*.onnx")) or not list(folder.glob("labels_raw-*")):
            missing.append(paths.shown(folder))
    return missing


def default_runs_dir(no_date, cfg=DEFAULT, range_source="geomodel"):
    version = f"v{cfg.version}" if range_source == "geomodel" else f"v{cfg.version}-{range_source}"
    return paths.work_dir() / "runs" / version / ("date_unknown" if no_date else "date_known")


def run_case(case, out_dir, no_date, cfg=DEFAULT, range_source="geomodel"):
    """One locate process for one case: the WAV path and (unless no_date) the date are all it is given."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    wav = wav_file(case)
    result_file = out_dir / "result.json"
    result_file.unlink(missing_ok=True)
    block = {"case_id": case["id"], "audio_file": wav.name, "date": None if no_date else case["date"],
             "mode": "date_unknown" if no_date else "date_known"}
    if not wav.is_file():
        result = report.failed_result(cfg, f"audio not obtained: {wav.name} is missing (run fetch-case)", block)
    else:
        cmd = [sys.executable, "-m", "birdloc", "locate", str(wav), "--out", str(out_dir)]
        cmd += ["--no-date"] if no_date else ["--date", case["date"]]
        if range_source != "geomodel":
            cmd += ["--range", range_source]
        done = subprocess.run(cmd, cwd=paths.PROJECT_DIR, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", check=False)
        with open(out_dir / "run.log", "w", encoding="utf-8") as fh:
            fh.write(done.stdout + "\n--- stderr ---\n" + done.stderr)
        if result_file.is_file():
            result = report.read_json(result_file)
        else:
            tail = paths.scrub(done.stderr.strip() or done.stdout.strip(), folders=[wav.parent])[-600:]
            result = report.failed_result(cfg, f"locate exited with code {done.returncode} and wrote no result: "
                                               f"{tail}", block)
    result.setdefault("input", block)["case_id"] = case["id"]
    report.write_json(result_file, result)
    return result


def run_cases(ids, no_date=False, runs_dir=None, cfg=DEFAULT, range_source="geomodel"):
    """Run every selected case. A failing case is recorded as failed and the loop goes on; exit code 1 at the
    end if any failed. There is no way to change the configuration from here."""
    cases = select(load_cases(), ids)
    if not cases:
        print("no cases in the manifest")
        return 1
    if range_source == "gbif" and no_date:
        raise ValueError("the gbif range source needs the date: it is not built for date-unknown mode")
    missing = missing_models(cfg, range_source)
    if missing:                       # one clear stop, not one failed result per case
        print(f"no model files under {', '.join(missing)}. run-cases never downloads; fetch them once with\n"
              f"  python -m birdloc locate AUDIO --date YYYY-MM-DD --allow-download\n"
              f"(any recording; without --detections it loads, and so downloads, both models, 394 MB)")
        return 1
    runs_dir = Path(runs_dir) if runs_dir else default_runs_dir(no_date, cfg, range_source)
    commit, dirty = report.code_commit()
    print(f"birdloc v{cfg.version}, config {cfg.sha256()[:12]}, code {str(commit)[:10]}"
          + (" with uncommitted changes" if dirty else "") + f", mode {'date unknown' if no_date else 'date known'}"
          + ("" if range_source == "geomodel" else f", range source {range_source} "
                                                   f"(config {GBIF_DEFAULT.sha256()[:12]})"))
    index, failed = [], 0
    for case in cases:
        t0 = time.time()
        result = run_case(case, runs_dir / case["id"], no_date, cfg, range_source)
        ok = result["status"] == "ok"
        failed += not ok
        index.append({"id": case["id"], "status": result["status"], "verdict": result.get("verdict"),
                      "error": result.get("error"), "seconds": round(time.time() - t0, 1)})
        print(f"{case['id']}: " + (f"{result['verdict']}, {result['n_species_used']} species used"
                                   if ok else f"FAILED: {result['error']}") + f"  ({time.time() - t0:.0f} s)")
    doc = {"schema": "birdloc.run_index/1", "created_utc": report.now_utc(), "version": cfg.version,
           "config_sha256": cfg.sha256(), "code_commit": commit, "code_dirty": dirty,
           "mode": "date_unknown" if no_date else "date_known", "cases": index}
    if range_source != "geomodel":
        doc["range_source"] = {"name": range_source, "config_sha256": GBIF_DEFAULT.sha256()}
    report.write_json(runs_dir / "run_index.json", doc)
    print(f"{len(cases) - failed} of {len(cases)} cases ran; results in {paths.shown(runs_dir)}")
    return 1 if failed else 0


def baseline_cases(ids, runs_dir=None, cfg=DEFAULT, gcfg=GBIF_DEFAULT, client=None):
    """Per case, the map that uses no audio at all: where the eBird checklists of the case's month were made.

    It is written as a run folder (result.json, posterior.npy) so that `grade-cases` grades it exactly like a
    locator run. Only the case's date is used. A case whose counts cannot be fetched is recorded as failed.
    """
    import numpy as np

    from birdloc import gbif, net, score
    from birdloc.grid import grid_for

    cases = select(load_cases(), ids)
    runs_dir = Path(runs_dir) if runs_dir else (paths.work_dir() / "runs" / f"v{cfg.version}-gbif" /
                                                "checklist_baseline")
    grid = grid_for(cfg)
    client = client or gbif.Client(gcfg)
    commit, dirty = report.code_commit()
    index, failed = [], 0
    for case in cases:
        out_dir = runs_dir / case["id"]
        out_dir.mkdir(parents=True, exist_ok=True)
        block = {"case_id": case["id"], "audio_file": None, "date": case["date"], "mode": "checklist_baseline"}
        try:
            month = int(case["date"][5:7])
            p, stats = gbif.checklist_map(client, month, grid, gcfg)
        except net.NotObtained as exc:
            failed += 1
            result = report.failed_result(cfg, f"NotObtained: {exc}", block)
        else:
            regions = {}
            for level in cfg.region_levels:
                mask, mass, area = score.region(p, grid.area_km2, level, cfg)
                regions[f"{round(level * 100)}"] = {"mask": mask, "mass": round(mass, 4), "area_km2": round(area),
                                                    "share_of_conus": round(area / grid.total_area_km2, 4),
                                                    "n_cells": int(mask.sum())}
            first = regions[f"{round(cfg.region_levels[0] * 100)}"]["mask"]
            best_cell, expected_km = score.point_estimate(p, grid.lat, grid.lon, first, cfg)
            np.save(out_dir / "posterior.npy", p)
            result = {
                "schema": report.RESULT_SCHEMA, "status": "ok", "error": None,
                "tool": {"version": cfg.version, "code_commit": commit, "code_dirty": dirty,
                         "config_sha256": cfg.sha256(), "config_modified": False},
                "config": cfg.as_dict(), "input": block,
                "grid": {"step_deg": grid.step, "lattice": grid.lattice, "n_cells": grid.n_cells,
                         "area_km2": round(grid.total_area_km2), "outline_file": grid.outline_file,
                         "outline_sha256": grid.outline_sha256},
                "n_species_used": 0, "verdict": "checklist_baseline",
                "verdict_reason": f"no audio used: eBird checklists of month {month} per geohash-3 cell",
                "best": {"lat": round(float(grid.lat[best_cell]), 4), "lon": round(float(grid.lon[best_cell]), 4),
                         "cell_index": best_cell, "p_cell": float(f"{p[best_cell]:.6g}"),
                         "expected_error_km": round(expected_km, 1), "week": None},
                "regions": {k: {kk: vv for kk, vv in v.items() if kk != "mask"} for k, v in regions.items()},
                "weeks": None, "range_source": gbif.source_block(gcfg, stats),
                "files": {"posterior": "posterior.npy", "range_used": None},
                "species": [], "created_utc": report.now_utc(),
            }
        report.write_json(out_dir / "result.json", result)
        index.append({"id": case["id"], "status": result["status"], "error": result.get("error")})
        print(f"{case['id']}: " + ("checklist baseline written" if result["status"] == "ok"
                                   else f"FAILED: {result['error']}"))
    report.write_json(runs_dir / "run_index.json", {
        "schema": "birdloc.run_index/1", "created_utc": report.now_utc(), "version": cfg.version,
        "config_sha256": cfg.sha256(), "code_commit": commit, "code_dirty": dirty, "mode": "checklist_baseline",
        "range_source": {"name": "gbif", "config_sha256": gcfg.sha256()}, "cases": index})
    print(f"{len(cases) - failed} of {len(cases)} baselines written; results in {paths.shown(runs_dir)}")
    return 1 if failed else 0


def grade_cases(runs_dir, truth_file, out_dir, paired=None, maps=False):
    """Grade all runs under runs_dir. The truth file is opened by grade.py, in this separate command only."""
    from birdloc import grade
    dates = {c["id"]: c["date"] for c in load_cases()}
    doc = grade.grade_cases(runs_dir, truth_file, out_dir, dates=dates, paired_runs_dir=paired, maps=maps)
    text = grade.summary_markdown(doc)
    with open(Path(out_dir) / "grade_summary.md", "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    print(text)
    return 0
