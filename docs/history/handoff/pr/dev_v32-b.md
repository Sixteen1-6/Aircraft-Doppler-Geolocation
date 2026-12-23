# v3.2 PR-5b: mode K seeds, hold-out admission and scoring (`dev/v32-b`, on `dev/v32-a`)

PLAN_v3.2 §1.2 steps 1-3 (and PR-5's "Picker, in K only": no residual cut). **Mode A (no inputs.json) is unchanged:
v3.1.1, `PIPELINE_VERSION` "v3.1.1", every output hash-identical to `dev/v32-a` on the synthetic harnesses; mode C
is unchanged too.** Commits: `b5bfdca`, then the review fixes `c383e7e` (see "Review fixes" at the end).

## What

New files (reached only with an inputs.json whose tolerance selects K, tol_s <= 15 s):

- **`kt_fits.py`** (no I/O at import): which fits mode K uses.
  - The picker's kept fits first: config.json's events and its hold-outs that have a fit file; with no config.json
    (the picker stopped), the candidates.json rows marked `kept`.
  - Every other traced, falling detection the picker tried (`work/NAME.candidates.json`, PR-2). With a config.json,
    candidates.json's `kept` rows are among them (a hand-written config's events need not be the pick's kept fits;
    a picker-written config's are, and `same_pass` drops them). `replaced` rows (parts of a merged box) are dropped.
  - **Every fit, kept ones too**, passes `admit_reasons`: n_eff >= `K_MIN_NEFF` (8), v < `K_V_MAX_C` x c, d not at
    afg fit_linear's bound (5 m / 60 km, within 0.1 %), >= `MIN_POINTS` (25) traced points, finite v/d/f0/t_cpa.
    The residual and afg's `implausible` flags are not read (a 1.5 %-residual, implausible-flagged fit is admitted).
  - Duplicates: the picker's own `same_pass` (imported from pick_events), kept fits first, then candidates.json's
    rows in the picker's order. Failed traces, junk, replaced parts, duplicates and missing files are listed in
    `dropped` with their source (`kept` / `candidate`) and reasons.
  - `read_candidates` refuses a candidates.json older than boxes.json (an earlier pick's: this one failed before
    writing its own), and, with no config.json, one that is missing or not at the stopped pick's stage `measured`.
  - `untried_falling`: falling boxes beyond the picker's MAX_TRY that were never traced (in seeds_k.json).
  - Each fit carries its afg fit file's `constraints` (the search windows afg fit wrote, as mode A's events) and its
    trace path.
  - `group_holdouts`: fits heard within `K_GROUP_GAP` = 2 HOLD_TOL = 30 s of the next one chain into one group (their
    ±HOLD_TOL windows overlap); each fit, seed stat and finalist carries its group index; `shift_group`: the null's
    one shared shift for a group. The evidence that uses them is PR-5c's.
  - `in_region`: the region test (used by kt_seed's flags and kt_score's finalists).
