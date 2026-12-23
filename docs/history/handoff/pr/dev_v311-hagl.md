# v3.1.1 PR-4c: step 2's height bound uses height above ground (`dev/v311-hagl`, on `dev/v311-holdv`)

PLAN_v3.2 PR-4, fix **4c**, approved on 2026-11-29 (§5). **This PR changes results.** `PIPELINE_VERSION` stays
`"v3.1.1"`, because 4a-4d together make v3.1.1. Commits: `8b8e903`, then the review fixes `a62e2f0` (no result
changes; see "Review fixes").

## What

- `step2_pairs.py`:
  - v3.1 set `hagl = S["h"] + 30.0`, which is the height above sea level. It is replaced by the height above the
    ground under each plane:
    `hagl = h - (elevation + GEOID_N)`, so `h + 30 - elevation`.
  - The elevation is `common.Terrain`'s ground height above sea level. It is the same tiles and the same datum as
    step 3, which places the ground at ellipsoidal height `elevation - 30` and its microphone 2 m above that. The
    comment in `heights_above_ground` derives the sign and the datum.
  - The new height feeds every place v3.1's did:
    - `pick()`: the samples kept are > 30 m and < `d_max` above the ground;
    - `abeam_spots`'s strip bounds (`r_range`);
    - the slant distances `dA` and `dB`, and through them k, d, the gap and the clock checks.
  - `pick()` is split into `prefilter(S, e)` and `pick(S, e, hagl, pre)`:
    - `prefilter` holds the tests that need no height: speed window, nominal slant `gs²/k_mid`, and the clock window
      when a clock is given;
    - `pick` holds the two height tests.

    Together they make the same tests as v3.1's closure, in another order (boolean AND), and both are now
    module-level so they can be tested.
  - `heights_above_ground(S, need)` samples the terrain only for the samples that pass either fly-over's
    `prefilter`. Every other sample is NaN, and no test reads those. It prints one new log line:
    `terrain under N samples (T tiles, s)`.
- `common.Terrain`:
  - `sample` is vectorised. It groups the points by tile (`lexsort`), then does one fancy-index per tile. The pixel
    formula is unchanged, so the height is the same float as v3.1's per-point loop. A test checks the two are equal
    with `array_equal`.
  - `keep=False` reads a tile, uses it and drops it. `prefetch(keep=False)` only downloads into the shared
    `DATA/terrain` cache (PR-3) and decodes nothing. Step 2 uses both, so its memory never holds the country's
    tiles: roughly 260 kB per decoded tile, times thousands of tiles.
  - The defaults (`keep=True`) keep v3.1's behaviour for steps 3, 4 and `quiet_audit`.
  - `prefetch` returns the tile count. Download is split out as `_fetch`; the write-then-rename to the `.part` file
    is unchanged.
- README, "What v3.1.1 changes": a 4c bullet.
- Tests: `tests/test_step2_hagl.py`, 13 tests.

### Review fixes (`a62e2f0`, no result changes)

- `step2_pairs.needs_terrain(S, *pres)`: the terrain is looked up only for prefiltered samples that can clear
  `pick()`'s 30 m floor. Terrain is never below 0 m, so `hagl = h - (elev + GEOID_N) <= h - GEOID_N`, also in
  floating point (both operations are monotone). A sample with `h - GEOID_N <= 30`, which is v3.1's own `hagl > 30`
  test, therefore fails the floor over any ground. The picks are the same. Only the count in the log line falls.
- `common.Terrain._fetch` tries a failed download up to `TRIES = 3` times in all, 1 s then 2 s apart (choice). Step 2
  now fetches thousands of tiles where v3.1 fetched tens, so one dropped connection or S3 error no longer stops
  step 2. A tile that still fails raises as before. No `.part` file is left behind.
- Steps 3 and 5 and `quiet_audit` now write the microphone datum as `elev + GEOID_N + 2.0`, not the literal
  `elev - 30.0 + 2.0`. It is the same float (IEEE `x - 30.0 == x + -30.0`; also checked on 10 M values). Steps 2,
  3 and 5 can no longer drift apart if `GEOID_N` changes. A test checks that the three sources use it.
