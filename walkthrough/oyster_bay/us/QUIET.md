# The quiet check (step 3)

Step 3 throws out a candidate spot when an aircraft that should have been heard there was not heard.
It has two modes. `QUIET_MODE=v2` is the default and the frozen baseline. `QUIET_MODE=heard` is new.
This page says what both assume, what was measured, what the new mode does, and how to run and check it.

**Status: experimental.** Nothing changes unless `QUIET_MODE=heard` is set. The new mode has been run on two
development recordings only. It removes many more wrong pairs on Oyster Bay. On a busy 40-minute test clip it
adds little, because most aircraft there cannot be judged. Read "Results" and "Known limits" before using it.

Details of the test clip (which aircraft, when, how far) are left out of this page on purpose: together with
the public flight archive they would give away where a volunteer's recorder stood.

## What the quiet check assumes

1. A propeller aircraft that passes close enough makes a tone the recording shows.
2. "Close enough" is a fixed slant range: 3,000 m for propeller and unknown aircraft, 2,500 m for
   helicopters (`QUIET_R`). Jets are left out: they make no propeller tone.
3. The aircraft is in the ADS-B archive. An aircraft with no ADS-B can never reject a spot.
4. We know when the recording was quiet.

Point 4 is where v2 is weak. v2 calls a moment quiet when the detector drew no box there. A plane
that was heard but got no box is then a false silence, and it rejects the true spot. That happened
in blind test 1. v2's cure was to trust only the time between the two search fly-overs, minus every
box and hold-out. On an automatic run that leaves seconds: 38.6 s of a 2,400 s clip on TS01.

Point 2 is an assumption in both modes. Nobody has measured a distance inside which an aircraft
must be heard (see the next section). The new mode does not change the radius. It changes point 4.

## What the research measured about pick-up distance

Two outdoor recordings with known answers were studied: Oyster Bay (a security camera, 60 min) and
a test-suite clip that has already been graded (TS01: an AudioMoth, 40 min). Every aircraft pass near the true
site was tested for its tone.
"Heard" means a test that knows the aircraft's exact Doppler curve at the true site found its tone.
The detector that works without that knowledge reaches less far.

| Class | Heard at closest approach | Tone followed out to | Closest NOT heard |
|---|---|---|---|
| Single turboprop (PC-12, C208) | 6.1 km and 8.4 km (2 aircraft, Oyster Bay) | 10.5-11.4 km inbound | none seen |
| Twin turboprop (King Air 350, 2 aircraft) | 3.65 km; 7.3 km (less sure) | 5.4 km in, 4.5 km out | none seen |
| Piston twin (2 aircraft) | 8.2 km (Oyster Bay); about 2.5 km (test clip) | about 5-6 km | none seen |
| Piston single (5 aircraft, all on the test clip) | 3 of 3 inside 2 km; one more near 6 km | 1-2 km receding or at low power; 2.5-4 km at cruise; 7.5-11 km for the loudest | about 5.5 km (two aircraft, one of them throttled back) |
| Helicopter (one R44) | 4.1 km, inbound only (less sure) | about 5.8 km inbound | 14.9 km (on the ground) |
| Unknown type | 0 of 3 (9.4-14 km; two were probably jets) | | 9.4 km |
| Jet | no tone in 40-400 Hz for 17 of 18 inside 5 km | | 0.9 km |

The honest limits:

- **No class has a measured "must be heard" distance.** All 4 pistons inside 2.4 km were heard, and
  nothing flew between 2.4 and 5.4 km. Four of four only shows the miss rate is below about 53 %
  (95 % confidence).
- Distance is not the main factor. Aircraft of one class differed by 20 dB or more on one recorder.
  That is a factor of about 7 in range.
