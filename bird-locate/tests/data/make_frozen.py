"""Rebuild the frozen real tables in this folder from the Oyster Bay recording and the real models.

    python tests/data/make_frozen.py            (from the bird-locate/ folder; needs the models and ffmpeg)

Nothing here is invented: the detections are the identifier's output on the real recording, the range tables are
the range model's output at real grid points. The tables are text CSV at 4 decimals so they diff and stay small.
PROVENANCE.md is rewritten with the inputs' checksums, the tool versions and the date.
"""
from __future__ import annotations

import csv
import hashlib
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRUE_PLACE = "40.876466, -73.524951 (public: given in the source video and in audio/clips.json)"
DATE = "2026-09-08"
SPECIES_48W = [                       # six used species for the small 48-week table
    "Corvus ossifragus_Fish Crow", "Sterna hirundo_Common Tern", "Larus smithsonianus_American Herring Gull",
    "Leucophaeus atricilla_Laughing Gull", "Melospiza melodia_Song Sparrow", "Pandion haliaetus_Osprey",
]


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _write_range(path, grid, weeks, labels, r):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["week", "cell", "lat", "lon", *labels])
        for k, week in enumerate(weeks):
            for c in range(grid.n_cells):
                w.writerow([week, c, f"{grid.lat[c]:.4f}", f"{grid.lon[c]:.4f}",
                            *(f"{v:.4f}" for v in r[k, c])])