- README: the tile numbers now give their sources (estimate: the CONUS box holds 4,080 zoom-9 tiles; 68 kB is
  measured on 63 tiles). The disk note in "Run it" counts up to about 280 MB of tiles.

## Why

Step 2 used the height above sea level as the height above the microphone. Over high ground that puts every plane
too high by the terrain elevation:
- a low pass is rejected by `hagl < d_max`;
- or it is kept with slant distances that are too long, so its k, gap and spot are wrong.

The plan found this by reading the code ("Seen in: none"). No clip outcome was used.

## Numbers and their sources

| Number | Value | Source |
|---|---|---|
| `GEOID_N` | −30 m | existing (`settings.py`, CONUS −8..−50). It is the same −30 that step 3 writes as `elev - 30.0` |
| height floor | 30 m | existing v1-v3.1 number (choice). In v3.1 it meant 30 m above sea level (`h + 30 > 30`). It now means 30 m above the ground under the plane, which excludes planes on the ground or taxiing |
| `d_max` bound | the fly-over's `d_max` | existing |
| `Terrain.TRIES` | 3 downloads per tile, 1 s then 2 s apart | choice. It changes no height, only whether a flaky download stops the step |
| tile count / size in the README | about 4,000 / 68 kB / up to about 280 MB | estimate: the CONUS box holds 4,080 zoom-9 tiles, and a day's traffic touches fewer. 68 kB is measured on 63 downloaded tiles |
| microphone +2 m | not applied | the task says "ground under a plane: elevation − 30". v3.1's `h + 30` had no +2 either, so sea level stays bit-identical |

No new constant in the results; `TRIES` is a choice and changes no result. The test fixtures (sites, elevations, speeds, seeds, synthetic tiles) are arbitrary and labelled
"choice".

## Which outputs change (and which must not)

- **Over sea-level ground** (elevation 0; `Terrain` also returns 0 over water) nothing changes:
  `h - (0.0 + -30.0)` is the same float as `h + 30.0` (IEEE: `a - (-b) == a + b`).
- **Elsewhere, the change reaches far beyond the site itself.** Step 2 searches the whole country, so a pair of
  planes over high ground anywhere in CONUS changes, even for a sea-level recording. The plan's "Effect: none at
  low sites" holds for the answer pair near a low site, not for the whole `pairs.npz`.

| Output | Changes? | Why |
|---|---|---|
| `pairs.npz`: `d_a`, `d_b`, `dgap`, `cost`, `lat`, `lon`, `strip*`, `t_a`, `t_b` | yes, wherever the ground under a sample is above sea level | the slant distances now use the height above ground, so spots move and the best crossing of a pair can be a different sample |
| `pairs.npz`: the set of pairs (`row_a`, `row_b`) | yes, at high ground | planes v3.1 placed too high come within reach, and planes less than 30 m above the ground (taxiing at high fields) drop out |
| `pairs_diag.json` (sidecar) | yes | it follows the pairs |
| step 3 (`quiet*`), step 4 (`ranked.json`, scores), step 5 (`holdout.json` and the others) | yes, downstream of `pairs.npz` | they rank and test the pairs step 2 gives |
| step 2's log | one new line (terrain count and time) | logs are not hashed |
| step 1, the picker's files, afg | **must not change** | untouched. `pick_events.py` and `dev/sim_e2e.py` import neither `common` nor `Terrain` |
| steps 3 and 4's terrain heights (`elev`) | **must not change** | same pixel, same float; the vectorised `sample` is `array_equal` to v3.1's loop |

### Golden hashes that change

- **Synthetic (all that can be run here):** only `work/pairs.npz` changes, plus `pairs_diag.json` when diag is
  on, and only when the ground under a sample is above sea level. On flat 0 m ground every output is
  hash-identical to the base. In this harness step 5 reads a stand-in `ranked.json`, so a change in `pairs.npz`
  cannot reach `holdout.json` there.
- **Per dev clip: not known yet.** The per-clip list needs a `dev/regress.py` + `golden.py compare` run on real
  data before approval (checklist below).
