# v3.2 PR-3: refactor, no result changes (`dev/refactor`, stacked on `dev/diagnostics`)

## What

Plan §PR-3, nothing else. **No output that a result is made of changes** (pairs\*.npz, coarse.npz, ranked.json,
holdout.json, the picker's config/E/H/S files, the VERDICT and finalist lines). The one printed difference is
below, under "V_MAX".

- **`settings.py` (new, no I/O).** Every frozen setting in one module: the picker's (`MAX_TRY`, `PARTNER_GAP`,
  `MERGE_GAP`, `SAME_DT/DV`, `MAX_SEARCHES`, `MIN_FLY_MULTI`, and the keep rule's numbers, now named
  `KEEP_REL_RMS`, `V_MIN`, `D_MIN`, `MIN_POINTS`) and everything common.py held (`CONUS`, `C`, `GEOID_N`, step 2-5
  settings, `QUIET_R`, `GUARD`, `HOLD_*`, `DET_PAD`, `UNKNOWN_JET_GS`, ...). The heard check's experiment settings
  keep being read from the environment by `common._env` (a test monkeypatches `common.ENV_ERRORS`, so `_env` stays
  in common); their defaults are `settings.QUIET_DEFAULTS`. Each value and comment moved unchanged.
  - Imported by `pick_events.py`, `common.py`, `quiet_heard.py` (its own `C = 343.0`), `dev/golden.py` (`CONUS`)
    and `dev/regress.py` (`CONUS`, `HOLD_TOL`). That ends the copies: the picker's `D_MAX = 10000` (now
    `D_MAX = HOLD_R`), and golden/regress's "= common.CONUS (common is not imported: it reads a config at import)".
  - `common.py` re-exports every name, so every `from common import X` works as before.
  - `PIPELINE_VERSION = "v3.1"`. A PR that changes a result bumps it (v3.1.1 for the PR-4 fixes).
  - `ruff.toml`: `settings` joins `diagnostics` in `known-local-folder` (it needs no setup), so imports sort with it.
- **V_MAX = 150.0 m/s.** Source: afg `physics.plausibility(fit, v_max=150.0, ...)`, the default that `afg fit`
  applies to every fit (afg_cli.py:194). The picker's speed cut `30 <= v <= 160` becomes `V_MIN <= v <= V_MAX`.
  `UNKNOWN_JET_GS` is now written `V_MAX * 1.24` (the same float as `150.0 * 1.24`).
- **Picker functions** (`pick_events.py`): `measure(b, pk)`, `drop_reasons(e, n)` (pure), `same_pass(f, others)`
  (pure), `show`, `keep_fits(falling, pk)` (the keep loop), `rel`, `merge_touching(falling, kept, pk)` (the
  touching-box merge), and PR-2's `candidate`/`describe`/`write_candidates`, all at module level. `Pick` holds what
  the closures shared (work folder, name, spectrogram, PR-2's `tried` and `replaced_by`). `main()` calls them in the
  same order. `keep_fits` and `merge_touching` take `measure=` so tests can stand in for afg.
- **Step 2:** the crossing and strip geometry moved verbatim into `abeam_spots(S, X, hagl, a, b, e1, e2, gap)`,
  which `main()` calls per chunk (a pure move: `continue` became `return None`).
- **Step 5:** pass 1 is `pass1(hyps, fly, oks, S, X, tree)` (verbatim; it still sets `holdout_chance_each` and
  returns `(timing, null, minima)`). `p_luck(js, e_min, q, w)` and `p_reach(js, p_star, q, w)` are module level, with
  q and w passed in instead of read from main's scope. `curve_check` already returned `(rms, step, gated)`: the plan's
  "curve_check returns its rms" is met by that existing tuple, **unchanged in signature**; only its docstring now says
  rms is first (inf when no piece is near). 4a should call it as it is.
- **Shared terrain cache:** `common.Terrain` downloads missing tiles into `DATA/terrain` (v3.1: each
  `WORK/terrain`, so every recording and search had its own copies). A tile already in `WORK/terrain` is read from
  there first, so an old run reads the same files. Downloads go to a `.part` file and are renamed, since runs
  now share the folder. `dev/regress.py` links its `DEV_CACHE/terrain` to `walk/terrain` as well as to each
  `WORK/terrain`. `golden.py record --name` hashes the tiles a run reads, in `Terrain.path`'s order: `WORK/terrain`
  first, then `walk/terrain` for tiles not in it (one folder alone hashes exactly as before).
- **WALK_DATA** falls back to `$FLYOVER_DATA` (the project's data folder outside the repo, which
  `scripts/fetch_data.py` fills, with the same `adsb/` layout), then to `us/data` as before (`common.data_dir()`; an
  empty value counts as unset). `run.sh` does the same before its "set WALK_DATA" check, and `dev/regress.py` takes
  FLYLOC_DATA, then WALK_DATA, then FLYOVER_DATA. fetch_data.py's own default (`~/flyover-data` when FLYOVER_DATA is
  unset) is not followed, on purpose: with nothing set, a run writes where v3.1 wrote.