def main():
    sys.path.insert(0, str(HERE.parents[1]))
    from birdloc import identify, paths, rangemodel, score
    from birdloc.config import DEFAULT as cfg
    from birdloc.grid import build_grid, week_of

    wav = paths.data_root() / "audio" / "oyster_bay_48k_mono.wav"
    work = paths.work_dir() / "frozen_build"
    work.mkdir(parents=True, exist_ok=True)
    clip = work / "oyster_bay_600s_180s.wav"
    subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-ss", "600", "-t", "180",
                    "-i", str(wav), "-c", "copy", str(clip)], check=True)
    ffmpeg = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True, check=True).stdout.splitlines()[0]

    # 1. detections: the 3-minute excerpt and the whole hour
    facts_clip = identify.run(clip, work / "clip", cfg)
    facts_full = identify.run(wav, work / "full", cfg)
    out_clip = HERE / "oyster_bay_600s_180s_detections.csv"
    out_full = HERE / "oyster_bay_detections.csv"
    identify.write_detections(out_clip, identify.read_detections(work / "clip" / "detections.csv"))
    identify.write_detections(out_full, identify.read_detections(work / "full" / "detections.csv"))

    # 2. range tables for the candidates of the whole hour
    species = identify.summarise(identify.read_detections(out_full), cfg)
    geo_labels, geo_path = rangemodel.load_labels(cfg)
    joined = dict(zip([s["label"] for s in species], rangemodel.join([s["label"] for s in species], geo_labels)))
    out_join = HERE / "oyster_bay_range_join.csv"
    with open(out_join, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["label", "range_join", "range_label"])
        for s in species:
            col, how = joined[s["label"]]
            w.writerow([s["label"], how, "" if col is None else geo_labels[col]])
    cand = score.candidates(species, joined, cfg)
    week = week_of(DATE)
    g1 = build_grid(1.0, cfg.lattice, cfg.outline_file, cfg.earth_radius_km)
    r1, _ = rangemodel.compute(g1, [joined[c][0] for c in cand], [week], cfg, geo_path, len(geo_labels))
    out_r1 = HERE / "range_w34_1deg.csv"
    _write_range(out_r1, g1, [week], cand, r1)
    g3 = build_grid(3.0, cfg.lattice, cfg.outline_file, cfg.earth_radius_km)
    weeks = list(range(1, cfg.n_weeks + 1))
    r3, _ = rangemodel.compute(g3, [joined[c][0] for c in SPECIES_48W], weeks, cfg, geo_path, len(geo_labels),
                               use_cache=False)
    out_r3 = HERE / "range_48w_3deg.csv"
    _write_range(out_r3, g3, weeks, SPECIES_48W, r3)

    versions = rangemodel.versions()
    files = [out_clip, out_full, out_join, out_r1, out_r3]
    lines = [
        "# Provenance of the frozen tables",
        "",
        "Written by `make_frozen.py`; do not edit by hand. Every number in these tables is real model output on",
        "the real Oyster Bay recording (the repository's development clip, whose true place is public).",
        "",
        f"- Built: {time.strftime('%Y-%m-%d')}, command `python tests/data/make_frozen.py` from `bird-locate/`.",
        f"- Recording: `$FLYOVER_DATA/audio/oyster_bay_48k_mono.wav`, SHA-256 `{_sha(wav)}`, "
        f"{facts_full['duration_s']:.2f} s, {facts_full['sample_rate_hz']} Hz mono. It is the 48 kHz mono decode "
        "of `audio/oyster_bay.webm` (SHA-256 in `audio/clips.json`) made by `scripts/fetch_data.py`.",
        f"- Recording date {DATE}, range-model week {week} of {cfg.n_weeks}. True place {TRUE_PLACE}.",
        f"- 3-minute excerpt: `ffmpeg -ss 600 -t 180 -i oyster_bay_48k_mono.wav -c copy`, {ffmpeg}.",
        f"- Identifier: `birdnet` {versions['birdnet']}, model file `{facts_full['acoustic_file']}` "
        f"({cfg.acoustic_model}); 3 s windows, no overlap, confidences from {cfg.keep_conf}, top_k "
        f"{cfg.top_k}, sensitivity {cfg.sensitivity}, one worker.",
        f"- Range model: file `{geo_path.name}` ({cfg.geo_model}) through onnxruntime {versions['onnxruntime']}, "
        f"{cfg.geo_threads} threads.",
        f"- Configuration SHA-256 at build time: `{cfg.sha256()}`.",
        "",
        "| File | Rows | Bytes | What |",
        "|---|---|---|---|",
        f"| `{out_clip.name}` | {facts_clip['n_rows']} | {out_clip.stat().st_size} | window detections, seconds 600 "
        "to 780 of the recording |",
        f"| `{out_full.name}` | {facts_full['n_rows']} | {out_full.stat().st_size} | window detections, the whole "
        "hour |",
        f"| `{out_join.name}` | {len(species)} | {out_join.stat().st_size} | for every class detected in the whole "
        "hour: how it was matched to a range-model class (exact label, scientific name, or none) |",
        f"| `{out_r1.name}` | {g1.n_cells} | {out_r1.stat().st_size} | range scores, week {week}, at the {g1.n_cells} "
        f"cells of the 1 degree grid, for the {len(cand)} candidate classes of the whole hour |",
        f"| `{out_r3.name}` | {g3.n_cells * len(weeks)} | {out_r3.stat().st_size} | range scores, all {len(weeks)} "
        f"weeks, at the {g3.n_cells} cells of the 3 degree grid, for {len(SPECIES_48W)} used species |",
        "",
        "Columns. Detections: `start_s, end_s, label, scientific_name, common_name, taxon_group, confidence` "
        "(confidence to 4 decimals; the taxon group comes from the label table shipped with the identifier). "
        "Range tables: `week, cell, lat, lon`, then one column per class label; `lat, lon` are the grid's "
        "evaluation points (the mean of a cell's land sample points) and values are rounded to 4 decimals.",
        "",
        "The coarse grids are built by `birdloc.grid.build_grid` with the same rules as the 0.25 degree grid; "
        "they only keep the tables small. `tests/test_models_live.py` (marker `model`) recomputes the two range "
        "tables, the join and the 3-minute detections from the models and compares them; the whole hour's "
        "detections are recomputed by its one slow test (markers `model` and `devdata`, a few minutes).",
        "",
    ]
    with open(HERE / "PROVENANCE.md", "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines))
    for f in files:
        print(f"{f.name}: {f.stat().st_size} bytes")


if __name__ == "__main__":
    main()
