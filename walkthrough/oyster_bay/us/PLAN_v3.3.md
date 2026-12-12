# PLAN v3.3: park mode K, a picker that keeps whole passes, and a 30-minute ceiling for mode A

Status: **proposal, not started.** Written 2026-12-12 on `main` @ `0c3301e`. Nothing below is implemented until the
user says go. Runs on real data are expected in a cloud session (§6).

Why (the diagnosis this plan acts on, 2026-12-11): on the 73-minute cabin recording the picker found 37 detections,
tried 25 and kept 1. It was limited by the algorithm, not by physics or the phone:
- **Boxes cut passes into pieces.** The detector's 15-45 s boxes held one piece of a pass, so the 4-parameter fit
  returned 4-30 m/s at 5-150 m (15 of 25 boxes).
- **The tracer hops between harmonics.** The clearest pass (~28 min) failed with "curve does not decrease": its
  harmonics are ~15 Hz apart, and the single-line tracer moved between them.
- **The model can't handle arches.** Three strong passes rise in pitch before they fall (a turn or a power change),
  which a straight-line model cannot fit.
- **12 detections were never tried.** Only the 25 strongest boxes are measured (`MAX_TRY`).

Jets (speeds over 150 m/s, distances over 10 km, step 2 pairing prop/unknown only) are a separate, expensive decision
(§5), not part of this plan's build.

Rules that hold throughout: [no tuning to test clips] every number has a physical or measured source, or is labelled
"choice"; blind clips (TS07-TS20) are never opened, run or graded; committed files hold no registrations, ICAO
addresses, site coordinates or absolute clip times.

---

## 1. PR-A: park mode K (no result changes for mode A or C)

**Goal:** mode K stays in the repository as documentation and parked code, and never runs, until the user says
otherwise. Mode A is bit-identical; mode C is bit-identical whenever the picker keeps two or more fly-overs.

### 1.1 What is K-only and what is shared (checked on `0c3301e`)

| File / part | Used by | Action |
|---|---|---|
| `kt_seed.py`, `kt_score.py` | K only | move to `us/parked/mode_k/` |
| `kt_measure.py`: `measure_box`, the K run's folder logic | K only | move to `us/parked/mode_k/` |
| `kt_measure.py`: `join_check`, `chains`, `own_window` (the physical merge of pieces) | K today; **the new picker (§2.1)** | move to a new shared module `us/pieces.py`; parked K imports it from there |
| `modes.py`: `plan()`'s `fallback`, `kbase`, `K_BASE`, `k_base()`, `select_run`'s `"K"` | K only | `plan()` never emits `FALLBACK K`; the rest moves to `parked/mode_k/modes_k.py` |
| `run.sh`: the `if [ "$MODE" = K ]` branch and the `A_STOP` → `KC_FALLBACK` hand-off | K only | removed from `run.sh`, copied verbatim into `parked/mode_k/run_k.sh.txt` (not executable) |
| `kt_evidence.py` `k_inputs`, the `RUN["mode"] == "K"` branches | K only | branch kept as one guard: `raise SystemExit(PARKED_K)` |
| `kt_evidence.py` (rest), `kt_verdict.py`, `kt_fits.py`, `pass_test.py`, `quiet_heard.py` | **mode C** | unchanged |
| `trace_report.py` / `slides.py` K sections | K only | guarded the same way (C sections unchanged) |
| `settings.py` `K_*` | some shared with C's evidence (`K_GROUP_GAP`, `K_SHIFT_*`, `K_MIN_NEFF`) | shared ones stay; K-only ones (`K_MAX_TOL`, `K_TOP_PLANES`, `K_TRACK_PAD`, `K_MERGE_*`, `K_TRACE_STEADY`) move under a `# ---- parked: mode K ----` block with `K_ENABLED = False` |
| K tests: `test_kt.py`, `test_kt_measure*.py`, `test_run_sh_k_world.py`, `kt_world.py`, `kt_e2e.py`, `kt_runsh.py`, the K cases of `test_modes.py`, `test_reports_kc.py`, `test_pass_test_*` | K only | move to `parked/mode_k/tests/`, listed in `collect_ignore` so a default `pytest` skips them; the chain/join tests move with `pieces.py` and stay active |

