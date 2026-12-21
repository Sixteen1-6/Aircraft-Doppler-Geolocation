# v3.2 PR-5c: K/C evidence, decoys, wrong-input checks and verdict (`dev/v32-c`, on `dev/v32-b`)

PLAN_v3.2 §1.2 steps 4-6, §1.3, §1.4, PR-1b's role in K/C, decision §5.3. **Mode A (no inputs.json) is unchanged:
v3.1.1, `PIPELINE_VERSION` "v3.1.1", every output hash-identical to `dev/v32-b` on the synthetic harnesses.**
Commits: `26565bd`, review fixes `6a2b561` (see "Review fixes" at the end; the sections below describe the fixed
state).

## What

New files. They run only with an inputs.json:

- **`kt_evidence.py`** (K and C). Output: `WORK/evidence_k.json`.
  - **Hold-outs.** Every fit `kt_fits.load_fits` admits is a hold-out. Fits heard within 30 s of each other form
    one group (`group_holdouts`). A group is one test, confirmed when any member is.
    - K: a finalist holds out every group except its seed's.
    - C: the hold-outs are all admitted fits, so the extra detections enter at this point only (§1.3). A finalist
      holds out every group that has no member that is one of its search's fly-overs (same fit file, or the
      picker's `same_pass`).
  - **The test** is step 5's `pass1` (all minima) plus `curve_check`/`ok_rule`, unchanged. The only change to
    step 5 is that `pass1` now takes `shifts=` (mode A passes none and still uses `SHIFTS`).
  - **The luck null** uses 52 shifts, `K_SHIFTS`: the window centres ±135, 165, …, 885 s, whose ±15 s windows tile
    120-900 s exactly.
    - The whole group moves by one shared shift.
    - A shift that puts a member within HOLD_TOL + 5 s of another group's fly-over is skipped (step 5's rule).
    - Each group and finalist gets `q_own`, and each group gets `q_pool`. The q used is `max(q_pool, q_own)`.
  - **Heard test (PR-1b's role).** `quiet_heard.check_spot` runs at every finalist on every pass (`stop_at=None`),
    using step 3's heard-mode tracks and map.
    - Clock: in K, the window's start with a slip of ±τ instead of 6 s. In C, the pair's clock with 6 s.
    - Quiet time is the recording minus the finalist's own search fly-overs.
    - A pass the test can judge (z is finite) becomes a hold-out with q = 1/(n_null+1), its rank among its own
      wrong-time blocks. It is confirmed when the verdict is "heard".
    - A pass within K_GROUP_GAP (30 s) of a detection group's member joins that group, so one plane at one time
      counts once. The joined q is the union bound min(1, Σq).
    - Other heard passes chain by 30 s into groups of their own.
    - "Unheard" only turns located into ambiguous.
  - **Answers.** Finalists within step 5's MERGE_KM (2 km) and MERGE_S (10 s), from any seed or search, are one
    answer (diameter reported). It is scored by sub-answer:
    - K: one sub-answer per seed group; the answer is the best one, with p_luck = min(1, p_best + each other
      sub-answer's chance to reach p_best). Two fly-overs at a known time are worth one hold-out, not two.
    - C: one sub-answer, v3.1's union rule across searches.
    - A group confirmed by any member is priced by any member being lucky: q = max(q_pool, (|∪ lucky shifts| +
      1)/(n + 1)). Heard passes are the representative's (chosen by detections and audio total, not by the heard
      test).
  - **`p_luck`/`p_reach` are an exact dynamic program over evidence sums.**
    - Sums are merged at 1e-12. Past 2^16 distinct sums the grid coarsens ×10 at a time.
    - E[others] sums over every other answer with something to test, confirming or not (step 5's rule); the plan's
      "confirms anything" sum is reported as `e_others_confirming`.
    - On a coarsened grid, sums are compared with a tolerance of n·res/2, so p_luck and p_reach are never understated.
    - With a region, the best answer is taken among the answers inside it, and the best one outside is reported.
  - **Offset scan** (given run only). At the best answer's representative, the evidence is scored again for each
    start offset over ±(τ+60) s in 1 s steps, with no time gate:
    - detection groups through `pass1` and `curve_check`;
    - heard passes through `heard_scan`: the heard statistic with the on-time block moved, against its own null.
    - It is flagged only if the best score outside ±(τ + CLOCK_SLACK) (the scorer's own window) is strictly larger
      than the best inside (ties go to the given time). `out_minus_in` is logged.
- **`kt_verdict.py`** reads the given run, every decoy run and mode A's `holdout.json` (WORK_A). It writes
  `result_k.json` and prints `VERDICT (K|C): …` following the plan's §1.4 table, in this order:
  0. nothing confirms at the given time or at any decoy → A's verdict, K/C's noted, "nothing to test" (row 3);
  1. a decoy does as well, or the scan is flagged → A's verdict, "the given time is not supported (…); best offset X";
  1b. fewer than 19 random decoys → A's verdict, K/C's noted, "too few decoys" (row 3);
  2. A is located elsewhere → "conflict: given time suspect; nothing located";
  3. otherwise "located (given time); mode A: …";
  4. otherwise A's verdict with K/C's noted.

  Logged only: the audio margin ranked among the random decoys', the scan's margin.

  X is the best decoy's offset when it did better with any evidence; otherwise it is the scan's offset.
  `--decoys` prints `DECOYS n`. The pure decision is `decide()`.
- **Decoys** (`modes.decoys`, `decoy_run`, `decoy_folder`, `mark_searched`; `common.kc_run` with `KC_DECOY=k`).
  - Each decoy reruns the whole K or C procedure in `<mode>-<hash>/D<kk>/` (seed/score/evidence, or steps
    2-5/evidence), with every window moved by the decoy offset. The inputs and the tag stay the same.
  - Random decoys: 19, seeded, whole seconds, within ±2 h. Every moved window stays clear of every searched window
    by tol+tol+60 s (so none falls within ±(2τ+60) of the given start) and lies wholly on the ADS-B day. With
    2(2τ+60) > 2 h, the range widens to ±2(2τ+60).
  - Whole-hour decoys: every entry of `hour_set(dst, local, pst)` that passes the same test; then ±rec_len
    (`stamp_minus_length` and its mirror), kind "length".
  - A decoy run keeps each window's `searched` from the given run.
  - The given start must have a strictly smaller best p_luck than every decoy, because ties count against it.
    p = (1 + random decoys at least as good)/20 is reported.
- **Mode A alongside.** There is a conflict only when both are located and the answers are more than 5 km apart, or
  their starts are more than τ + CLOCK_SLACK apart.

Changed files:
- `settings.py`: the new settings below.
- `common.py`: re-exports the new settings; `kc_run` computes `RUN["decoys"]` and handles `KC_DECOY`.
- `modes.py`: decoys; `work_dir(…, decoy)`; `describe` records the decoy; the `pr5c_hook` and UNCHECKED text now
  point at kt_evidence and kt_verdict.
- `step5_holdout.py`: `pass1(shifts=)`, docstring.
- `run.sh`:
  - K runs kt_evidence, then `kc_decoys`, then kt_verdict.
  - C runs kt_evidence after step 5, then decoys (steps 2-5 including S<k>, plus evidence), then kt_verdict.
  - The decoy and verdict part is skipped while `result_k.json` exists.
  - `KC_DECOY` is unset for mode A.
- `dev/regress.py`: strips `KC_DECOY`.
- `kt_score.py` messages, README.

## Settings and their sources

| Setting | Value | Source |
|---|---|---|
| `K_SHIFT_RANGE` | (120, 900) s | step 5's existing SHIFTS range (`step5_holdout.py`) |
| `K_SHIFT_STEP` | 30 s = 2 HOLD_TOL | PLAN PR-5: "52 shifts = 2 × (900 − 120) / 30"; non-overlapping ±HOLD_TOL windows |
| `K_SHIFTS` | 52 centres (kt_evidence.shift_grid) | derived; settings.py may not call anything (test) |
| `KC_E_OTHERS_MAX` | 0.5 | v3.1's bar, reused |
| `KC_DECOYS` | 19 | PLAN PR-5 / §5.4 (p ≤ 0.05) |
| `KC_DECOY_SPAN` | 7200 s | PLAN §1.2 step 5 (choice: comparable traffic) |
| `KC_DECOY_GAP` | 60 s | task: exclude ±(2τ + 60 s) (choice, the scan's pad) |
| `KC_DECOY_SEED` | 20261129 | choice (any fixed seed: resumable, checkable) |
| `KC_SCAN_PAD` / `KC_SCAN_STEP` | 60 s / 1 s | PLAN §1.4 (choice: minute typo) / task |
| `KC_CONFLICT_KM` | 5 km | PLAN §1.4 |
| `KC_DP_RES` / `KC_DP_MAX_STATES` | 1e-12 nats / 2^16 | choice (exact up to float rounding; n ≤ 16 always exact) |
| union q of joined heard passes | min(1, Σq) | union bound (choice: no new number) |
| heard q | 1/(n_null+1) | the heard test's own null (PLAN PR-1b role) |
| heard slip | K: τ; C: 6 s | PLAN PR-1b ("±6 s shrinks to ±τ"); C keeps the pair clock |
| MERGE_KM, MERGE_S, HOLD_TOL+5 | 2 km, 10 s, 20 s | step 5's existing numbers |
| decoy range widening | ±2(2τ+60) when wider than ±2 h | choice (C with τ near 1 h) |

No number comes from a dev clip.

## Judgement calls (please confirm)

1. **Decoys are a shift of the whole window set.** With alternatives, a decoy moves every window. A random or
   whole-hour offset that would land any window on a searched window is not used. Without this, an alternative given
   by the user would be scored as its own decoy.
2. **Decoys run as separate processes** (`KC_DECOY`). This is literally the whole procedure, and it reuses steps
   2-5 for C, at the plan's cost: 20+ runs.
3. **E[others] sums over every answer with something to test (changed in review).** This is step 5's rule. The
   plan's wording (§1.2 step 4: "every patch group that confirms anything") conditions on the competitors' outcomes.
   On the luck-only generator it left 187/300 (heterogeneous rates) and 276/300 (r = 0.05) runs "located" by K's own
   rule; summing over every answer gives 53/300 and 122/300. **The plan text needs amending** (it is on
   `dev/v3.2-plan`, not edited here). The confirming-only sum is still reported.
4. **Answers merge across seeds and searches, and are scored per seed group in K (changed in review).** Merging stops
   one plane's nodes from counting as competitors of each other. Scoring per seed group stops two seeds on one site
   from counting as two coincidences. C keeps v3.1's union rule.
5. **The heard scan is only a plateau for a strong tone.** A strong tone stays "heard" over ±60 s, because the
   flat ends of the curve still match (tested). Its argmax is at the right clock, but the scan's sharp peaks come
   from the detection groups, whose curve check allows ±5 s.
6. **The scan's offsets are taken from the representative's window start, and "inside" is ±(τ + CLOCK_SLACK)**
   (changed in review), the window the scorer searches, so a finalist the search may return never flags itself.
7. **Nothing to test is row 3 (changed in review).** When nothing confirms anywhere (p = 1 at the given time and at
   every decoy, e.g. one fly-over and no heard pass), the report is A's verdict with "nothing to test", never "not
   supported".
8. **The region is applied at the verdict only.** The best in-region answer is the candidate. E[others] counts
   every answer, including those outside the region.
9. **An unheard plane checks any member of the best answer.** (A heard confirmation is the representative's only.)
10. **Fewer than 19 random decoys is row 3, "too few decoys" (review).** R1 said row 3, R2 row 4; row 3 is used because
    the time was not shown wrong, only not checked. A decoy that does as well is still row 4.

## How it was verified (no ADS-B data, no real spectrograms)

- **Mode A is hash-identical.** `pr/dev_v32-c_same_path.sh` checks out one worktree path at `dev/v32-b` (c383e7e)
  and then at `26565bd`, and makes every record with the base's golden.py. golden.py compare reports
  **identical** on:
  - the heights harness (none, mixed, sparse_mid);
  - the PR-2 e2e harness;
  - the picker on afg simulate seed 7, plain and with `--start-utc`.

  The step 5 logs are byte-identical, and the pick logs differ only in the path on the "wrote" line. run.sh without
  INPUTS, using a stand-in interpreter, gives identical calls and identical stdout.
  Review fixes: `pr/dev_v32-c_review_same_path.sh` (`26565bd` against `6a2b561`, same path) gives **identical** on
  all six records, byte-identical step 5 logs (heights none/mixed/sparse_mid, e2e) and identical run.sh calls and
  stdout. No step 2-5, common.py or run.sh line changed in the fixes.
- **pytest: 472 passed** after the review fixes (469 fast + the 3 kt_verdict e2e tests; 462 at `26565bd`). `ruff check .` is clean; py_compile and `bash -n run.sh` pass.
  - `test_kt_evidence.py` (18 tests):
    - DP = `step5.p_luck`'s enumeration to 1e-9, for n ≤ 10 (120 random cases with repeated q, q = 1, and
      thresholds at a subset's own evidence, at 0 and at 5e-10). DP = `p_reach` for n ≤ 8.
    - The binomial tail for 60 equal hold-outs; the coarse grid stays close.
    - The 52 shifts tile 120-900 s.
    - Shared shift and skip rule for a group.
    - **q ≥ pooled** on fixed and random cases.
    - Heard joins and union bound.
    - A heard plane is priced 1/(n_null+1) and an unheard one downgrades (real `check_spot` on the synthetic flat
      world).
    - `heard_scan` peaks at the right clock (0, and +40 s for an early clock); a silent plane is never heard.
    - Verdict, ties and region.
    - Decoys: 19 within ±2 h, outside ±66 s; 7 hour decoys; seeded; alternatives respected; late-day and C
      widening.
    - A fresh interpreter with `KC_DECOY=2` writes to D02 with shifted windows, and 99 is refused.
    - All four rows of the §1.4 table, including a tie, an hour decoy and a scan flag.
    - **Shift-as-truth**: 300 synthetic recordings with luck only and heavy-tailed, busy, heterogeneous luck rates.
      With the given time being one of 20 exchangeable wrong starts, the result is located 17/300 = 5.7%, within
      the bound 1/20 + 3σ = 8.8%. The luck model alone says located 194/300, which the decoys bring down. Each start
      taken in turn as the given one is located at most once per recording.
  - `test_kt_verdict.py` runs on kt_world (heard planes, the real afg scorer, `pass1` and `curve_check`), with
    1 given run + 26-28 decoy runs, 1.5-3.5 min each test (after the review fixes):
    - **Two passes, true start (2 s off, τ = 3): row 3, K "ambiguous: the evidence could be luck".** The answer is
      next to the site, has 2 seed-group sub-answers each confirming the other group (q = 1/51), p_luck 0.039 =
      2 × 0.0196 (was 3.8e-4 = both groups by union), E[others] 0.88 over 41 other answers (0.0 over confirming
      ones only). Decoys beaten, scan not flagged.
    - **Three passes (kt_world `third=True`), true start: `VERDICT (K): located (given time)`.** Two groups confirmed
      by the best seed group, p_luck 1.2e-3 (best sub-answer 4.2e-4, 3 seed groups), E[others] 0.03 over 67 other
      answers, decoys beaten (p = 0.05), scan not flagged.
    - **Start +1 h: "the given time is not supported … best offset −3600 s (−3600 s (DST, 1 h ahead))"**. Nothing is
      located; the −1 h decoy has the smallest p_luck (< 0.1); the ±600 s length decoys run.
  - `test_kt_evidence_world.py` (new, in process, kt_world): `c_inputs` (E1 excluded by its fit file, c4 by
    `same_pass` through a copy H1, the pair clock, no holdout.json → no finalists, nothing from step 5 → refused),
    C's evidence through the real `pass1`/`curve_check` (confirms c4, one answer by the union rule, "located"), and
    the offset scan: not flagged at the given start, flagged near −35 s from a start 35 s late.
  - `test_run_sh_modes.py` is updated for the new run.sh flow (K/C evidence, a decoy run with KC_DECOY=1 including
    S2 in C, the verdict, skipping when finished).
- **Mode C on the synthetic day** (`pr/dev_v32-c_run_c.sh`; τ 60 s with +3600/−2400 alternatives; heard test stubbed
  out because there is no spectrogram; fits given n_eff 50):
  - 4 groups. E1 and E2 (the search) are left out of each finalist's hold-outs, and H2/H1 are confirmed.
  - The true spot and a spot 0.2 km away merge into one answer.
  - 23 decoys (19 + 4 hour decoys; ±1 h collide with the alternatives, +8 h is off the day; ±2400 s collide with
    the −2400 alternative), all with p = 1.
  - Result: `VERDICT (C): located (given time); mode A: ambiguous: 2 candidates …` (rerun after the review fixes:
    p_luck 0.008, E[others] 0.006, scan inside ±64 s).
  - Mode A's files are byte-identical after the whole C run and its decoys, and A's golden record is unchanged.

## Must be checked on real data

1. **Hash gate.** Run `dev/regress.py` on this branch, then golden.py compare against the `dev/v32-b` record:
   expect 0 differences.
2. **Runtime on Oyster Bay (public start).** Measure:
   - kt_evidence per run: pass1 over K's untruncated finalists × 52 shifts, the curve checks, and the heard test at
     every finalist (the plan estimates ~1 min);
   - the 26 decoy runs (the plan estimates 10-25 min per K run plus ~20 min of heard tests);
   - whether `KC_DP_MAX_STATES` ever snaps.
3. **The heard test in K with the given clock.** Check the `n_null` per pass on 40-min clips; the q floor is
   1/(n_null+1), about 1/20. Check how many passes join detection groups.
4. **Decoy calibration (PLAN PR-5 check without the key).** Treat each decoy as the given time: no decoy start
   should be "located". Run a wrong-date run (+7 days) as well.
5. **With `DEV_TRUTH`:**
   - p_luck calibration on answers more than 5 km from the truth;
   - no "located" more than 5 km off, in any mode;
   - the offset scan's best offset at the true site.
6. **Judgement calls 3-5** (E[others] only over confirming answers; merging across seeds; the heard plateau in the
   scan).
7. **Mode C on a dev clip.** Check whether the hold-out set (`load_fits` with config.json, and candidates.json in
   `REPO/work`) matches expectation, and whether search events are excluded by `same_pass`.

## Files (scratchpad)

- `pr/dev_v32-c_same_path.sh`: the mode A golden comparison; `pr/dev_v32-c_review_same_path.sh`: the same for
  `26565bd` against `6a2b561` (records in `v32cr/`).
- `pr/dev_v32-c_run_c.sh` with `pr/dev_v32-c_run_steps.py`: the mode C harness with decoys and the verdict.
- `kc_e2e.py`: the K driver (given run, decoys and verdict).

## Review fixes (`6a2b561`)

Fixed:
- **K counted both seeds' groups when finalists of two seeds merge** (R1.1, R2.1). In K an answer is scored per seed
  group (`answer_subs`) and takes the best; its p_luck is min(1, p_best + each other sub-answer's chance to reach
  p_best) (`answer_p`), and a competitor's chance to reach p_star is the same union (`answer_reach`). C keeps v3.1's
  union rule. The two-pass e2e now gives p_luck 2/51, not (1/51)², and K's own verdict is "ambiguous"; a three-pass
  e2e locates.
- **E[others] over confirming answers only** (R1.2, R2.8). It now sums over every answer with something to test (step
  5's rule); `e_others_confirming` is reported. The reviewer's luck-only measurement reproduces exactly: 187 → 53 /
  300 (heterogeneous) and 276 → 122 / 300 (r = 0.05) located by K's own rule. The plan's wording (§1.2 step 4) needs
  amending on `dev/v3.2-plan` (not edited here: only dev/v32-c).
- **No null for "any member confirms"** (R1.3, R2.1). `answer_det`: per group, q = max(q_pool, (|∪ members' lucky
  shifts| + 1)/(n + 1)). Heard passes: the representative's only, chosen by detections and audio total, not by the
  heard test (R2's second option; a union bound over near-identical members would discard the heard evidence).
  The answer's diameter is reported.
- **Decoys pass with fewer than 19 random decoys** (R1.4, R2.2). `beaten` needs all 19; with fewer, row 3 "too few
  decoys"; a decoy that does as well is still row 4.
- **Nothing to test reported as "not supported"** (R1.5). p_luck 1 at the given time and every decoy → row 3,
  "nothing to test".
- **Heard pass counted apart from its detection** (R2.3). It joins a detection group within K_GROUP_GAP (30 s).
- **Decoy runs searched windows the given run did not** (R2.5). `decoy_run` keeps each window's `searched`.
- **Coarse DP grid** (R1.7b). Sums are compared with n·res/2 once the grid coarsens (p_luck from e − tol, p_reach
  from s + 2 tol), so neither is understated; tested at a subset's own evidence.
- **Scan inside ±τ vs finalists at τ + CLOCK_SLACK** (R1.8b). "Inside" is ±(τ + CLOCK_SLACK), documented; a tie
  inside reports the offset nearest 0.
- **Plan pieces** (R1.6, R2.6), logged only: the audio margin (per search, top, at the best answer) ranked among the
  random decoys' in result_k.json; graded hold-out p-values (rank of the best curve rms among the luck trials' best
  rms, per finalist and group); a pitch-step ordering (confirming answers by groups confirmed only with a pitch step,
  then p_luck); ±rec_len decoys (kind "length"), so an offset of the recording's length can be named.
- **Scan bias unmeasured** (R2.4). `out_minus_in` logged in evidence_k.json and result_k.json; the flag path is driven
  through the real `pass1`/`curve_check` (start 35 s late).
- **Untested paths** (R1.7, R2.7): `c_inputs`, C's evidence, `answer_groups`, the any-member null, the two-seed answer
  and the scan flag now have pytest (`test_kt_evidence_world.py`, `test_kt_evidence.py`).
- **Wording** (R1.8a): "the same p_luck".
Not done:
- **The scan at the decoys** (R2.4's second option): the decoys skip the scan (127 extra pass1 finalists each); the
  margin is logged for the Oyster Bay measurement instead.
- **C's decoy loop in run.sh** (R2.7) is still covered by the stand-in interpreter test and the scratch harness
  (rerun: 23 decoys, located), not by a pytest that runs steps 2-5.
Rejected: none.

Must be checked on real data (added): how often K answers hold several seed groups and their diameter; the q floor
1/(n+1) ≈ 1/51 makes one hold-out worth at most ln 51, so E[others] with many answers will often say "ambiguous"
with two passes; the audio margin's rank among the decoys.

