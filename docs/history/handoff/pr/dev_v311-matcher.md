# v3.1.1 PR-4a: step 5's matcher tests every pass (`dev/v311-matcher`, on `dev/refactor`)

PLAN_v3.2 PR-4, fix **4a**, approved on 2026-11-29 (§5, decision 1: 4a goes into mode A as v3.1.1).
**This PR changes results.** `PIPELINE_VERSION` is now `"v3.1.1"`.

## What

`step5_holdout.py`, pass 1 and the curve check:

- **Every pass is tested.** v3.1 took only the closest 4 s sample of each ADS-B piece within `HOLD_R`. Pass 1 now
  takes every local range minimum of each piece (`pass_samples`). The minima come from afg's
  `afg.search.cpa_events`, run on `samples_view(S, X)`: a read-only view of step 5's resampled samples (`ecef=X`, `t`,
  `dt=4.0`, `gs`, `fid`, with `has_prev`/`has_next` taken from fid continuity). It uses step 5's own KD-tree, and
  neighbour ranges come from the full arrays, so the minima do not depend on where the 10 km ball cuts a piece.
  Matching uses the 4 s sample's own time and range, with no parabola. Each piece's v3.1 closest sample, chosen with
  v3.1's own lexsort, is added to the set. It is already a minimum except in an exact range tie with the next sample,
  so with it added every v3.1 tuple stays exactly.
- **The test and the luck null use the same candidates.** Each candidate gets its own `HOLD_V` check
  and its own heard time. They run through one loop, so a luck trial at shift q is exactly the test of a hold-out
  moved by `SHIFTS[q]` (there is a test for this).
- **Track ends.** A minimum at a track end is kept for a hold-out with a trace, because the curve check's 50 %
  coverage rule rejects a pass that fell in an ADS-B gap. A timing-only hold-out (no trace) keeps exactly v3.1's one
  tuple per piece, the closest sample, because nothing could reject a track end at an airport.
