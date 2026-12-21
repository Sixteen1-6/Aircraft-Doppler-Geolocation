# v3.2 PR-1b: the heard quiet check, opt-in, with its five fixes (`dev/quiet-heard` → `dev/harness`)

## What

1. **Merge of `dev/quiet-check-heard-aircraft`** (merge commit `5f6d510`, `--no-ff`, so the other author's commit
   `3fdeb3a` keeps its authorship). It adds `QUIET_MODE=heard` to step 3, plus `quiet_heard.py`, `quiet_audit.py`,
   its tests and `QUIET.md`. Two conflicts, both resolved by keeping both sides:
   - `step3_quiet.py`'s docstring: PR-1's output paths plus the branch's two-mode text;
   - `README.md`: PR-1's harness section plus the branch's heard-mode section.
2. **Test isolation** (`ee28c0b`). `test_quiet_heard.py` set `RECORDING`/`WALK_DATA` itself after PR-1's conftest
   had already set them, so one test failed in the full suite. It now uses the conftest, which also clears
   `FROZEN` and every `QUIET_*`/`HEARD_*`/`EVENT_EXEMPT_S` override.
3. **The five changes PLAN_v3.2.md lists under PR-1b** (`d232583`). All of them are heard mode only.
   1. **The test tone is drawn into the map.**
      - `block_with_tone()` draws the tone into a copy of the on-time block. Each cell along the nominal curve,
        and its slack rows, takes the louder of the tone (8 dB above the whitened floor) and what it already
        holds, since a narrow tone fills one bin of a row's band.
      - Those columns go back through `build_map`'s own units (`_units`: row median and sigma, the column's floor,
        the cap).
      - `_scores()` then runs the full search on that block (every pitch, spot, slip, half and harmonic) against
        the same null. `_scores()` is the old statistic loop, moved out of `heard_test` unchanged.
      - The null blocks are at least 1.5 blocks away, so they cannot see the tone. A test checks this against a
        whole map rebuilt with the tone.
      - The old `inject()` is gone. It added power on top of the band maximum and summed one row with no search.
   2. **Overrides.**
      - `common.frozen_overrides()` names every `QUIET_*`/`HEARD_*`/`EVENT_EXEMPT_S` variable that is set,
        misspelt ones included.
      - Step 3 prints them, but only when some are set, so a default log is unchanged.
      - Heard mode writes them into `pairs_checked.npz` and `pairs_quiet.npz` as a per-pair `quiet_overrides`
        text.
      - With `FROZEN=1`, `run.sh` refuses to start (exit 2), and so does step 3 run on its own. `run.sh` uses
        `compgen -e` with the same pattern, and a test checks that the two lists match.
      - `dev/regress.py` now also strips `EVENT_EXEMPT_S` from dev runs.
   3. **`quiet_audit.py --suite-clip`** reads the clip's site and start from `DEV_TRUTH` (or `--truth`), through
      `dev/regress.py:load_truth`. That applies PR-1's custody rule: refused inside the repo, refused with a clip
      outside the dev set. Only TS01-TS06 are allowed; every other id is refused. The ground height comes from
      the terrain tiles. It no longer reads the full answer key or `~/.cache/flyover-test-suite/sites.json`.
   4. **Every pass.**
      - `passes()` returns every counting range minimum. It uses the same find_peaks minima code as before;
        `closest_pass()` is now its first element.
      - `check_spot()` searches every stretch of every piece (`Tracks.runs`, which replaces `segment`, so passes
        on the far side of a data hole count too).
      - Each airframe's passes are tested closest first, until one is unheard.
      - Airframe verdict: unheard if any pass is, else heard if any is, else masked, else skipped. It still
        counts once, so `QUIET_MIN_UNHEARD` counts airframes.
      - A pass at a track end is still skipped, but it no longer hides the airframe's other passes.
      - New outputs: an `n_passes` field, a "(k passes)" note in `quiet_detail`, and one audit row per extra
        pass.
   5. **Speed guard.** Heard mode leaves out "unknown" aircraft whose median ground speed over the day is above
      `UNKNOWN_JET_GS = 150 × 1.24 = 186 m/s`. 150 m/s is afg's plausibility `v_max` and 1.24 is afg's
      search-window floor (plan 4b). The v2 rule inside heard mode (`QUIET_KEEP_V2`) still counts them, so heard
      mode is still never weaker than v2.
4. **QUIET.md** describes each change and says that all of its measurements predate the changes. README has a
   short note.

## Why

PLAN_v3.2.md: the heard check lands opt-in after PR-1. It has to get these fixes before it is used in K/C
(PR-5). Mode A keeps `QUIET_MODE=v2`.

## How it was verified (no ADS-B, spectrograms or network on this machine)

