# bird-locate v0.1: run record of the 14 test cases

Run on 2026-11-29 (UTC) on one Windows 11 laptop, CPU only, Python 3.13.14, birdnet 1.6.0, onnxruntime 1.32.0,
NumPy 2.5.5, soundfile 0.14.0, matplotlib 3.11.2, ffmpeg 8.1.1 (the full list: `../../requirements-lock.txt`).
Results and findings: `summary.md`. Numbers: `summary.json`. This file says what was run and what went wrong.

## Blockers and problems, first

No blocker. All 14 recordings were obtained and all 28 runs finished. Four things did not go as planned:

1. **One download failed once.** The first attempt to fetch BL03 (one 91.6 MB member of a 27.8 GB zip on
   Zenodo, read in 256 KiB range requests) stopped after 183.5 s with

   `NotObtained: HTTP 500 INTERNAL SERVER ERROR for https://zenodo.org/api/records/7079380/files/soundscape_data.zip/content`

   The fetcher retried only HTTP 429 and 503. It was changed to retry 500, 502 and 504 as well (same backoff,
   same limit of 4 tries), with a test. The second attempt succeeded: 352 range requests in 370 s. This change
   is in the frozen commit and touches no score.
2. **BL03 is fetched differently from the research note.** The note fetched only the first 16 MiB of the
   member's compressed stream. That leaves a truncated file with no checksum to compare, so the whole member
   is fetched instead (CRC-32 and size from the zip's directory, SHA-256 of the extracted file) and the case
   is cut to its first 600 s when the WAV is made (`clip_s` in the manifest, added to `cases.py` with a test).
   The audio the tool hears is the same first 600 s.
3. **The first download was made by a small script, not by `fetch-case`.** `fetch-case` needs the SHA-256 in
   the manifest before it accepts a file, and the checksums did not exist yet. A scratch script (not committed)
   used the package's own `net.py` (same client name, same pause and backoff) to download each file once and
   print its size and SHA-256. The manifest was written from that, and `fetch-case all` then re-hashed all 14
   files against the manifest ("reused, SHA-256 OK" for each) and made the 14 WAVs. Nobody has yet fetched the
   set from scratch with `fetch-case` alone. For the two Internet Archive files, the Archive's own SHA-1 also
   matched.
4. **The identifier ran about twice as fast in the second run** (214 s against 451 s for the same 14 files).
   The reason was not looked for (the same model, files and settings; probably files and model already in the
   operating system's cache). The times below are as measured.

Not done:

- Nothing was listened to. Whether a bird named by the identifier is really in a recording is not verified
  anywhere in these results.
- xeno-canto's terms on automated downloads were not read (9 files fetched, once each).
- No case was re-run, no setting was changed, no second version was tried.

## Code and configuration

| What | Value |
|---|---|
| Frozen code ("freeze v0.1") | commit `21b59c9d9e062a92a180b08cb45c00c45dd1b86e` |
| Verdicts committed before grading | commit `07ac2ceac4e82bef41e84b0049ee7a58a9195cee` |
| Configuration SHA-256 | `29e77938847fedf39f28fb3697976b8fed0f6f6f6da3423a4e78e7022a96e0b4` (unchanged since the package was built) |
| Models | acoustic `model-fp32-1486452fd754.onnx` (V3.0), range `model-fp32-0de81d222c23.onnx` (Geomodel V3.0.4) |
| Working tree during both runs | clean (`code_dirty: false` in all 28 results) |

What changed between the package as built (`4ab2454`) and the frozen commit: the two manifests and
`cases/README.md`; `clip_s` in `cases.py`; the retry on HTTP 500/502/504 in `net.py`; two tests. Nothing in
`identify.py`, `rangemodel.py`, `score.py`, `grid.py`, `pipeline.py`, `grade.py` or `config.py`.

## What was run, in order (times in UTC, 2026-11-29)

| Step | Command (from `bird-locate/`) | When | Wall time |
|---|---|---|---|
| First download of 13 files | scratch script over `birdloc.net` | 04:55 to 05:02 | 0.3 s to 94 s per file, 5 s pause between files |
| BL03, first attempt | same | 05:02 to 05:05 | 183.5 s, failed (HTTP 500, above) |
| BL03, second attempt | same, after the retry fix | 05:05 to 05:12 | 370 s, 352 range requests |
| Check and convert | `python -m birdloc fetch-case all` | 05:12 | 14 of 14 "SHA-256 OK"; 14 WAVs (48 kHz, mono, 16 bit, no metadata) |
| Tests, lint, blind check | `pytest bird-locate -q`, `ruff check .`, `blind_check.sh --allow-known-history` | before each commit | 69 passed, 6 deselected; "All checks passed!"; "0 failure(s), 2 warning(s)" |
| Freeze | commit `21b59c9` | 05:12 | |
| Main mode | `python -m birdloc run-cases` | 05:12:46 to 05:22:41 | 595 s |
| Extra mode | `python -m birdloc run-cases --no-date` | 05:22:41 to 05:37:41 | 900 s |
| Verdicts | 28 `result.json` copied unchanged to `date_known/`, `date_unknown/`; commit `07ac2ce` | 05:38 | |
| Grading | `python -m birdloc grade-cases RUNS/date_known --out GRADES/date_known --maps` | after `07ac2ce` | 19 s |
| | `python -m birdloc grade-cases RUNS/date_unknown --out GRADES/date_unknown --paired RUNS/date_known --maps` | | 18 s |
| Summary and figures | `PYTHONPATH=. python results/v0.1/make_summary.py RUNS GRADES` | after grading | about 20 s |

`RUNS` is `$FLYOVER_DATA/work/birdloc/runs/v0.1`, `GRADES` is `$FLYOVER_DATA/work/birdloc/grades/v0.1`. Each
`locate` process was given the WAV named by the case id and, in the main mode, the date; nothing else. The two
warnings of the blind check are the known ones about the repository's history (31 answer blobs and 7 commits of
the aircraft test suite reachable in history); they do not concern these cases.

The true places were read for the first time by `grade-cases`, after the verdict commit. One exception, made
before the runs and stated here: each true point was passed once to `grid.locate_cell` in a separate process
to check that it lies inside the search grid (all 14 do, snap distance 0 km). Nothing from that reached the
runs.

## Time per step

Seconds, as recorded in each `result.json` (`timing_s`). "Report" is writing the files and the map.

Main mode (audio and date):

| case | audio, s | identify | range | score | report | total |
|---|---|---|---|---|---|---|
| BL01 | 458 | 64.0 | 2.9 | 3.2 | 2.9 | 73.0 |
| BL02 | 115 | 12.4 | 2.7 | 6.2 | 2.5 | 23.8 |
| BL03 | 600 | 69.4 | 2.7 | 3.7 | 2.5 | 78.3 |
| BL04 | 300 | 32.0 | 2.7 | 1.6 | 2.3 | 38.6 |
| BL05 | 393 | 48.5 | 2.7 | 4.5 | 2.2 | 58.0 |
| BL06 | 363 | 43.9 | 2.7 | 2.1 | 2.5 | 51.2 |
| BL07 | 116 | 14.0 | 2.8 | 2.8 | 2.2 | 21.9 |
| BL08 | 80 | 10.4 | 2.6 | 18.3 | 2.3 | 33.7 |
| BL09 | 105 | 11.8 | 2.7 | 1.6 | 2.3 | 18.5 |
| BL10 | 349 | 44.4 | 3.9 | 2.4 | 2.2 | 53.0 |
| BL11 | 183 | 20.0 | 2.7 | 0.3 | 2.5 | 25.6 |
| BL12 | 133 | 14.9 | 2.7 | 2.3 | 2.4 | 22.3 |
| BL13 | 146 | 16.5 | 2.6 | 6.3 | 2.1 | 27.6 |
| BL14 | 421 | 48.6 | 2.7 | 1.1 | 2.3 | 54.6 |
| **sum** | **3761** | **450.9** | **39.1** | **56.4** | **33.1** | **580.0** |

Extra mode (audio only; the range model is asked for all 48 weeks):

| case | audio, s | identify | range | score | report | total |
|---|---|---|---|---|---|---|
| BL01 | 458 | 49.0 | 54.2 | 2.5 | 1.4 | 107.2 |
| BL02 | 115 | 8.1 | 44.9 | 4.1 | 1.1 | 58.4 |
| BL03 | 600 | 32.8 | 46.1 | 2.4 | 1.4 | 82.9 |
| BL04 | 300 | 13.3 | 46.8 | 1.6 | 1.5 | 63.2 |
| BL05 | 393 | 15.6 | 47.1 | 2.4 | 1.4 | 66.5 |
| BL06 | 363 | 14.9 | 45.6 | 1.9 | 1.3 | 63.8 |
| BL07 | 116 | 7.3 | 45.4 | 2.1 | 1.4 | 56.3 |
| BL08 | 80 | 5.7 | 0.1 | 10.1 | 1.4 | 17.3 |
| BL09 | 105 | 7.6 | 55.8 | 1.3 | 1.1 | 65.9 |
| BL10 | 349 | 15.4 | 45.5 | 1.7 | 1.4 | 64.1 |
| BL11 | 183 | 11.5 | 46.0 | 0.5 | 1.4 | 59.5 |
| BL12 | 133 | 9.0 | 43.7 | 1.2 | 1.4 | 55.4 |
| BL13 | 146 | 7.5 | 46.7 | 3.7 | 1.5 | 59.4 |
| BL14 | 421 | 16.6 | 46.8 | 1.6 | 1.5 | 66.5 |
| **sum** | **3761** | **214.4** | **614.8** | **37.3** | **19.3** | **886.4** |

The "score" time is longest where the map is flattest (BL08: 18.3 s), because the best cell is then searched
over a very large region.

## Changes after the run (no score changed)

After a review of the published results, these were changed in the code. None touches identification,
scoring, the grid, the grading or the configuration (SHA-256 unchanged, `29e77938...e0b4`), and no case was run
again. By the README's rule a run made with this code is labelled v0.1.1 in its run record; its `result.json`
still says version 0.1, because the version string is part of the frozen configuration.

- `net.py`: an answer whose body breaks, stalls or ends early while it is read is asked for again (same backoff,
  same 4 tries) and is then "not obtained", instead of ending `fetch-case all` with a traceback; a range answer
  shorter than asked for is refused; a half-written `.part` file is removed.
- `cases.py`: `fetch-case` reports any other error of one case as "not obtained" and goes on; `run-cases` checks
  that both model folders hold a model before the first case and stops with one message naming the command
  that downloads them, instead of recording every case as failed.
- `paths.py`, `pipeline.py`, `cases.py`: the error text written into a failed run's `result.json` no longer
  carries the machine's folders (data folder written `$FLYOVER_DATA`, home `~`, the audio's folder left out).