- **`kt_seed.py`**: per fit (seed) and per searched clock window (given start, plus alternatives whose own
  tolerance selects K):
  - candidate pieces: step 2's `prefilter` (speed in the fit's v window, nominal slant gs²/k_mid in 0.8 d_min ..
    1.2 d_max, the clock test over the K windows), `needs_terrain`/`heights_above_ground` (4c's terrain, one fit at a
    time so a day of samples × fits never sits in memory), and `pick` (30 m < h_agl < d_max), all reused from
    step2_pairs; then the window's own clock test (`modes.heard_in_windows`, step 2's: heard time
    start + t_rec ± (τ + t_tol + CLOCK_SLACK), any slant in the d window, emission + d/c);
  - per piece, the sample heard nearest start + t_rec (step 2's nominal slant d_nom = gs²/k_mid), moved along its
    track by gs·dt to the moment it is heard exactly then: the reference point t_c = start + t_rec − d_nom/c;
  - two patches, left (+1) and right (−1) of the track: across from sqrt(d_lo² − h²) to sqrt(d_hi² − h²) with step 2's
    strip windows d_lo = max(gs²/k_max, d_min), d_hi = min(gs²/k_min, d_max) (capped at R_MAX). **Each across row is
    centred on its own slant**: a microphone at slant d is abeam the plane at start + t_rec − d/c, i.e. gs·(d_nom −
    d)/c along the track from t_c; the row spans ±gs·(τ + t_tol), t_tol afg search_constraints' max(3σ_t, 4 s).
    Spots at most NODE_STEP (400 m) apart along and across, edges included. Each spot records the plane's time
    abeam it (start + t_rec − d/c + a/gs, |a| ≤ gs·(τ + t_tol)), its slant, along (from t_c) and across;
  - optional region (inputs.json `region`): **every spot is kept** and flagged `in_region` (counted);
  - writes `WORK/K-<hash>/seeds_k.json` (base: config.json or k_base.json, falling boxes untried, fits with groups,
    dropped rows, groups, per seed and window: pieces airborne, planes in the fit's windows, patches, spots, spots
    outside the region, t_tol, seconds) and `patches_k.npz` (every spot, with `in_region`).
- **`kt_score.py`**: each seed its own search with ONE event (the seed):
  - afg tracks ±400 s around every spot's pass (`common.afg_tracks`, 4d's heights), `Resampled`, `CurveModel`,
    `Terrain` elevations, the spectrogram's steady view as step 4;
  - coarse pass: afg `score_point` on every spot, `cfg["clock"] = (start, τ + CLOCK_SLACK)` of the spot's window
    (Pool(4), chunks of 500, as step 4);
  - fine pass (`fine_in_batches`): per seed and window the planes in coarse-rank order, in batches of
    `K_TOP_PLANES` (= TOP_PAIRS = 100), through afg `score_candidates(..., clock=)` with `events=[seed]`; the next
    batch runs while the last gave a finalist, and a window stops at the first batch without one or when every
    plane is scored (its stop reason, batches and planes are logged). **score_candidates supports one event as it is** (nev =
    len(events): it scores fid1 only, keys planes by fid1, keeps 4 diverse nodes per plane so both sides of a
    track survive); no wrapper was needed. Pool(min(4, groups));
  - afg `trace_check` with the seed's trace and fit;
  - finalists: every hypothesis with `trace_check.consistent is True` (its start is inside its window, τ +
    CLOCK_SLACK, by score_point's clock). **No top-25 cut.** Each records `seed`, `seed_index`, `group`, `window`,
    `clock_offset_s`, `coarse_rank`, `fine_batch`, `in_region`, plane label/hex/cache row;
  - refuses a seeds_k.json whose `base` (config.json / k_base.json) is not the recording's current one;
  - writes `WORK/K-<hash>/ranked_k.json` (run, region, rule, per seed: group, spots, scored, fine planes, per-window
    batches and stop reason, hypotheses, trace failures, finalists, seconds; the finalists). No K verdict until PR-5c.

Changed files (mode A paths untouched):
- `settings.py` / `common.py`: the K settings below (common re-exports them). `common.kc_run` no longer refuses K.
  When INPUTS is set **and** config.json is missing, `CFG = modes.k_base(...)`; otherwise `read_json(config.json)`
  as before. `_has_outputs` skips `[KC]-<12 hex>` folders (a K folder can exist before mode A wrote anything, when
  the picker stopped; without this A's folder was labelled v3.1 and refused).
- `modes.py`: `k_base` (reads `K-<hash>/k_base.json`; refuses mode C, which needs the picker's pairs),
  `write_k_base` + CLI `modes.py kbase INPUTS --name --date --spec [--boxes] [--repo]` (name, date, rec_len from the
  spectrogram's `duration`, detections from boxes.json as the picker rounds them, spec relative to the repo; no
  events; stamps the K folder's VERSION v3.2), `not_in_k(run, step)`.
- `step2_pairs.py`, `step3_quiet.py`, `step4_score.py`, `step5_holdout.py`: one line at the top of `main()`,
  `not_in_k(RUN, "<step>")` (a no-op without INPUTS and in C).
- `run.sh`: mode K runs `kt_seed.py` then `kt_score.py` (logs `NAME.K-<hash>.seed.log` / `.kscore.log`, finished steps
  skipped, INPUTS and INPUTS_MODE=K exported). When a K run is planned and config.json is missing, the pick runs
  outside `run()`; if it stops with "the search needs two" (any other failure: tail and exit 1, as `run()`), mode A
  ends there ("mode A stopped at the picker"), K writes its base
  (`modes.py kbase`) and runs step 1 itself, and any C run is skipped. Without INPUTS (or with a C plan only) a
  stopped pick still exits 1 exactly as before; the A steps sit in an unindented `if [ -z "$A_STOP" ]` block, so
  every v3.1.1 line is still there. A K folder made from another state of the recording (k_base.json present but
  config.json now exists, or seeds_k.json without k_base.json and no config.json) is refused (delete it).
- README (mode K paragraph), ruff.toml (`kt_fits` in the local-folder section).

## Why

PLAN_v3.2 §1: a known start fixes the clock, so one fly-over at a known time puts the site in two patches beside each
candidate track, and every heard pass is a search of its own (TS04 stopped with one fly-over). §1.2 step 2 and PR-5:
every traced falling non-duplicate detection is a hold-out in K, whatever the residual; overlapping hold-outs are one
test. §1.2 step 3: afg's scorer and fine pass rank the patches with the given clock, and every trace-consistent
hypothesis inside the clock is kept. Reuse: afg `score_point`/`score_candidates`/`trace_check`/`CurveModel`,
`common.resample`/`afg_tracks`/`Terrain`, step 2's prefilter/terrain/pick and strip windows, the picker's
`same_pass`, `modes.heard_in_windows`; no new fit, resampler, terrain source or speed of sound.

## Settings and their sources

| Setting | Value | Source |
|---|---|---|
| `K_MIN_NEFF` | 8 | choice, PLAN_v3.2 PR-5 (4 fit parameters + 4 dof; σ good to ~35 %) |
| `K_V_MAX_C` | 0.5 (× c) | choice, task's junk guard (afg's own bound 0.85 c) |
| `FIT_D_BOUNDS` | (5, 60000) m | afg `physics.fit_linear` bounds, inline there (a test reads the source) |
| `FIT_BOUND_REL` | 1e-3 | choice ("at a bound" = within 0.1 %) |
| `MIN_POINTS` | 25 | existing picker setting, reused |
| `K_GROUP_GAP` | 2 × HOLD_TOL = 30 s | PLAN_v3.2 PR-5 ("grouping window 2 × HOLD_TOL") |
| `K_TOP_PLANES` | TOP_PAIRS = 100 | step 4's fine-pass cut, reused as the batch size per seed and window |
| patch along-track | ±gs·(τ + t_tol) | afg `search_constraints` t_tol = max(3σ_t, 4 s), its own floor (no K setting) |
| `K_TRACK_PAD` | 400 s | step 4's inline afg-track window |
| spot spacing | ≤ NODE_STEP = 400 m | step 4's grid step |
| scorer clock | (start, τ + CLOCK_SLACK) | PLAN §1.2 step 3 / §1.3; CLOCK_SLACK 4 s existing |
| finalist clock rule | τ + CLOCK_SLACK | step 5's per-window rule |
| piece window | step 2's clock test | existing (t_tol, CLOCK_SLACK, d/c) |

No number comes from a dev clip.

## Judgement calls (please confirm)

1. **Fine pass in batches** (was a top-100 cut; review). Batches of 100 planes by coarse rank, the next while the
   last gave a finalist. A trace-consistent plane can still be missed when a whole batch above it has none; each
   finalist's coarse rank and each window's stop reason are logged. PR-5c's nulls and decoys must run the same
   rule so E[others] and p_luck stay exchangeable.
2. **Finalist = `consistent is True`**, not step 4's `is not False`: with one event, a hypothesis whose trace check
   could not run has no evidence beyond brightness.
3. **Kept fits pass K's rule too** (was: exempt; review): every K fit is a seed and a hold-out, and PR-5 admits a
   hold-out at n_eff >= 8. Mode A is untouched.
4. **Region is a flag** (was: a filter; review): spots and finalists carry `in_region`; the verdict (PR-5c) applies
   it and reports the best site outside it.
5. **Junk guards are exactly the task's list**; v at afg's lower bound (1 m/s), V_MIN 30 and D_MAX 10 km are not
   applied to K's admitted fits.
6. **Along-track length uses afg's t_tol** = max(3σ_t, 4 s) (was raw 3σ_t; review), centred per across row on its
   slant. The ~1 s of ADS-B timing (PLAN §1) is inside the 4 s floor at the median σ_t (1.7 + 1 < 4); no extra
   second is added for wider σ_t (no new inflation, PLAN PR-5). The scorer's clock allows ±(τ + 4 s), so the fine
   pass may climb a little beyond a patch's along-track ends.
7. **The picker-stopped path:** mode A ends at the picker, K runs with its own base config in its folder (never in
   the recording folder, never config.json), mode C is skipped. common reads `k_base.json` only with INPUTS set and
   no config.json.
8. **Steps 2-5 refuse K** with one guard line each, rather than an implicit check in common.
9. Hold-outs in K are all admitted fits; **a seed's whole group is not evidence for it, and two seeds of one group
   are not independent searches** (for PR-5c to apply; the group index is in seeds_k.json and on every finalist).

## How it was verified (no ADS-B data, no real spectrograms here)

- **Mode A, hash-identical** (`pr/dev_v32-b_same_path.sh`: one worktree path checked out at `dev/v32-a` (b1c7924),
  then `dev/v32-b` (b5bfdca); records by the base's golden.py, compared by golden.py, unchanged on this branch):
  "identical" on the heights harness (`none`, `mixed`, `sparse_mid`: 13 files + 2 diag each), the PR-2 e2e
  harness, and the picker on afg simulate seed 7 (plain and `--start-utc`); step 5 logs byte-identical; step 2 logs
  differ only in the "wrote <path>" line; run.sh without INPUTS (stand-in interpreter): calls and stdout identical.
- **Mode C unchanged:** `pr/dev_v32-a_run_c.sh` on `dev/v32-a` and on this branch: the C record and the A record after
  C compare identical (5 finalists, "window given", verdict unchecked, as in PR-5a).
- **Unit tests** (`tests/test_kt.py`, 13 new; `test_run_sh_modes.py` +2 and the K expectation; `test_modes.py` K now
  accepted): pytest **433 passed** (418 before); `ruff check .` clean; py_compile on every us/ file; `bash -n run.sh`.
  - admission keeps a 1.5 %-residual, implausible-flagged fit (which the picker's `drop_reasons` drops) and drops a
    junk fit with all four reasons; edges (n_eff 8, 25 points), None/NaN; a same-pass harmonic dropped; failed
    traces; config kept fits first, another recording's candidates unread;
  - grouping merges two detections 10 s apart (not same pass), chains 300/325/350 s, splits at 30.01 s; one shared
    shift;
  - patches: on a synthetic day the true plane's left patch contains the true site (along within ±v(τ+3σ), across
    within [r_lo, r_hi], a spot within 283 m) with the start exact or off by ±τ; a too-fast plane and one not airborne
    get none; a 30 s wrong clock moves the patch 1.8 km along the track; across limits equal step 2's strip
    windows, slant = hypot(across, h_agl), t_cpa = t_c + along/gs; region drops and counts;
  - `FIT_D_BOUNDS` equal afg's source; `K_NSIG_T` equal afg's nsig; K_GROUP_GAP/K_TOP_PLANES;
  - steps 2-5 refuse K at the top of main(); K folders are not A outputs; `modes.py kbase` → `k_base.json`, VERSION
    v3.2, a fresh interpreter's common with INPUTS and no config reads it (WORK the K folder), mode C and a missing
    base refused, mode A without config still fails;
  - **one-fly-over recording produces finalists** (`kt_world.py` + `kt_e2e.py`, fresh interpreter, ~20 s): a
    synthetic day (1 true plane + 24 traffic), a synthetic whitened spectrogram hearing only the true plane, the
    picker's files with one kept fit (a real afg `fit_linear`/`search_constraints` fit), a junk row and a failed row,
    no config.json, start given 2 s off with τ = 3 s: kbase → kt_seed → kt_score: seeds `[c1]`, junk/failed dropped,
    a spot of the true plane's patch at the site, 34 finalists all trace-consistent and inside the clock, one on the
    true plane within v(τ + slack) + 200 m of the site; nothing written into mode A's folder;
  - run.sh: K runs kt_seed/kt_score with INPUTS and K; a stopped picker with a K plan → kbase, step 1, K steps, C
    skipped; without K a stopped picker still exits 1.
- **After the review fixes (`c383e7e`):** pytest **442 passed**; `ruff check .` clean; py_compile and `bash -n` clean.
  Mode A same-path (`pr/dev_v32-b_same_path.sh`, `dev/v32-a` vs `c383e7e`): "identical" on the heights harness (none, mixed, sparse_mid), the PR-2 e2e harness and the picker on afg simulate seed 7 (plain and `--start-utc`); step 5 logs byte-identical; run.sh without INPUTS: calls and stdout identical. Mode C
  (`pr/dev_v32-a_run_c.sh`): the A records before/after C and the C record compare identical to the `b5bfdca`
  run, A's files byte-identical after C. New tests: far-slant patches (v 60 and 100 m/s, d 425-2,700 m from the
  nominal slant, both sides, start off ±τ: site inside, a spot within 283 m, every spot's t_cpa within
  ±(τ + t_tol) of start + t_rec − d/c; the old code puts the nearest spot 626 m off in the 100 m/s case);
  `fine_in_batches` (continues past rank 100 while batches give finalists, stops at an empty batch, coarse ranks);
  stale/wrong-stage/missing candidates.json refused; kept fits with n_eff 5 or missing files dropped (no crash);
  replaced rows dropped; a hand-written config's extra kept row used; untried falling boxes counted; region flags
  without dropping; **an end-to-end K run with a config.json** (E1 kept, c4 admitted, c1 = E1 dropped as same pass,
  c5 replaced, two clock windows: every finalist inside the window it names, each seed's true plane near the site,
  groups 0/1, ~25 s); run.sh: a picker crash exits 1 (no K), a K folder from another recording state is refused.
  K on afg simulate seed 7 (re-picked, `pr/dev_v32-b_k_sim.py`, τ 3 s, start 2 s off): both seeds rank the true
  plane #1, nearest true-plane finalist 91 m and 161 m (was 213 / 299 m), 8 + 8 finalists, one fine batch each.
- **Mode K on afg simulate seed 7, before the fixes** (real afg spectrogram, the real picker's traces and fits; the simulated readsb
  traces turned into a flyloc cache, flat terrain at the scenario's ground; `pr/dev_v32-b_k_sim.py`), τ = 3 s,
  start 2 s off: both seeds independently rank the true plane #1 among their finalists (8 and 7 finalists), nearest
  true-plane finalist 213 m and 299 m from the site; ~20 s. Cut to 700 s (one pass, the picker stops "needs two"):
  `kbase` path, seed c1 alone gives 8 finalists, true plane #1, 213 m. (Synthetic scenario only; no dev clip.)

## Must be checked on real data

1. **Hash gate:** `dev/regress.py` on this branch (mode A and the τ3/15/60 config-clock modes) and `golden.py compare`
   against the `dev/v32-a` record: expect 0 differences.
2. **Runtime and size on Oyster Bay (public start):** per seed the pieces airborne, planes in the windows, patches
   and spots (the plan estimates 870-1,700 planes and 1,700-3,500 patches per GA fit), seconds for seeding (resample
   + terrain over the day, prefilter twice per fit) and for kt_score (coarse over ~10⁴-10⁵ spots, fine passes in
   batches of 100 planes: how many batches per seed and window, from ranked_k.json's `windows`);
   memory of patches_k.npz / tracks_k.npz; the plan's 10-25 min per K run.
3. **With `DEV_TRUTH` (grader side):** does the true plane's patch contain the true site for each heard pass; is the
   true plane's coarse rank (`coarse_rank`), and does any window stop before it (judgement call 1); how many
   finalists per seed, and
   how many wrong planes pass the one-event trace check.
4. **Admission counts** from real candidates.json (TS03/TS05: dropped or misfit passes): which rows become hold-outs,
   which junk guard drops which, how many duplicates; the n_eff values of real fits.
5. **TS04 (picker stopped):** `modes.py kbase` reads the spectrogram's `duration` and boxes.json correctly; step 1 runs
   in K; K produces finalists.
6. **Hand-picked configs** (Oyster Bay committed config) have no candidates.json: K then uses the config's fits only.
7. **Region flag** on a real region box: spots outside per seed (`spots_outside_region`); nothing dropped.
8. **Untried falling boxes** (`seeds_k.json` `falling_boxes.untried`) on busy recordings.
9. Not in this PR, assigned: **PR-5c**: hold-out evidence (per-finalist q, DP p_luck, E[others] over finalists
   using the same batch rule), excluding a seed's whole group from its evidence and not counting two seeds of one
   group as independent, the region at the verdict (and the best site outside it), the heard test at finalists,
   decoys (same seeding/batch rule), the offset scan and the K verdict. **PR-5d** (the picker in K only, with the
   afg edit: en, sync, tests): the plain-spectrogram re-trace, the physical merge check replacing MERGE_GAP, and
   tracing the falling boxes beyond MAX_TRY in K. (Stage numbers as planned for this stack; reassign if 5c-5e
   split differently.)

## Review fixes (`c383e7e`)

Fixed (both reviews):
- **Patch along-track placement** (R1.1, R2.1): rows centred on their own slant; along ±gs·(τ + t_tol) with afg's
  4 s floor; tests with d far from d_nom and ±τ (the old test had d ≈ d_nom).
- **Fine-pass cut** (R1.2, R2.7): batches until one gives no finalist; coarse rank, batch and stop reason logged.
- **Kept fits skip n_eff** (R1.3, R2.3): every fit, kept too, through `admit_reasons`.
- **Hand-written config loses kept rows** (R1.4): kept rows tried like the others when a config exists.
- **Any picker failure = stop** (R1.5, R2.2): only "the search needs two"; stale/wrong-stage/missing candidates.json
  refused; stale K folders refused in run.sh and by kt_score (`base`).
- **Region filter** (R1.6): a flag on spots and finalists.
- **"replaced" rows** (R2.4): dropped with "replaced by <tag>".
- **Grouping** (R1.8): group index on fits, seed stats and finalists; PR-5c's rule written down (call 9).
- **Nits** (R1.9): a kept row's missing file is a dropped reason; `in_clock` / `outside_clock` removed (score_point's
  clock already enforces it).
- **Test gaps** (R2.6): e2e with config, two seeds, two windows; stale K folder in run.sh.
Partly done:
- **MAX_TRY cap** (R1.7): the untried falling boxes are counted in seeds_k.json; tracing them in K needs the
  picker's K-only entry point and is assigned with the re-trace (item 9 above).
- **Unassigned plan pieces** (R2.5): named and assigned in item 9 above; the region one is fixed here.
- **~1 s ADS-B timing** (R1.1): not added on top of t_tol: the 4 s floor covers it at the median σ_t, and an extra
  second for wider σ_t would be a new inflation (PLAN PR-5); the scorer's ±(τ + 4 s) clock also reaches past the ends.
Rejected: none.