- **v2 is unchanged.**
  - By reading: `main_v2` + `v2_violations` match the old `main` line by line. The only change is that
    `print` became `say=print`. `quiet_intervals`'s v2 branch only moved its masks into `v2_masks()`, in the same
    order.
  - By running: `v2_same.py` (in this folder) runs `dev/harness`'s old `step3_quiet.main` and the new
    `main_v2` on the same synthetic flight cache (60 aircraft) and 400 pairs.
  - Result: `pairs_checked.npz` and `pairs_quiet.npz` are identical in every array (name, dtype, shape, bytes),
    and the logs match apart from the timing figures. 360 of the 400 pairs are rejected, so the rule is
    exercised.
  - Not done: the hash-gated proof on the dev clips (`dev/golden.py`) needs the real data. See below.
- **Tests:** 125 passed, 14 of them new (`tests/test_quiet_heard_fixes.py`). Each module also passes on its own,
  and they pass with `QUIET_MODE`/`HEARD_*` set in the caller's environment. Run with
  `python -m pytest walkthrough/oyster_bay/us/tests`.
  - a drawn tone is found and a too-flat one is not;
  - the tone block matches a map rebuilt with the tone, and the null blocks are unchanged;
  - the tone's level matters;
  - a circling aircraft heard on lap 1 and missed on lap 2 comes out unheard (closest-pass-only said heard);
  - a closest pass at a track end no longer hides the next pass;
  - passes on both sides of a data hole are found;
  - two silent passes count as one airframe;
  - the speed guard;
  - `frozen_overrides`, step 3's log and refusal, and `run.sh`'s refusal under `FROZEN=1`;
  - the audit's custody rule.
- `ruff check .` is clean, everything `py_compile`s, and `bash -n run.sh` passes.
- **Heard-mode smoke run** (`heard_smoke.py`): `main_heard` end to end on synthetic flights and a synthetic
  spectrogram with 2 workers. It writes every field, and one fast "unknown" is left out.
- **Tone check** (`exp_tone.py`), on synthetic white noise. The drawn tone's z is close to that of the same
  8 dB tone drawn into W with the map rebuilt (60-200 Hz: within a few z). It is lower at 300 Hz, which is the
  safe side.

## What must still be checked on real data

1. **Hash gate.** Run `dev/golden.py` on Oyster Bay (hand and auto) and TS01-TS06 in mode A (and the τ modes),
   `dev/harness` against `dev/quiet-heard`. No output may change. Expected: none, because the v2 code path is
   the same.
2. **The test-tone fix, with the review's method.** Draw real 8 dB tones into the *spectrogram* (not the map)
   along the curves of aircraft step 3 now calls "unheard", and check that most are found. The fix draws at
   map level, so this is the one claim the synthetic tests cannot settle. Synthetic white noise has no clutter,
   so its z values (about 30-70) say nothing about a real clip.
3. **Every number in QUIET.md again:**
   - the audit at both true sites (nothing inside the radius may be "unheard");
   - step 3 in heard mode on Oyster Bay and TS01;
   - the 125 shifted-spot cases.
   The fixes move verdicts both ways: (1) and (5) loosen, (4) tightens. So check that Oyster Bay's and TS01's
   true pairs still pass.
4. **Every pass:** how often a second pass is what rejects a pair, and its runtime (the plan budgets about 0.5
   core-s per aircraft).
5. **The speed guard:** how many "unknown" aircraft it removes on a real day. Also check that `adsb.classify`
   labels untyped aircraft exactly `"unknown"`, which the code assumes.

## Notes and choices made where the plan is silent

- **The tone model.** Each cell takes the louder of the tone and its old value, rather than adding the powers.
  The tone is drawn in the used frames only, over its row ±1 slack row, and only where `tone_survives`. The
  first build's `inject()` power-added onto the band's loudest noise bin; I judged that to be the
  over-generous part.
- **"Same minima code".** I read this as "the same minima finder for every pass" (`passes`' find_peaks on the
  densified track). It is not afg's `cpa_events`, which 4a will use in step 5. Unifying the two is left for
  PR-3/PR-4.
- **Circuits.** An aircraft flying circuits that never leave 8 km of the spot is always "masked", because of
  `self_r`. "Every pass" helps for aircraft that leave and come back (QUIET.md, "Known limits").
- **Pre-existing content.** QUIET.md (from the merged branch) names Oyster Bay aircraft, including one ICAO
  address. That comes from the public Oyster Bay answer and is unchanged here. Nothing new names an aircraft,
  a site or a test-clip time.
- **Override scope.** `QUIET_MODE=heard` is itself an override, so a `FROZEN=1` run cannot use heard mode
  through the environment. That matches the plan: blind mode A is v2, and PR-5 will turn heard on in code.

Not pushed; no PR opened.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
