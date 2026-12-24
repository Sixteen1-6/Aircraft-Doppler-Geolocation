# Provenance of the frozen tables

Written by `make_frozen.py`; do not edit by hand. Every number in these tables is real model output on
the real Oyster Bay recording (the repository's development clip, whose true place is public).

- Built: 2026-11-28, command `python tests/data/make_frozen.py` from `bird-locate/`.
- Recording: `$FLYOVER_DATA/audio/oyster_bay_48k_mono.wav`, SHA-256 `25c52a63b2342420e03ca67f76ec32d342462998a1cf7d9edae96cdd0e3b674c`, 3600.18 s, 48000 Hz mono. It is the 48 kHz mono decode of `audio/oyster_bay.webm` (SHA-256 in `audio/clips.json`) made by `scripts/fetch_data.py`.
- Recording date 2026-09-08, range-model week 34 of 48. True place 40.876466, -73.524951 (public: given in the source video and in audio/clips.json).
- 3-minute excerpt: `ffmpeg -ss 600 -t 180 -i oyster_bay_48k_mono.wav -c copy`, ffmpeg version 8.1.1-full_build-www.gyan.dev Copyright (c) 2000-2026 the FFmpeg developers.
- Identifier: `birdnet` 1.6.0, model file `model-fp32-1486452fd754.onnx` (acoustic/3.0/onnx); 3 s windows, no overlap, confidences from 0.1, top_k None, sensitivity 1.0, one worker.
- Range model: file `model-fp32-0de81d222c23.onnx` (geo/3.0/onnx) through onnxruntime 1.32.0, 4 threads.
- Configuration SHA-256 at build time: `29e77938847fedf39f28fb3697976b8fed0f6f6f6da3423a4e78e7022a96e0b4`.

| File | Rows | Bytes | What |
|---|---|---|---|
| `oyster_bay_600s_180s_detections.csv` | 89 | 8984 | window detections, seconds 600 to 780 of the recording |
| `oyster_bay_detections.csv` | 1703 | 157511 | window detections, the whole hour |
| `oyster_bay_range_join.csv` | 147 | 10917 | for every class detected in the whole hour: how it was matched to a range-model class (exact label, scientific name, or none) |
| `range_w34_1deg.csv` | 908 | 290521 | range scores, week 34, at the 908 cells of the 1 degree grid, for the 42 candidate classes of the whole hour |
| `range_48w_3deg.csv` | 6048 | 395841 | range scores, all 48 weeks, at the 126 cells of the 3 degree grid, for 6 used species |

Columns. Detections: `start_s, end_s, label, scientific_name, common_name, taxon_group, confidence` (confidence to 4 decimals; the taxon group comes from the label table shipped with the identifier). Range tables: `week, cell, lat, lon`, then one column per class label; `lat, lon` are the grid's evaluation points (the mean of a cell's land sample points) and values are rounded to 4 decimals.

The coarse grids are built by `birdloc.grid.build_grid` with the same rules as the 0.25 degree grid; they only keep the tables small. `tests/test_models_live.py` (marker `model`) recomputes the two range tables, the join and the 3-minute detections from the models and compares them; the whole hour's detections are recomputed by its one slow test (markers `model` and `devdata`, a few minutes).
