# v3.2 PR-1: dev harness, tests, CI (`dev/harness`, stacked on `chore/v3.2-cleanup`)

## What

- **`us/dev/regress.py`**: runs the dev clips of the committed, truth-free `us/dev/clips.json` (Oyster Bay
  hand-picked `recordings/oyster_bay`, automatic `recordings/oyster_bay_auto`, TS01-TS06) in modes `none`, `tau3`,
  `tau15` and `tau60`. 60 s is kept in the grid even though v3.1 only widens its clock filter with it.
  - **Runs are always blind.** Each run is `run.sh` on a copy of the recording in
    `DEV_OUT/runs/<clip>/<mode>/rec/NAME/`. The copy leaves out `answer_key.json` and the old `results*` folders.
    `ANSWER_KEY` points at a missing file. `DEV_TRUTH`, `ANSWER_KEY_FILE`, `START_UTC`, `CLOCK_TOL`, `SPEC`,
    `SCORE_STEADY`, `RECORDING`, `REC_ROOT` and any `QUIET_*`/`HEARD_*` variable are removed from the run's
    environment.
  - **Clock modes** add `"clock": {rec_start_utc, tol_s}` to `config.json` and every `S<k>/config.json`. Mode
    `none` removes any clock.
  - **Re-picks.** TS01 and TS04 have no committed v3.1 pick, so `pick_events.py` re-picks them once from
    `test-suite/clips/TS0x.flac` into `REC_ROOT=DEV_OUT/picks`. TS04's expected stop ("needs two") is recorded
    as `stopped`.
  - **Spectrograms.** Committed clips get their spectrograms and boxes from `dev/prepare.py` first.
  - **Shared data and caches.** `WALK_DATA` (or `FLYLOC_DATA`) is the existing ADS-B data folder; runs read it
    through `FLYLOC_DATA`. Terrain and map tiles live in one shared `DEV_CACHE`, symlinked into each run.
  - **Refusals.** `DEV_OUT`, `DEV_CACHE` and `DEV_TRUTH` are refused when they resolve inside the repo (symlinks
    are followed). `DEV_TRUTH` is also refused when it holds a clip id outside the dev set.
  - **Grading** happens afterwards, from `DEV_TRUTH` (`{lat, lon, rec_start_utc, pair, heard:[{t,type,v,d}]}`).
    It covers:
    - picker recall and precision (HOLD_TOL = 15 s);
    - how far the true pair got: step 2, step 3, coarse rank, fine rank, step 5 candidate, finalist (also when
      the key lists the pair in reverse order);
    - verdict, finalist count, E[others], best p_luck;
    - error km and clock error of the reported answer, plus the error of the top audio answer;
    - a `located_wrong` flag for answers more than 5 km off.

    Results go to `DEV_OUT/metrics.json`, with no sites or aircraft, and to a redacted `DEV_OUT/summary.txt`.
    Without `DEV_TRUTH`, the harness runs mode A and reports verdicts only.
  - **Golden hashes.** At the end it writes `DEV_OUT/golden.json`. A finished run is not repeated without
    `--force`. Other options: `--grade-only`, `--list`, `--clips`, `--modes`.
- **`us/dev/golden.py`**: content hashes of every output.
  - npz files are hashed per array (name, dtype.str, shape, C-order bytes), sorted by name.
  - JSON files go through json.loads, then dumps(sort_keys=True). Strings that contain DEV_OUT, or a path
    separator plus the run NAME, become `<path>`.
  - The picker's CSVs are hashed as bytes, and the VERDICT and finalist lines are hashed too.
  - `record` (a whole DEV_OUT, or one plain `run.sh` run) also writes the environment: interpreter,
    numpy/scipy/matplotlib/pillow, BLAS build and thread variables, PYTHONHASHSEED, git commit, and SHA-256 of
    the type table, each region npz, each audio file, each spectrogram and the terrain cache.
  - `compare` prints environment differences and exits 1 when any output differs.
  - The docstring and the README describe the determinism check: two DEV_OUTs, different PYTHONHASHSEED, one
    DEV_CACHE.
- **`us/dev/prepare.py`**: rebuilds `work/NAME.spec.npz`, `work/NAME.local.spec.npz` and `work/NAME.boxes.json`
  for a committed config. It calls `pick_events.spectrograms()`, the picker's own three afg commands, which were
  moved out of `main()` without changes. It then checks the audio length against `rec_len`, and the boxes against
  the config's `detections` list.
- **Pipeline-adjacent edits** (none to steps 1-5 or `common.py`):
  - `run.sh` calls `${PYTHON:-python3}` and honours `REC_ROOT`; a relative `REC_ROOT` is made absolute before
    the `cd`.
  - `pick_events.py` honours `REC_ROOT`; without it, the path is still `HERE/"recordings"`.
  - `trace_report.py` and `slides.py`: a `--key` file that does not exist now gives an ungraded report, not a
    crash. This is needed because `run.sh` passes `ANSWER_KEY` to the reports.
  - `blind_check.sh` fails while `DEV_TRUTH` is set, like `ANSWER_KEY_FILE`. Its `--help` range now prints the
    header only.
  - `.gitignore` adds `walkthrough/oyster_bay/us/recordings/_*/`.