- Tests for all of the above, and for paths the review found untested; `requirements-lock.txt`; README.

Problems the review found in identification, scoring and grading are not fixed in v0.1. They are listed with
their likely effect under "Known issues in v0.1" in the README.

## Corrections

Text of `summary.md` corrected after the review, so that it matches the saved data. No result file, grading
file or figure was changed; `grading/*.grade_summary.md` are the grader's own output and keep the old digits.

- Six table cells were off by one unit in the last digit, because the stored values (log score at 3 decimals,
  region shares at 4) were rounded a second time for printing. Recomputed from `posterior.npy`: date known,
  BL07 log score +1.8053 bits (printed +1.80, now +1.81), BL10 90 % region 29.851 % of CONUS (29.8, now 29.9),
  BL13 77.252 % (77.2, now 77.3); date unknown, BL02 log score -0.4251 (-0.42, now -0.43), BL04 50 % region
  7.151 % (7.1, now 7.2), BL07 50 % region 17.953 % (17.9, now 18.0).
- Greater Prairie Chicken in BL14 was given "range score 0.10". 0.10 is the soft mask `min(1, 2r)`; the range
  score at the true cell is 0.051. Now "range score 0.05, soft mask 0.10".
- "Independence from the identifier's training data" counted BL03 among the cases independent of the
  identifier's data. BL03 is from a collection by two of the identifier's authors that was BirdCLEF test data.
  The split is now 10 cases (8.3 % mean rank, 9 of 10 "region") against 4 (14.3 %, 2 of 4), instead of 9
  (8.5 %, 8 of 9) against 5 (12.6 %, 3 of 5).