- **Expected on real data, and why it is not "none at low sites":**
  - `pairs.npz` will change on every dev clip, low ones included. The search is national: pairs over the Rockies
    get in, and planes taxiing at high fields drop out.
  - Near the site, `d_a`/`d_b` shift by the local elevation (tens of metres at Oyster Bay).
  - Step 3 takes `rec0 = t_a + d_a / C`, so a near-site pair's `rec0` moves by about elevation / C (about 0.1 s at
    30 m). `quiet*` can then change slightly on a low clip too.
  - `ranked.json` changes on a low clip only if a pair that moved, or a high-ground pair that entered or left,
    reaches the scored top N, or if a near-site score moves with its `rec0`.
  - The plan's check judges what matters: the verdict, the finalists and the distance from the answer.
- **The plan's wording.** PLAN_v3.2 §PR-4 4c says "Effect: none at low sites". That holds for the answer pair's
  verdict at a low site, not for `pairs.npz` as a whole. The line should be corrected on `dev/v3.2-plan`, or the
  user told before merge. This PR does not edit that branch.
- **Golden "environment differs" is expected.** Step 2 now fills the shared terrain cache with thousands of tiles.
  `golden.py`'s `environment()` hashes every tile in that cache, so two records made against the same `DEV_CACHE`
  will show "environment differs", depending on which ran first. That is the input record only; outputs are
  compared as before. To avoid it, run the new branch once to fill the cache, then record both base and new.

## How it was verified (no ADS-B data and no spectrograms here)

- **Base:** a detached worktree of `dev/v311-holdv` (293fe71). All hashing used the base's `dev/golden.py`
  (`record --name synth`, then `compare`).
- **Harness:** `pr/dev_v311-hagl_run_steps.py`. It is PR-2's synthetic steps 2 and 5 (29 planes), with two knobs:
  - `HAGL_ALT` lifts the whole synthetic world (planes and microphone);
  - `HAGL_GROUND` gives step 2 a flat terrain of that elevation, or `real` for the real tiles.

  The harness's ground is at ellipsoidal ALT + 10 m, which is ALT + 40 m above sea level.

Results:

1. **Sea-level terrain (ground 0, ALT 0): identical.**
   - `golden compare`: every output hashed the same;
   - the diag hashes are equal;
   - the verdict lines are equal;
   - the step 5 log is byte-identical;
   - the step 2 log differs only by the new terrain line.
2. **High world over sea-level terrain (ALT 1500, ground 0): identical.** At zero elevation the formula is v3.1's
   whatever the planes' heights.
3. **The harness's own ground (ALT 0, ground 40 m):**
   - only `pairs.npz` differs, plus `pairs_diag.json` under diag;
   - the same 14 pairs;
   - `d_a` and `d_b` shift by up to 35 m (the 40 m height correction);
   - `dgap` shifts by ≤ 0.09 s;
   - spots move by at most 39 m (median 0 m);
   - `holdout.json` and the verdict are identical, because the harness's step 4 stand-in fixes `ranked.json`.
4. **The fix at work (ALT 1500, ground 1540, which is the same world on a 1.5 km plateau):**
   - Base: E1's picks fall from 8,429 to 4,114 samples, because planes count as 1.5 km too high. It keeps 5 pairs
     instead of 14, and the true pair's best spot is 3.4 km away from where the sea-level world puts it
     (d_a 2149 / d_b 2165 m against 2251 / 2562 m).
   - New: equal to case 3 (the same pairs, spots and times; distances agree to 2e-13 m).
5. **Unit tests:** 312 passed after the review fixes (299 before, plus 13 new). Before them, 310 passed. `ruff check walkthrough/oyster_bay/us` is clean. The
   changed files pass `py_compile`. The new tests cover:
   - sea level gives `h + 30` bit for bit;
   - the elevation is subtracted;
   - step 3's datum (a plane H above step 3's microphone is H + 2 above the ground, at 0-3000 m);
   - the terrain is sampled only for prefiltered samples, including through `main()`;
   - `prefilter` + `pick` equal v3.1's inline pick at sea level, with and without a clock;
   - a high-site pass is kept and a taxiing plane is dropped, where v3.1 did the opposite;
   - `abeam_spots`' slants over a 1.6 km site;
   - the vectorised `sample` is `array_equal` to v3.1's loop on synthetic Terrarium tiles (4 tiles, 2,000 points,
     water clipped), for keep True and False, a scalar and empty input;
   - `keep=False` downloads into the shared folder once and caches nothing in memory.
