# v3.2 PR-5f: the pass test in modes K and C (`dev/v32-f`, on `dev/v32-e`)

PR-1b's heard test (`quiet_heard.py`) and v4's traffic check (step 6 on `origin/timestampaudioclipeval`,
`step6_traffic.py`: its map, profile, power-change gate and own-stretch mask) combined into one measurement,
`pass_test.py`, used as evidence in modes K and C only, behind `KC_PASS_TEST`. **Mode A (no inputs.json) is unchanged:
v3.1.1; no mode A code path changed, and run.sh's mode A calls and output are byte-identical to `dev/v32-e`'s.** With
the default `KC_PASS_TEST=heard`, every K/C output is as before except that `evidence_k.json` and `result_k.json`
record `"pass_test": "heard"`. run.sh refuses a finished (or partly finished) K/C folder made under another
`KC_PASS_TEST`, before its first step. Commits: `f0701ca` (pass_test.py, settings, tests), `e8d0130` (the wiring), `00f9a11`
(selftest_pass), then the end-to-end test and the docs (see the branch log).

## What

- **`pass_test.py`** (new; no I/O at import; numpy, afg and quiet_heard; dataclasses and functions, no module state).
  For one finalist (`test_spot`):
  - **Map** (`build_map`, `map_from_spec`): afg's spectrogram in the picker's steady view (20 s), the
    `.local.spec.npz` beside `SPEC` when it exists (as step 6), on 0.4 % log rows from 40 Hz × the slowest Doppler
    ratio to 2 × 400 Hz × the fastest (rows above the spectrogram's top are zero), 0.8 s columns (frame means), clipped
    to 0 .. the recording's own 99th percentile, gated columns unusable, padded after the end by the longest curve.
  - **Passes** (`spot_passes`): every local range minimum (`quiet_heard.range_minima`, afg's `cpa_events`) of every
    stretch of every non-jet airframe in step 3's heard-mode tracks within `PT_REACH` = 10 km, heard inside the
    recording.
  - **Curve** (`pass_curve`): the track densified to 1 s, `quiet_heard.velocity` and `doppler_factor` (afg's
    emission-time model), the pitch ratio over ±half, half = clip(√3·d/v, 30, 120 s), at 41 points; the power-change
    gate (`power_change`, step 6's energy rate, step 5's `STEP_GATE_VZ` over `GATE_S` = 60 s).
  - **Statistic** (`profile`): step 6's vectorised best-pitch mean brightness (fundamental + 2nd harmonic inside the
    spectrogram) with the closest approach at every column, NaN under 60 % usable points; the after-half may move up to
    `STEP_MAX` when the gate opens.
  - **Masks** (`finalist_map`): the finalist's own search fly-overs' stretches (`t_rec` ± `half_span_s`, the spec's
    `evs`) are unusable at every placement; a placement whose closest approach lies in one, or outside [0, rec_len),
    is never valid.
  - **Rank** (`smear`, `rank_test`): S' = max of S within ±w columns (w = the finalist's slack as kt_evidence gives it
    to the heard test: K τ, C 6 s; at least one column), the same filter at every placement; q_rank = #{valid j:
    S'_j ≥ S'_pred} / #valid. **Found** when the rank is ≤ m = ⌊n/53⌋ (q_rank ≤ `PT_ALPHA` = 1/53). The hold-out's q is
    the exact share of the valid placements that would pass the same rule (= m/n without ties, less with them).
  - **Silence** (`silence_test`, `draw_tone`, `tone_level`): within the class's `QUIET_R` and not found, a test tone is
    drawn into a copy of the map along the curve at the predicted placement (each of the heard test's `inject_f0`,
    fundamental and 2nd harmonic, power-summed in dB, usable columns only, where it survives steady-tone removal), S
    recomputed at every placement, the same rank rule: **unheard** when found for a majority of the f0s tried (an f0
    whose curve leaves the map's rows is not tried; one drawable nowhere is tried and not found: quiet_heard's rule),
    else **masked**. The level is the faintest kept fly-over's mean map value along its trace (fundamental and 2nd
    harmonic, best of ±1 row); without a kept trace, masked.
  - **Output**: hold-outs and unheard airframes in `heard_holdouts`' schema ({row, piece, t, q, conf, verdict, p_rank,
    r, f0, n, split}; {row, t, r}), every pass with its verdict and reason, and per hold-out its S' and valid
    placements for the offset scan (`found_at`).