- **Tests** (`us/tests/`, pytest, 77 tests, about 9 s, synthetic data only):
  - The conftest sets `RECORDING` (a fixture recording) and `WALK_DATA`/`FLYLOC_DATA` (tmp) before `common` is
    imported, and blocks `urllib.request.urlopen`.
  - Characterisation of `quiet_intervals`, `heights` (all three branches) and `resample`: the 45 s split (45 s
    joins, 46 s splits), the 30 s minimum piece, the 4 s grid, heading wrap through north, and duplicate times.
  - `curve_fits` on afg's emission-time Doppler:
    - exact at delta 0 and scale 1;
    - absorbs clock errors within ±5 s and pitch errors within ±8 %;
    - the exact fit is lost past ±5 s, and the rule fails at 15 s or more;
    - needs 50 % coverage;
    - the pitch step works only with split, and the mean pitch must stay within 8 %.
  - `ok_rule` and `power_gate` (the climb-rate criterion, the speed criterion, and the 5-sample minimum).
  - `flyovers()` for the v3, v2 and v2 hold-out-times-only config forms.
  - golden: an npz written twice (and compressed, in another member order) hashes the same; value, dtype and
    shape changes are seen; JSON order is ignored and paths are stripped; compare, its exit codes and
    record_dev_out.
  - regress: custody refusals, copying, clock injection, kept fits, picker scores, pair stage, grading,
    redaction, `run_one`, and `main` end to end with `run.sh` stood in.
  - prepare: on a synthetic WAV through the real afg commands.
  - `run.sh` with a stand-in interpreter (it honours PYTHON and REC_ROOT, keeps the step order and the S<k>
    loop, and passes `--key`).
- **Root CI** `.github/workflows/ci.yml`: checkout with `lfs: false` and `fetch-depth: 1`.
  - lint: ruff 0.17.6, report-only (`continue-on-error`).
  - tests on Python 3.11 and 3.13, after `pip install -r requirements.txt pytest`:
    - afg `tools/build.py check`, afg unittest and one afg selftest seed (about 1 min);
    - a flyloc CLI smoke test (`python -m flyloc --help` and `selftest --help`);
    - pytest on `walkthrough/oyster_bay/us/tests`.
  - blind-check: `test-suite/tools/blind_check.sh --allow-known-history` on the shallow clone. It runs there;
    history beyond the shallow boundary only produces its warning.
- **`us/README.md`**: notes on PYTHON, REC_ROOT and prepare, and a "Dev harness" section.

## Why

PLAN_v3.2.md, PR-1: no later change can be judged, or shown harmless, without a reproducible, blind run on the dev
clips and content hashes of every output.

## How it was verified (no ADS-B day, spectrograms or network on this machine)

- `python -m pytest walkthrough/oyster_bay/us/tests`: 77 passed (also with `PYTHONHASHSEED=7`, and in a clean
  worktree of the branch).
- `ruff check .` passes on the whole repo. `py_compile` passes on all changed Python. `bash -n` passes on
  `run.sh` and `blind_check.sh`.
- afg: `tools/build.py check` ok, 51 unit tests ok, `selftest --seed 7` ok (53 s).
- `blind_check.sh` with `DEV_TRUTH` set prints `FAIL  DEV_TRUTH is set in this environment`.
- `regress.py --list` works, and refuses a DEV_OUT inside the repo.
- `prepare.py TS02` reaches afg. It stops at audio decoding because this machine has no ffmpeg, so prepare was
  only exercised on a synthetic WAV.
- The `pick_events.py` diff was read line by line: the three afg calls are unchanged in arguments and order.

## What must still be checked on real data (Step 0 and the first matrix)

1. `dev/prepare.py` on every committed clip, with ffmpeg: the rebuilt boxes must equal each config's `detections`
   (TS02/03/05/06, oyster_bay_auto). A difference means another audio decode or afg, and must be recorded before
   any golden comparison.
2. Reproduce the committed v3.1 records (PLAN Step 0) with `regress.py --modes none,tau3`. Compare verdicts and
   counts with the TS02-TS06 RUN.md records and the redacted summary. The tau3 runs inject the exact key start,
   while the dev runs passed it through `START_UTC`; both give the same `rec_start_utc` up to ms rounding.
3. **Determinism:** run the matrix twice with PYTHONHASHSEED=1 and 2, into two DEV_OUTs with one DEV_CACHE.
   `golden.py compare` must print no output differences. This also checks the re-picked TS01/TS04 picks.
4. **`PYTHON` vs `python`:** if the machine's `python` and `python3` differ, record golden hashes with
   `PYTHON=python` and with the default, and compare (the plan's "run.sh calls ${PYTHON:-python3}, proven by the
   hashes").
5. **Reports:** with ANSWER_KEY missing, `trace_report.py` and `slides.py` should now finish ungraded. Check
   `reports_ok` in run.json. Map tiles need network, through the shared DEV_CACHE/tiles.
6. **Timing** of the whole matrix, against the plan's estimate of about 1-2.5 h warm.
7. **CI on GitHub:** the 3.11 job (requirements on 3.11), and `blind_check.sh` on the runner's shallow checkout.
8. **DEV_TRUTH:** the grader must make it outside git, including the order of `pair` (E1's plane first;
   regress also accepts the reverse and says so) and `heard[].t` in recording seconds of closest approach.

## Not done

- The plan's "end-to-end run on afg `simulate` output, report-only". The us/ pipeline needs a flyloc region cache
  in its own format plus terrain, so a synthetic end-to-end run is a bigger job than this PR. The prepare test runs
  the real afg spectrogram/detect commands on synthetic audio, and the regress `main` test runs the harness end to
  end with `run.sh` stood in.
- flyloc's real `selftest` in CI: it needs a cached ADS-B day and terrain tiles.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