- **`WORK/VERSION`:** written on first use, as `v3.1 <git short hash>` (`v3.1` alone without git). A step stops
  (SystemExit, naming both versions) on a WORK whose VERSION names another version. The same version at another
  commit may reuse it. A WORK that already has outputs but no VERSION predates the check, so v3.1 (or earlier) made
  it: its VERSION is written as `settings.LEGACY_VERSION` = `v3.1 (folder made before VERSION existed)` and then
  checked like any other. v3.1 reuses it as before; v3.1.1 refuses it (it is not stamped with the current version,
  which would let run.sh skip every step whose output exists). Outputs are files other than VERSION outside
  `terrain/` folders, in WORK or its `S<k>/` subfolders, so regress's fresh `S<k>/terrain` links do not count. The
  check runs when common.py is imported, so every step and both reports refuse a mismatched folder. golden hashes
  only npz/json, so VERSION is never hashed. **Not covered:** the picker's `recordings/NAME/` files carry no VERSION
  and run.sh reuses them whenever config.json exists; harmless while no PR-4x changes the picker (the README says
  to delete them after one that does).
- **Reports:** the code anchors moved with the code:
  - picker: `^def measure\(` to `^def candidate\(` (120 lines). v3.1's anchor was capped at 90 lines and cut the
    merge loop off midway; the new block shows measure through merge_touching in full;
  - step 2: `# (1) tracks that cross` to `^    return a, b, na_`;
  - step 5's luck block ended at `# v3: finalists of different`, which matches no line in the file, so it always
    ran to the 40-line cap. It now ends at `# finalists of different searches`, and `func_src(p_luck)` is added.
  - The keep rule's text reads 30–150 m/s instead of 30–160.
- README: one paragraph on the FLYOVER_DATA fallback, the terrain folder, VERSION and settings.py.

## V_MAX: why the kept set cannot change, and the one printed difference

A fit is kept only when its drop list is empty. afg flags any fit with `v > 150` (or a non-finite v) as implausible,
and "implausible" alone drops it. So in v3.1 a kept fit already had `30 <= v <= 150`, and the 160 cut never decided
anything. With V_MAX the condition is `30 <= v <= 150` and not implausible: the same set. **The one visible change:**
a fit at 150 < v <= 160 m/s was already dropped as `drop (implausible)`, and now also lists `speed N m/s`, both in
its `cN box` line and in `candidates.json`'s drop list. Its status and every other line stay the same.
trace_report's verdict parse (`-> (.*)$`, then `startswith("KEEP")`) and the slides' regex read only the box
times, numbers and KEEP, so they are unaffected.

## Numbers and their sources