- "Winter is weaker" was a finding from 7 cases against 7 that is confounded with clip length and species
  count; it now says so, with the numbers.
- Added: a note that the "No information" values of region membership and size are not what the grader gives
  a uniform map (whose regions are all of CONUS under the tie rule), that BL05's and BL08's 50 % regions hold
  79 % and 98 % of the mass, and that the coverage p = 0.0002 is against `Bin(12, 0.5)` (about 0.0008 against
  the regions' actual masses, 0.0005 without the date); also where p = 0.0002 is quoted in the findings.

## Files in this folder

| File | What it is | Made |
|---|---|---|
| `date_known/BLxx.result.json`, `date_unknown/BLxx.result.json` | The tool's answer for each case and mode, unchanged copies. No truth in them. | before grading |
| `date_known/run_index.json`, `date_unknown/run_index.json` | Status and wall time per case | before grading |
| `grading/date_known.grade.json`, `grading/date_unknown.grade.json` | Output of `grade-cases`: every metric per case, calibration, the permutation test | after grading |
| `grading/*.grade_summary.md` | The grader's own short table | after grading |
| `summary.json` | Everything in `summary.md` as numbers, plus the case-level null, the month check and the species comparison | after grading |
| `summary.md` | Tables and findings | after grading |
| `figures/maps_date_known.png`, `figures/maps_date_unknown.png` | All 14 maps of each mode with the true place marked | after grading |
| `figures/distance_vs_null.png` | Each map's best cell against its own place and against the other cases' places | after grading |
| `figures/months_date_unknown.png` | Probability of each month when the date is not given | after grading |
| `make_summary.py` | The script that made `summary.json` and the figures | after grading |

The run folders themselves (detections, species tables, posterior arrays, per-case maps) stay under
`$FLYOVER_DATA/work/birdloc/` and are not in the repository.
