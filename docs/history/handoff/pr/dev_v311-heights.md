# v3.1.1 PR-4d: one height rule for the track builder (`dev/v311-heights`, on `dev/v311-hagl`)

PLAN_v3.2 PR-4, fix **4d**, approved on 2026-11-29 (§5). **This PR changes results.** `PIPELINE_VERSION` stays
`"v3.1.1"`, because 4a-4d together make v3.1.1. Commits: `9601b57`, review fixes `1118d23`.

## What

All in `walkthrough/oyster_bay/us/common.py`. afg is not edited.

- `heights(p, ref=None, msl=False)`. The rule itself is unchanged:
  - geometric (GNSS, ellipsoidal) height where a sample has one;
  - otherwise baro + the median geom − baro offset, when the piece has at least 3 samples with both;
  - with fewer than 3, NaN (the sample is dropped) if the piece has any geometric height at all;
  - baro + `GEOID_N` if it has none.

  Two keyword arguments are new:
  - `ref` is the piece that the offset and the branch are taken from. Its default is `p`, so the call in
    `resample()` (steps 2 and 3, and step 5's pass 1) computes the same floats as before, op for op.
  - `msl=True` returns the same heights above sea level (HAE − `GEOID_N`), which is afg's datum. A row with no
    geometric height comes out as plain `baro * FT`, with no `+ GEOID_N − GEOID_N` round trip, so it is the same
    float afg's `finalize` gave.
- `row_points(z, row)` returns a cache row sorted by time, without repeats closer than 0.05 s. This is the piece
  `resample()` took its heights over; `resample()` now calls it, with the same operations as before, and an empty
  row returns empty instead of raising.
- `afg_tracks` computes each window's heights with `heights(p, ref=row_points(z, row), msl=True)`. A window of a
  row therefore gets the whole row's offset, as in steps 2 and 3. It fills `cols["h"]` itself and keeps the only
  other thing `finalize` did: it drops samples with no height or no position.
  - (review fix) The baro-only samples `heights()` drops (NaN height, finite baro) leave **before** afg's
    `_segments` split, as `resample()` drops before it splits, so a gap > 45 s they leave splits the flight. Dropped
    after the split, afg's `Resampled` bridged the hole with PCHIP (positions steps 2 and 3 never had), and a piece
    of nothing but such samples kept an `owner` entry with no samples, which step 4's ±5 s fid lookup could pick.
    A dropped sample's break flag passes to the next kept sample. Samples with no height at all (v3.1 dropped
    them too) and no position are still dropped after the split, as in v3.1.
  - The npz layout and `meta` are unchanged.
  - `alt_baro`/`alt_geom` are still the raw columns.
- README, "What v3.1.1 changes": a 4d bullet.
- Tests: `tests/test_afg_heights.py`, 12 tests (9, plus 3 from the review). They keep v3.1's `afg_tracks` body (with afg's `finalize`) as a
  reference.

## Why

Steps 2, 3 and 5's timing test give a sample that has only a barometric altitude its aircraft's median
geom − baro offset. Step 4's tracks and step 5's curve check took the same sample at standard pressure
(`finalize(acc, "auto", 1013.25, GEOID_N)`), with no offset. So one plane had two heights in one run, and the
afg one was wrong by the day's pressure error. The plan found this by reading the code ("Seen in: none"). No clip
outcome was used.

**Datum check.**
- afg's `finalize` defines `h` as MSL (`alt_geom − geoid_n`). `Resampled` feeds `fl.h` straight into
  `geodetic_to_ecef`.
- Step 4 (`step4_score.py:62`) and step 5's curve check (`step5_holdout.py:291`) put the microphone at
  `elev + 2.0` through the same function. So afg's world is MSL on both sides, and `msl=True` matches it.
- Steps 2, 3 and 5's pass 1 stay in ellipsoidal heights, with the microphone at `elev + GEOID_N + 2`.

## Numbers and their sources

| Number | Value | Source |
|---|---|---|
| pressure error | about 110 m on a 1000 hPa day | the plan: 13 hPa × 8.3 m/hPa. 8.3 is afg's `HPA_TO_M` (`afg/common.py`) |
| `GEOID_N` | −30 m | existing (`settings.py`) |
| ≥ 3 samples with both | 3 | existing (`common.heights`, v3.1) |
| 0.05 s repeat cut, 45 s gap | — | existing (`resample`, `afg_tracks`) |
| test and harness values (100 ft and −459 ft offsets, 1000 hPa, sites, speeds, seeds) | — | choice. −459 ft = −(13.25 × 8.3 + 30) m, the plan's day |

No new constant.

## Which outputs change (and which must not)