- V_MAX = 150 m/s: afg `physics.plausibility`'s `v_max` default (a test asserts that they are equal).
- No other new number. `KEEP_REL_RMS = 0.01`, `V_MIN = 30`, `D_MIN = 150`, `MIN_POINTS = 25` are the picker's
  inline numbers, now given names. The 1 % rule cites doppler-locate; the other three have no recorded source and
  are labelled "choice, as in v1-v3.1". `D_MAX = HOLD_R = 10000 m`, as the v3 docstring says.
- `PIPELINE_VERSION = "v3.1"` and `LEGACY_VERSION = "v3.1"`: labels.
- `_git_short`'s `timeout=10` s: choice (git answers in well under a second; a hung git must not stop a step).

## Which outputs change

- None of the hashed outputs.
- New, unhashed: `WORK/VERSION`, and the shared terrain folder `$WALK_DATA/terrain/`. New tiles go there instead
  of `WORK/terrain/`; the tile files and heights are the same.
- The picker's stdout (pick.log) and `candidates.json`: the speed note above, on implausible fits at 150-160 m/s
  only. Neither is hashed and nothing parses drop reasons, but a before/after **pick.log diff for PR-4 will show
  it** on any recording with such a fit; it is not a result change.
- Reports: the code snippets and the 30–150 text.

## Review fixes (second commit)

- VERSION: unversioned folders with outputs are labelled v3.1 and checked, so a later version refuses them; fresh
  `S<k>/terrain`-only folders no longer count as old outputs. Tests: v3.1.1 refuses a legacy folder (also with
  outputs only in `S2/`); a fresh folder with `S<k>/terrain` symlinks and an `S<k>/VERSION` is written plainly.
- golden: the terrain record is the union of the WORK and shared folders, the WORK copy first (test added).
- regress.py: the FLYOVER_DATA fallback. Wording: FLYOVER_DATA is "the project's data folder, outside the repo".
- pick_events docstring: "the same printed lines, except that a fit at 150-160 m/s, already dropped as implausible,
  also lists its speed".
