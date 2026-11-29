# v3.2 PR-5a: inputs.json, mode dispatch and mode C (`dev/v32-a`, on `dev/v311-heights`)

PLAN_v3.2 §1 (mode design) and PR-5, first stage: the infrastructure for K and C, and mode C itself. **Mode A (no
inputs.json) is unchanged: v3.1.1, `PIPELINE_VERSION` "v3.1.1", every output hash-identical to `dev/v311-heights`
on the synthetic harnesses.** K/C outputs are "v3.2". Commits: `4514c74`, review fixes `b1c7924` (see "Review fixes" at the end; the
sections above describe the branch after them).

## What

- **`us/modes.py` (new; no I/O at import, like settings.py).**
  - Schema and validator for `inputs.json`: `start_utc` (ISO UTC such as `2024-01-01T12:00:00Z`, trailing Z
    optional, no +hh:mm offsets; or epoch seconds), `tol_s` (>= 0), optional `alternatives`
    (`[{"offset_s", "why", "tol_s"?}]`), optional `region` (`[lat_min, lon_min, lat_max, lon_max]` or null, checked
    for order and range), optional `source` (text). Unknown keys are refused at the top level and inside an
    alternative. Booleans, NaN and inf are not numbers. `InputsError` names the key.
  - Mode selection, per start (the given one and each alternative, by its own tolerance): `tol <= 15` K (15
    inclusive), `15 < tol <= 3600` C, `> 3600` A. `plan()` groups the starts into at most one K run and one C run;
    a start that selects A is left to mode A, with a note. So `tau > 3600` gives A plus the alternatives that carry
    their own `tol_s <= 3600`, run as K or C by it. Mode A always runs and is not listed.
  - Alternative sets: `hour_set(dst, local_as_utc, pst)` (±1 h; +4..+7 h; +8 h), `stamp_minus_length(L)`, and
    `expand(*sets)`, the product without the given start and without repeats (e.g. {stamp, stamp − L} × hour set:
    13 alternatives). CLI: `python modes.py hours [--stamp-minus-length L] [--pst] [--no-dst] [--no-local]`.
  - Run tag `<mode>-<12 hex of HMAC-SHA-256 of the normalised inputs, keyed by a 128-bit salt in
    WALK_DATA/.kc_salt>` (`kc_salt`, made on first use, never committed); `work_dir()` =
    `WALK_DATA/us/<recording>/<tag>/[S<k>]`; `check_inputs_file()` stores the normalised inputs there and refuses
    a folder that holds other inputs.
  - Mode C helpers: `heard_in_windows` and `pair_window` (step 2: v3.1's single-clock formulas per window,
    OR'ed; a pair must fit one window with both planes, and the window is saved per pair), `day_check` (each
    window against the config's ADS-B day), `merged_clocks`/`scorer_clocks`/`window_spans` (step 4), `kc_verdict`,
    `window_of` (step 5), `describe` (holdout.json), and **`pr5c_hook`, the TODO(PLAN_v3.2 PR-5c) hook** (extra
    hold-outs with grouping and shared-shift null, heard test at finalists, per-finalist q, decoys, offset scan,
    region, K/C verdict alongside A). Today it prints one line and returns the finalists unchanged.
  - CLI `python modes.py plan INPUTS`: `RUN <mode> <tag> <n windows>` lines for run.sh; exit 2 on bad inputs.
- **`settings.py`:** `KC_VERSION = "v3.2"`, `K_MAX_TOL = 15.0`, `C_MAX_TOL = 3600.0` (re-exported by common).
- **`common.py`:** `WORK_A` (mode A's folder). With `INPUTS` set, `kc_run()` loads and validates the inputs and picks
  the run (`INPUTS_MODE=K|C` when both exist). It refuses a config that has a v3.1 `clock` (the two filters would
  stack) and stops in mode K (PR-5b). Otherwise it checks mode A's `VERSION` (v3.1.1), makes the tag folder with
  its own `VERSION` (v3.2), stores the inputs, and sets `RUN`, `WORK` (the tag folder) and `WINDOWS` (`((start,
  tol), ...)`). Without `INPUTS`: `RUN = None`, `WINDOWS = ()`, `WORK` as before. `Terrain`'s legacy local folder is
  `WORK_A/terrain`, the same folder in mode A.
- **Step 2:** `elif WINDOWS:` after each of v3.1's two `if CLOCK:` blocks (prefilter and pair test), plus a print.
  The config-clock code is untouched; it wins if both are set, and common refuses that combination anyway.
- **Step 4 (mode C only):** each spot is scored with its pair's window clock: `cfg["clock"] = (start, tau +
  CLOCK_SLACK)` in the coarse pass (`_coarse` takes `G["cfgs"][G["cwin"][i]]` when present), and
  `score_candidates(..., clock=...)` in the fine pass (`_fine_clock`, groups split per clock). The pair's clock is
  the window step 2 found both its planes fit (pairs.npz `win`; nearest start when several do). Windows that overlap are
  merged into one span, scored with the clock (centre, half-width + slack). In mode A `_coarse` passes the same cfg
  object and `_fine` is unchanged. `Pool(min(4, len(groups)))` equals `Pool(len(groups))` there (≤ 4 groups).
- **Step 5 (mode C only):** finalists must start within one window (`tol + CLOCK_SLACK`, v3.1's rule per window).
  Each records `clock_window` ("given" or "+3600 s (DST)"), which is the "states which alternative it used" of
  §1.3, also printed on each finalist line. holdout.json gains `"run"` (mode, v3.2, windows with `searched`; no hash),
  `"verdict_checked": false` and `"verdict_v311_rule"`. The hold-out set is v3.1.1's kept set and the verdict is
  v3.1.1's rule, but a "located..." is reported `unchecked (PR-5a: no decoys, offset scan or mode A comparison until
  PR-5c): v3.1.1's rule over the C finalists says located...` (§1.4). `pr5c_hook` marks the rest.
- **run.sh:** reads `INPUTS` into `KC` and `unset INPUTS INPUTS_MODE` before anything runs, so mode A never sees
  them. With `INPUTS` it runs `modes.py plan` first (bad inputs stop it before A, exit 2). Mode A then runs or is
  reused, followed by each planned run: K prints "not built yet (PR-5b), skipped"; C runs steps 2-4 (and the S<k>
  searches), then step 5, with `INPUTS`/`INPUTS_MODE` exported. Logs go to `$WALK_DATA/NAME.<tag>.<step>.log`,
  outputs to `$WALK_DATA/us/NAME/<tag>/`, and finished steps are skipped. The picker is never re-run (A's config is
  used). Reports stay mode A's; K/C reports come with PR-5c.
- **dev/golden.py:** a mode A record leaves out top-level `[KC]-<12 hex>/` folders, so a C run beside A changes no
  A hash (no such folder existed before). `record --name ... --mode TAG` records a K/C run.
- README: a "v3.2: what is known about the start" section. ruff.toml: `modes` joins the local-folder section.

## Why

PLAN_v3.2 §1: a given start removes the clock. Mode C (§1.3) is v3.1's pair search with the clock filter over the
union of the alternatives' windows, with the clock also passed to step 4. The design rules: mode A stays v3.1.1;
new code lives in new files and runs only with an inputs.json; inputs never go into config.json; outputs stay
apart. The C path reuses step 2's own clock formulas, afg's `score_point` clock (`cfg["clock"]`) and
`score_candidates(clock=)`, and step 5's existing rule. There is no new fit, resampler, terrain source or speed of
sound.

## Settings and their sources

| Setting | Value | Source |
|---|---|---|
| `K_MAX_TOL` | 15 s, inclusive | PLAN_v3.2 §1: 2 v τ < `QUIET_R` = 3000 m at v = 100 m/s (choice in the plan) → 15 s. A test ties it to `QUIET_R` |
| `C_MAX_TOL` | 3600 s, inclusive | PLAN_v3.2 §1 (choice): C keeps ~1/7 of the wrong pairs at 1 h |
| `KC_VERSION` | "v3.2" | label (task) |
| scorer clock | (start, τ + `CLOCK_SLACK`) | PLAN_v3.2 §1.3; `CLOCK_SLACK` = 4 s existing |
| step 2 / step 5 window tests | v3.1's formulas | existing (`t_tol`, `CLOCK_SLACK`, strip spread; tol + slack in step 5) |
| hour set | ±1 h, +4..+7 h, +8 h | PLAN_v3.2 §1 table and §4's wrong-time mechanisms (see judgement call 1) |
| `HASH_LEN` | 12 hex | choice (48 bits per folder name; a clash is also caught by the stored inputs) |

No number comes from a dev clip.

## Judgement calls (please confirm)

1. **Sign of the hour alternatives.** The plan's table lists "−4…−7 h" and "−8 h". The blind protocol (§4)
   defines the mistake as "local time entered as UTC, −k h", so given = true − k h, and the start that undoes it is
   given **+ k h**. That is also the physics: 11:00 EDT is 15:00 UTC. `hour_set()` returns offsets to add to the
   given start: +4..+7 h, +8 h, and ±1 h for DST. So the plan's numbers are the *error* (given − true), and
   `stamp_minus_length` (offset −L) follows the same convention. A test checks that the true start is among the
   alternatives for each §4 mechanism. If the plan meant the other direction, flip the sign in `hour_set`.
2. **"By their own tau".** The schema lists `{offset_s, why}`. To give alternatives their own tau (needed when τ >
   3600 s), an alternative may also carry an optional `tol_s`. It defaults to the given τ, so with τ > 3600 an
   alternative without one is left to A.
3. **K and C from one inputs file.** When the starts select both, `plan()` gives one K run and one C run; a step picks
   with `INPUTS_MODE`. How K uses its windows (plan §1.2 step 5: competitors to beat) is PR-5b's choice.
4. **Overlapping C windows** are merged into one scorer clock spanning their union (afg's scorer takes one clock per
   candidate). Step 5 still tests each window by its own tolerance, to say which one a finalist used.
5. **Folder hash salted (changed in review).** The tag is keyed by `WALK_DATA/.kc_salt`, so folder names, log names
   and run.sh's output do not reveal the start; the salt file must never be shared with a blind run's outputs.
6. **Synthetic times in committed tests and docs** use 2024-01-01T12:00 (as the README's v3.1 example already does),
   not the test suite's ADS-B day.

## How it was verified (no ADS-B data, no spectrograms here)

- **Mode A, hash-identical.** One worktree path, checked out first at `dev/v311-heights` (1118d23) and then at this
  branch (4514c74); every record made by the base's golden.py (`pr/dev_v32-a_same_path.sh`). `golden.py compare`
  reports "identical" (13 files + 2 diag sidecars equal) on:
  - the PR-4d synthetic steps 2 + 5 harness (`dev_v311-heights_run_steps.py`), variants `none`, `mixed` and
    `sparse_mid`;
  - the PR-2 e2e harness;
  - the picker on afg simulate seed 7, plain and with `--start-utc`: config, E/H files identical, pick.log
    identical.

  The step 5 logs are byte-identical. The step 2 logs differ only in the "wrote <path>" line and a terrain timing
  second. `run.sh` without INPUTS, with a stand-in interpreter: the call log and stdout (times stripped) are
  identical to the base's.
- **Mode C end to end** on the synthetic day (`pr/dev_v32-a_run_c.sh`): mode A first, then `INPUTS` with τ = 60 s
  plus +3600 s and −2400 s alternatives, in the same WALK_DATA.
  - Every mode A file is byte-identical after the C run (sha256 listing), and the A golden record is unchanged.
  - C's pairs are a subset of A's: 2 of 14, the true pair kept. All 12 A pairs whose implied start is outside every
    window (by > τ + t_tol + slack + 30 s) are dropped.
  - C's step 5 keeps 5 of the 6 stand-in finalists (the one 120 s off is dropped), each with `clock_window` "given".
    holdout.json has `run` (C, v3.2, 3 windows), the hook's line is in the log, and the C folder has VERSION v3.2.
- **Unit tests:** 401 pass at 4514c74 (324 before, 77 new); 417 after the review fixes. `ruff check .` is clean, and `py_compile` passes on every us/ file.
  - `test_modes.py`: the schema (valid forms, ISO = epoch, 18 refusals, unknown keys at both levels), mode
    boundaries (0, 3, 15 → K; 15.000001, 60, 3600 → C; 3600.000001 → A), runs by their own tolerance, τ > 3600
    (A plus alternatives), the hour set and §4's mechanisms, expand, the hash (order- and form-independent).
    - Window helpers: one window equals v3.1's prefilter mask bit for bit; the union is the OR; a pair must fit one
      window with both planes; merged clocks; `window_of` edges.
    - The K/C folder and `kc_run` refusals (K, unknown key, missing file, both modes, a v3.1 clock).
    - A fresh interpreter with INPUTS: WORK is `.../R/C-<hash>`, S2 goes under it, and VERSIONs are v3.2/v3.1.1.
      Without INPUTS: mode A's folder, no windows.
    - The CLI, modes.py doing no I/O at import, and golden leaving K/C folders out.
  - `test_step2_windows.py`: `step2_pairs.main()` on a synthetic day with the true pair and two copies at +2 h and
    −1.5 h. With no clock all three survive. The union keeps exactly the pairs whose clock a window holds, so the
    true pair is kept and pairs outside all windows are dropped; whole-hour-off windows keep nothing. Kept rows are
    identical to mode A's rows. One window gives output identical to v3.1's config clock, and the clock path
    ignores the windows.
  - `test_mode_c_steps.py`: step 4's coarse pass gets no clock in A (the same cfg object) and its window's clock
    in C; the fine pass passes `clock=`. Step 5 finalists: A takes none, C names each one's window, and one window
    equals v3.1's clock filter. The hook is a marked no-op.
  - `test_run_sh_modes.py`: with INPUTS, the plan runs first, then mode A with no INPUTS in its environment (even
    when `INPUTS_MODE=K` is exported), then C with `INPUTS` and `INPUTS_MODE=C`. There is no pick, S2 runs under
    the tag, K is skipped, the logs are named by tag, finished C steps are skipped, and bad inputs stop before A.

**Step 4's main()** is covered with afg's scorer, tracks, terrain and spectrogram stubbed (A and C), not end to end
on a spectrogram: no harness here has one.

## Must be checked on real data

1. **Hash gate:** `dev/regress.py` on this branch (mode A, and the τ3/15/60 config-clock modes, which use v3.1's
   path), then `golden.py compare` against the `dev/v311-heights` record: expect 0 differences.
2. **Mode C on a dev clip** with `INPUTS` (τ = 60 s, the true start floored to the minute, and a whole-hour set):
   - step 2's surviving pair count against mode A's and against v3.1's config clock at τ = 60 s, which must give
     identical `pairs.npz` with a single window;
   - step 4's `rejected_clock` counts in afg's log;
   - step 5's finalists and `clock_window`.
   - Runtime: step 4 with several clocks splits its fine pass into more, smaller groups.
3. **Step 4 in mode A** (the one step no harness covers): `ranked.json` and `coarse.npz` hash-identical per clip.
4. **Folder layout:** the K/C tag folders appear only under `WALK_DATA/us/NAME/`; trace_report/slides still read
   mode A's.
5. Confirm judgement call 1 (the sign of the hour set) before PR-6 builds the wrong-time conditions on it.

## Review fixes (`b1c7924`)

Two reviews (statistics/correctness, and plan completeness). Every finding was fixed; none rejected.

1. **C could print a confident "located" without §1.4's checks** (both reviews). `modes.kc_verdict`: in K/C a
   v3.1.1 "located..." (including "located (audio only)") becomes `unchecked (PR-5a: no decoys, offset scan or mode A
   comparison until PR-5c): v3.1.1's rule over the C finalists says located...`; "not located"/"ambiguous" are kept.
   holdout.json: `"verdict_checked": false`, `"verdict_v311_rule"`. run.sh prefixes the C lines with
   `[mode C, unchecked until PR-5c]`. Test: kc_verdict over every verdict literal step 5 can write, and the mapping
   sits before the VERDICT print and the holdout.json write.
2. **Step 4 took the clock from plane A alone** (both). Step 2 now saves per pair the window both planes fit
   (`modes.pair_window`, pairs.npz `win`, mode C only; step 3 carries it); step 4 maps it to its merged span
   (`modes.window_spans`) and refuses a C pairs file without it. `nearest_clock` is gone. Tests: the reviewer's case
   (τ 600 s, windows 1220 s apart, plane A at −605 s, B at −1300 s) in `pair_window` and through step 4's `main()`.
3. **Windows off the ADS-B day were searched silently** (both). `common.kc_run` runs `modes.day_check` with the
   config's date and rec_len: a given start whose window misses the UTC day (another date, epoch ms) is refused; an
   alternative off it is not searched (left out of WINDOWS and window_of, a note in every step's log,
   `"searched": false` in holdout.json); a window crossing midnight is noted; a run with no window on the day is
   refused (it would otherwise run with no clock filter). `modes.py plan --date DATE` (run.sh passes it) refuses a
   start more than a day off before mode A runs.
4. **Relative INPUTS resolved against us/** — now resolved before the `cd`; test with a relative path.
5. **Unsalted hash** (both) — HMAC with the WALK_DATA salt; `inputs_hash` dropped from holdout.json. Tests: not the
   plain SHA-256, salt-dependent, no salt refused, salt file made once with mode 600.
6. **Invalid ISO date gave a traceback** (both) — `InputsError` ("not a valid date"); `kc_run` and `modes.py plan`
   (exit 2, no traceback) tested with month 13, 30 February, hour 25.
7. **The alternative used was not in the log** (both) — each K/C finalist line ends `; window <label>`; A unchanged.
8. **Untested paths** — step 4 main() in A and C (stubs), overlapping pads, the day check.
9. **regress.py STRIP_ENV** now strips `INPUTS`, `INPUTS_MODE`.
10. **expand() lost a reason on a collision** — both kept, joined by " or ".
11. **A test used the suite's ADS-B day** — the mode tests use 2024-01-01 (`write_recording(date=)`; the shared
    fixture's default is unchanged, as other test files use it).

Verified after the fixes: pytest 417 passed, `ruff check .` clean, `py_compile` and `bash -n run.sh` pass.
Mode A, with the base's golden.py at one worktree path (`pr/dev_v32-a_same_path.sh`, base 1118d23 vs b1c7924):
identical on the heights harness (none, mixed, sparse_mid), the PR-2 e2e harness and the picker on afg simulate
seed 7 (plain and clock); step 5 logs byte-identical; run.sh without INPUTS: calls and stdout identical. Mode C on
the synthetic day (`pr/dev_v32-a_run_c.sh`): A files byte-identical after C, A golden record unchanged, C pairs 2 of
14 with the true pair, `win` = [0, 0] (A's pairs.npz has no `win`), 5 finalists each "window given",
`verdict_checked` false, no hash in holdout.json, all three windows searched. (Its verdict is "ambiguous", so the
unchecked mapping is covered by the unit tests, not this run.)
