# v3.2: PR #32's one command and aria2 downloads on top of 5f, and parallel decoys (`dev/v32-g`, on `dev/v32-f`)

PR #32 (`dev/one-command-aria2`) was built on `dev/v32-e`. Its four commits on top of 5e (`55fdb68`, `1d14482`,
`c6c64f7`, `d6c4a4c`) are merged here onto `dev/v32-f` (5f) unchanged, so the faster downloads and `./locate` run
the newest v3.2 code. The merge had no conflicts. The only code this branch adds is run.sh's parallel decoys (`KC_DECOY_JOBS`, below).

## What it brings (PR #32's own description has the details)

- **`./locate AUDIO DATE [--start ... --tol ...]`** or **`./locate run.json`**: one command, run by uv, which installs
  the Python packages declared in the script (numpy, scipy, matplotlib, pillow, numba, imageio-ffmpeg). Only uv and
  aria2 are installed by hand.
- **Every download through aria2c** (`flyover-locate/flyloc/net.py`, and a copy in afg). The ADS-B day archive
  downloads on 8 connections and resumes when cut off. Missing terrain tiles are fetched in one batch. A file appears
  only when complete. An outage raises an error instead of reading as a missing file.
- Fixes: `run.sh` accepts a Windows drive path in `REC_ROOT` and no longer needs `realpath`.

## How it works with 5f

- `./locate` unsets only the settings that change a result without being an input (`QUIET_*`, `HEARD_*`, `SPEC`,
  `SCORE_STEADY`, `STEP4_PRUNE`, ...). `KC_PASS_TEST`, `STEP4_MODE` and `STEP4_WORKERS` pass through, so, for example,
  `KC_PASS_TEST=pass STEP4_WORKERS=16 ./locate run.json` runs mode K with the pass test and 16 scorer threads.
- run.sh's finished-folder refusal (5f) applies to `./locate`'s runs as well. A run is named after the audio, its
  date and 8 hex digits of the audio's SHA-256, so the same audio and date with another `KC_PASS_TEST` is refused,
  with the files to delete. Use another data folder (`--data`) for each value.

## How it was verified (no real data here)

- The walkthrough suite (630 passed), `ruff check .`, afg's 54 unit tests, afg's editions in sync, and the
  flyloc CLI parsing all pass on the merge.
- `./locate` and the aria2 downloads were checked on real data in PR #32 itself, on `dev/v32-e`. They are not re-run
  here.

## Must be checked on real data (by the user)

1. `./locate` on a dev clip, audio and date only: the same mode A verdict as `run.sh`.
2. `./locate run.json` with a start (mode K): runtime on the larger machine. PR #32 measured about 18 min of K
   scoring alone on 4 cores, so a K verdict with 19 decoy runs is about 9-10 hours there. `STEP4_WORKERS` sets the
   scorer's threads.
3. `KC_PASS_TEST=pass` through `./locate`, with its own `--data` folder.

## Parallel decoys (`KC_DECOY_JOBS`, run.sh)

Tests: `tests/test_run_sh_decoy_jobs.py` (stand-in interpreter: calls, order, concurrency, failure, resume, bad
values, stopping, `FROZEN=1`, `./locate`), `tests/test_run_sh_decoy_jobs_world.py` (kt_world through run.sh,
`tests/kt_runsh.py`); harness `handoff/harness/dev_v32-g_parallel_decoys.sh` (against ada57a2, with the strace
audit). Suite: 656 passed (630 before).

