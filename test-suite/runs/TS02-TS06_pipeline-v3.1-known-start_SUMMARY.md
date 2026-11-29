# TS02-TS06 on pipeline v3.1 with the true start time (dev, not blind)

**Stopped after TS06 on 2026-11-29 to fix the pipeline first; TS07-TS10 were not run.**

- Code: `main` at `06de84a` (pipeline v3.1 from PR #8, merge `9a4cbfc`); frozen, same settings for every clip, each
  clip run once, no tuning between clips.
- Per-clip records: `test-suite/runs/TS0[2-6]_pipeline-v3.1-known-start/RUN.md`, each committed before its grading.
- Machine: 4 CPUs, 15 GB RAM, Python 3.13.18 (numpy 2.5.3, scipy 1.18.1, matplotlib 3.11.2, pillow 13.0.0), cloud
  container.
- **Start times came from the answer key** (`true_start_utc`, ±3 s, `CLOCK_TOL=3`), a best case for the clock. This is
  a development evaluation, not a blind test. Running and grading it used TS02-TS06 up: **TS01-TS06 are dev data
  now.** TS07-TS10 have not been run or graded; run them only from a fresh session and clone that holds no copy of
  the key.
- **Redacted for the repo:** this is a grading write-up, so it names no aircraft (registration or ICAO address), no
  site coordinates and no absolute recording times. Aircraft appear only as type and time into the clip. Together
  with the public clip date, aircraft identifiers would locate the volunteers' sites through public ADS-B. The full
  version, with identifiers, is kept outside git.

## Results

"Error" is the distance from the true site to the first finalist, or, where the pipeline abstained, to its top
candidate (in brackets). Clock error is that candidate's start minus the true start.

| Clip | Verdict | Error | Clock error | Fly-overs (search + hold-outs) | Flight pairs after step 2 | Finalists | True pair audio rank | Hold-out confirmed? | E[others] | Runtime |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| TS01 (reference, **tuned on**) | located | 110 m | +2.0 s | | 10 | 1 | | H1 yes | | 1.5 min (steps 1-5) |
| TS02 | ambiguous (2 tied) | 48 m (other finalist 1,523 km) | +1.2 s | 2 + 1 | 44 | 2 | #1 | H1 yes (right plane) | 0.146 | 9.1 min (incl. ADS-B download) |
| TS03 | not located | no answer (abstained) [821 km] | −0.9 s | 2 + 0 | 2 | 0 | not searchable (E2 is not a heard pass) | no hold-outs | – | 2.6 min |
| TS04 | not located | no answer (abstained) [no candidate] | – | 1 + 0 (picker stops) | – | 0 | not searchable | no hold-outs | – | 1.5 min |
| TS05 | not located | no answer (abstained) [2,690 km] | +6.8 s | 2 + 1 | 184 | 10 (none confirm) | not searchable (E2 is not a heard pass) | H1 no (H1 is not a heard pass) | 0.000 | 7.6 min |
| TS06 (hard) | not located | no answer (abstained) [**302 m**] | −4.8 s | 2 + 1 | 43 | 4 (none confirm) | **#1** | H1 no (matcher bug, see below) | 0.000 | 4.8 min |

## Per clip: where the true pair went

**TS02** (standard; key: only 3 passes within 3 km clearly heard). Key passes: a T-6 (965 s, heard), a C82R (980 s,
heard), a P32R (1961 s, heard), an SR20 (2218 s, not heard), a C172 (2257 s, heard). The picker kept 3 of 7
detections: E1 = the P32R, E2 = the C172, H1 = the 965/980 s passes (fit 972 s). The true pair (P32R + C172) was kept
at step 2 (44 pairs) and step 3 (36), coarse rank 1 of 36, fine rank 1 (12 % ahead of the next distinct pair). The
clock cut 7 consistent hypotheses to 2 finalists. Both confirmed H1: the truth with the C82R (the right plane,
3.8 Hz rms, no pitch step), the wrong pair (1,523 km away) with another plane and a −12 % pitch step. One hold-out
with a 14.6 % luck rate cannot separate them, so the rule called a tie even with a 25 % audio margin.

**TS03** (standard; only 3 passes within 3 km clearly heard). Heard: an SR20 (92 s), a BE30 (454 s), a BE35 (795 s);
five more not heard. The picker tried 20 detections and kept 2: E1 = the SR20 (right), and E2 at 1781 s (fit 53 m/s,
0.5 km), which lines up only with an unheard BE33 (78 m/s, 2.9 km, outside E2's 2.0 km distance window). The two other
heard passes were detected and fitted well but dropped: the BE30 (fit 154 m/s, 1.9 km vs real 148 m/s, 2.1 km) as
"implausible, residual 1.4 %", the BE35 (fit 106 m/s, 2.6 km vs 93 m/s, 2.0 km) for residual 1.2 %. With a wrong E2
the true pair could not be in the search: step 2 found 2 pairs (both strips), the quiet check kept 1 (821 km away),
and none of its 3 hypotheses reproduced the traced curves (E2 rms 33-37 Hz), so step 5 had nothing to check. A
correct abstention, caused by the picker (one false fly-over, two dropped real ones, no hold-outs).

**TS04** (standard). Heard: a BE36 (417 s, 0.9 km), an SR20 (981 s), a C172 (1755 s, 1.3 km), an S22T (2140 s,
4.1 km), an AA5 (2234 s, 0.9 km); two more not heard. The picker tried 25 of 44 boxes and kept only the BE36
(62 m/s, 1.0 km, right). The others were found but misfitted: the SR20 as 37 m/s at 22 m (residual 4.4 %), the C172 as
84 m/s at 3.6 km (real 59 m/s, 1.3 km; residual 1.4 %), the AA5 split into two boxes (21 m/s and 97 m/s fits); the S22T
(4 km) was not detected. With one fly-over the picker stops (two are needed even with a given clock), so nothing
was searched.

**TS05** (standard; only 3 passes within 3 km clearly heard; key clock ±2.5 s). Heard: a C172 (490 s, 0.8 km),
another C172 (1046 s, 1.5 km), the first C172 again (2194 s, 1.8 km); three more not heard (a flight-school fleet).
The picker kept 3 of 25: E1 = the 1046 s C172 (right: 47 m/s, 1.1 km vs 54 m/s, 1.5 km), E2 at 1884 s (67 m/s, 1.1 km)
and H1 at 1820 s (45 m/s, 0.27 km). Neither E2 nor H1 is a heard ADS-B pass; the nearest key pass (a PA44 at 1826 s,
3.3 km) was not heard, so they may be planes without ADS-B or other sounds. Both passes of the first C172 were
detected but misfitted (138 m/s at 13.6 km; the 2194 s pass split into three boxes with fits of 292 and 9 m/s and
one failure). So the true pair was never searchable. Step 2 found 184 pairs (85 strips), 95 passed the quiet check,
32 hypotheses reproduced the curves, 14 were within the clock, giving 10 finalists; none confirmed H1 (luck 7.5 %),
so "not located". Finalists were 151-3,366 km off. A correct abstention.

**TS06** (hard; the two closest heard passes are 10° from parallel, so a strip). Heard: a P46T (520 s), a C140
(537 s, 0.5 km), the same C140 again (1228 s, 1.1 km), a PA24 (1991 s, 2.3 km); an RV8 (2200 s, 2.5 km) is marked
"not heard" in the key. The picker kept 3 of 25: E1 = the C140's second pass, E2 = the PA24 (both right), and H1 at
2201 s, fitted as 82 m/s at 2.5 km, which is exactly the RV8 (82 m/s, 2.5 km): it was heard after all. The true pair
was kept at step 2 (43 pairs; the strip search worked) and step 3 (26), coarse rank 2, fine rank 1 (5.9 % margin),
within the clock, a finalist, 302 m from the site. But H1 found no plane at all at the true spot: step 5 tests each
track piece only at its closest sample to the spot, and the RV8 came back later (closest at 3153 s, 0.8 km, after the
clip ends), so its pass at 2200 s was never tested. No finalist confirmed H1, so "not located". **With that pass
tested, this would very likely have been "located" at 302 m** (H1's luck rate was only 1.2 %, and the true pair was the
only finalist within 150 km). The early passes at 520-537 s were not kept (two overlapping passes).

## Totals (TS02-TS06, 5 clips)

- **located 0 / ambiguous 1 / not located 4** (TS01 reference: located, tuned on).
- "located" errors: none (no located verdicts), so no median or worst.
- **Confidently wrong "located" (> 5 km): none.** Every far-off top candidate (821, 2,690 km) came with an abstention.
- Where an answer was right, the pipeline did not commit to it: TS02's first finalist was 48 m off (tied with a
  1,523 km one) and TS06's top candidate 302 m off (abstained).
- The true pair was searchable (both search fly-overs were its heard passes) in 2 of 5 clips (TS02, TS06); in both
  it ranked #1 on audio. In TS03, TS04 and TS05 the picker never offered it.
- Runtime 1.5-9.1 min per clip (TS02 includes the 1.8 GB ADS-B download).

## Analysis

**What separated the near-successes from the failures was the picker, not the search.** Given the true start, the
search and scoring are strong: whenever both search fly-overs were real heard passes (TS02, TS06), the true pair
survived step 2 and the quiet check and came out #1 on audio, including TS06's near-parallel strip case. All three
outright failures (TS03, TS04, TS05) started with the picker. It kept 1-3 fly-overs out of 20-25 detections. It
dropped real, well-placed passes on its residual and "implausible" cuts (TS03: the BE30 and the BE35, cut at 1.4 % and
1.2 %; TS04: the C172 misfitted to 84 m/s at 3.6 km; TS05: both passes of one C172 split or misfitted). And it kept
events that are not heard ADS-B passes (TS03 E2, TS05 E2 and H1; perhaps planes without ADS-B). Busy airspace (TS04's
7 passes, TS05's flight-school fleet) made splitting and misfits worse. Power changes were not a cause in these five.

**The verdict step then lacks evidence.** Every clip had at most one hold-out, so the luck model works with a single
yes/no. In TS02 a wrong pair also matched H1 (with a −12 % pitch step), and the 25 % audio margin counted for
nothing; in TS06 the one hold-out was lost to a matcher bug. The luck model itself behaved (luck rates 1.2-15 %,
E[others] small), and the abstentions were honest: nothing confidently wrong.

**Three changes most likely to help:**
1. **Step 5: test every pass of a plane, not only its closest sample per track piece** (local minima of range within
   the recording, ± tolerance). TS06 would very likely have become "located" at 302 m. Cheap, and a pure bug fix.
2. **Picker: keep more real fly-overs.** Loosen the residual cut (1 % to about 2 %), stop calling good fits
   "implausible" on residual alone, and merge boxes split across closest approach before fitting; with a given clock,
   prefer fly-overs that some ADS-B plane can explain at that time. Shown by TS03 (BE30, BE35), TS04 (C172, AA5, SR20)
   and TS05 (both passes of one C172). More fly-overs also mean more hold-outs and multi-pair searches.
3. **Break ties with more than one hold-out's yes/no.** With one hold-out, let a large audio margin (TS02: 25 %) or the
   hold-out's fit quality (TS02: 3.8 Hz on the right plane with no step vs 3.4 Hz needing a −12 % step) separate
   finalists, or count a pitch step only when ADS-B supports it. TS02 would then have been "located" at 48 m; check on
   TS01 and Oyster Bay that this does not make wrong answers confident.

Also seen: `trace_report.py` and `slides.py` crash when step 5 writes no `holdout.json` (TS03), and the picker's stop
message says "without a known clock" even when the clock is given (TS04). The answer key's `heard_in_audio` flag can
be wrong (TS06's H1).

## Records

Branch `dev/ts02-ts10-v3.1-known-start`: `test-suite/runs/TS0[2-6]_pipeline-v3.1-known-start/RUN.md` (each verdict
committed before grading; TS03's was later corrected for its detection count, verdict unchanged) and
`walkthrough/oyster_bay/us/recordings/TS0[2356]_v31ks/`, with the answer-derived `clock` entry removed. Not in git:
result.json files, gradings, logs, slide decks, trace reports and the answer key.
