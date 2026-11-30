# v3.2: PR #32's one command and aria2 downloads on top of 5f (`dev/v32-g`, on `dev/v32-f`)

PR #32 (`dev/one-command-aria2`) was built on `dev/v32-e`. Its four commits on top of 5e (`55fdb68`, `1d14482`,
`c6c64f7`, `d6c4a4c`) are merged here onto `dev/v32-f` (5f) unchanged, so the faster downloads and `./locate` run
the newest v3.2 code. The merge had no conflicts, and this branch adds no code of its own.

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