| Output | Changes? | Why |
|---|---|---|
| `tracks_pairs.npz`, `tracks_holdout.npz`: `h` | yes, on baro-only samples of rows that have ≥ 3 samples with both | the shift is `off·FT − GEOID_N` (about −110 m on a 1000 hPa day; it has the sign of the pressure error) |
| the same files: every array | yes, for rows that have geometric heights but < 3 samples with both | their baro-only samples are now dropped, and a gap > 45 s they leave splits the flight (more pieces, other fids). Steps 2 and 3 already drop and split there; v3.1 kept them at standard pressure |
| `ranked.json` and the other step 4 scores | yes, when a scored plane has such samples | afg's model slant distance moves by up to the height shift |
| `holdout.json`, `holdout_diag.json` | yes, likewise | curve rms, pitch step, confirmations, verdicts, and through the null trials the luck rates and evidence; and everything that reads step 4/5 output (the ranking, located or not) |
| figures from `slides.py`/`trace_report.py` | yes | they read the tracks files (not hashed) |
| every `h` of a sample that has a geometric height | **must not change** | the same float as `finalize` (`geom·FT − GEOID_N`) |
| every `h` of a row with no geometric height | **must not change** | plain `baro·FT`, the same float |
| steps 1-3 (`pairs*.npz`, `quiet*`), step 5's pass 1 (its timing tuples), the picker, afg | **must not change** | `heights()` without `ref`/`msl` runs the same ops; `row_points` is `resample`'s own prep |

The plan's wording "model slant distances change by up to about 100 m on baro-only tracks" means the baro-only
**samples of planes that also send geometric heights**. A plane that sends no geometric height at all gets the
same heights as before.

**Judgement call (please confirm).** For a row that has geometric heights but fewer than 3 samples with both,
`common.heights` gives the baro-only samples NaN. I kept that literal rule ("one rule"), so those samples are now
dropped from the afg tracks too. The alternative is to keep v3.1's standard-pressure fallback for that rare
case. That would be a third rule, so I did not choose it. It can matter: in the synthetic `sparse` case below, it
changed one luck rate.

## How it was verified (no ADS-B data and no spectrograms here)

- **Base:** a detached worktree of `dev/v311-hagl` (`a62e2f0`), and for the review fix also one of `9601b57`
  (both removed afterwards). All hashing used `dev/golden.py record --name
  synth`, then `compare`.
- **Harness:** `pr/dev_v311-heights_run_steps.py`. It is PR-4c's synthetic steps 2 and 5 (29 planes), plus two
  knobs:
  - `HEIGHTS_BARO`: `none`, `all`, `mixed`, `sparse` or `sparse_mid`;
  - `HEIGHTS_OFF_FT`: geom − baro, 100 or −459 ft.

  Step 4 needs a spectrogram, so it is in no harness. Its only change is the shared `afg_tracks`, which the unit
  tests cover directly.

Results:

1. **No baro-only samples (`none`), or all samples baro-only (`all`), at both offsets: identical.** Every output
   hashed the same.