- Approaching aircraft were louder than receding ones: one King Air by 14 dB.
- A power change moves the tone. One piston single dropped its pitch by about a fifth at its closest approach.
- Both recorders were outdoors on a calm afternoon. A phone, a window or wind will hear less far.
- In every case where a wide quiet window rejected a true site, the rejecting aircraft was audible.
  It was simply not recognised as heard. That is the gap the new mode is aimed at. It closes it only in
  part: see "Known limits".

## What the new mode does

`QUIET_MODE=heard` asks each nearby aircraft: "is your own tone in the recording?"

1. **Quiet time is the whole recording** minus the two search fly-overs' spans (their traced
   half-span plus 25 s on both sides). Boxes and hold-outs are not masked any more.
2. **Candidates.** Every non-jet airframe below 7 km that comes inside its class radius, with its
   closest approach heard in quiet time. Sound travel time is included.
   - The track is interpolated every 0.5 s between the 4 s samples. A short quiet stretch or a fast
     pass cannot fall between two samples.
   - Gliders, balloons, airships, drones, parachute drops, ground vehicles and obstacles are left
     out. They make no propeller tone. "Unknown" aircraft still count, as in v2.
   - A search fly-over's own aircraft is excused only within 180 s of its event. If it comes back
     later, that pass is tested like any other.
   - Each airframe counts once, by its closest pass.
3. **The curve.** From the aircraft's real path, the Doppler factor g(t) at the spot is worked out
   with the sound delay. A propeller tone of rest pitch f0 would lie along f0 x g(t). We do not know
   f0, so every f0 from 40 to 400 Hz is tried (0.5 % steps).
4. **The statistic.** The spectrogram is turned into a small map: log-spaced pitch rows, 1 s
   columns, each cell in units of its row's noise, with the local noise floor taken off. A cell
   brighter than 2.5 sigma earns no more, so a short loud burst cannot outweigh a steady faint tone.
   The statistic is the sum of the map along the curve, divided by the square root of the number of
   frames. The 2nd and 3rd harmonics may join. The approach half and the receding half are also
   scored alone, because a pilot may change power. The clock may slip by 6 s. The best of all counts.
   Only frames in quiet time are used, and only where the aircraft is within twice its closest range.
5. **The spot is not exact.** A pair's spot can be 0.4 to 1.6 km from the true spot. So the curve is
   tried at 17 spots: the nominal one, 8 at 500 m and 8 at 1,000 m. The best counts.
6. **The null.** The same curve, the same search and the same 17 spots, laid over wrong times of the
   same recording. Wrong-time blocks are half a block apart. They avoid the search fly-overs' spans
   and every second in which this aircraft is within 8 km. z = (statistic - null median) / robust
   null sigma.
7. **Verdict for one aircraft.**
   - **heard**: z >= 5 and brighter than every wrong-time block. The aircraft is explained.
   - **unheard**: z < 5, and a test tone would have been found. This is the only verdict that counts
     against a spot.
   - **masked**: cannot tell. Too little usable time (under 20 s), too few wrong-time blocks (under
     8), something bright that some wrong time matches as well, or a test tone that would not be found.
   - **skipped**: no fair test. The track ends at the closest approach, the track is too short, or
     only the far end of the pass is in quiet time.
8. **The test tone.** An 8 dB tone is added to the map along the nominal curve, over the whole pass,
   at 60, 90, 135, 200 and 300 Hz in turn. It must be found by the same test (z >= 5 and brighter than
   every wrong-time block) at most of the five pitches. This checks that the place in the recording
   is usable. It does not check that the aircraft is loud enough: that is still the radius's job.
   `HEARD_TONE` changes where the tone goes (see "Three ways to place the test tone").
9. **Verdict for a pair.** The pair is rejected when at least `QUIET_MIN_UNHEARD` (1) airframes are
   unheard. Testing stops at the first one.
10. **Never weaker than v2** (`QUIET_KEEP_V2`, on). The v2 rule is run first, on v2's own narrow quiet time,
    and every pair it rejects stays rejected. The heard test can only add rejections. Without this, an
    aircraft that v2 counted could come out "masked" or wrongly "heard", and the pair would be let back in
    (this happened on the test clip, where such a pair then won a wrong "located").