6. **Review fixes against `8b8e903`** (the same harness, `golden.py compare`): identical in all four cases above
   (ground 0; ground 40 m; ALT 1500 over ground 0; ALT 1500 over ground 1540). New tests:
   - over flat 0, 0.4 and 900 m ground, and over a mix of zeros and up to 2 km, the floor skip gives the same picks
     and heard times as looking up every prefiltered sample, with 50 samples placed around the bound itself;
   - two dropped downloads are retried (waits 1 s, 2 s), and `TRIES` failures raise and leave no `.part`;
   - steps 3 and 5 and `quiet_audit` use `GEOID_N + 2.0` and no literal `- 30.0 + 2.0`.

   Step 3 is in neither synthetic harness. Its only edit is the datum literal, shown above to be the same float.
7. **Cost:**
   - **Harness, real tiles** (`HAGL_GROUND=real`): 11,448 samples on 10 tiles. That took 1.0 s with downloads and
     under 0.5 s cached, against about 1.0 s for the whole harness run before.
   - **Bench, sampling** (real cached tiles): 1 M points take 0.24 s cold (keep=False) where v3.1's loop takes 0.37 s;
     5 M points take 0.87 s where the loop takes 2.08 s. Both give equal values.
   - **Bench, decoding:** 1.4 ms per tile.
   - **Bench, downloading:** 63 tiles took 1.0 s (15 ms per tile with 16 threads), at about 68 kB per tile.
   - **CONUS estimate:** the bounding box holds 4,080 zoom-9 tiles, and a day's traffic touches fewer (estimate).
     So a first run downloads about 1 min and about 200-280 MB into `DATA/terrain`, once for all recordings. Later
     runs take about 5-10 s (decoding plus sampling). This agrees with the plan's "about 1-2 min".

## What must be checked on real data (`dev/regress.py` + `dev/golden.py`)

Run the dev matrix on `dev/v311-holdv` and on this branch with the same `DEV_CACHE`, then `golden.py compare`. The
terrain tiles will be the same files.

- **Expect differences in** `pairs.npz` (and its diag) on every clip, then possibly in quiet, ranked and holdout
  downstream. The search is national, so pairs over the Rockies and other high ground change even for a sea-level
  site. Nothing upstream of step 2 may differ: step 1 and the picker's files.
- **The plan's check: low-elevation dev clips change little or nothing**, where it counts:
  - the answer pair's spot, `d_a`/`d_b` (expect shifts of the order of the local terrain, tens of metres);
  - the verdict, the finalists and the distance from the answer.

  Report the redacted per-clip changes.
- The step 2 log's new `terrain under N samples (T tiles, s)` line gives the real cost. Record the first run, which
  downloads, and a cached re-run. Watch peak memory: it should not grow by the tile count.
- Steps 3 and 4's `elev` columns, and step 5's site heights, must be unchanged for the same spots. The vectorised
  `sample` gives the same floats.
- Record the pair count (`pairs.npz` rows) and the run times of steps 3 and 4, before and
  after. Mountain-west traffic that now enters could grow `pairs.npz`, and the plan's cost line covers only tile
  sampling.
- Expect golden's "environment differs" for the terrain cache (see above). Outputs are compared regardless.
- The first run needs network for the tiles: up to about 4,000 (estimate), about 280 MB, in `WALK_DATA/terrain`.
  Failed downloads are retried twice.

## Known limitation (as the plan specifies)

`abeam_spots` measures each slant distance against the ground under each plane, not the ground at the microphone
spot. On sloping ground, with A and B over different ground about 1.5 km away, the two slants assume slightly
different microphone heights. Step 3 samples the terrain at the spot. The docstring says so. A spot-terrain
refinement is a candidate for a later fix (4e); it is not in this PR.
