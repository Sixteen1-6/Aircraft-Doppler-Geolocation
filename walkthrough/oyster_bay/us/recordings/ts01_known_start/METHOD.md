# TS01 with a known start time: the method, fixed before any flight data is opened

Written and committed before the flight archive for the day is downloaded, extracted or read, and before any
candidate location exists. Nothing below is changed after candidate locations are seen.

## What is given

- The audio (40 min, 16 kHz mono), decoded with its metadata stripped.
- The UTC time of its first sample: `2024-04-06T15:42:48.375Z`, good to about 1 s.
  As Unix seconds: **T0 = 1712418168.375**.
- Recorded outdoors by a fixed recorder somewhere in the continental US.

## What the pipeline does today, and where its clock is free

The pipeline (`pick_events.py`, then steps 1 to 5) is given only the date. The recording start is an unknown
that it solves for:

| Step | How the clock is used today |
|---|---|
| 2 pairs | Only the time *between* fly-overs 1 and 2 is used (within 12 s). The pair may be anywhere in the 24 h day. |
| 3 quiet check | Each pair sets its own clock: its first plane is heard closest at fly-over 1's time. |
| 4 audio score | Each spot sets its own clock from its first plane, then shifts it by a few seconds to fit the audio. |
| 5 hold-out | Each candidate is checked on the clock step 4 found for it. |

## How the start time is used

### Recording time to UTC, and sound travel time

- A moment `t` seconds into the recording is UTC **T0 + t**. No drift correction (a recorder clock drifts well
  under 1 s in 40 min).
- Sound heard at the microphone left the aircraft earlier by `range / 343 m/s`. So an aircraft that is at closest
  approach at UTC `t_c`, at slant distance `d`, is heard closest at `t_c + d / 343`.
- A fly-over that the picker measures as heard closest at recording time `t_k` therefore needs a real aircraft
  with `t_c + d / 343 = T0 + t_k`, within the tolerance below.
- Step 2 uses the slant distance at its own crossing point for `d`. Steps 4 and 5 use `afg`'s model, which adds
  `range / 343` to every point of the aircraft's real path.

### Tolerances (fixed numbers)

| Part | Size | Why |
|---|---|---|
| Given start time | 1.0 s | stated accuracy |
| ADS-B time stamps and position delay | 1.0 s | positions are stamped on reception |
| Sound travel time | 1.0 s | speed of sound fixed at 343 m/s (real value and wind differ by a few %), ground height |
| **Scoring tolerance (steps 4 and 5)** | **3.0 s** | sum of the three above |
| Step 2's own timing error | 12.0 s | the pipeline's existing allowance for step 2 (`GAP_TOL`: fit error and 4 s sampling) |
| **Step 2 tolerance, each fly-over** | **15.0 s** | 3.0 + 12.0 |

Step 2 is rough on purpose: it reads flights every 4 s, takes the fly-over time from a straight-line fit and
treats the ground as sea level, which moves its crossing point (and so the sample times) at a site above sea
level. Its existing 12 s allowance covers that for the time between two fly-overs; here the same 12 s is given
to each fly-over's time on the known clock. Step 4 then works on the real paths and the real ground, with 3.0 s.

Why a wider step 2 costs little: 15 s out of a day still removes about 2,900 of every 2,901 pairs that only fit
by time of day, and every pair that passes must still meet the 3.0 s tolerance in step 4.

The start time is not used to pick the fly-overs from the audio.

### Step 2 (pair search): hard constraint, the earliest point where flights are read

For fly-over k (k = 1, 2) with fitted time `t_k`, tolerance `tol = 15.0` s and distance window up to
`d_max_k`:

1. **Sample filter.** Only flight samples with time in
   `[T0 + t_k - tol - (d_max_k + 9500) / 343,  T0 + t_k + tol]` are considered for fly-over k.
   This is wider than the exact test in 2, so it removes nothing that test would keep.
2. **Exact test.** A sample pair with its crossing point is kept only if, for both fly-overs,
   `| t_sample + d / 343 - (T0 + t_k) | <= tol`, with `d` the slant distance from the crossing point to that
   aircraft. For a near-parallel pair (a strip) the strip's half-length / 343 is added, as the existing
   gap test already does.
3. **Which crossing point is kept per flight pair.** The one with the smallest `r_1^2 + r_2^2`, where `r_k`
   is the difference in the exact test. (Without a start time it is the one with the smallest gap error, as
   before.) This centres step 4's grid on the spot that fits the known clock.

Every existing test in step 2 still applies unchanged: aircraft classes, speed windows, steepness windows,
distance windows, reach, crossing angle, strip rule and the 12 s gap test.

### Step 3 (quiet check)

The clock is T0 for every pair, instead of each pair's own clock. The quiet stretches, the distances, the
classes counted and the guard times are unchanged.

### Step 4 (audio score)

`afg`'s scorer already has a known-clock option. It is switched on with `clock = (T0, 3.0 s)` in both passes
(the coarse pass on every spot and the fine pass with its hill-climb). A spot's time shift is allowed only if
the recording start it implies is within 3.0 s of T0; a spot with no allowed shift gets no score. The shift
range, pitch sweep, grid, number of pairs refined and the trace check are unchanged.

