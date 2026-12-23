# PR #16 in the v3.2 stack: the compiled scorer for step 4 and mode K (`dev/v32-fast`, on `dev/v32-d`)

This branch merges PR #16 (`dev/step4-speedup`, the compiled step 4 scorer, open against `main`) into the v3.2 stack
and extends it to modes C and K. PR #16's three commits are unchanged in its history, so merging #16 into `main` later
does not conflict with this branch. Commits: the merge `22ed2fb`, then `d71e6de` (the fixed 5d merged in). The joint
review of this branch and 5e found three defects in `golden.py close` and the golden environment; they are fixed on
`dev/v32-e` (see `dev_v32-e.md`, "Review fixes").

## What

- **From PR #16:**
  - `fastscore.py`: afg's brightness scorer as Numba loops, with the same formulas in the same order.
  - `check_fastscore.py`: compares it with afg's own scorer on real spots.
  - `numba` in `requirements.txt`.
  - Step 4 runs on threads in one process. The old `Pool(4)` failed on Windows, whose pool workers start empty, and
    copied the spectrogram into each worker.
- **`scorer.py`** (new): one driver for every pass that scores the spectrogram: step 4 in modes A and C, and
  `kt_score.py` in mode K, decoy runs included. kt_score had the same `Pool(4)` pattern.
  - `STEP4_MODE=fast` (the default): compiled, on `STEP4_WORKERS` threads (default 4). Without numba it falls back
    to `reference` and says so.
  - `STEP4_MODE=reference`: afg's own `score_point`, serially. Every output is v3.1.1's bit for bit: the same calls on
    the same spots in the same order. The fine pass keeps v3.1's four groups per window, whatever the thread count.
    PR #16's own reference mode used one group.
  - The fine pass swaps the compiled `score_point` into afg's `score_candidates` and always puts afg's back.
- **The clock in the compiled path.** `fastscore.score_spots(clocks=)` takes one (start, tol) per spot. Mode C's
  per-window clock and mode K's clock therefore run compiled, under afg's rule: a shift whose start falls outside the
  clock is not allowed, and a spot with none left scores -inf. PR #16's `score_spots` refused any clock.
- **Windows:**
  - the heard test's fork pools (`step3_quiet.py` with `QUIET_MODE=heard`, `kt_evidence.py`) run in one process
    where fork is missing, with the same results;
  - terrain tile temp files are named per thread too.
- **`STEP4_PRUNE` changes which pairs reach the fine pass.** A frozen run (`FROZEN=1`, `common.frozen_overrides`)
  and `blind_check.sh` refuse it, and `dev/regress.py` strips it. `STEP4_MODE` and `STEP4_WORKERS` pass through.
- **`dev/golden.py close A B --rtol 1e-5`:** two DEV_OUTs whose outputs are equal within a float tolerance, with
  integers, strings and order exact. It is for comparing the compiled default with `reference`. On `dev/v32-e`,
  coordinates and times are compared absolutely and the K/C folders are included.

## Which outputs change

- With `STEP4_MODE=reference`: none, in any mode.
- With the default (compiled), compared with v3.1.1:
  - the float scores in `coarse.npz`, `ranked.json`, `ranked_k.json` and what is computed from them differ in about
    the 7th digit, because afg sums float32 samples in float32 and fastscore sums them in float64;
  - PR #16 measured the same ranking on Oyster Bay: identical pair order over 2,801 pairs, the same 212 fine
    hypotheses, totals within 2e-6.
- step 4's and kt_score's logs gain a `scorer: ...` line.

## Settings and their sources

| Setting | Value | Source |
|---|---|---|
| `STEP4_MODE` | fast | PR #16 |
| `STEP4_WORKERS` | 4 | v3.1's `Pool(4)`; it changes the speed only |
| `STEP4_PRUNE` | 0 (off) | PR #16; frozen runs refuse it |
| `scorer.FINE_GROUPS` | 4 | v3.1's fine-pass groups, kept so that hypotheses with equal totals stay in v3.1's order |
| `golden.py close --rtol` | 1e-5 | choice: 5× PR #16's measured 2e-6 |

## How it was verified (no ADS-B day here)

- `tests/test_scorer.py`, 12 tests on a synthetic world (two straight flights, a spectrogram that hears both):
  - fast and reference coarse passes agree within 1e-5 with no clock, with one clock per spot (including spots
    outside their clock) and with one event (K);
  - reference equals afg's `score_point` spot by spot, bit for bit;
  - the fine pass gives the same hypotheses in the same order, and afg's `score_point` is restored, after an error
    too;
  - v3.1's grouping holds for any thread count;
  - the settings, the frozen `STEP4_PRUNE`, and golden's tolerance compare.
- `tests/test_mode_c_steps.py` was moved onto `scorer.py`: mode C's clock per spot and per fine group, and mode A's
  none.
- The whole `us/tests` suite passes (511). `ruff check .` is clean.

## Must be checked on real data

1. Mode A hash gate with `STEP4_MODE=reference`: `dev/regress.py --modes none`, then `golden.py compare` against a
   `dev/v32-d` record. Expect no difference.
2. Compiled against reference on every dev clip: `golden.py close`. Expect the same verdicts and finalists, and
   floats within 1e-5. Repeat `check_fastscore.py` on a spectrogram built by `run.sh`.
3. Speed of step 4 and of a K run with its decoys, on Linux and on Windows.
4. Windows: run.sh end to end. The heard test then runs in one process: check its runtime.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