### 1.2 Behaviour after the change

- **The picker keeps fewer than two fly-overs and a start time is given.**
  - **Before:** mode K ran.
  - **After:** `run.sh` prints `mode K is parked (PARKED_MODE_K.md): not located, the picker kept N fly-over(s)`,
    writes a `result_k.json` with that verdict and exits 0.
- **`settings.K_ENABLED`.** It is `False`. A test asserts that it is `False` and that `modes.py plan` never emits K,
  so un-parking takes a deliberate code change, not an environment variable.
- **`./locate`.** Its help text, and `DEFAULT_TOL_S`'s comment, stop naming K as a route. `--start` with any
  tolerance up to an hour is mode C.
- **Version.** `KC_VERSION` becomes `v3.2.2`, because the stop case's verdict changed. `PIPELINE_VERSION` stays
  `v3.1.1`.

### 1.3 Documentation (so it is clear this was done)

- **New `us/PARKED_MODE_K.md`:**
  - what was parked, the date, and the user's decision ("documentation, not practice, until further notice");
  - why: runtime of hours per recording, and an unvalidated verdict;
  - where every K piece now lives, and what still uses the shared pieces;
  - the cost model, from the 2026-12-11 analysis: seeds × every prop plane airborne in the US × ~300 spots per
    plane, plus refinement batches that run until one gives no finalist;
  - what un-parking would require: the seed cap, the plane cap, and the rule that a capped search is never
    "located".
- **Banner at the top of these files:**
  - `us/README.md`'s "Mode K" sections ("PARKED: see PARKED_MODE_K.md; nothing below runs");
  - `V3.2.md` and `PLAN_v3.2-exact.md`;
  - `handoff/HANDOFF.md`;
  - `parked/mode_k/README.md`.
- **`MAIN_BREAKDOWN`-style map** (`REPO_MAP.md`): one line for `us/parked/`.

### 1.4 Checks

- `dev/golden.py compare`: no difference in mode A on the synthetic harnesses. On real dev clips, Oyster Bay and
  TS01-TS06 must show identical outputs (cloud run, §6).
- Mode C on the synthetic C harness: identical `pairs.npz`, `ranked.json`, `holdout.json`, `evidence_k.json` and
  `result_k.json`.
- A `run.sh` test with a stub picker that stops: the parked message, the parked `result_k.json`, and no `kt_*`
  scoring called.
- `pytest` (default collection) passes; `pytest us/parked/mode_k/tests` still runs for whoever revives K.

---

## 2. PR-B, PR-C, PR-D: a picker that keeps whole passes