### Where this differs from the first design, and why

- **Steady tones are removed first** (afg's 20 s steady-tone view, the same view the detector and the
  tracer use). The design asked for the plain view, because steady-tone removal also erases the flat
  tone of a slow, distant pass. Measured: in the plain view engines, pumps and hum spread the
  wrong-time statistic two to three times wider. The first build on Oyster Bay then called 86 % of its
  tests "masked", and at the Oyster Bay true site two of the four firmly heard aircraft fell under the
  bar (z 2.8 and 4.2). With the 20 s view all eight firmly heard aircraft at the two true sites are
  found at the exact spot. The danger the design warned about is handled directly: the test tone is
  only credited where the curve moves fast enough to survive the same removal. A curve too flat to
  survive gives "masked", never "unheard". `HEARD_STEADY_S=0` gives the plain view.
- **A tone that reaches z >= 5 but does not beat every wrong-time block is "masked"**, and no test
  tone is tried. Something is there. It may be this aircraft or another one.
- **A 3rd harmonic** may join. All five certain passes on TS01 show three harmonics.
- **Per-cell cap of 2.5 sigma** and **only frames within twice the closest range**. Both cut the
  recording's clutter out of the statistic.
- **Wrong-time blocks half a block apart**, not a whole one. A 40 min clip has too few whole blocks.
- **Closest approach must be in quiet time.** If only the far end of a pass is in quiet time, the
  pass is skipped. Receding tones were lost within 20 s of a heard closest approach.
- **The spectrogram map is built once** and shared by the worker processes (they fork), instead of
  being loaded in each worker.

## Settings

All are in `common.py` beside `QUIET_R`. Each can be set from the environment for an experiment.

| Setting | Default | Meaning |
|---|---|---|
| `QUIET_MODE` | `v2` | `v2` or `heard` |
| `QUIET_R` | 3,000 / 3,000 / 2,500 m | radius for prop / unknown / rotor (both modes) |
| `HEARD_Z` | 5.0 | null sigmas needed for "heard", and for the test tone to be "found" |
| `HEARD_INJECT_DB` | 8.0 | level of the test tone above the noise floor |
| `HEARD_TONE` | `whole` | where the test tone goes: `whole`, `halves`, `approach` or `whole-z` (see Results) |
| `HEARD_MIN_S` | 20.0 | usable seconds needed, else masked |
| `HEARD_STEADY_S` | 20.0 | steady tones longer than about half of this are removed first; 0 keeps them |
| `HEARD_SITE_OFFSETS` | `0:1,500:8,1000:8` | rings of spots tried, as radius_m:points |
| `HEARD_MASK_BOXES` | off | also mask hold-outs and detection boxes as v2 does (for comparison) |
| `EVENT_EXEMPT_S` | 180.0 | an event aircraft is excused only this close to its own event |
| `QUIET_KEEP_V2` | on | heard mode also applies the v2 rule, so it never passes a pair that v2 rejects |
| `QUIET_MIN_UNHEARD` | 1 | unheard airframes that reject a pair |
| `QUIET_MIN_ELEV_DEG` | 0 (off) | skip aircraft lower than this above the horizon |
| `QUIET_WORKERS` | min(8, cores) | worker processes |

Fixed inside `quiet_heard.py` (`Settings` and `build_map`): window +-60 s, clock slack +-6 s, rest
pitch 40-400 Hz, 140 rows per octave, cap 2.5 sigma, at least 8 wrong-time blocks, 8 km self range.

## How to run it

```bash
export WALK_DATA=~/flyover-data/walk RECORDING=recordings/NAME SPEC=/path/NAME.spec.npz
QUIET_MODE=heard python step3_quiet.py        # then step4_score.py and step5_holdout.py as usual
```