- **`kt_evidence.py`**: `pass_test_mode` (refuses anything but heard/pass/off), `kc_tests` (the dispatch),
  `pass_tests` (one `PassMap` and one track set per run, one masked map per own-stretch set, a plain loop),
  `kept_traces`; `evaluate(heard_items=...)` takes per-finalist (hold-outs, unheard) in place of the heard test's;
  `offset_scan(pass_scans=...)` reads `found_at` at each offset (offsets are from the window's start, so each is
  re-based to the spec's clock, C's pair clock, as `heard_scan` re-bases its heard time); `main` records `"pass_test"` (and `"pass_summary"`).
  Second review: `combine_pass` (the pass test's chaining by curve reach), `own_search_rows` (the own search planes'
  rows, `spec["own_rows"]`), `evaluate(unheard_rep=...)` (pass mode: the representative's unheard).
  The heard path (`load_heard`, `heard_tests`, `evaluate(heard_lists=...)`, `offset_scan` without `pass_scans`) is
  unchanged. Decoy runs are the same `main`, so they use the same mode.
- **`kt_verdict.py`**: `same_pass_test` refuses a given run and decoy runs rated with different modes, or with another
  mode than `KC_PASS_TEST` (run.sh skips an existing `evidence_k.json`); `main` records the evidence's mode in
  `result_k.json` (`"pass_test"`, the only key added).
- **The finished-folder refusal** (`modes.py`: `check_pass_test`, `recorded_pass_tests`, `kc_pass_test`,
  `pass_test_mode`; the `passtest` command). run.sh skips `kt_evidence.py` where `evidence_k.json` exists and the
  decoys and the verdict where `result_k.json` exists, so switching `KC_PASS_TEST` on a finished folder kept its old
  verdict and reports. Now run.sh runs `modes.py passtest "$W/$TAG"` at the start of every K and C run (after INPUTS
  is exported and the folder checks, before any step) and exits 1 when any `evidence_k.json`, `D<kk>/evidence_k.json`
  or `result_k.json` there was made with another mode (an evidence file without the key: `heard`; a `result_k.json`
  without it: its evidence's mode). The message names the current mode, the
  recorded one(s) and the files to delete (the evidence files that differ, `result_k.json`, `report/`). It imports
  `settings.py` only (common.py builds the folder and needs the run's config); `kt_evidence.pass_test_mode`'s
  validation is now `modes.pass_test_mode` (same message). A C folder's `S<k>/` hold no evidence and are not read.
- **`settings.py`**: `KC_PASS_TEST` = "heard" and the `PT_` block. **`common.py`**: re-exports them, reads
  `KC_PASS_TEST` from the environment, lists it in `OVERRIDE_NAMES`. **`run.sh`, `test-suite/tools/blind_check.sh`**:
  the override regex matches `^KC_PASS_TEST$`; run.sh also gains the two `modes.py passtest` lines in the K/C loop
  and comments (no mode A line changed).
  **`dev/regress.py`**: passes `KC_PASS_TEST` through (a comment; as `STEP4_MODE`). **`ruff.toml`**: `pass_test` in
  the walkthrough-setup import section. **`tests/conftest.py`** clears `KC_PASS_TEST`.
- **`dev/selftest_pass.py`** (new): `test_spot` at N random wrong hypotheses on the pipeline's recording (spots on a
  50-200 km ring round `--near`, never printed, or uniform in the CONUS box; starts uniform over the ADS-B day; the
  config's search fly-overs as own stretches); per x in 0.01, 0.02, 0.05, 0.1 the share of tested passes with
  q_rank ≤ x against x + 3σ, and the found rate against 1/53 and the mean exact q. Report-only; no site, no time.
- Docs: README (the pass test, under K/C), V3.2.md (§1.6, the 5f settings table, judgement calls f1-f9 (f8 from
  the second review, f9 the finished-folder refusal), the 5f checks and commands), HANDOFF.md.

## Settings and their sources

| Setting | Value | Source |
| --- | --- | --- |
| `KC_PASS_TEST` | "heard" | choice: the default keeps every K/C output; frozen override |
| `PT_STEADY_S` | 20 s | the picker's detection view (`HEARD_STEADY_S`' default, step 6's `STEADY_S`) |
| `PT_LOG_STEP` | 0.4 % | step 6's `LOG_STEP` (choice, not swept) |
| `PT_HOP` | 0.8 s | step 6's `HOP` (choice, not swept) |
| `PT_SAT_Q` | 0.99 | step 6's `SAT_Q`: **v4 chose the saturation between variants on its development clips; dev-informed, flagged** |
| `PT_SAT_EVERY` | 7 | step 6's (speed; choice) |
| `PT_F0_BAND` | 40-400 Hz | afg detect's band (`quiet_heard.Settings.f0_band`) |
| `PT_V` | `HOLD_V` | step 5's hold-out speed window (the map's rows only) |
| `PT_HALF` | 30-120 s | step 6's `HALF`; √3·d/v = within 2 d, 6 dB by spreading (physics); limits step 6's choice |
| `PT_N_SAMPLE` | 41 | step 6's (choice, not swept) |
| `PT_COVER` | 0.6 | step 6's (choice, not swept) |
| `PT_GATE_S` / `PT_GATE_MIN` | 60 s / 5 samples | step 5's `GATE_S` (test: equal) / step 6's `power_change` (choice) |
| `PT_REACH` | `HOLD_R` 10 km | step 5's hold-out reach |
| `PT_ALPHA` | 1/53 | 1/(len(`K_SHIFTS`) + 1): as unlikely by luck as the best detection hold-out (test: equal) |
| `PT_TONE_SLACK_ROWS` | 1 | the heard map's `slack_rows` (choice) |
| clock slack w | K τ, C 6 s, ≥ 1 column | as kt_evidence gives the heard test (C: `quiet_heard.Settings.slack_s`) |
| test-tone pitches | 60-300 Hz (5) | the heard test's `inject_f0` (existing, choice) |
| test-tone level | faintest kept fly-over's map level | task (replaces the heard test's dev-tuned 8 dB) |
| curve window / minimum search | ±180 s around closest approach, ±30 s | step 6's (`HALF[1]` + 60, ±30 s; choice) |
| `NEAR_KM`, `N_DRAWS`, `SEED` | 50-200 km, 50, 1 | choice (selftest_pass) |
| `X_LEVELS`, `SIGMAS` | 0.01-0.1, 3 | task; as selftest_shift |

No number was set from a dev clip's outcome. The one value inherited from a v4 dev-clip choice is `PT_SAT_Q`, flagged.

## Judgement calls (please confirm)

1. **A found pass's rank is at least 2w + 1 (the clock filter's plateau).** S' = max over ±w makes every placement
   within ±w of the brightest one read the same value, so a real tone ranks 2w + 1 at best (measured: exactly 3, 9, 17
   and 39 for w = 1, 4, 8, 19 on the synthetic world) and can be found only while 2w + 1 ≤ ⌊n/53⌋: at 0.8 s columns
   τ = 3 s needs 6.4 min of valid placements, C's 6 s 12 min, τ = 15 s 27.6 min. Another bright plane at another time
   also occupies about 2w + 1 placements above the null. The task's full rank is built as written. An open limit:
   a ±w clock makes 2w + 1 placements equally right, so 1/53 needs 53(2w + 1) of them. A sub-lattice of placements
   (only j ≡ j0 mod (2w + 1), as step 6's tiles) removes the ties but divides n by 2w + 1 as well, so it needs the
   same 53(2w + 1) (second review: refuted as a fix by both skeptics).
2. **q is the share of placements that would pass**, not ⌊n/53⌋/n: equal without ties, smaller with them (the plateau
   makes ties common: 33/2079 against 39/2079 at w = 8). It is still the exact chance of "found" for a uniformly
   placed wrong hypothesis. A pass where no placement could pass (q = 0) is skipped, which is the same as a hold-out
   with q = 0.
3. **A placement whose closest approach lies in an own stretch is never valid**, at every placement, so every pass
   heard closest inside one is untested: any plane heard along with the own fly-overs (step 6's lesson: nothing heard
   along with them is new evidence). Since the second review every pass of the own search airframes themselves is
   skipped too, wherever it lies (step 6's rule).
4. **No ring of site offsets.** On kt_world (three planes) the true answer holds a member 500 m off; its two true
   planes read "unheard" there, and under the any-member rule (V3.2.md c9) K's own verdict is "ambiguous: 2 aircraft
   ... not heard" with the pass test, where the heard test (which tries 16 spots up to 1 km) gives "located". The
   decoys are still beaten and the scan is not flagged (row 3, not row 4). A ring for the silence decision only was
   tried and dropped: at 1/53 per offset, the 16 offsets excused 8 of 32 silent planes by luck on the noise world.
   **Decided in the second review:** in pass mode "unheard" is checked at the representative only (below); kt_world's
   K verdict with the pass test is now "located".
5. **The test tone is power-summed** (task) with each cell at the faintest kept fly-over's level, whose measurement
   holds its noise: slightly generous, so a little more "unheard" (only ever a downgrade). It is drawn only on usable
   columns and where it survives steady-tone removal (`quiet_heard.tone_survives`; the map is the steady view), and S
   is recomputed at every placement of the copy.
6. **The `.local.spec.npz` is found beside `SPEC`** (so a `SPEC=` override points it), not at `REPO/CFG["spec"]` as
   step 6 does; the kt_world tests have none.
7. **The mode is recorded in every `evidence_k.json`**, so a heard run's file gains one key (its values are identical
   to `dev/v32-e`'s, checked); `result_k.json` gains the same key, nothing else (call 11). `dev/regress.py` passes `KC_PASS_TEST` through (mode A
   ignores it), so the pass test is run on dev clips with its own `DEV_OUT`.
8. The map's columns are the spectrogram's frames times round(0.8 s / hop): 0.8 s on afg's 0.2 s frames, 1 s on
   kt_world's 0.5 s ones.
9. A pass's reported f0 can be its 2nd harmonic (f0 rows whose harmonic leaves the spectrogram read the fundamental
   alone): a label in the log, not used by any rule.