### Step 5 (hold-out check)

The hold-out rule is unchanged. It runs on each candidate's own clock, which step 4 has already held within
3.0 s of T0. Step 5 also drops any hypothesis whose clock is more than 3.0 s from T0 before it takes the top
15 (this can only happen if step 4's output comes from a run without the start time), and prints each
candidate's clock minus T0.

## What stays exactly as it is

- Every existing setting in `common.py`: `PAIR_CLASSES`, `GAP_TOL` 12 s, `R_MAX` 9500 m, `MIN_CROSS_DEG` 15,
  `ALIGN_TOL` 400 m, `QUIET_R`, `GUARD` 25 s, `NODE_STEP` 400 m, `NODE_HALF` 4, `F_REL` 0.08, `TOP_PAIRS` 40,
  `HOLD_TOL` 15 s, `HOLD_R` 10 km, `HOLD_V`, `N_CHECK` 15, `HOLD_HALF` 100 s, `DET_PAD` 30 s, speed of sound 343 m/s,
  the US box and the geoid height.
- The picker's fixed rule (`pick_events.py`): detection, tracing, fitting, which fly-overs are kept, which two
  are searched and which are hold-outs.
- The hold-out rule and step 5's verdict rule: the timing and distance limits, the curve check, the luck
  check at 20 wrong times, the evidence weights.
- The trace check and the ranking in step 4.

With no start time in the recording's config, every step runs exactly as before.

## How the start time reaches the run

`pick_events.py` gets a new optional argument `--start-utc`. It writes `"start_utc"` into
`recordings/ts01_known_start/config.json`. `common.py` reads it; every step takes it from there. Nothing is
edited by hand.

```bash
cd walkthrough/oyster_bay/us
export WALK_DATA=/home/user/flyover-walk
python pick_events.py /home/user/Aircraft-Doppler-Geolocation/work/ts01.wav --name ts01_known_start \
    --date 2024-04-06 --start-utc 2024-04-06T15:42:48.375Z
export RECORDING=$PWD/recordings/ts01_known_start
python step1_extract.py && python step2_pairs.py && python step3_quiet.py && python step4_score.py && python step5_holdout.py
```

The slide deck and the trace report are not built (they draw maps of the answer).

## Awkward cases, decided now

| Case | What happens |
|---|---|
| The picker keeps fewer than two usable fly-overs | It stops with its own message. No search is run and no one-fly-over search is added. Verdict: not located. |
| The flight archive cannot be downloaded | Stop and report the blocked host. No other source is tried. |
| Step 2 leaves no flight pair | Not located. The tolerances are not widened and no other fly-overs are tried. |
| Step 3 leaves no pair | Not located. Step 4 writes an empty ranking and step 5 prints the verdict. |
| Step 4 leaves no hypothesis, or none that reproduces the traced curves | Not located (step 5's existing message). |
| Several finalists | Step 5's rule decides: equal hold-out evidence gives "ambiguous". All are reported in chat. |
| One candidate and no hold-out fly-overs | Step 5's existing rule applies as written: with no hold-outs the leader is "located (audio only)" if it leads the next pair by 10 % or more; a single candidate counts as leading. |
| A candidate confirms no hold-out although hold-outs exist | Step 5's existing rule applies as written: not located. The clock match is not counted as a hold-out. Candidates that passed steps 2 to 4 on the given clock are listed in chat as "not confirmed", outside the answer; `results.json` stays `null`. |
| A finalist whose fitted clock disagrees with the given start | Cannot differ by more than 3.0 s (step 4 forbids it, step 5 drops it). Inside 3.0 s the difference is reported and changes nothing. |

## Verdict and results.json

The verdict is step 5's, unchanged, reduced to three words:

| Step 5 prints | Verdict | lat, lon in results.json |
|---|---|---|
| `located` or `located (audio only)` | `located` | the one finalist |
| `ambiguous: ...` | `ambiguous` | the finalist with the best audio score (the first in step 5's list) |
| `not located: ...`, or the run stopped earlier as in the table above | `not located` | `null`, `null` |

`results.json` is written outside the repository:

```json
[{"clip": "TS01", "lat": ..., "lon": ..., "start_utc": "2024-04-06T15:42:48.375Z", "verdict": "..."}]
```

Coordinates are step 5's values rounded to 5 decimal places. The number of finalists is the length of step 5's
finalist list (0 when not located).

## Revisions before any flight data

- First version: step 2 tolerance `t_tol_k` + 5.0 s (at least 9.0 s). Changed to a flat 15.0 s, for the reason
  given under "Tolerances", and the "not confirmed" chat listing added. Both changes were made before the
  flight archive was downloaded and before any code that reads flight data was run.

## No tuning

- No setting, tolerance or rule is changed after any candidate location has been seen.
- A code fix needed only to get past a crash is allowed. Each one is listed in `FROZEN.md` with what crashed and
  what was changed.
- No coordinates, maps or reports are committed.
