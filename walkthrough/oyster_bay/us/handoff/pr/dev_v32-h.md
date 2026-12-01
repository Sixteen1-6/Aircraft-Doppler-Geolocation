# v3.2.1: no decoys, no wrong-time self-test, exact times by C, K as the fallback, `WITH_A` (`dev/v32-h`, on `dev/v32-g`)

Builds [PLAN_v3.2-exact.md](../../PLAN_v3.2-exact.md), the user's decisions of 2026-11-30 and 2026-12-01. A v3.2 run
took about 10 h on one recording, mostly the decoy reruns, so they go. Mode A (no `inputs.json`) is unchanged
(v3.1.1), and is hash-checked against `dev/v32-g`. K/C outputs are now `v3.2.1`, so a v3.2 K/C folder (decoy
verdicts) is refused by its `VERSION`, never reused. Nothing was run on real data.

## What changes

| | `dev/v32-g` | This branch |
| --- | --- | --- |
| Decoys | 19 random + whole-hour + length starts, each a full K or C rerun (`KC_DECOY_JOBS`) | **none** |
| Wrong-time self-test | `dev/selftest_shift.py`; `regress.py --wrong-time`, `--wrong-date` (`kw_*`, `kd7`) | **none** |
| Exact time (τ ≤ 15 s), picker keeps ≥ 2 fly-overs | mode K | **mode C** (v3.1's clock-filtered pair search at τ) |
| Exact time, picker stops ("the search needs two") | mode K | mode K, the **fallback** (over the starts with τ ≤ 15 s) |
| Rough time (15 s < τ ≤ 1 h) | mode C | mode C |
| τ > 1 h | mode A, plus the alternatives within an hour | the same ("A needed") |
| Mode A beside a K/C run | always, steps 2-5 in full | picker and step 1 always; steps 2-5 and reports only with `WITH_A=1` or "A needed" |
| The K/C verdict | after the decoys; skipped once `result_k.json` exists | on every `run.sh` run (cheap; mode A's result may have appeared since) |
| No input | mode A (v3.1.1) | mode A (v3.1.1), unchanged |

- **`modes.py`.** `mode_of` gives C up to 3600 s, A beyond. `plan()` returns the C run, the K `fallback` (the windows
  with τ ≤ `K_MAX_TOL`) and `a_needed`. `modes.py plan` prints `A needed` or `A optional`, `RUN C <tag> <n>` and
  `FALLBACK K <tag> <n>`. `select_run` without a mode gives C, with `K` the fallback. `common.kc_run` and
  `modes.k_base` default to K when the recording has no `config.json` (the picker stopped). The decoy code
  (`decoys`, `decoy_run`, `decoy_folder`, `_decoy_ok`, `work_dir`'s decoy, `describe`'s `"decoy"`) is gone, and
  `recorded_pass_tests` (run.sh's `KC_PASS_TEST` refusal) reads only `evidence_k.json` and `result_k.json`.
- **`kt_verdict.decide`** without decoys, PLAN_v3.2-exact §3, in order:

  | Row | Case | Reported |
  | --- | --- | --- |
  | 3 | nothing to test (no answer confirms anything) | A's verdict if A ran, else "not located (nothing to test at the given time ...)"; K/C's noted |
  | 4 | offset scan flagged | A's verdict if A ran, else "not located"; "the given time is not supported; best offset X" |
  | 2 | K/C located, A ran and located elsewhere | "conflict: given time suspect", nothing located |
  | 1 | K/C located | "located (given time)", A noted if it ran |
  | 3 | K/C not located or ambiguous | A's verdict if A ran, else K/C's |

  "A ran" means mode A's `holdout.json` exists (this run's or an earlier one's). `result_k.json` loses `decoys` and
  `decoy_p_luck`; `audio_margin` is `{"given": x}`; `mode_a` gains `"ran"`. `same_measurement` (decoys vs the given
  run) is gone; `same_pass_test` checks the one evidence file. No new number.
- **`run.sh`.** No decoy loop, no `KC_DECOY_JOBS`, no `KC_DECOY`. `WITH_A`: `1`, `true`, `yes` (any case) on; `0`,
  `false`, `no`, empty off; anything else exit 2 before any call. It is read only with `INPUTS`. When the picker
  stops and there is a `FALLBACK K` line, mode A ends there, the C run is reported skipped and K runs. Without a
  fallback a stopped picker ends `run.sh` with exit 1, as before. **Without `INPUTS` the script is unchanged**: mode
  A's lines sit under one `if [ -n "$A_FULL" ]`, and `A_FULL` is always set without `INPUTS`.
- **Reports.** The K/C sections of `trace_report.py`, `slides.py` and `by_hand.py` lose the decoy step, figure, rows,
  p and `by_hand.decoy_p`; the verdict step shows the new table. When mode A has no result, the K/C report is a
  "Mode A: not run" step and the K/C section. Without `--kc` both scripts are unchanged (`test_reports_kc.py` compares
  them byte for byte with the code from git).
- **`./locate`.** `--with-a` (sets `WITH_A=1` with a start time; without one, mode A is the run anyway). The help text
  says what runs. `WITH_A` is dropped from the caller's environment, like the other settings that change what is run.
  `KC_DECOY`/`KC_DECOY_JOBS` are gone. At the end it also lists this run's K/C reports.
- **`dev/`.** `selftest_shift.py` (and `EXCH`) removed; `regress.py` loses `--wrong-time`, `--wrong-date`,
  `--fetch-days` and the `kw_*`/`kd7` modes (`clips.json`); `k3` and `k15` take the exact route (C, or K when the pick
  stopped; `run.json`'s kind is the mode that ran); `c60` stays; the decoy fields leave the grading and summaries;
  `a_ran` is added; `WITH_A` is stripped. `golden.py`: docstring only.
- **`settings.py`.** `KC_DECOYS`, `KC_DECOY_SPAN`, `KC_DECOY_GAP`, `KC_DECOY_SEED` removed. `KC_VERSION = "v3.2.1"`.
  `K_MAX_TOL` (15 s) keeps its physical meaning but gates only the fallback.
- **Docs.** `us/README.md` (the v3.2.1 section, dev harness, reports), `V3.2.md` (modes, run order, outputs, the
  verdict table, settings, moot calls, the checks owed), `handoff/HANDOFF.md`.

## What is lost (PLAN_v3.2-exact §4)

Nothing tests a given time against other times any more but the luck model (p_luck, E[others] < 0.5), the offset
scan (±(τ + 60 s)) and mode A when it runs. On `test_kt_evidence`'s adversarial luck-only generator a wrong start is
"located" exactly as often as its own verdict says, about 20 % (`test_without_decoys_..._own_verdict_says`); 19
decoys kept that under 1 in 20. That is not a prediction for real clips, and it matters only when the given time is
wrong. A whole-hour or end-as-start mistake is no longer named: with a wrong hour, nothing confirms at the given time
on the synthetic world, so the verdict is "not located (nothing to test ...)" (`test_kt_verdict.py`), but a wrong
"located" is possible on real data.

## How it was verified (no real data here)

- **Tests:** the walkthrough suite, 643 passed (`dev/v32-g`: 656; the difference is the removed decoy and self-test tests). Removed: the decoy and self-test tests
  (`test_run_sh_decoy_jobs*.py`, `test_selftest_shift.py`, the decoy cases elsewhere). New or rewritten:
  - `test_run_sh_k_world.py`: run.sh's K fallback end to end on kt_world (picker stopped, K's steps for real): no
    `D<kk>/`, VERSION v3.2.1, "mode A not run"; a second run runs only the verdict and the K folder comes out the
    same, file for file;
  - `test_run_sh_modes.py`: the exact route (C, not A's steps 2-5, not K), `WITH_A` on/off/refused/ignored without
    `INPUTS`, "A needed", the fallback, the refusals;
  - `test_kt_verdict.py`: every row of the table on hand-made evidence, and K end to end (2 fly-overs: ambiguous;
    3: located; 1 h late: nothing to test); `test_pass_test_e2e.py` the same with `KC_PASS_TEST=pass`;
  - `test_modes.py`: the boundaries (C up to 3600 s; the fallback up to 15 s inclusive), `plan`'s output lines;
  - `test_step2_windows.py`: mode C with one window gives the same `pairs.npz` as v3.1's config clock at τ = 3, 15
    and 60 s, with the start on time, 2 s off and 40 s off.
- **`ruff check walkthrough/oyster_bay/us locate`:** clean (as on `dev/v32-g`).
- **Mode A identity against `dev/v32-g`** (`harness/dev_v32-h_same_path.sh`: both sides checked out at one worktree
  path, records made with the base's `golden.py`):
  - `dev_v311-heights_run_steps.py` with `HEIGHTS_BARO` none and mixed, and `dev_diagnostics_e2e_run_steps.py`:
    `golden.py compare` says "identical" for all three. Step 5 logs are byte-identical; step 2 logs differ only in
    the "wrote <path>" line (the side's own folder).
  - `run.sh` with a stand-in interpreter, no `INPUTS` (and `WITH_A=maybe`, which must be ignored): fresh, with every
    step's output already there, and with an answer key. The call logs and stdout (times stripped) are identical to
    the base's.
- **One review pass** by a separate reviewer. No high-severity finding; mode A's path was confirmed unchanged. Fixed
  (second commit), each with a test:
  - the verdict said "mode A not run ... WITH_A=1 runs it" when mode A ran but its step 5 wrote no `holdout.json`,
    and when the picker had stopped. Now `kt_verdict.mode_a_state` reads mode A's step 5 log (or its
    `holdout_diag.json`) and gives A's own verdict, or "mode A stopped at the picker";
  - on Windows (Git Bash) `modes.py plan` writes CRLF, so "A needed" was missed and a start beyond an hour searched
    by nobody: run.sh strips the CR;
  - `KC_RUNS`/`KC_FALLBACK` could leak in from the caller's environment without `INPUTS` (as `KC_RUNS` could on
    `dev/v32-g`): now set empty first;
  - `./locate` listed an earlier run's mode A report as this run's;
  - two docstrings (`regress.seed_mode_a`, `modes.recorded_pass_tests`).
  The identity checks above were run again after these fixes: still identical.

## Found on a first real run (Oyster Bay, start given ±15 s, 2026-12-01)

- **Fixed:** step 4 crashed ("no ADS-B samples inside the requested window") when the quiet check left a search no
  pair. With a clock filter that is normal for an extra search S<k> (here S4: 3 pairs, 0 after the quiet check). It
  now writes an empty `ranked.json` and `coarse.npz`. Mode A only changes in that case, which used to crash
  (`test_step4_main_with_no_pair_left_writes_an_empty_ranking`).
- **Not fixed (open):** the main search ranked the true pair first (about 130 m off, the start exactly the given
  one, a 41 % lead), but the evidence step's best answer was a pair from extra search S6, about 2,440 km away
  (p_luck 0.29 against 0.34 at the true site: 3 hold-out groups confirmed against 2, every q 0.07-0.27 on this
  busy recording). The offset scan ran at that wrong answer and was flagged, so the verdict was "not located; the
  given time is not supported". No wrong "located", but the reason given is wrong.

## The offset scan made fair (asked for after the Oyster Bay run)

- **Why:** the old scan (best single offset in ±(τ + 60 s) against the best inside ±(τ + 4 s)) flagged the given time
  at every answer on Oyster Bay, the true site included (4.90 at +58 s against 4.54 inside): 112 outside offsets
  against 39 inside give the outside about 3× the chances to win by luck.
- **Now** (`kt_evidence.scan_grid`, `rank_windows`, `scan_answers`, `scan_day`): the given start's window is ranked by
  its best evidence against same-width windows of other starts out to ±900 s (the luck null's range), p = (1 + others
  at least as good) / (others + 1), flagged when p > 0.5. It runs at the 3 best answers, with the day's positions built
  once. `kt_verdict`: the time is "not supported" when the scan flags a best answer that would be located, or flags at
  every scanned answer; a flag at the best answer alone is noted. New settings, all labelled: `KC_SCAN_REACH` (900 s,
  reused), `KC_SCAN_STEP` 3 s, `KC_SCAN_HALF_POINTS` 6, `KC_SCAN_MIN_WINDOWS` 10, `KC_SCAN_P_MAX` 0.5, `KC_SCAN_TOP` 3
  (choices); `KC_SCAN_PAD` removed.
- **On Oyster Bay** (evidence and verdict re-run on the same search results): Houston p = 0.53 flagged, the true site
  p = 0.09 (rank 4 of 43, best offset +0 s) supported, Oklahoma p = 0.67 flagged. Verdict "ambiguous ... the given
  time does no better than other times at the best answer, but does at answer 0" instead of "not supported". Scans
  86 s (with the shared day), 37 s, 42 s; the evidence step 294 s (was 207 s with one scan over ±75 s).
- Tests: 654 passed (grid, ranking, scanned answers, shared day, the verdict's rules).

## Open calls

- **Reports without mode A.** By default (no `WITH_A`) a K/C run's deck and trace are a "Mode A: not run" step plus
  the K/C section. They no longer walk from every flight in the US down to the spot, as mode A's do. Mode C's own
  steps 2-5 files (pairs, quiet check, scores) are in its folder and could feed that walk; not done here (not in the
  plan). `WITH_A=1` adds mode A's report in front.
- **`regress.py` seeds mode A** for k3/k15/c60 from the clip's `none` run when it is in the same `DEV_OUT` (as
  before, for speed). The K/C verdict then reads mode A's result ("A ran", the summary's "A" column), unlike a
  user's run without `WITH_A`. Without the `none` run, A is not run.
- **The K fallback runs only on the picker's stop.** Plan decision 3: no K run when C locates nothing.

## Must be checked on real data (by the user, PLAN_v3.2-exact §6)

- Hash gate: mode A unchanged on every dev clip (`STEP4_MODE=reference` against records from before PR #16).
- `pairs.npz` identity: C with one window against v3.1's config clock at τ = 3, 15 and 60 s.
- Runtime of the exact route and of the K fallback on Oyster Bay (public start), with the compiled scorer (plan
  estimate: 3-12 min per recording).
- Graded dev clips at their correct start times: no "located" more than 5 km off.