All three change which fly-overs are kept, so they change mode A and mode C results: `PIPELINE_VERSION` becomes
`v3.3` with PR-B (and stays `v3.3` through PR-D, each PR's golden diff recorded in its description).

### 2.1 PR-B: measure whole passes

| Change | What | Source of every number |
|---|---|---|
| B1. Try every falling box | `MAX_TRY` 25 → all falling boxes, with a work cap `PICK_MAX_BOXES = 60` | the cap is a **choice**: 60 boxes × ~1.4 s measured per trace ≈ 1.5 min |
| B2. Trace the flat parts too | `afg trace --steady 20 --plain-corridor` (afg's model-guided second pass on the plain spectrogram) | already K's choice in PR-5d; afg's own option |
| B3. Join pieces of one pass physically | replace `MERGE_GAP`'s "touching boxes" union with `pieces.chains` / `join_check` (moved from K in PR-A): the gap lies where the joint curve's \|u\| ≤ 1, the jump is within the tracer's slope limit, and the joint fall is no more than 2v/(c+v) | PR-5d's derivations, unchanged |
| B4. Extend each kept piece or chain to the whole pass | re-trace over t_cpa ± 3 d/v from its own fit (at \|u\| = 3 the Doppler is within ~5 % of its asymptote), clipped to ±400 s (`K_TRACK_PAD`, renamed `TRACK_PAD`, shared with step 4) | the 3 follows from the Doppler formula, not from a clip |
| B5. Candidates file | `candidates.json` lists chains and extensions, so a dropped pass can still be audited | diagnostics only |

### 2.2 PR-C: trace the whole harmonic comb

A new module, `us/comb.py`.
- **How it works.** On a log-frequency grid every harmonic of one engine shifts by the same ln D(t). The module
  aligns each frame to a comb template by cross-correlation, smooths the path with a Viterbi pass (the step limit is
  the tracer's existing max slope), and iterates the template.
- **Output.** D(t) and f0, fitted with `afg.physics.fit_linear` (f0 free), so the downstream format is unchanged.
- **When it is used.** When the box holds at least 3 lines in a constant frequency ratio. Detection: harmonic-sum
  peak with ≥ 3 members above the detector's own threshold; 3 is a **choice**, the fewest lines that make a comb
  rather than a pair.
  - Otherwise the single-line trace (PR-B) is used.
  - The rule is fixed in advance, never "whichever fits better".
- **Tests.**
  - Synthetic combs (5-20 harmonics, 10-25 Hz spacing, noise, a crossing second source): the comb trace recovers
    v and d within the fit's sigmas, and the single-line trace is shown to hop.
  - A prototype on the cabin clip already followed the ~28-min pass that the current tracer loses (2026-12-11, a
    scratch script; not evidence of accuracy).
- **Cost:** ~0.1-0.5 s per box (a matrix product over ~750 frames × ~350 shifts × ~1,000 bins); about a minute at
  most per clip.

### 2.3 PR-D: arches (pitch drift during a pass)

- **Model.** Add a nested model to `fit_linear`'s caller: `f0(t) = f0 · (1 + a (t − t_c))`, one extra parameter.
- **When it is used.** Only when an F-test on the two fits' residuals says the drift term is needed (p < 0.01,
  **choice**; a standard nested-model test, so nothing is tuned to a clip).
- **Physical bound.** |a| is limited by how fast a piston or turboprop can change power. The source must be cited
  in the PR, or the bound labelled a **choice**.
- **Not changed.** Steps 2-5 keep their straight-line windows from the fit. The drift fit only decides keep or drop,
  and supplies v, d and t_cpa with honest sigmas. If the drift fit's sigmas are wider, step 2's windows widen with
  them, and §3's budget pays for it.

### 2.4 How the picker is judged (no tuning)

- **Dev ground truth.** The redacted TS02-TS06 summary lists every heard pass (type, time into clip, real speed and
  distance), and Oyster Bay's answer is public.
- **Per dev clip and per PR:**
  - heard passes kept (recall);
  - false fly-overs kept (non-passes);
  - each kept fit's speed and distance against the real ones.
- **The cabin clip** gives counts only until an ADS-B census exists. Its coordinates stay outside the repo
  (`DEV_TRUTH` file, as `quiet_audit.py` does).
- **Guard against overfitting.** A change must not be justified by one or two clips (it is flagged if it is). Each
  PR reports wins and losses on every dev clip.

---

## 3. PR-E: mode A never runs past 30 minutes

Two layers, with the deterministic layer first, so the same clip gives the same result on any machine.

### 3.1 Timing (lands first, inside PR-E or before PR-B)

- Every step writes its seconds to `WORK/timing.json`, and `run.sh` prints a table at the end: picker, extract,
  per-search steps 2-5, reports.
- The ADS-B download is timed separately and is **outside** the 30 minutes (network-bound, once per date).
  `extract` is inside.

### 3.2 Work limits

Budget split (**choice**, to be confirmed by the first cloud timing run):

| Part | Limit |
|---|---|
| Picker (incl. comb tracking) | ≤ 6 min |
| Step 1 extract | ≤ 5 min |
| Searches, steps 2-5 | ≤ 16 min |
| Reports | ≤ 3 min |

How the limits are enforced:
- **Reference throughput.** The work limits are counts, converted from time with **fixed reference throughputs**
  measured once on the cloud machine type and written in `settings.py` with their source. Example from the
  laptop: step 4 coarse ≈ 9,000 spots/s; fine ≈ 0.46 s per pair; step 2 ≈ 1 min per search.
- **Searches.** After the primary search's step 2, each extra search (S2…S6) runs only while the predicted cost
  (pairs × 81 spots / coarse rate + fine pass + steps 2, 3 and 5) fits the remaining search budget. Searches stay in
  today's priority order. Predicted, not measured, so the choice is machine-independent.
- **One search too wide.** If the primary search's predicted cost alone exceeds the search budget, it is not cut
  arbitrarily: the run reports "not located (search too wide for the budget: N pairs)". Abstaining is honest; a
  silent cut could hide the true pair.
- **Picker.** `PICK_MAX_BOXES` (B1) bounds it. A recording longer than 3 hours gets a one-line warning, since the
  spectrogram time grows with length.

### 3.3 Watchdog (safety net)

- `RUN_BUDGET_S = 1800`. `run.sh` starts a deadline after the download. Each step runs under `timeout` with the
  time remaining.
- On expiry: the verdict is `not located (time budget: stopped in <step>)`. A location is never reported from
  partial work. Finished outputs stay, so a rerun resumes (steps already skip finished outputs).
- Applies to mode C runs too: one 30-minute budget per clip, shared when `WITH_A=1` runs A and C.

### 3.4 Checks

- Unit tests:
  - the search-budget choice is identical for given pair counts, whatever the machine;
  - the watchdog stops a stub step that sleeps past the deadline and writes the budget verdict.
- **Acceptance:** every dev clip (Oyster Bay, TS01-TS06, the cabin clip), mode A and mode C at its known start,
  finishes in ≤ 30 min on the cloud machine, excluding the download. The timing table goes into the PR description.
  Any run that hits a limit is listed.

---

## 4. Order, branches and versions

| PR | Branch | Changes results? | Version |
|---|---|---|---|
| A: park mode K | `dev/v33-park-k` from `main` | only the K stop case | `KC_VERSION` v3.2.2 |
| E: timing, limits and watchdog | `dev/v33-budget` on A | no, unless a limit is hit (none expected on dev clips today) | unchanged |
| B: whole passes | `dev/v33-picker-pass` on E | yes (picker) | `PIPELINE_VERSION` v3.3 |
| C: comb tracking | `dev/v33-picker-comb` on B | yes | v3.3 |
| D: arches | `dev/v33-picker-drift` on C | yes | v3.3 |

- **Order.** E comes before B, so the picker changes are measured under the budget from the start.
- **Each PR:** draft PR, synthetic tests, ruff, golden diff on dev clips, and the timing table from a cloud run.
- **Merging.** Only on the user's go.

## 5. Not in this plan (needs its own decision)

- **Jets** (speeds over 150 m/s, up to ~15 km, path-mean speed of sound, ≥ 60 s track spanning the inflection, step 2
  and the quiet check counting jets).
- **Cost** (2026-12-11 estimate): mode C a few minutes more; mode A ~3-10× steps 2-4, which would break §3's budget
  unless jets enter mode C only.
- **First measurement:** the jet-to-prop count in a day's ADS-B cache (one minute, cloud) and an ADS-B census at the
  cabin.

## 6. Running in the cloud

- **Branch.** A cloud session starts from a pushed branch (or `main`). Each PR's branch is pushed before its cloud
  run.
- **Setup:**
  - `apt install aria2`;
  - uv (installs the Python packages and ffmpeg on first run);
  - `WALK_DATA` on a disk with ≥ 10 GB free: about 4 GB of ADS-B per date, plus the extracts and terrain tiles.
- **Audio via LFS.** Use `git lfs pull --include` for the dev files only: `audio/oyster_bay.webm`,
  `audio/PersonalAudioCabin.wav` and the TS01-TS06 FLACs. **Never** pull or open TS07-TS20; pass the exact include
  list.
- **Nothing persists between cloud sessions.** Expect one ~4 GB download per date per session (outside the budget).
  Keep runs that share a date in one session.
- **Private inputs.** The cabin's coordinates and any `DEV_TRUTH` file are given to the session outside the repo
  (an environment secret or a file under `$WALK_DATA`), never committed.
- **Reference throughput.** The first cloud run of PR-E measures it on that machine type. Those numbers become
  §3.2's constants, so the limits match the machine the runs use.
- **Threads.** `STEP4_WORKERS` is set to the machine's core count; this changes no result.