`run.sh` works unchanged: export `QUIET_MODE=heard` before calling it, **with a NAME that has not been run
before**. `run.sh` skips a step whose output exists, so on an old NAME it would silently keep the v2 files
(or delete `pairs_quiet.npz`, `coarse.npz`, `ranked.json` and `holdout.json` in `$WALK_DATA/us/NAME/`). The
slide deck and the trace report still describe step 3 in v2's words. The log ends with the same
`quiet check: N of M pairs pass` line. `pairs_checked.npz` and `pairs_quiet.npz` keep every field.
In heard mode `quiet_violations` is the number of unheard airframes and `first_violator` is the
closest one. New fields: `n_near`, `n_heard`, `n_masked`, `n_skipped`, `n_unheard`, `quiet_detail`
(one line of text per pair: each aircraft, its range and its verdict), `v2_violations` (the v2 rule's count
for the same pair) and `quiet_mode`. Counts cover
the aircraft tested before the first unheard one; `n_near` counts all of them.

Step 3 loads the day's flights (6 to 10 GB of memory). Run one such job at a time.

### The audit tool

`quiet_audit.py` lists every non-jet aircraft near one known spot, with the heard test's verdict.
Use it to grade the test against a known answer.

```bash
python quiet_audit.py                                  # site and start from the recording's answer_key.json
python quiet_audit.py --lat 40.8765 --lon -73.5250 --start 2026-09-08T20:17:30Z --range-km 6
python quiet_audit.py --suite-clip TS01 --key ~/flyover-answers/answer_key.json   # a graded clip; grader's key
python quiet_audit.py --offsets 0:1                    # the exact spot only, no offset search
python quiet_audit.py --quiet step3                    # step 3's quiet time instead of the whole recording
```

At a true site, aircraft the ear can follow should say "heard", and nothing inside the quiet radius
should say "unheard". `--suite-clip` works only for a clip that has already been graded, with the grader's
own copy of the answer key (it is not in the repository; see REPO_MAP.md, "Grading"). The site is read at run
time and never printed. Do not run it in a clone or session that will later run a blind test.

### Tests

```bash
python -m pytest tests -q        # synthetic data only, about half a minute
```

## Results

Two development recordings, both with known answers: Oyster Bay (public) and one graded test-suite clip.
Numbers marked "first build" were measured before `QUIET_KEEP_V2` existed and on pipeline v2's steps 4 and 5;
they are kept because they show what went wrong. Because of the test-tone bug (see "Known limits"), every
heard-mode rejection count is an upper bound.

### Heard test at the two true sites (audit tool, default settings, true clock)

Settings as step 3 (17 site offsets), every pass tested over the whole recording. "Research" is the
verdict of the research round's own tests. z in brackets is with the exact spot only (`--offsets 0:1`).

Oyster Bay (8 non-jets within 12 km):

| Aircraft | Range | Elevation | Research | Heard test | z |
|---|---|---|---|---|---|
| King Air 350 N93CQ (search fly-over 2) | 3.65 km | 17° | heard, firm | heard | 8.3 (9.3) |
| R44 N829RP | 4.06 km | 4° | heard, less sure | unheard | 2.9 (4.6) |
| PC-12 N22NY (search fly-over 1) | 6.12 km | 65° | heard, firm | heard | 18.1 (18.5) |
| King Air 350 N360NY | 7.26 km | 7° | heard, less sure | unheard | 2.7 (2.5) |
| PA-30 N7681Y (the hold-out) | 8.20 km | 5° | heard, firm | heard | 5.8 (8.6) |
| C208 N501EX | 8.41 km | 3° | heard, firm | heard | 9.7 (11.3) |
| unknown a45a19 | 9.35 km | 5° | not heard | unheard | -0.7 |
| PA-28 N2152Z | 11.85 km | 2° | not heard | masked | 0.4 |

The test clip (6 non-jets within 9 km; aircraft are not named and ranges are given as bands):