A K verdict reruns the whole K procedure at every decoy start (about 26: 19 random starts within ±2 h, the
whole-hour alternatives, ±the recording's length), `kt_seed.py` → `kt_score.py` → `kt_evidence.py` in each
`D<kk>/`, one after another: each decoy costs as much as the given start's own K run, so the decoys are most of a
K verdict's time. `KC_DECOY_JOBS=J` runs up to J
of them at once.

**What changes.** `run.sh` only (plus `./locate`'s docstring, the docs and tests); no step changes.

- `KC_DECOY_JOBS` unset, empty or 1: the loop before this change, call for call and line for line (tests, and
  `handoff/harness/dev_v32-g_parallel_decoys.sh` against ada57a2).
- J > 1 in mode K: each decoy is one background job (`kc_decoy_k`) running its three steps in order with its own
  `KC_DECOY`, with run()'s call, clock line and log (`$WALK_DATA/NAME.<tag>.D<kk>.<step>.log`) and the same skip
  rules; a decoy whose three outputs exist is not started. At most J at once (`jobs -pr` once a second: bash 3.2 has
  no `wait -n`). A failed step starts no further decoy; the running ones finish; each failed decoy's step and log
  end are printed; exit 1, no verdict. `kt_verdict.py` runs only after every job ended well. Stopped (INT, TERM,
  HUP), run.sh stops each running job's whole process tree: the job, its step and the step's workers, such as
  kt_evidence's heard-test pool (`kc_stop_jobs`, the tree found with `pgrep -P` before any kill).
- Mode C: one at a time whatever J (each decoy reruns step 3, 6-10 GB and 8 workers), with a log line saying so.
- Validation before any call: a whole number ≥ 1 (`04` is 4), else exit 2. Mode A never reads it. Not a frozen
  setting (it changes no file): `FROZEN=1`, `blind_check.sh` and `common.frozen_overrides` leave it alone, and
  `./locate` passes it through (not in `UNSET`).

**Same files, whatever J, whichever version.** The steps and their outputs are untouched, so a K folder made with
any J, or partly by ada57a2 and finished here (or the other way round), is the same folder: no new file, no rename,
nothing new for the finished-folder refusal (`modes.py passtest`) or `kt_verdict`'s `same_measurement` /
`same_pass_test`. Checked on kt_world through run.sh (`tests/test_run_sh_decoy_jobs_world.py`, the harness): the
K folders made with J = 1 and J = 4 are identical in every JSON and NPZ (177 files; timing fields and the root path
aside), `result_k.json` and the `VERDICT (K)` lines included; a folder cut after decoy 13 (D14 seeded only) and
finished with J = 4 is the J = 1 folder again; ada57a2's whole folder is the same folder; ada57a2's folder cut the
same way and finished here with J = 4, and this code's J = 4 folder cut and finished by ada57a2, are too. With J
unset or 1, run.sh's calls and stdout in mode K (and mode A, plain and `FROZEN=1`) are ada57a2's, stand-in
interpreter, clock lines blanked; `dev_v32-f_same_path.sh` with `BASE=ada57a2` passes as well.

**Collision audit** (V3.2.md §1.7 has the table). `strace -f` of every step of a J = 4 run on kt_world: each decoy
wrote only its own `D<kk>/` (`VERSION`, `inputs.json`, `seeds_k.json`, `patches_k.npz`, `ranked_k.json`,
`tracks_k.npz`, `evidence_k.json`, `tracks_evidence.npz`); the given run its own tag-folder files and
`tracks_scan.npz`; nothing else but `/dev/null`, anonymous temporary files and multiprocessing's random semaphores.
What kt_world stands in for, from the code: terrain tiles go to `$WALK_DATA/terrain` under a per-process,
per-thread `.part` name and are renamed whole (flyloc.net); numba's cache and `.pyc` files are written under a
temporary name and renamed; the ADS-B cache, the type table, the spectrogram, the picker's `work/`, mode A's folder
and `.kc_salt` exist before any decoy and are only read. No fix was needed.

**Measured on kt_world** (4 cores; synthetic, so the memory says nothing about a real day; four runs of each): per
decoy step peak resident memory about 155 MB (seed), 210 MB (kscore), 357 MB (evidence), the same with J = 1 and
J = 4 (getrusage of each step's process; the largest single process); the 26 decoy runs take 133-144 s one after
another, 55-58 s four at a time (about 2.4×); the whole run.sh mode K 151-161 s against 74-80 s. Each decoy step is
slower with four at once (kscore 2.3-2.5 s → 3.7-4.1 s mean: four jobs share four cores) but four run together.

**Sizing (V3.2.md §1.7).** P clips at once, C cores, R GB: J ≤ (R − about 4 GB) / (P × M), with M one decoy step's
peak (read it from the given run's `kt_evidence` / `kt_score`, e.g. `grep VmHWM /proc/<pid>/status`), and
`STEP4_WORKERS = max(1, ⌊C / (P × J)⌋)` (speed only; default 4 unchanged). J above C / P gains nothing.

**Two clones on one data folder.** Different recordings share no written path. One recording must run from one
clone at a time, and the picker's `work/NAME.*` sits in the clone, so a second clone continues a recording only
with that `work/` copied or linked. Two runs that still have to download or extract the same ADS-B day write the
same `.part` / `_tmp.npz` (flyloc.adsb).

**A step stopped while writing.** `write_json` and `np.savez` write in place. A decoy step writes its `.npz` first and
the `.json` run.sh checks last: stopped during the `.npz`, the step simply runs again; stopped during the `.json`,
the cut file counts as done and the next step fails on it (a JSON error at kscore or evidence, or `modes.py
passtest`'s refusal for `evidence_k.json`), naming it: delete it and run again. Not changed here (open call g2).

**Open calls:** g1 (mode C stays sequential), g2 (non-atomic writes), g3 (`STEP4_WORKERS` rule: max(1, ...), not
max(4, ...)), in V3.2.md §3.

**Must be checked on real data (by the user):** one decoy step's peak memory on a real day (M above); a K run with
J = 4 against J = 1 on one dev clip, `result_k.json` compared with `dev/golden.py compare`; the decoy phase's time
with J and `STEP4_WORKERS` set by the rule.
