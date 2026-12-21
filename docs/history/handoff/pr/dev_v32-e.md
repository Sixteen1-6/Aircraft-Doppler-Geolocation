# v3.2 PR-5e: the dev harness for K and C, the shift self-test, the K/C reports and V3.2.md (`dev/v32-e`, on `dev/v32-fast`)

HANDOFF item 2. **Mode A (no inputs.json) is unchanged: v3.1.1 (bit for bit with `STEP4_MODE=reference`), its
reports' HTML byte-identical without `--kc`.** Commits: `768aae6` to `c01e838`, `V3.2.md` at `488454d`, then the
review fixes (see "Review fixes" at the end). PR-6, the blind protocol, is dropped at the user's request.

## What

- **`dev/regress.py` runs K and C** from an inputs.json, never through config.json:
  - **new modes in `dev/clips.json`:**
    - `k3`: tol 3 s, the true start;
    - `k15`: tol 15 s, the start 10 s late;
    - `c60`: tol 60 s, the start floored to the minute.

    `none` and `tau3`/`tau15`/`tau60` (v3.1's config clock) are kept as they were. Without `DEV_TRUTH` every mode
    that gives a start is skipped.
  - **`--wrong-time`** adds K runs at the true start plus one of plan §4's mistakes, tol 3 s each (choice):
    - `kw_dst`: +3600 s;
    - `kw_utc`: −5 h (local time entered as UTC, k = 5 of {4…7});
    - `kw_len`: + the recording length;
    - `kw_round`: +25 s.

    A "located" in any of them is a false positive (`false_located`). A window off the ADS-B day is `refused`.
  - **`--wrong-date`** adds `kd7`: the true time of day 7 days later. It needs that day's ADS-B data, so it is
    skipped unless the day is present or `--fetch-days` is given. A "located" within 5 km is a weekly regular, counted
    apart; any other is a false positive.
  - **Mode A is not run twice.** A K/C run's mode A is seeded with a copy (not links) of the clip's finished `none`
    run.
  - **One salt per `DEV_CACHE`** is copied into each run, so tags and golden hashes repeat across DEV_OUTs.
  - **Outcome and grading:**
    - from each K/C folder's `result_k.json`: row, located, decoy p, scan flag, E[others], p_luck, mode A's verdict;
    - `given_flagged` means rows 2 or 4 of §1.4's table;
    - with `DEV_TRUTH`: error km, `located_wrong`, clock errors (metrics.json and summary.txt only), and the true
      pair's stage in a C folder.
  - **(fit − truth)/σ pulls** (5d review; PLAN PR-5 "reported as a check, never as a setting"), for v, d and t of
    the picker's fits and of K's measured fits:
    - each fit is matched to a heard pass within HOLD_TOL;
    - only aggregates (n, median |pull|, share beyond 3) go to `DEV_OUT/pulls.txt`;
    - DEV_TRUTH's heard t is the reception time of closest approach.
  - **`summary_pr.txt`** gains K/C rows. Wrong runs show only "false located". Numbers in seconds inside a verdict
    are masked.
  - **`golden.py`** records each K/C folder (keyed `K-<tag>`, inputs.json not hashed) and the salt's hash.
- **`dev/selftest_shift.py`**: the K/C check without the key (PLAN PR-5; dev_v32-c's real-data item 4). From a
  finished K or C folder, each random decoy is taken in turn as the given start. The pool is the given run plus the
  other decoys, and the result is decided by `kt_verdict.decide` itself, with no scan (decoys run none: check 2 is
  not exercised).
  - It reports how many rotated starts are "located" (false positives), their rows, and the bound
    1/(KC_DECOYS + 1) + 3σ.
  - It is report-only: exit 0, or exit 2 on an unreadable folder.
  - No absolute start is printed.
  - Rotations next to another decoy (they bias the rate low) are counted apart.
- **K/C reports:**
  - `trace_report.py --kc` and `slides.py --kc` add a K/C section after mode A's content: inputs (as offsets),
    measurement and joins, seeds, finalists, evidence, decoys, the offset scan, mode A alongside, the table row and
    the verdict;
  - a "by hand" slide reproduces the decoy p = (1 + k)/(n + 1) and the best answer's p_luck from the saved numbers;
  - run.sh builds them after each K/C verdict into `<mode>-<hash>/report/`, never over mode A's report. A failed
    K/C report no longer skips the later K/C runs; run.sh then ends with exit 1;
  - without `--kc` the code path and HTML are mode A's, byte for byte;
  - the inputs' free text is masked.
- **`us/V3.2.md`:** what v3.2 is and how to run it, including the PR #16 scorer. It also has:
  - every setting with its value, where it is read and its source;
  - the open judgement calls (31);
  - the real-data checks owed, by branch, with the commands;
  - the questions found while cross-checking.

## Settings and their sources

| Setting | Value | Source |
|---|---|---|
| k3 / k15 / c60 | τ 3 / 15 (+10 s) / 60 (floor) | PLAN PR-1's grid (3 s as the dev runs, 15 s the K/C boundary, 60 s a floored minute) |
| wrong-time offsets | +3600, −18000, +rec_len, +25 s | PLAN §4's four mechanisms; the values are choices inside each |
| wrong date | +7 days | PLAN PR-5 ("same weekday") |
| `PULL_BIG` | 3 | afg search_constraints' nsig |
| `EXCH` | 1/(KC_DECOYS + 1) | derived (review fix) |
| `KC_ENUM_MAX` | 16 | choice: subsets shown by hand up to 16 items |
| `COORD_ATOL`, `TIME_ATOL` | 1e-7 deg, 1e-3 s | choice (review fix) |

## How it was verified (no ADS-B day)

- **pytest: 578 passed** (the whole `us/tests` suite). This includes `test_regress.py`, `test_golden.py`,
  `test_selftest_shift.py`, `test_reports_kc.py`, `test_run_sh_modes.py` and `test_scorer.py`. Among the checks:
  - a mode-A-only DEV_OUT's golden record equals the one made with the previous golden.py;
  - the no-`--kc` report path is unchanged;
  - run.sh's mode-A lines are word for word v3.1.1's.
- `ruff check .` is clean. afg `tools/build.py check` passes.

## Must be checked on real data (by the user)

1. regress `--modes none,k3,k15,c60` on Oyster Bay, whose start is public, then `--wrong-time` and `--wrong-date`:
   no false "located"; K's runtime; whether the seeded mode A is reused (steps 2-5 skipped).
2. `selftest_shift.py --dev-out DEV_OUT` on those runs: the rotated "located" rate against its bound.
3. The K/C decks: they build, the by-hand numbers match, and the extra build time.
4. With `DEV_TRUTH` (the grader's): `pulls.txt` for the picker's fits against K's measured fits.

## Review fixes

Two reviewers (statistics and correctness; mode-A identity, completeness and rules) covered this branch and
`dev/v32-fast`; two independent skeptics checked each finding.

Fixed:
- **`golden.py close` used one relative tolerance for everything** (major, both). An hour of start time
  (1e-5 × 1.8e9 s) or tens of metres of site passed. Coordinates are now compared within 1e-7 deg and times
  within 1e-3 s, absolutely. Scores keep `--rtol`. Printed lines may move one unit in their last place; whole
  numbers are exact.
- **`close` skipped the K/C folders** (both reviewers, both skeptics each), though kt_score runs compiled too.
  They are now compared, including D<kk>/, with each folder's VERDICT line.
- **Golden records did not say which scorer ran** (both). They now hold `STEP4_MODE`, `STEP4_WORKERS` and numba's
  version.
- **`EXCH` and the tag length were hard-coded** (both). They come from `KC_DECOYS` and `modes.HASH_LEN`.
- **The pulls' t convention was unstated** (one of two). DEV_TRUTH's heard t is the reception time; v pulls
  include the wind.
- **HANDOFF was stale.** 5d, PR #16, 5e and the PR-6 drop are recorded.
- From V3.2.md's own questions:
  - the README named `compare --rtol` for `close`;
  - the `K_MERGE_JUMP_HZ_S` comment lacked afg's `2 df` floor.

Not changed:
- Test literals on the suite's public day (2024-04-06): refuted by both skeptics. Most are older than 5e, and the
  date is public.

The questions V3.2.md lists (§5) are for the user, chiefly the heard test's unsourced settings, which K and C use at
the finalists.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
