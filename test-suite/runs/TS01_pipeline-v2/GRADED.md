# TS01 blind test: what went wrong

2026-11-28. Graded after the blind verdict was committed (c917951); that verdict is unchanged. The site's
coordinates are kept out of this file.

## Result

The pipeline found the right answer and then threw it away. Finalist #9 (DA40 N72MZ + C310 N5083J) was the
true flight pair, **110 m from the recorder and 2.0 s off on the clock**. It ranked 9th on audio and failed
the hold-out check, so the verdict was "not located". The top finalist sent to the grader was 2,547 km away
(Arizona; the site is in Ohio).

| | Pipeline | Truth |
| --- | --- | --- |
| Verdict | not located | standard clip, Ohio, Eastern grid |
| Top finalist (graded) | 2,546.9 km off, clock +5,083 s | |
| Finalist #9 (true pair) | 0.110 km off, clock +1.98 s | start 2024-04-06T15:42:48.4Z |
| Hold-out H1 (1925.3 s) | nearest plane N80254 rejected, "curve off 12.3 Hz" | C172 N80254, heard at 1922.5 s, 979 m |

"Not located" was safe (no confident wrong answer), but the site was within reach.

## Step by step

The true pair survived every cut. Two things went wrong: it scored only 9th on audio, and the hold-out check
vetoed it because N80254 changed engine power in the middle of its pass.

| Step | Output | True pair (N72MZ + N5083J) | Verdict on the step |
| --- | --- | --- | --- |
| Pick | 4 fly-overs kept of 25 tried | E1 = N72MZ (1095.4 s vs truth 1094.6 s), E2 = N5083J (2146.8 s vs 2148.5 s), H1 = N80254 (1925.3 s vs 1922.5 s) | Right planes. H2 (747.4 s, 13.4 km) matches no heard pass in the key. Box c2 (2150 s), probably N72MZ's second pass at 2161 s, was dropped as "implausible" (151 m/s fitted, truth 58 m/s). |
| 1 Extract | 33,310 US aircraft | both present | OK |
| 2 Pairs | 9,503 pairs | kept, crossing point 0.71 km from the site (not a strip) | OK |
| 3 Quiet check | 5,770 pass | kept | OK |
| 4 Coarse score | 5,770 pairs, 310,620 spots | rank 37 of 5,770 (17.05 vs top 18.50); best spot 0.39 km off | Weak: only the top 40 go to the fine pass |
| 4 Fine score | 54 consistent hypotheses | 9th distinct pair, 13.29 vs 14.33 (7 % behind); 110 m off, clock +1.98 s | Found, but not ranked first |
| 5 Hold-outs | 0 of 15 confirm | H1: right plane, rejected at 12.3 Hz (limit 4.7 Hz). H2: no plane timed within ±15 s | Vetoed the truth; this decided the verdict |

Recorder clock in the key: the file's timestamp ran 71.6 s ahead of true time. The pipeline's clock for the
true pair was 2 s from the corrected start.

## Root causes

1. **N80254's pilot cut power during the pass (decisive).** The trace is right: it is N80254's
   propeller tone (about 91 Hz approaching, with harmonics near 182 and 272 Hz). But its pitch falls 1.61x
   across the pass, and Doppler at the plane's 52 m/s allows at most 1.37x. ADS-B shows N80254 starting a
   descent at about 1920 s (-2.4 to -3.4 m/s), so the extra ~15 % drop is the engine slowing from roughly
   2,300 to 1,950 rpm (the two-step drop at 1920 s and 1930 s shows it). The check assumes one engine pitch
   for the whole pass. Each half fits on its own (receding half 0.96 Hz), but the whole trace scores 12.3 Hz
   against a 4.7 Hz limit. No fainter line follows N80254's constant-pitch curve on both halves either.
   Had H1 counted, finalist #9 would have been the only confirmed
   one, with 0.09 others expected by luck: verdict **located, 110 m**.
2. **H2 could not confirm anything.** Its fit is 13.4 km away, beyond the 10 km match radius, and the key has
   no heard pass at 747 s. The nearest pass, BE36 N818LA at 732.8 s and 5.9 km, is marked not heard and is
   timed outside ±15 s at the true clock. The picker still kept it as a hold-out.
3. **The audio score barely separates pairs.** The 15 finalists span 13.03-14.33, and the truth trailed a
   pair 2,547 km away by 7 %. A possible factor (untested): E2's window holds two planes 13 s apart (N5083J
   at 2148.5 s, N72MZ's second pass at 2161.3 s). Per-event scores: truth 5.82 + 7.47, #1 6.04 + 8.29.
4. **The coarse-to-fine cut is tight.** The truth was coarse rank 37 with a 40-pair cut. Earlier Oyster Bay
   runs failed the same way (rank 810 with a 300 cut).

What worked: automatic picking found three of the four heard passes, pairing and the quiet check kept the
truth, and the abstain logic stopped a confident wrong answer.

## What to change for v3

Any of these is a new version, so it needs a fresh blind clip. TS01 now counts as dev data.

- [ ] Hold-out check: allow the engine pitch to change once during a pass (separate pitch before and after
      closest approach, step bounded at about 25 %), instead of one pitch for the whole curve.
- [ ] Picker: read a pitch drop too big for a propeller plane's speed as a possible power change, not a fast
      plane (H1 fitted 82 m/s; the plane flew 52 m/s).
- [ ] Picker: refuse hold-outs whose fitted distance is beyond the 10 km match radius (H2 here).
- [ ] Picker: when two boxes overlap within ~15 s (c1/c2 here), trace both instead of dropping one.
- [ ] Scoring: widen the fine-pass cut beyond 40 pairs, or keep the best pair per region (truth was rank 37).
- [ ] Grading: treat "not located" as no answer, not as the top finalist's 2,547 km.

## How this was graded

- `test-suite/tools/grade.py` with `--key` pointing to a copy of `test-suite/answers/answer_key.json` taken
  from git (sparse checkout still hides the folder); it reads the site from the clip's Zenodo record.
- The true pair was tracked through `pairs.npz`, `pairs_quiet.npz`, `coarse.npz`, `ranked.json` and
  `holdout.json` in `$WALK_DATA/us/TS01/`.
- The H1 replay used step 5's own `curve_fits` and `doppler_from_track`, on the full trace and on each half,
  plus a sweep of every pitch (60-240 Hz) along N80254's predicted curve: every strong match covered only one
  half of the pass. N80254's height and climb rate come from its ADS-B track.
