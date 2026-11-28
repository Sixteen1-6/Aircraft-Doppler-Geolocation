# Blind test 1: graded

Graded after both verdicts were committed (v1 in 149e824, v1.1 in cbad8d1).

**Recording:** a public CC BY 4.0 Eclipse Soundscapes recording (Zenodo 10.5281/zenodo.21830593, site ESID#912).
It is a volunteer's AudioMoth in eastern Massachusetts, about 6 km from a small airport. The 3 hours start
at 15:06:03 UTC on 2024-04-08 and end before the eclipse. The exact coordinates stay in the sealed key and
are not copied here: the site is a volunteer's, possibly their home.

## Result: not located, and v1 was confidently wrong

| Version | Verdict | Distance from the truth | Clock |
|---|---|---|---|
| v1 (frozen, 43798a1) | **located** | **713 km** | 43 min late |
| v1.1 (quiet check counts hold-outs) | ambiguous, 3 finalists | 710, 1,111 and 1,499 km | wrong |

## Why

The sealer listed 17 propeller passes within 3 km of the site during the clip, which is busy small-plane airspace.
The two search fly-overs were real: E1 is an SR22 (heard at 995 s, 2.1 km slant, 75 m/s) and E2 is a PA-28
(heard at 4,168 s, 1.0 km, 61 m/s). Both pass every speed, steepness and distance window, and their heard gap
is 8.6 s from the measured one.

1. **Step 2 threw the true pair away.** The two planes flew nearly parallel (headings 286° and 112°, 6°
   apart). Step 2 places the microphone where the two "abeam" lines cross. Parallel tracks give parallel
   lines and no crossing point, and the 15° minimum crossing angle silently discards such pairs. afg's
   regional search reports this case as a strip; the US-wide step 2 drops it. The true pair never reached
   scoring.
2. **The quiet check is fragile in busy airspace.** Several real close passes were not kept as fly-overs:
   - a C72R almost overhead at 3,557 s was fitted as 174 m/s at 16 km and dropped;
   - passes at 332, 1,628 and 2,663 s were not kept either.

   So they count as planes heard while "quiet". Every pair found near the true site has 4–16 quiet
   violations, and the true spot would have failed too.
3. **The hold-out chance model is too optimistic.** v1's wrong answer matched 3 of 9 hold-outs (planes 6.5–9.6
   km away, all 8–15 s early), and the rule put the chance of that at 0.01. Traffic is not spread evenly
   over the day: this was early afternoon on eclipse day, and a 10 km radius in GA-dense airspace holds many
   slow planes. At the true site, with the true clock, about 6 of the 9 hold-outs line up with real passes
   within ±15 s. The hold-out signal was there; the truth never reached the finalists.

## What to change before blind test 2

- Keep near-parallel pairs: search along a strip (both abeam lines), not just at a crossing point.
- Make the quiet check tolerant: count violations, or only veto with a plane that should have been loud
  (close and slow), and treat every detection, not only plausible fits, as possibly busy.
- Estimate hold-out luck from traffic at that hour and place, not from the daily average, and ask for more
  than timing (the matching plane's speed should fit the hold-out's curve).
- Show the true-pair score when it is known (dev) so missing-candidate failures are visible.

## v2 re-run (development, not blind: the answer was already known)

The v2 fixes were made after grading v1, so this re-run of the same recording is a development check, not a
second blind test. v2 picks its fly-overs automatically: E1 at 3,983 s and E2 at 4,173 s, which the answer key
matches to the true pair (a C208 heard at 3,984 s and a PA-28 at 4,166 s).

| Step | Result |
|---|---|
| 2 pairing (now with near-parallel strips) | 29,174 pairs; **true pair kept** |
| 3 quiet check (now only between the two fly-overs) | 24,918 pairs; **true pair kept** |
| 4 audio score | true pair ranked **3,310 of 24,918** (best coarse 18.67 dB, leader 24.74): not refined, not a finalist |
| 5 hold-out check (measured luck) | **ambiguous**: 3 finalists tied on hold-out evidence (3.8), 1.68 others expected by luck |

The finalists are 197 to 4,137 km from the truth. v2 abstained instead of naming a wrong spot, so the two v1
failures (pairing, quiet check) are fixed, and the measured-luck rule no longer turns a lucky match into a
confident answer. The recording is now lost at the audio score: in this busy, tonal 3-hour clip, wrong pairs
find brighter streaks under their predicted curves than the true pair does. That is the next thing to study
(for example the scoring spectrogram's window and steady-tone removal), and a fresh sealed recording is needed
for the next blind test.
