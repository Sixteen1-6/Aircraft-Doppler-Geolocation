"""Command line: python -m birdloc <command> ...   (run from the bird-locate/ folder)

  identify    AUDIO --out DIR                    list the classes heard, window by window (detections.csv)
  locate      AUDIO (--date YYYY-MM-DD | --no-date) [--range geomodel|gbif] [--detections CSV] [--out DIR]
                                                 where in CONUS the recording fits; takes no place and no truth
  grade       RESULT --lat LAT --lon LON [--date YYYY-MM-DD] [--out DIR]
                                                 grade one finished run against a known place
  fetch-case  ID... | all                        download and checksum test recordings from cases/cases.json
  run-cases   [ID...] [--no-date] [--range gbif] run locate on every case, with the audio and the date only
  baseline-cases [ID...]                         per case, the map that uses no audio: that month's checklists
  grade-cases RUNS_DIR [--truth FILE] --out DIR  grade all runs (separate process; the only reader of the truth)
  config                                         print the frozen configuration and its SHA-256

Exit codes: 0 done, 1 something failed, 2 wrong usage.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

from birdloc import paths
from birdloc.config import DEFAULT

RANGE_SOURCES = ("geomodel", "gbif")      # the same tuple as pipeline.RANGE_SOURCES (not imported: keep --help light)


def _date(text):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        raise argparse.ArgumentTypeError("date must be YYYY-MM-DD")
    from birdloc.grid import week_of
    try:
        week_of(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from None
    return text


def _cfg(a):
    overrides = getattr(a, "dev_override", None) or []
    try:
        return DEFAULT.with_overrides(overrides), bool(overrides)
    except (ValueError, TypeError) as exc:
        raise SystemExit(f"--dev-override: {exc}") from None


def cmd_identify(a):
    from birdloc import identify
    cfg, _ = _cfg(a)
    facts = identify.run(a.audio, a.out, cfg, a.allow_download)
    species = identify.summarise(identify.read_detections(Path(a.out) / "detections.csv"), cfg)
    print(f"{facts['n_rows']} window detections in {facts['duration_s']:.0f} s of audio, {facts['seconds']:.1f} s; "
          f"{len(species)} classes; written to {paths.shown(Path(a.out) / 'detections.csv')}")
    print(f"{'windows':>7} {'cmax':>6} {'E':>8}  class")
    for s in species[: a.top]:
        print(f"{s['n_windows']:7d} {s['cmax']:6.3f} {s['E']:8.2f}  {s['common_name']} ({s['scientific_name']}, "
              f"{s['taxon_group']})")
    return 0


def cmd_locate(a):
    from birdloc import pipeline
    cfg, modified = _cfg(a)
    date = None if a.no_date else a.date
    out = Path(a.out) if a.out else (paths.work_dir() / "locate" /
                                     f"{Path(a.audio).stem}_{'nodate' if a.no_date else date}_"
                                     f"{time.strftime('%Y%m%d-%H%M%S')}")
    result = pipeline.locate(a.audio, date, out, cfg, detections=a.detections, allow_download=a.allow_download,
                             make_map=not a.no_map, config_modified=modified, range_source=a.range, workers=a.workers)
    print(f"written to {paths.shown(out)}")
    return 0 if result["status"] == "ok" else 1


def cmd_grade(a):
    from birdloc import grade, report, score
    run_dir = Path(a.result)
    run_dir = run_dir.parent if run_dir.is_file() else run_dir
    g = grade.grade_run(run_dir, a.lat, a.lon, a.date)
    print(json.dumps(g, indent=2, ensure_ascii=False))
    if a.out:
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        report.write_json(out / "grade.json", {"schema": grade.GRADE_SCHEMA, "created_utc": report.now_utc(),
                                               "cases": [g]})
        if g["status"] == "ok":
            result, cfg, grid, p = grade.load_run(run_dir)
            regions = {}
            for level in cfg.region_levels:
                mask, mass, area = score.region(p, grid.area_km2, level, cfg)
                regions[f"{round(level * 100)}"] = {"mask": mask, "mass": mass, "area_km2": area,
                                                    "share_of_conus": area / grid.total_area_km2}
            report.plot_map(out / "map_graded.png", grid, p, regions, result["best"],
                            f"{result['input']['audio_file']}: error {g['error_km']:.0f} km, true place at area "
                            f"rank {g['percentile']:.2f} %", truth=(a.lat, a.lon))
    return 0 if g["status"] == "ok" else 1


def cmd_fetch_case(a):
    from birdloc import cases
    return cases.fetch_cases(a.ids)


def cmd_run_cases(a):
    from birdloc import cases
    return cases.run_cases(a.ids, no_date=a.no_date, runs_dir=a.runs_dir, range_source=a.range)


def cmd_baseline_cases(a):
    from birdloc import cases
    return cases.baseline_cases(a.ids, runs_dir=a.runs_dir)


def cmd_grade_cases(a):
    from birdloc import cases
    return cases.grade_cases(a.runs_dir, a.truth, a.out, paired=a.paired, maps=a.maps)


def cmd_config(a):
    print(json.dumps(DEFAULT.as_dict(), indent=2))
    print("sha256", DEFAULT.sha256())
    return 0


def build_parser():
    ap = argparse.ArgumentParser(prog="python -m birdloc", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("identify", help="list the classes heard in a recording")
    p.add_argument("audio")
    p.add_argument("--out", required=True, help="folder for detections.csv")
    p.add_argument("--top", type=int, default=30, help="classes to print (default 30)")
    p.add_argument("--allow-download", action="store_true", help="let the model files be downloaded if missing")
    p.set_defaults(fn=cmd_identify)

    p = sub.add_parser("locate", help="score CONUS for one recording (no place, no truth)")
    p.add_argument("audio")
    when = p.add_mutually_exclusive_group(required=True)
    when.add_argument("--date", type=_date, help="recording date, YYYY-MM-DD")
    when.add_argument("--no-date", action="store_true", help="date unknown: search place and week together")
    p.add_argument("--range", choices=RANGE_SOURCES, default=RANGE_SOURCES[0],
                   help="range source: the range model (default), or eBird checklist frequencies from GBIF "
                        "(needs --date and, the first time, the network)")
    p.add_argument("--detections", help="reuse a detections.csv instead of running the identifier")
    p.add_argument("--out", help="output folder (default: a new folder under $FLYOVER_DATA/work/birdloc/locate)")
    p.add_argument("--no-map", action="store_true", help="skip the map PNG")
    p.add_argument("--workers", type=int, help="processes that listen side by side (default 1); the result is the same")
    p.add_argument("--allow-download", action="store_true", help="let the model files be downloaded if missing")
    p.add_argument("--dev-override", action="append", metavar="KEY=VALUE",
                   help="development only: change a config value; the result is marked config_modified")
    p.set_defaults(fn=cmd_locate)

    p = sub.add_parser("grade", help="grade one finished run against a known place")
    p.add_argument("result", help="a run folder or its result.json")
    p.add_argument("--lat", type=float, required=True)
    p.add_argument("--lon", type=float, required=True)
    p.add_argument("--date", type=_date, help="true date, to grade the week of a date-unknown run")
    p.add_argument("--out", help="folder for grade.json and a map with the true place marked")
    p.set_defaults(fn=cmd_grade)

    p = sub.add_parser("fetch-case", help="download and checksum test recordings")
    p.add_argument("ids", nargs="+", help="case ids, or: all")
    p.set_defaults(fn=cmd_fetch_case)

    p = sub.add_parser("run-cases", help="run locate on test cases with the audio and the date only")
    p.add_argument("ids", nargs="*", help="case ids (default: all)")
    p.add_argument("--no-date", action="store_true", help="date-unknown mode: the date is not passed on")
    p.add_argument("--range", choices=RANGE_SOURCES, default=RANGE_SOURCES[0],
                   help="range source handed to locate (default: the range model)")
    p.add_argument("--runs-dir", help="where run folders go (default under $FLYOVER_DATA/work/birdloc/runs)")
    p.set_defaults(fn=cmd_run_cases)

    p = sub.add_parser("baseline-cases", help="per case, the no-audio map of that month's eBird checklists")
    p.add_argument("ids", nargs="*", help="case ids (default: all)")
    p.add_argument("--runs-dir", help="where the folders go (default under $FLYOVER_DATA/work/birdloc/runs)")
    p.set_defaults(fn=cmd_baseline_cases)

    p = sub.add_parser("grade-cases", help="grade all runs in a folder against the truth file")
    p.add_argument("runs_dir")
    p.add_argument("--truth", default=str(paths.TRUTH_FILE), help="truth file (default cases/truth.json)")
    p.add_argument("--out", required=True, help="folder for grade.json")
    p.add_argument("--paired", help="runs folder of the date-known mode, for the paired comparison")
    p.add_argument("--maps", action="store_true", help="also write one map per case with the true place marked")
    p.set_defaults(fn=cmd_grade_cases)

    p = sub.add_parser("config", help="print the frozen configuration")
    p.set_defaults(fn=cmd_config)
    return ap


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")   # species and recordist names on cp1252
    a = build_parser().parse_args(argv)
    try:
        return int(a.fn(a) or 0)
    except (FileNotFoundError, KeyError, ValueError, RuntimeError) as exc:
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
