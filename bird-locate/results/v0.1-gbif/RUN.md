# bird-locate, second range source (`--range gbif`): run record of the 14 test cases

Run on 2026-11-29 (UTC) on one Windows 11 laptop, CPU only, Python 3.13, birdnet 1.6.0, onnxruntime 1.32.0.
Results and findings: `summary.md`. Numbers: `summary.json`. This file says what was run and what went wrong.

## Blockers and problems, first

No blocker. All 14 runs finished, no request to GBIF failed, and every candidate name was found in the dataset
or shown not to be a US bird. Three things to know:

1. **One result says `code_dirty: true` (BL02).** The code was not changed. While BL02 ran, an untracked draft
   of this folder's `make_summary.py` lay in the working tree, and the tool records any uncommitted file under
   `bird-locate/` as "dirty". The draft was moved out for the other 12 cases. BL02 was then run a second time
   from the clean tree into a scratch folder: `posterior.npy`, `species.csv` and `detections.csv` are identical
   byte for byte, and `result.json` differs only in `tool.code_dirty`, the request counts, the times and the
   timestamp. The first run is the one kept and graded.
2. **The interpolation between cells was chosen on the development recording**, after a first run on it
   without interpolation (true place outside the 90 % region, 10 km from a cell edge). That was before the
   freeze and before any test case; it is listed with the other departures from the research notes in the
   README. No constant was changed after the freeze, and v0.1's results on the test cases were not used to
   choose anything.
3. **GBIF's answers for empty tiles came in both forms**: 13 times HTTP 204 and twice HTTP 400 with "Tile is
   missing the expected layer: occurrence" during the test run. Both are read as zero, as intended.

Not done:

- Date-unknown mode was not run: this source is not built for it.
- Nothing was listened to.
- No case was re-run for a different result, no setting was changed, no second version was tried.
- GBIF's rate limits are not documented; 539 requests were made in all (145 while building, 394 in the test
  run), one at a time, about one per second. No HTTP 429 was received.

## Code and configuration

| What | Value |
|---|---|
| Frozen code and constants of this source | commit `d31f0265d8b8cb4c275124485c7611d86130f8d8` |
| Verdicts committed before grading | commit `066d2e42a0f1f09b0e5f2d5b6c73c02461e6d175` |
| Configuration SHA-256 (shared with v0.1) | `29e77938847fedf39f28fb3697976b8fed0f6f6f6da3423a4e78e7022a96e0b4`, unchanged |
| Constants of this source (`GbifConfig`) SHA-256 | `94189c72ae9b9488d6c1dd166e1e6b54fc8765f3bb93e1135478bc5dd4a8af84` |
| Identifier | acoustic `model-fp32-1486452fd754.onnx` (V3.0), as in v0.1. The range model is not loaded. |
| Data | EOD, eBird Observation Dataset, through `https://api.gbif.org`; DOI 10.15468/aomfnb; CC BY 4.0; accessed 2026-11-29 |
| Working tree during the run | clean for 13 cases; BL02 as in point 1 above |

What changed in the package for this source: `gbif.py` (new); `GbifConfig` in `config.py`; `score_frequency` and
a shared tail (`_finish`) in `score.py`; the `--range` option in `cli.py`, `pipeline.py`, `cases.py`; the
`baseline-cases` command; a status-returning `get` in `net.py`; in `grade.py` the "in range at the true place"
table reads the frequency threshold for runs of this source. The default source's formulas, constants and
results are untouched: re-grading the v0.1 date-known runs with the changed grader gives a `grade.json` equal
to the committed one in every field but the timestamp.

## What was run, in order (times in UTC, 2026-11-29)

| Step | Command (from `bird-locate/`) | When | Wall time |
|---|---|---|---|
| Development recording, first time | `locate ... --range gbif --detections tests/data/oyster_bay_detections.csv` | 05:57 to 05:59 | 138 s, 136 requests |
| Frozen tables for the tests, and one old name tried by hand | `python tests/data/make_frozen_gbif.py` | 06:02 to 06:04 | 9 more requests (the dataset's record, one cross-check count, 7 for the names `Accipiter cooperii` and `Astur cooperii`) |
| Freeze | commit `d31f026` (87 tests, ruff, blind check: 0 failures) | before 06:12 | |
| 14 cases | `python -m birdloc run-cases --range gbif` | 06:12 to 06:22 | 562 s, 394 requests |
| BL02 again, scratch folder | `run-cases BL02 --range gbif --runs-dir SCRATCH` | 06:22 | 10 s, 0 requests |
| No-audio baselines | `python -m birdloc baseline-cases` | 06:23 | under 1 min, 0 requests (all 8 months were cached) |
| Verdicts committed | commit `066d2e4` | after 06:23 | |
| Grading | `grade-cases RUNS/v0.1-gbif/date_known --out ... --maps`; the same for `checklist_baseline` and for `RUNS/v0.1/date_known` | 06:24 | about 1 min each |
| Tables and figures | `PYTHONPATH=. python results/v0.1-gbif/make_summary.py RUNS/v0.1 RUNS/v0.1-gbif GRADES` | after grading | about 1 min |

Runs are under `$FLYOVER_DATA/work/birdloc/runs/v0.1-gbif/{date_known,checklist_baseline}/<id>/`, gradings under
`$FLYOVER_DATA/work/birdloc/grades/v0.1-gbif/{gbif,checklist_baseline,default}/`. The GBIF answers are under
`$FLYOVER_DATA/birdloc/cache/gbif/` (540 files, 3.3 MB, with `requests.tsv`).

## Requests and names

- 394 requests in the test run: 379 answered HTTP 200, 13 HTTP 204, 2 HTTP 400 (the empty-tile text). 91
  answers came from the cache (species or months already asked for by an earlier case). Time spent waiting
  for GBIF: 389 s.
- 16 of all requests were for checklists (2 per month, 8 months); the rest were record counts and species tiles.
- 98 distinct candidate names over the 14 cases: 92 found under the identifier's own scientific name, 1 under
  GBIF's species key (Winter Wren), 5 known to the dataset but with fewer than 100 US records (Great Spotted
  Woodpecker, Large Hawk-Cuckoo, Mottle-cheeked Tyrannulet, European Green Woodpecker, Goldcrest), 0 unknown to
  the dataset.
- Checklists in the search area per month (2015 to 2025): 4.6 million (July) to 8.6 million (May). Geohash
  cells of the search area with fewer than 30 checklists: 2 to 7 of 484.

## Time per step (sum over the 14 cases, seconds)

| | identify | range | score | report | total |
|---|---|---|---|---|---|
| `--range gbif` | 134.5 | 393.0 | 14.2 | 18.9 | 562.1 |
| default (v0.1 run, for comparison) | 450.9 | 39.1 | 56.4 | 33.1 | 580.0 |

The identify step is the same code and settings in both; it ran faster here for reasons not looked for (v0.1's
own record notes the same spread between its two runs). The range step is network time: one request per second.
A second run of the same cases needs no request and its range step takes under a second per case.

## Files in this folder

- `date_known/BLxx.result.json`: the tool's result for each case with `--range gbif`, as committed before
  grading. `date_known/run_index.json`: the batch.
- `checklist_baseline/BLxx.result.json`: the no-audio map's record for each case (month, checklists, best cell,
  regions).
- `grading/gbif.grade.json`, `grading/checklist_baseline.grade.json` and their `grade_summary.md`: the grader's
  output. The default source's grading is `../v0.1/grading/date_known.grade.json`.
- `summary.json`, `summary.md`, `figures/` (2 PNG, 0.6 MB), `make_summary.py`.
