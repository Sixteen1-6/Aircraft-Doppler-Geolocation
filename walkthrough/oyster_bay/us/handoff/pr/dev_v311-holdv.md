# v3.1.1 PR-4b: step 5's speed window reaches 186 m/s (`dev/v311-holdv`, on `dev/v311-matcher`)

PLAN_v3.2 PR-4, fix **4b**, approved on 2026-11-29 (§5). **This PR changes results.** `PIPELINE_VERSION` stays
`"v3.1.1"`: 4a-4d together make v3.1.1.

## What

- `settings.py`:
  - New `V_WINDOW = 1.24`, next to `V_MAX`.
  - `HOLD_V = (15.0, V_MAX * V_WINDOW)`, which is 15 to 186 m/s. It was `(15.0, 120.0)`. The top is built from
    `settings.V_MAX`, not written as a literal.
  - `HOLD_TOL, HOLD_R` keep their values on their own line.
  - `UNKNOWN_JET_GS = V_MAX * V_WINDOW`. It was `V_MAX * 1.24`, so its value is unchanged. PR-1b's jet guard and
    step 5 now read one number, as the plan's item 5 for the heard check asks ("use 186 m/s (4b's bound)").
- `common.py` re-exports `V_WINDOW`, the same as every other setting.
- `step5_holdout.py`: no code change. Every use of `HOLD_V` already went through the setting:
  - pass 1's per-candidate speed check, which serves the timing test, the luck null and `n_hour`;
  - `minima_row`'s `at_matched_speed` column in holdout_diag.

  The module docstring gets a "v3.1.1 (PLAN_v3.2 4b)" section.
- README, "What v3.1.1 changes": a 4b bullet.

## Why

The picker keeps fits up to `V_MAX` = 150 m/s, which is afg's `physics.plausibility` `v_max`. Step 5 matched only
planes flying 15-120 m/s, so a hold-out fitted at turboprop speed (120-150 m/s) could never confirm, even with the
right plane in ADS-B. The plan's example is TS03, one clip, there only as an illustration: there the pass was
dropped by the picker before step 5. The fix comes from reading the picker's limit against step 5's, not from any
clip's outcome.

## Numbers and their sources