2. **`mixed`.** The four fly-over planes lose their geometric height from 60 s before their closest approach,
   and the traffic loses it on a random half of its samples.
   - Only `tracks_holdout.npz` (array `h` only) and `holdout.json` differ. `pairs.npz` and the step 2 log are
     identical.
   - Of 4,101 samples, 2,142 move. All of them are baro-only, and each moves by exactly `off·FT + 30`: +60.48 m at
     100 ft, and −109.90 m at −459 ft (the plan's 110 m).
   - The true finalist's curve rms falls: 0.160 → 0.157 Hz and 0.166 → 0.151 Hz at 100 ft, and 0.166 → 0.157 Hz
     and 0.163 → 0.151 Hz at −459 ft.
   - At 100 ft, H1's luck rate goes 0.113 → 0.104, and the evidence goes 5.26 → 5.34.
   - The verdict lines' confirmations are unchanged (2/2 for the true finalist).
   - **Key check:** the new `mixed` run's `holdout.json` is hash-identical to the new `none` run, where every
     sample has a geometric height. Its tracks' `h` is also identical (only `alt_geom` differs). It is also
     identical at both offsets. The heights no longer depend on the day's pressure.
3. **`sparse`.** The fly-over planes have geometric heights first and baro after, with both on only 2 samples.
   - Only `tracks_holdout.npz` and `holdout.json` differ. Samples go from 3,983 to 3,388, which are the dropped
     baro-only samples.
   - H2's luck rate goes 0.0275 → 0.0367 through one null trial.
   - The verdicts are unchanged.
   - The review fix changes nothing here (hash-identical to `9601b57`): the dropped samples are the end of each
     track, so no gap is left inside one.
4. **`sparse_mid`** (added for the review fix): the fly-over planes are baro-only within 60 s of their closest
   approach (a 120 s stretch) and geometric elsewhere, with both on 2 samples only.
   - Against `9601b57`: `tracks_holdout.npz` keeps the same 3,992 samples but splits into 13 flights instead of 10
     (`fid` and the `f_*` arrays), and in `holdout.json` H1's luck rate goes 0.104 → 0.113 and H2's 0.0275 →
     0.0367 (the bridged gap had given a null trial a curve). The verdict lines are unchanged.
   - `pairs.npz` and the step 2 log are identical.
5. **Review fix against `9601b57` on every other variant** (`none`, `all`, `mixed`, `sparse`, each at 100 and
   −459 ft) and on the PR-2 e2e harness: hash-identical, `*_diag.json` included. Fuzz (300 iterations × 5 random
   rows, float32 and float64, gaps, break flags, NaN baro/geom): every iteration with no sample to drop gives the
   same owner map and bit-identical npz as `9601b57`; in every iteration, each owner entry has samples.
6. **Unit tests:** 324 passed (312 before, plus 12 new); 8 of the first 9 fail on the base `common.py`, and the 3
   review tests and the updated < 3 pairs test fail on `9601b57`.
   `ruff check walkthrough/oyster_bay/us` is clean, and `py_compile` passes. The new tests cover:
   - `heights()` by default is v3.1's body, bit for bit, on 50 random mixed pieces;
   - `msl=True` baro-only is plain baro;
   - `ref` sets the offset and the branch;
   - `row_points` (repeats and an empty row);
   - geometric, baro-only and gappy rows are bit-identical to v3.1's builder in every array, and the owner map is
     the same;
   - a mixed row's baro samples get the true height, where v3.1 had them 110 m high;
   - the tracks' `h + GEOID_N` equals steps 2 and 3's `heights()` at every sample;
   - the < 3 pairs case drops exactly what `resample` drops (a row left with < 3 samples forms no flight);
   - a dropped stretch > 45 s splits the track, and afg's `Resampled` has no sample inside it;
   - a piece of only dropped samples gets no owner entry; a dropped sample's break flag splits at the next sample;
   - end to end through `Resampled` with the microphone at elev + 2 m, the slant distance is the true one, where
     v3.1's was off by the 110 m vertical.

## What must be checked on real data (`dev/regress.py` + `dev/golden.py`)

Run the dev matrix on `dev/v311-hagl` and on this branch with the same `DEV_CACHE`, then `golden.py compare`.

- **Only these may differ:** `tracks_pairs.npz`, `tracks_holdout.npz`, `ranked.json` (and the step 4 scores),
  `holdout.json` and their diag sidecars.
  - `pairs*.npz`, `quiet*`, step 1 and the picker's files must be hash-identical.
  - Within the tracks files, `fid`, `t`, `lat` and `lon` must be identical unless the < 3 pairs drop happened.
    Count how often it did, and how often it split a track.
- **How common it is:** for each clip, count the tracks' baro-only samples whose row has geometric heights, and
  the shift (median and range of `off·FT − GEOID_N`).
- **The plan's check: changes limited to step 4 and 5 scores.** Report the redacted per-clip changes: step 4's
  ranked order and top scores, step 5's curve rms, confirmations, luck rates, verdicts and finalists, and the
  distance from the answer.

**Golden hashes, in one line:** the synthetic harness as shipped is hash-identical to `dev/v311-hagl` (every
sample carries both heights); expected to change on real data: `tracks_pairs.npz`, `tracks_holdout.npz`, step 4
scores, step 5 curve-check rms, confirmations and luck rates (and the ranking from them), only where a row mixes
geometric and baro-only samples. Per-clip changes cannot be measured here (no ADS-B data).

## Review fixes (`1118d23`)

- **Fixed:** dropped baro-only samples now leave before the split (above); the README's 4d bullet says tracks can
  lose samples or split and that every output downstream of the tracks files can change; the commit lists the
  golden-hash results; the test docstring gives the real offset (about −459 ft, implied by the 1000 hPa day and
  `GEOID_N`), not 100 ft; `heights()`' docstring says the offset is taken over `ref` (the whole cache row from
  `row_points`), not a "piece".
- **Noted, no code change:** the plan's Effect line says "baro-only tracks"; what changes is the baro-only samples
  of planes that also send geometric heights (as said above). `row_points` returns an empty row as empty, where
  `resample()` raised an IndexError; no real output reaches that case.

## Known limitations

- The offset is one median over the whole cache row (as in steps 2 and 3). A long flight through changing
  pressure gets one offset; that is unchanged from steps 2 and 3, and not refined here.
- `walkthrough/oyster_bay/truth_check.py` (outside `us/`) still calls afg's `finalize` directly. It is not part of
  the pipeline, and I left it alone.