- **`n_hour` counts what it prices (review fix).** `n_hour` sets `holdout_chance_each`, whose only use is the q of
  timing-only hold-outs (`timing_q`; a traced hold-out's q is its luck null). It counts each piece's closest sample,
  as in v3.1, because that is all a timing-only hold-out is tested on. A timing-only hold-out's tuples, q, weight and
  so its share of the evidence are therefore v3.1's. The plan's "same rule for the test, the null and `n_hour`" is
  read as: each charges for the tests that are made. (The first commit counted every pass, so timing-only q could
  only rise, with no extra chance to confirm.)
- **The curve check is taken at each minimum's own time.** Its ADS-B slice (te ± 150 s) and the power gate were
  already centred on te. The pitch-split centre changes: it was the slice's global range argmin (v3.1 `:150`) and is
  now `cpa_index`, the 1 s local range minimum nearest te. Local minima are counted as cpa_events counts them, and a
  slice end counts when its one neighbour is farther. On an out-and-back inside the slice, v3.1 centred the split on
  the other pass. `curve_fits(..., k_cpa=None)` keeps v3.1's centre.
- `settings.PIPELINE_VERSION = "v3.1.1"`. `WORK/VERSION` now refuses v3.1 work folders, so use a fresh
  `WALK_DATA`/`DEV_OUT`. `LEGACY_VERSION` stays "v3.1".
- Docs: step 5's module docstring has a v3.1.1 section, the README has a "What v3.1.1 changes" bullet, and the
  holdout_diag note is reworded.

## Why

`step5_holdout.py:262-285` (v3.1) kept only the closest sample per piece, which contradicts its own docstring
("a real plane is heard closest within ±15 s of each of them"). Planes fly circuits and come back, so the day's
closest approach is often not the pass that was heard. The plan lists this as seen on one dev clip; the reason for
the fix is the code contradicting its docstring, not that clip's outcome.

## Numbers and their sources

- **No new constant.** The only numbers used are existing ones: `HOLD_R` 10 km, `HOLD_V` (15, 120) m/s, `HOLD_TOL`
  15 s, the `n_hour` window [−3600, length + 3600] s (v3.1, which bounds the search, as the plan says), resample's
  4 s step (`common.resample` default), and `CURVE_HALF + 90` s (v3.1's slice).
- `cpa_index` adds no threshold: it picks the nearest local minimum, and an exact tie in time goes to the smaller
  range.
- Test fixtures are synthetic. Their coordinates, epoch and speeds are arbitrary, labelled as such, and reused from
  the existing step 5 tests.

## Which outputs change (and which must not)

The change can only add candidates. It never removes one (old ⊆ new, exactly).

| Output | Changes? | Why |
|---|---|---|
| `holdout.json`: `holdout_hits`, `holdout_confirmed`, `holdout_evidence`, `explains` | yes, rises | a hold-out may now be confirmed by another pass of a plane; a hit's plane, distance and time may move to a better-fitting pass |
| `holdout.json` `luck.per_flyover` / q, `weight_per_flyover`, `evidence_weight` | yes, q can only rise | more tuples per luck trial, and the number of tries is unchanged |
| `holdout_chance_each` (from `n_hour`), and so the timing-only q | **no** | v3.1's count (each piece's closest sample), the only tests a timing-only hold-out makes |
| `answer_p_luck`, `best_p_luck`, `expected_chance_others`, `finalists`, `verdict` | possibly, either way | confirmations and q both rise (plan: "verdicts don't move one way only") |
| `suspect_flyovers`, `left_out` | possibly | they are built from the hits |
| `tracks_holdout.npz` | yes, when a row gains a tuple | its ±400 s window per row grows; v3.1's points are a subset (checked) |
| `holdout_diag.json` (diag, not compared) | yes | more `checks` and `null` rows; `minima` (its pieces and n_hour) is unchanged |
| a v3.1 check's rms (TS03 risk) | rarely | `cpa_index` centres the pitch split on the 1 s minimum nearest te, not the slice's argmin; they differ when the slice holds two 1 s minima (a turn near closest approach, a slice clipped at a track end). The synthetic harness has none. If TS03 is not byte-identical, look here first |
| step 1-4 outputs, the picker's files, `pairs.npz`, `pairs_diag.json`, `quiet`, `ranked.json` | **must not change** | step 5 only |
| step 5's printed lines | the luck, finalist and verdict lines | same as holdout.json |

**Golden hashes (synthetic steps 2-5 harness, `golden.file_hash`):**

| File | dev/refactor vs this PR | first 4a commit (cacf709) vs this PR |
|---|---|---|
| `pairs.npz`, `pairs_diag.json`, `ranked.json` | identical | identical |
| `holdout.json` | changes (hits, evidence, q of H1, verdict) | changes: `holdout_chance_each` only, back to v3.1's values |
| `holdout_diag.json` | changes (new checks and null rows) | changes: `n_hour` only |
| `tracks_holdout.npz` | changes (40 points of the twice-passing plane) | identical |
| `VERSION` | v3.1 -> v3.1.1 | identical |

The harness has no timing-only hold-out, so the `n_hour` fix moves no q, weight or verdict there; the unit tests
check that timing-only tuples and `n_hour` equal v3.1's on 8 random days.

**Not done (review, optional):** de-duplicating two minima of one piece within ±`HOLD_TOL` of a hold-out (ADS-B
jitter at a flat closest approach). They have different heard times, so their curve checks differ (window and split
centre); dropping one could change a confirmation, so it is not a free saving. The cost shows in item 5 below.

## How it was verified (no ADS-B data, no spectrograms here)

Base runs used a detached worktree of `dev/refactor` (ec3ac91), and the base's `golden.py` did all the hashing.

1. **Synthetic steps 2 and 5** (`pr/dev_diagnostics_e2e_run_steps.py`, with a hook that dumps pass 1's tuples).
   The fake day has 29 planes, one of them flying past twice (300 s and 2100 s heard), and there are 6 stand-in
   finalists.
   - Re-running the base reproduces itself (`golden compare`: identical).
   - Branch against base, `golden compare`: 2 differences, both expected: `holdout.json` and `tracks_holdout.npz`
     (plus `holdout_diag.json` under "diag" and `VERSION`; table above).
     `pairs.npz` and the recording files are identical.
   - **Subset invariant:** timing 5 → 6 tuples and null 24 → 26, with old ⊆ new **exactly** (same floats).
     `n_hour` stays 13-14 per finalist, as in v3.1 (the first 4a commit counted 14-15).
   - Every old `holdout_diag` check row (rms, gate, everything) is identical. The two old null trials that changed
     gained a plane, and both confirmed by luck.
   - `tracks_holdout.npz`: every v3.1 point is still there; the only additions are 40 points of the twice-passing
     plane.
   - **The fix at work:** v3.1 tested that plane only at its 2100 s pass, so the true spot (#1) missed H2. Now #1
     confirms H2 (0.16 Hz) and H1. The H1 luck q goes from 0.0870 to 0.1043 (H2's stays 0.0459). The verdict goes
     from "located" (#6) to "ambiguous: 2 candidates have the same hold-out evidence" (#1 and #6). This is an
     artefact of the stand-in ranked list: #6 is the same plane pair moved 200 m and 1 s from #1, so both now explain
     all four fly-overs.
   - **Picker** (`dev/sim_e2e.py --seed 7`, base and branch): stdout identical; `config.json` and E/H json
     identical; E/H csv identical apart from the header's absolute spectrogram path, because the worktrees differ.
     The picker is untouched.
2. **Unit tests:** `tests/test_step5_matcher.py`, 22 tests.
   - An out-and-back piece: both minima are tested; `n_hour` is v3.1's (1); v3.1's reference tests only one.
   - A circling plane: one minimum per orbit (the period checked), every orbit matching its own hold-out; v3.1
     matches one; `n_hour` stays 1.
   - A per-pass `HOLD_V` check: a second pass at 130 m/s is skipped.
   - A track-end minimum: confirmed for a traced hold-out, not for a timing-only one, which gets exactly v3.1's tuple
     (cpa_events flags it as an edge).
   - `samples_view`: read-only and zero-copy, piece-end flags correct, S and X untouched.
   - `pass_samples`: equals `diagnostics.range_minima` (holdout_diag's count), including a piece grazing `HOLD_R`.
   - **The test and the null use the same code:** on 6 random busy days, null trial q equals the timing tuples of
     the hold-out moved by `SHIFTS[q]`.
   - **Subset invariant:** on 8 random days (out-and-backs, circles, straight pieces, some too fast; traced and
     timing-only hold-outs), v3.1's pass 1, copied verbatim as the reference, gives old ⊆ new for timing and null,
     both exactly and on (row, heard time ±2 s). Timing-only tuples and `n_hour` are identical to v3.1's, and new
     tuples appear.
   - `cpa_index`: the nearest minimum, and slice ends.
   - **The pitch split** is centred on the tested pass: with a power cut at the second of two passes 148 s apart,
     v3.1.1 confirms it (step ≈ −7.7 %). v3.1's centre, the closer first pass, leaves no split and fails.
   - A mutation check: reverting pass 1 to the closest sample fails 12 tests, and reverting the split centre fails
     1.
   - `test_settings.py` follows the version bump. The v3.1 behaviours of `check_version` are now tested with
     `version="v3.1"`.
3. Full suite **285 passed** (after the review fixes too). `ruff check .` and py_compile are clean.

## Must be checked on real data (`us/dev/regress.py` + `us/dev/golden.py`)

Run `dev/regress.py` into a **fresh** `DEV_OUT`, because v3.1.1 refuses v3.1 work folders. Then run `golden.py
compare` against the PR-3 (v3.1) record.

1. **Only step 5 differs:** on every dev clip, only `holdout.json`, `tracks_holdout.npz` and step 5's verdict lines
   may differ (plus `holdout_diag.json` under "diag"). Any step 1-4 or picker difference is a bug.
2. **Subset invariant on real data:** for each clip, every `holdout_diag.json` `checks` row of the v3.1 run
   (finalist, flyover, row, t_heard_s) has a v3.1.1 row with the same finalist, flyover and row and t_heard_s within
   ±2 s, with the same rms. Every v3.1 `null` trial (finalist, flyover, shift) exists in v3.1.1, with best rms ≤ the
   old one.
3. **Plan gates (4a):**
   - **TS03 byte-identical:** `golden compare` shows 0 differences for TS03.
   - **TS05 never located**, and **TS02's 1,523 km finalist never located**.
   - **No "located" more than 5 km off** on any dev clip.

   If any gate fails, this PR does not go in as is.
4. **Report per clip, redacted** (no registrations, ICAO addresses, coordinates or absolute times):
   - confirmations per finalist, before → after;
   - q per hold-out, before → after, and `holdout_chance_each`;
   - p_luck, E[others] and the verdict;
   - how many confirmations come from a non-closest pass or a track-end minimum (from the diag checks against the
     minima).

   The plan expects TS06 to become located. That is an expectation, not a gate, and nothing here was tuned on it.
5. **Cost:** step 5's wall time per clip. There are more curve checks, mainly in the null. The plan's budget is about
   20-60 s, which is unverified here.
6. **Timing-only hold-outs:** confirm their `holdout_chance_each`, q and confirmations are v3.1's on every dev clip.

**Status:** items 1-6 need ADS-B and are pending; approval should not rest on the synthetic tests alone.