10. **The test tone's level ignores the pass's distance** (V3.2.md f8, recorded in the second review, no code change):
    L_tone is laid flat along any pass within `QUIET_R`; a plane at 3 km is about 15-20 dB below one at a few hundred
    metres, so a far pass's "unheard" comes easier (only ever a downgrade). Option: scale by 20·log10(R_pass/R_kept).

11. **The finished-folder refusal names only what must go**: the evidence files whose mode differs (a decoy run made
    with the current mode is kept, as run.sh would rerun only the missing ones and `same_pass_test` checks the mix at
    the verdict), `result_k.json` and `report/` whenever they exist. It lives in `modes.py`, not `kt_verdict.py`
    (that imports `common.py`, which could not run before K's first step when the picker stopped: no config yet). A
    file that cannot be read is refused too; an invalid `KC_PASS_TEST` is refused there with `pass_test_mode`'s message.

## How it was verified (no ADS-B data, no real spectrograms)

- **pytest**: full suite **630 passed** (12 min on 4 shared cores; 52 new tests: 24 for the pass test, then 2 added in the
  first review, 7 in the second and 1 in its review; 18 for the finished-folder refusal); `ruff check .` clean.
  - `tests/test_pass_test.py` (14): settings equal their sources; the map's rows, columns, clipping, padding and gated
    columns; a planted plane found at 110 Hz with rank 2w + 1 and q equal to a brute-force share; a silent plane
    "unheard" within 3 km and "not found" beyond, "masked" without a kept trace; the test tone gives "unheard" on a
    clean map and "masked" where the steep middle is gated; the tone level is the faintest kept fly-over's; **luck**:
    95 passes of random silent planes on three noise maps with other planes' tones, shares of q_rank ≤ 0.02, 0.05,
    0.1, 0.2, 0.5 within x + 3σ (measured 1.1 %, 1.1 %, 6.3 %, 15.8 %, 42.1 %), found 1/95; another plane's tone
    elsewhere does not credit a silent twin; the own-stretch mask: usable counts at every column equal the brute
    force, the pass still found on its clear part, a pass heard inside the stretch untested; the pitch step only when
    the energy-rate gate opens (level vs climbing vs decelerating); `found_at` finds a 40 s clock error.
  - `tests/test_pass_test_kc.py` (15): the mode and its refusal; the frozen override in common, run.sh and
    blind_check.sh; "heard" is load_heard + heard_tests and the same evidence through `heard_items` (JSON-identical),
    "off" has none; a found pass is a hold-out with its exact q, "unheard" only downgrades; joining a detection group
    within the curve's reach (45 s joins, reach + 1 s stays apart, a heard-schema item at 45 s stays apart), one
    airframe once, a chain reaching two groups merges them; unheard at the representative in pass mode;
    `own_search_rows`; step 3 never names `KC_PASS_TEST`; `golden.py` records it only when set; `pass_tests` shares masked maps and the tone level, the scan is not flagged at the
    true clock and flagged 40 s early; the verdict refuses a mix; `pass_test` is imported only by kt_evidence (lazily)
    and selftest_pass, and no mode A script reads `KC_PASS_TEST`.
  - `tests/test_kc_pass_test_check.py` (15, the finished-folder refusal): a heard folder (with and without the key)
    passes under heard, also by settings.py's default and an empty variable; under pass or off it is refused naming
    every file and `report/`; a partly finished folder (the given evidence only), a mixed folder (only the files that
    differ are named) and `result_k.json` alone disagreeing are refused (one without the key takes the given evidence's mode); `S<k>/`,
    `D<kk>/S<k>/` and non-decoy folders are not read; an unreadable file and a bad mode are refused; the mode is
    common.py's and the validation kt_evidence's; `modes.py passtest` is silent (exit 0) or refuses (stderr, exit 1);
    `kt_verdict.main` writes `"pass_test"` into `result_k.json` (heard, pass, no key) and nothing else changes.
    `tests/test_run_sh_modes.py` (+2): a finished K and a finished C folder run with another `KC_PASS_TEST`: exit 1,
    the files named, no K/C step, verdict or report rerun (mode A's ran first); unchanged (unset or `heard`): skipped
    as before; the existing run.sh tests see the check once before each K/C run (also before K's base config).
  - `tests/test_selftest_pass.py` (3): the draws (ring, CONUS box, the day, seeded); luck within its bounds on the
    synthetic world with random wrong clocks and spots, the report holding no site or time; `main` with the loaders
    stood in.
  - `tests/test_pass_test_e2e.py` (2, about 1 min each): mode K on kt_world with `KC_PASS_TEST=pass`, the given run,
    26 decoy runs and the verdict. True start: every evidence file made by the pass test, the true planes found (q ≤
    1/53), decoys beaten (p = 0.05), scan not flagged; K's own verdict "located" (since the second review:
    unheard at the representative, call 4), row 1. Start +1 h:
    row 4, "the given time is not supported", the −1 h decoy the best.
- **Checker's review (fixes on this branch).** (a) In C the offset scan read the pass test's found rule at
  `delta` from the window's start as if it were from the spec's clock (the pair's `rec_start_utc`, which differs from
  the window's start); K was unaffected (its spec clock is the window's start). The scan now re-bases each offset by
  `spec["rec0"] - start`, as `heard_scan` does; a test plants a pass found at the spec's clock and a window starting
  40 s early (flagged, best offset +40 s; it fails without the fix). (b) `silence_test` left an f0 the tone could be
  drawn for nowhere out of the majority (so 2 found of 2 drawable gave "unheard" where the heard test's rule, 2 of 5
  tried, gives "masked"); it now counts it as tried and not found, as `quiet_heard`'s test tone does (a test). (c) The
  same-path harness compared run.sh's stdout including its `===== step hh:mm:ss` clock lines, so two runs a second
  apart "differed"; it now blanks the clock.
- **Heard path identical to `dev/v32-e`.** One kt_world (three planes) with one fixed salt, the given K run's evidence
  at `c09722f` and at this branch: `evidence_k.json` identical apart from the added `"pass_test": "heard"` (verdict
  "located", best p_luck 0.00125, as before).
- **Mode A's run.sh calls identical.** run.sh at `c09722f` and at this branch with a stand-in interpreter, without
  INPUTS, plain and with `FROZEN=1`: the calls and the stdout are byte-identical. `KC_PASS_TEST=pass FROZEN=1` is
  refused (exit 2). After the finished-folder refusal, `handoff/harness/dev_v32-f_same_path.sh` again, against
  `c09722f` and against `fee6016` (this branch before the refusal): evidence identical (with and without the added
  key respectively), run.sh's mode A calls and stdout identical.

## Second review

A review with skeptic verification; fixed on this branch, pass mode only unless said (the heard path and mode A
unchanged, checked above). Fixed:

1. *F3, an answer's "unheard".* `kt_evidence.evaluate(unheard_rep=...)`: with the pass test an answer's "unheard"
   is its best sub-answer's representative's (`unheard[rep]`), the finalist its items, evidence and p_luck come
   from; the any-member rule (c9) was set for the heard test, whose 16-spot ring absorbs a member's spot error, and
   without a ring each extra member up to `MERGE_KM` away was one more chance to lose "located". The heard test keeps
   it. Closes call f4. Test: a non-representative member reading a true plane "unheard" leaves the answer "located";
   the same structure through the heard test is "ambiguous", as before. kt_world's K run with `pass`: "located"
   (was "ambiguous: 2 aircraft ... not heard"; p_luck 0.00291 both).
2. *F5, one tone confirming two passes.* `kt_evidence.combine_pass` (called by `combine` for the pass test's
   hold-outs, which now carry their curve's `half` and the clock filter's `w_s`): passes chain when |t_i − t_j| ≤
   min(half_i, half_j) + w·hop (the curves' own reach and the clock filter), and join a detection group within
   min(half, `CURVE_HALF`) + w·hop of a member (step 5's checked ridge), never less than `K_GROUP_GAP`; linked passes
   are connected components with combine's union-bound q. Test (the reviewer's repro): a silent follower 35 s
   behind a heard plane on the same path (30 m/s at 1.5 km, a 2 h noise recording, steady view off) is "found";
   the old 30 s rule gave two confirmed items, now one.
3. *F1, the own search planes.* `pass_test.test_spot` skips every pass of `spec["own_rows"]` ("own search plane"),
   filled in pass mode by `kt_evidence.own_search_rows`: K the finalist's matched plane (`row`, `hex`), C the pair's
   `hex1`, `hex2`, every cache row with those addresses. Step 6's reason: their tracks and the clock were fitted
   together, so their other passes (another lap) sit where that fit put them, not uniformly against the audio under
   a wrong finalist. Header §4/§5 updated. Tests: a circling own plane whose second lap would be found is skipped;
   the rows of K and C finalists.
4. *modeA F2.* `dev/golden.py`'s environment records `KC_PASS_TEST` (`KC_ENV`) when set; unset, no key, so a mode-A
   record is as before (`test_golden`'s fixed-hash test passes). Test: unset no key, set an environment difference.
5. *modeA F1.* `common.KC_ONLY_OVERRIDES = ("KC_PASS_TEST",)`: `step3_quiet.overrides_text()` leaves it out (log
   line and quiet.npz's `quiet_overrides`), so mode A never names it; it stays in `OVERRIDE_NAMES` (run.sh,
   blind_check.sh), and step 3's frozen refusal checks `frozen_overrides()` itself, so `FROZEN=1` still refuses it.
   `regress.py`'s `STRIP_PREFIX` comment corrected. Test: `KC_PASS_TEST=pass` set, `overrides_text() == ""`.
6. *modeA F4.* HANDOFF.md: 5f reviewed.
7. *Recorded, no code:* V3.2.md f8 (the test tone's level ignores the distance) and f1 (the plateau, stated as an
   open limit).
8. *Builder's find.* The K/C report (trace_report.py `--kc`, slides.py `--kc`, by_hand.kc_luck) said "heard test"
   in pass mode; it now names the evidence from `evidence_k.json`'s `"pass_test"` ("heard test", "pass test", or
   no heard or pass evidence; a file without the key reads as the heard test). Without `--kc`, and with `heard`, the
   HTML is byte-identical (test_reports_kc's identity tests pass). Test: the evidence step's words in each mode.

Its own review (two reviewers, two skeptics each) upheld three findings, all fixed: **a chain of passes reaching
two detection groups was credited to the nearest one** (major: the pass beside the other group confirmed both, one
tone counted twice, p_luck about 60× too small in the repro). Groups and passes are now one graph, and a component
holding several groups is one item (`"groups"`; the offset scan and the confirmed groups read every group of it);
test: a three-pass chain between two groups is one item, without its middle pass two. The stale e2e line (row 1, not
row 3) and the per-file test counts here (nits).

Tests added (7, then 1 in its review): `test_pass_test.py` (the own search plane's every pass skipped; the silent follower chained),
`test_pass_test_kc.py` (unheard at the representative in pass mode, any member in heard mode; `own_search_rows`;
step 3 never names `KC_PASS_TEST` but `FROZEN=1` still refuses it; `golden.py` records it only when set),
`test_reports_kc.py` (the evidence step names the run's evidence). Full suite 611 passed at that point (630 with the refusal and the chaining fix); `ruff check .` clean;
`handoff/harness/dev_v32-f_same_path.sh` against `c09722f`: heard `evidence_k.json` identical but the `"pass_test"`
key, run.sh's mode A calls and stdout identical.

Not changed, with reasons:

- f1's residue-class tiling (a reviewer's proposal): both skeptics refuted it as a fix, since testing only j ≡ j0
  mod (2w + 1) divides n by 2w + 1 too and needs the same 53(2w + 1) placements; f1 stays an open limit.
- f8's distance scaling of the test tone: recorded as an open call, not built (downgrade-only).
- modeA F1 was refuted as harmless by both skeptics (mode A reads no K/C setting); made literally true anyway, as
  decided (5 above).
- Heard mode: no change to its rules (any-member unheard, the 30 s chaining, its own-stretch handling).

## Must be checked on real data

1. **Mode A hash gate** against 5e (`regress.py --modes none,tau3`, `golden.py compare`): expect 0 differences.
2. **The luck check without the key** on Oyster Bay and every dev clip: `dev/selftest_pass.py` (and with `--near`
   round a busy spot, and `--slack 3`/`15` for K's τ). Every share within x + 3σ and the found rate within 1/53 + 3σ;
   an excess means the predicted placement of a wrong hypothesis is not exchangeable there (e.g. a clock-locked tone),
   and the pass test must not be used before it is understood.
3. **K and C with `KC_PASS_TEST=pass`** on every dev clip, in a `DEV_OUT` of their own, against `heard`'s: verdicts,
   decoy p, scan flags, error km, `pass_summary` (found / not found / unheard / masked / skipped), the test-tone level
   against the kept fly-overs', and `--wrong-time`.
4. **Call 1 on real clips**: with `DEV_TRUTH`, how many true passes cannot be found because 2w + 1 > ⌊n/53⌋ (k15 on
   short clips) or because another bright plane outranks them (the open limit f1).
5. **Call 4**: how often a true answer is downgraded by its representative's "unheard" (pass mode; any member's with `heard`).
6. **Runtime** of the pass test per K run and per decoy run (one profile is n0 × columns × 41 slice-adds, about 0.1 s
   on a 30 min map; a silence test adds about five).
7. **Decoys as the given time** with `pass`: `selftest_shift.py --dev-out` on the `pass` folders.