| Aircraft | Range | Research | Heard test | z |
|---|---|---|---|---|
| piston single (search fly-over 1) | under 1 km | heard, certain | heard | 7.2 (12.1) |
| piston single that cut power at closest approach | under 1 km | heard, certain | masked: bright, but one wrong time is as bright | 5.5 (6.4, heard) |
| piston twin (search fly-over 2) | 2-3 km | heard, certain | heard | 14.8 (12.7) |
| piston single | 5-6 km | not heard | unheard | -0.5 |
| piston single | 5-6 km | heard, certain | heard | 20.0 (21.5) |
| piston single | 8-9 km | not heard | masked | 1.7 |

- All eight firmly heard aircraft are found at the exact spot. With the offset search seven are found
  and one is "masked". None is "unheard".
- Nothing inside the quiet radius is "unheard" at either true site.
- The two Oyster Bay passes the research called "heard, less sure" are "unheard" here. Both are outside
  the quiet radius. **Do not raise the radii on the strength of this test.**
- The margins are small: the weakest firm passes score z 5.5 to 7.2 with the offset search, against a bar of 5.

### Step 3 on the two development recordings

Same `pairs.npz` as the finished v2 runs, 8 workers, 16-core machine with 13 GB.

| Recording | Mode | Pairs passing | True pair | Time |
|---|---|---|---|---|
| Oyster Bay | v2 | 2,801 of 4,042; all 17 output fields equal to the old files | kept | 47 s |
| Oyster Bay | heard (with `QUIET_KEEP_V2`) | **1,388 of 4,042**: the heard test alone passes 1,445, the v2 rule removes 57 more | kept (no aircraft in range) | 232 s |
| Test clip | v2 | 5,770 of 9,503; all fields equal (first build) | kept | 31-90 s |
| Test clip | heard, first build, without `QUIET_KEEP_V2` | 5,984 of 9,503, more than v2 passes | kept (one aircraft in range, "masked") | 605 s |
| Test clip | heard (with `QUIET_KEEP_V2`) | not run yet; at most v2's 5,770 by construction | | |

On Oyster Bay the heard test alone judged 3,421 aircraft: heard 39, masked 485, skipped 300, unheard 2,597.
On the test clip it judged 54,771: heard 1,668, masked 39,179, skipped 10,405, unheard 3,519. That clip is a
busy 40 minutes; most tests end as "a test tone would not be found here".

Where Oyster Bay's new rejections come from (a review compared the two modes pair by pair): 990 by an
aircraft before the first fly-over, 280 after the second, and 143 inside v2's own window. Those 143 are the
pair's own airframe on a separate pass, which v2 excuses for the whole day.

### Steps 4 and 5 after heard-mode step 3 (first build, pipeline v2's steps)

| Recording | Mode | Pairs into step 4 | True pair: coarse rank | Audio rank | Verdict |
|---|---|---|---|---|---|
| Oyster Bay | v2 | 2,801 | 16 | 2 | ambiguous (0.55 other finalists expected by luck) |
| Oyster Bay | heard | 1,445 | 11 | 2 | located, 0.11 km from the answer (0.40 expected by luck) |
| Test clip | v2 | 5,770 | 37 | 9 of 15 | not located |
| Test clip | heard, without `QUIET_KEEP_V2` | 5,984 | | about 10th | **located, at a wrong spot** |

- Oyster Bay's "located" is a narrow crossing of one bar. The audio order of the top six did not change, the
  true pair is still second by 0.9 %, and the wrong audio leader was not removed. Five lower finalists were
  removed, which moved the luck estimate from 0.555 to 0.397 across the 0.5 bar.
- The test clip's wrong "located" is why `QUIET_KEEP_V2` exists. A pair that v2 had rejected came back,
  because the aircraft v2 counted against it was only "masked", and it then passed the hold-out check by
  coincidence. With `QUIET_KEEP_V2` that pair is rejected again. The full run with it is still to do.