| Number | Value | Source |
|---|---|---|
| `V_MAX` | 150 m/s | existing (PR-3): afg `physics.plausibility(v_max=150.0)` |
| `V_WINDOW` | 1.24 | afg `physics.search_constraints` (afg/physics.py): a fit at v gets the speed window up to v + dv, with dv = max(3σ_v, v × `v_rel_margin` 0.20) + v × `c_rel_uncert` 0.04 ≥ 0.24 v. 1.24 is the narrowest top, reused (the plan's "afg's search-window floor, 20 % + 4 %"). Not fitted to any clip |
| `HOLD_V[1]` | 150 × 1.24 = 186 m/s | the two above. At 186 m/s, afg's own search window for a fit at `V_MAX` ends at its narrowest, so step 5 does not refuse a plane afg would match |
| `HOLD_V[0]` | 15 m/s | unchanged (v1-v3.1), for helicopters |

The test fixtures are synthetic. Their speeds, spot, epoch and seed are arbitrary, and the seed is labelled
"choice". `test_step5_holdv.py` reads 0.20, 0.04 and 150 from afg's own function signatures, so a change in afg
shows up as a failing test.

## Which outputs change (and which must not)

The change can only add candidates, namely planes whose ADS-B ground speed is in (120, 186] m/s. It never removes
one.

| Output | Changes? | Why |
|---|---|---|
| `holdout.json`: `holdout_hits`, `holdout_confirmed`, `holdout_evidence`, `explains` | yes, can only rise | hold-outs flown 120-186 m/s can now be confirmed, and a faster plane can now be a slower hold-out's match |
| `holdout.json`: luck q (`luck.per_flyover`), `weight_per_flyover`, `evidence_weight` | yes, q can only rise | the null uses the same window, so faster planes are luck trials too; the number of tries is unchanged |
| `holdout_chance_each` (from `n_hour`), and so the q of timing-only hold-outs | yes, rises | `n_hour` counts pieces inside `HOLD_V`; the fast ones now count |
| `answer_p_luck`, `best_p_luck`, `expected_chance_others`, `finalists`, `verdict` | possibly, either way | confirmations and q both rise |
| `suspect_flyovers`, `left_out` | possibly | they are built from the hits |
| `tracks_holdout.npz` | yes, when a fast plane gains a tuple | it gets that plane's ±400 s window; the old points are a subset |
| `holdout_diag.json` (a sidecar, not compared) | yes | more `checks` and `null` rows; `minima` `n_hour` and `at_matched_speed` rise |
| steps 1-4 outputs, the picker's files, `pairs.npz`, `pairs_diag.json`, `quiet*`, `ranked.json` | **must not change** | `HOLD_V` is used only by step 5; `UNKNOWN_JET_GS` keeps its value |
| step 5's printed lines | the finalist, luck and verdict lines | same as holdout.json |

## How it was verified (no ADS-B data and no spectrograms here)

The base runs used a detached worktree of `dev/v311-matcher` (41fdd90). The base's `golden.py` did all the hashing.

1. **Synthetic steps 2 and 5, unchanged harness** (`pr/dev_diagnostics_e2e_run_steps.py`: 29 planes, all at
   40-90 m/s):
   - `golden compare`: identical;
   - `holdout_diag.json` and the step 5 log are byte-identical;
   - this confirms that no plane inside v3.1's window is affected.
2. **The same harness with fast traffic** (`pr/dev_v311-holdv_fast_run_steps.py`): a fast hold-out H3 (a 140 m/s
   PC12-type plane, heard at 1800 s) plus one fast plane (135 m/s) that is not a fly-over. `golden compare` shows 2
   differences, both expected: `holdout.json` and `tracks_holdout.npz`. `holdout_diag.json` also changes, under
   "diag". `pairs.npz`, `pairs_diag.json`, `ranked.json` and `VERSION` are identical.
   - **The fix at work:** in the base, H3 was never matched at the true spot (#1: 2/3 confirmed). Now #1 confirms
     H3 at 0.19 Hz, giving 3/3 and evidence 5.3 → 10.0. The wrong spots #2 and #3 now test H3 too and reject it
     (7.0 and 4.2 Hz off).
   - The verdict stays "ambiguous", from the harness's stand-in #6 (the same pair 200 m and 1 s off).
   - p_luck goes 0.0061 → 4.4e-5, and E[others] 0.030 → 0.0002.
   - The H3 luck q stays 0.0092: there are 3 more null trials, and none confirms by luck.
   - `n_hour` rises by 2 per finalist (13-14 → 15-16, the two fast planes), and `holdout_chance_each` rises with it.
   - **Subset:** every base `checks` and `null` row is identical in the branch, with 4 checks and 3 nulls added.
     Every base `tracks_holdout` point is still there; the added points belong to the two fast planes only.
3. **Picker** (`dev/sim_e2e.py --seed 7`, base and branch):
   - stdout is identical;
   - `config.json` and the E json files are identical;
   - the E csv files differ only in their header's absolute spectrogram path, because the worktrees differ;
   - afg simulate's gzipped traces have identical contents.
4. **Unit tests**, `tests/test_step5_holdv.py`, 14 tests:
   - HOLD_V is 15 to 186 m/s;
   - V_WINDOW equals 1 + afg's `v_rel_margin` + `c_rel_uncert`, read from the signature;
   - `V_MAX` equals afg's `plausibility` `v_max`;
   - afg's window for a fit at `V_MAX` ends at exactly 186 m/s when σ_v is small, and wider otherwise;
   - HOLD_V's top is a `V_MAX × V_WINDOW` expression in settings.py (AST check), and follows `V_MAX` when it is
     changed (exec with V_MAX = 100);
   - `UNKNOWN_JET_GS` equals `HOLD_V[1]`;
   - pass 1 matches exactly 15 ≤ gs ≤ 186, both ends included, for traced and timing-only hold-outs (10, 190 and
     250 m/s are refused; 121, 150, 180 and 186 are matched);
   - `n_hour` and `holdout_chance_each` count the same window;
   - the luck null meets 150 and 180 m/s planes exactly where the moved test does, and not 190 m/s;
   - against pass 1 with v3.1's window (monkeypatched), every old timing and null tuple stays exactly, and every
     added one is a plane in (120, 186] m/s;
   - holdout_diag's `at_matched_speed` follows the window.

   The existing tests that used 130 m/s as "too fast" (`test_step5_luck`, `test_step5_matcher`) now use 200 m/s.
   4a's random days now draw speeds up to 220 m/s, so some planes fall in the new band and some above it.
   `test_settings` follows.
   - **Mutation check:** setting HOLD_V back to (15, 120) fails 11 of the 14 new tests.
5. Full suite **299 passed**. `ruff check .` is clean, and so is py_compile on every us/ file.

## Risk

- `HOLD_V` compares the plane's ADS-B **ground** speed, while `V_MAX` bounds afg's fitted speed, which is relative
  to the air (sound travels in the air). A 150 m/s fit with a tailwind of more than 36 m/s would have a ground speed
  above 186 m/s and still be refused. The plan is silent on wind; 1.24 already leaves 36 m/s of margin, and no
  wind term is added (it would be a new, unsourced number). Noted in step5_holdout.py's docstring.
- afg's window for a fit at `V_MAX` is wider than 186 m/s whenever 3σ_v > 0.2 v, so 186 m/s is afg's
  *narrowest* window, not every window. The docstring now says so.

## Review fixes (second commit)

- Commit and PR text: the dev-clip checks below (golden hashes changed, the redacted per-clip changes, the plan's
  "as 4a" gates) are listed as **still owed**; they need ADS-B.
- README 4b bullet: also names the timing-only chance (`holdout_chance_each`, via `n_hour`), `holdout_diag.json`'s
  minima (speed column) and `tracks_holdout.npz`.
- step5_holdout.py docstring: "afg's narrowest search window for a fit at V_MAX", plus the ground-vs-air note.
- tests: `test_settings.py`'s dangling comment points to test_step5_holdv; the V_MAX exec test asserts its
  `"V_MAX = 150.0"` anchor first; the heard-mode test now checks by AST that `HOLD_V[1]` and `UNKNOWN_JET_GS` are
  both written as `V_MAX * V_WINDOW` (it fails if `UNKNOWN_JET_GS` goes back to `V_MAX * 1.24`), instead of
  repeating the value check; 4a's random day notes its old 20-140 m/s range.
- No code path changed. Both synthetic harnesses (unchanged and fast-traffic) against c5827f3: `golden compare`
  identical, diag included; step5.log byte-identical, step2.log differs only in its output path. 299 passed, ruff
  clean.

## Must be checked on real data (`us/dev/regress.py` + `us/dev/golden.py`)

Run `dev/regress.py` into a **fresh** `DEV_OUT`. A work folder made by the 4a branch also says v3.1.1 and would be
reused without being re-run, so it must not be reused. Then run `golden.py compare` against the 4a record
(`dev/v311-matcher`).

1. **Only step 5 differs:** on every dev clip, only `holdout.json`, `tracks_holdout.npz` and step 5's verdict
   lines may differ, plus `holdout_diag.json` under "diag". Any step 1-4 or picker difference is a bug.
2. **Subset:** every 4a `checks` row (finalist, flyover, row, t_heard_s) is in 4b with the same rms. Every 4a
   `null` trial is in 4b with a best rms ≤ the old one. Every added check or trial is a plane with an ADS-B
   ground speed in (120, 186] m/s (cache row → gs). `minima` `n_hour` is ≥ 4a's.
3. **Plan gates (4b's check is "as 4a"):**
   - TS03 byte-identical against 4a;
   - TS05, and TS02's 1,523 km finalist, never located;
   - no "located" more than 5 km off on any dev clip.

   If any gate fails, this PR does not go in as is.
4. **Report per clip, redacted** (no registrations, ICAO addresses, coordinates or absolute times):
   - confirmations per finalist, before → after;
   - q per hold-out and `holdout_chance_each`, before → after;
   - p_luck, E[others] and the verdict;
   - how many confirmations and luck trials come from planes above 120 m/s;
   - how many fitted hold-outs on the dev clips are above 120 m/s at all (the plan expects few).
5. **Cost:** step 5's wall time per clip. The plan says none; there are a few more curve checks where fast traffic
   is in reach.

**Status: still owed.** Items 1-5 need ADS-B and have not been run: the dev-clip regress, the golden hashes that
change and the redacted per-clip changes. Approval should not rest on the synthetic tests alone.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