- Rechecked after the fixes, base (fb5341b) against this branch from one worktree path: synthetic steps 2 and 5,
  `golden.py compare` (the base's golden): identical (files, verdict, diag); step 5 log identical, step 2 log only
  its "wrote <out-dir>" line. Picker via `dev/sim_e2e.py`, seeds 7 and 3: config.json, E/H csv+json and sim_e2e stdout
  identical; pick.log only its "wrote" path; afg's gzip traces differ only in gzip mtime (contents equal).
  pytest 263 passed; ruff and py_compile clean.

## How it was verified (no ADS-B, no spectrograms, no network here)

All base-vs-branch runs used one worktree path, checked out first at the base (`dev/diagnostics`, fb5341b) and
then at this branch, so even the absolute spectrogram path in afg's trace CSV header matches. One copy of
golden.py (the base's) did all the hashing.

1. **Steps 2 and 5, synthetic day** (the PR-2 harness `dev_diagnostics_e2e_run_steps.py`: a 29-plane fake ADS-B
   day, a fake recording traced from the true planes' Doppler, 6 stand-in finalists; it runs `step2_pairs.main()`
   and `step5_holdout.main()`). `golden.py compare`: **0 differences**. This covers pairs.npz, holdout.json,
   tracks_holdout.npz, the verdict lines and the recording files, with the diag files under "diag". The step 2 and
   step 5 logs are identical. (In an earlier run from two different paths, the logs differed only in the "wrote
   <path>" lines.)
2. **Picker on `afg simulate` recordings** (seeds 7, 11 and 3, each with and without `--start-utc`): `golden.py
   compare`: **0 differences** in config, E/H json and csv. Stdout and candidates.json are identical too.
   (afg's scenario has 2 passes per recording, so the merge loop is barely used there; hence item 3.)
3. **Picker main() on synthetic fits, at scale** (`fake_pick.py`). afg is stood in for by a seeded scenario: 5-15
   passes, each heard as one box, as harmonics, or cut into 2-3 touching boxes; junk boxes; failed traces; fits
   from 10 to 200 m/s, including 150-160. Each fit's `implausible` list comes from afg's real `plausibility`.
   The runs: 60 seeds, plus 15 with a clock. They have many merges, both kept and refused, same-pass drops,
   up to 6 searches, and "needs two" stops. Every recording file (config, E/H/S) is byte-identical. stdout and
   candidates.json are identical except 75 drop lines that gained ", speed N m/s", each an implausible fit at
   150-160 m/s.
4. **Unit tests** (100 new; the suite is 263 passed): `test_pick_refactor.py`, `test_step2_geometry.py`,
   `test_step5_luck.py`, `test_settings.py`, and `test_regress.py` updated for the shared terrain link.
   - `test_pick_refactor.py`: v3.1's keep rule, same_pass, keep loop and merge loop, copied verbatim as the
     reference, run on 40 seeded scenarios. It checks: the same fits kept, in the same order; the same boxes
     measured; the same keep/drop decision for each; the same parts replaced by the same merged boxes; stdout
     equal to v3.1's code with 160→150; and that v3.1's printed lines differ from that only on implausible fits.
     Also: 5,000 random fits through `drop_reasons` against v3.1's rule; the V_MAX edges (150, 150.01, 160, 160.01,
     nan, inf); V_MAX equal to afg's default; same_pass on 2,000 cases; `measure()` with afg stood in (the exact afg
     arguments, PR-2's tried list, the failed-trace line).
   - `test_step2_geometry.py`: a crossing pair recovers the microphone (1500 m east of A) and both slant ranges.
     Each window (k, d, gap, reach) rejects it. Near-parallel tracks give the two strips that the closed-form
     windows predict (centre and half-length within 1 m). Beyond ALIGN_TOL: no strip. MIN_CROSS_DEG separates the
     two cases. No overlap returns None. 36 pairs at once equal one pair at a time.
   - `test_step5_luck.py`: `p_luck` equals `scipy.stats.binom.sf(k-1, n, q)` for equal hold-outs (n up to 10). So
     does `p_reach` at p* = P(X >= k). Both equal brute-force enumeration over 40 random unequal sets. `pass1` on a
     synthetic day: the closest sample is timed, a too-fast piece is skipped, a luck-shifted piece goes to null,
     n_hour and holdout_chance_each are right, an out-of-reach spot gives nothing. And `curve_check`'s rms comes
     first.
   - `test_settings.py`: every name re-exported by common is the same object. The quiet defaults are the ones
     common uses. The picker and the heard check share the values. Every value equals v3.1's. golden and regress
     read the same CONUS and HOLD_TOL. Importing settings opens no file other than its source (audit hook) and
     contains no import or call (AST). Also tested: `data_dir`'s fallback order, run.sh's fallback, VERSION
     (written, reused, refused both ways, unnamed, the legacy label, without git), terrain (the shared folder,
     the WORK tile first, a download into the shared folder, the defaults) and regress's link.
5. `ruff check .` is clean; py_compile passes on every us/ file; the report anchors resolve.

## Must be checked on real data (`dev/regress.py` + `dev/golden.py`)

1. **The hash gate on every dev clip:** `dev/regress.py` on this branch, then `golden.py compare` against the PR-1
   v3.1 record. Expect 0 differences. Run it in a fresh `DEV_OUT`: an old run folder has no VERSION, is reused as
   before, and gets labelled. If a recording ever had a fit at 150-160 m/s, its `pick.log` shows the extra speed
   note; golden does not hash it.
2. **Terrain:** with `DEV_CACHE` shared, the record's `terrain_cache` should list the same tiles as before. A plain
   `run.sh` run on an old `WALK_DATA` reads the old `WORK/terrain` tiles and downloads only the missing ones, into
   `$WALK_DATA/terrain`.
3. **Reports:** build the trace report and the slides for one clip and look at the "Find the fly-overs" code
   block (it now shows measure through merge_touching), step 2's block and step 5's luck block.
4. **VERSION:** a re-run in an existing `WALK_DATA` passes (same version). After the PR that bumps
   `PIPELINE_VERSION` (PR-4a), the same folder must be refused.