### Other settings tried (first build, step 3 only; the true pair is kept in every one)

| Setting | Oyster Bay | Test clip |
|---|---|---|
| `HEARD_TONE=whole` (default) | 1,445 | 5,984 |
| `HEARD_TONE=halves` | 2,307 | 7,543 |
| `HEARD_TONE=approach` | 2,050 | not run |
| `HEARD_TONE=whole-z` (unsafe, see "Known limits") | 1,439 | 2,712 |
| `QUIET_MIN_UNHEARD=2` | 2,526 | |
| `QUIET_MIN_ELEV_DEG=10` | 1,535 | |
| `HEARD_MASK_BOXES=1` | 1,522 | |

### Still to do

- The test-tone fix, then every number above again.
- The full pipeline (v3.1 steps) in heard mode on both recordings.
- Blind test 1's recording, and then clips that were not used to build this.

## Known limits

- **Known bug, fix in progress: the test-tone check is too generous.** The test tone is credited on the
  finished map by bookkeeping, not drawn into the spectrogram. A review drew real 8 dB tones along the curves
  of aircraft that step 3 had called "unheard" and ran the same test: a single tone was then heard at most
  pitches for 0 of 30 aircraft on the test clip and 3 of 16 on Oyster Bay (with three harmonics: 5 of 7 and
  4 of 4). So part of the "unheard" verdicts should be "masked", and **the heard-mode rejection counts below
  are upper bounds** until this is fixed.
- The radius is still an assumption. The heard test removes false silences. It does not prove that
  an aircraft inside 3 km is always loud enough.
- The closest aircraft are the hardest to judge: inside 1 km only about 40 s of curve is usable, and most
  verdicts there are "masked". An airframe whose closest pass ends its track is skipped, and its other passes
  are not tested yet.
- About 1 % of tests at wrong spots come out "heard" because the curve happens to lie on another aircraft's
  real tone. That only makes the check more lenient.
- On a busy recording most verdicts are "masked", so the heard test rejects little. "Masked" is safe for
  the true pair, but it also lets wrong pairs through; `QUIET_KEEP_V2` is there so the mode is at least
  never weaker than v2.
- **The true pairs pass partly through "masked", not through "heard".** On the test clip one clearly audible
  aircraft inside the radius comes out "masked" at the true site, because another aircraft's loud pass makes
  a wrong time score as high. If it had come out "unheard", the true pair would have been rejected.
- **Moving the spot matters.** A review moved each true site by 0, 0.5, 1.0 and 1.6 km in 8 directions and
  the clock by 0, 2 and 4 s (125 cases). The test clip's true pair was never rejected with the default
  settings. Oyster Bay's was rejected in 5 of 125, all 1.6 km to one side, where a helicopter comes inside
  its radius and is "unheard" although the research found it faintly audible.
- `HEARD_TONE=whole-z` is unsafe: it rejected the test clip's true site in 24 of those 125 cases.
- Some "unknown" aircraft are jets with no type code (17 of 30 in one sample flew faster than 130 m/s). They
  make no propeller tone and can be "unheard". A speed guard is planned.
- Faint tones are missed. Two Oyster Bay passes that the research called "heard, less sure" (4.1 and 7.3 km)
  come out "unheard". Both are outside the radius. Do not raise the radii on the strength of this test.
- A helicopter that hovers, or any aircraft whose pitch barely moves, is always "masked": its tone
  cannot be told from a machine.
- The site offsets cost sensitivity. The null takes the best of 17 spots too, so a real tone needs
  more to stand out.
- A recording shorter than about 20 minutes has too few wrong-time blocks. Everything is masked.
- The test tone is ideal: steady, exactly on the nominal curve. It is added to the map, not to the
  audio.
- Two recordings, about 20 judged passes. Nothing here is a measured error rate. Results on clips that
  were not used to build this are still to come.
