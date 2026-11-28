# TS01, pipeline v3.1: without a clock, and with the true start time (dev runs, not blind)

**Not blind.** v3.1 fixes the multi-pair search after a review of v3 on TS01, whose answer was known. The clock run
also uses the true start time, which comes from the answer key (the file's own timestamp was over a minute off). It
measures the best case with a perfect clock, not what a user with only the audio file gets.

| Run | Verdict | Graded | True pair (aircraft A, a DA40, + aircraft B, a C310) |
|---|---|---|---|
| v2, blind | not located | no answer (its top candidate > 1,000 km off) | finalist #9, hold-out H1 failed |
| v3 | ambiguous, 2 tied | > 1,000 km | finalist #11 of the primary search; 8th on evidence |
| **v3.1, no clock** | **ambiguous, 4 tied** | **> 1,000 km** (the first of the four) | **one of the 4 tied finalists** |
| **v3.1, start given ±3 s** | **located** | **110 m, clock +2.0 s** | **the answer, #1 on audio (audio margin 22 % over the other finalist)** |

## What v3.1 changed (from the multi-pair review)

1. **Extra searches only with 5 or more fly-overs.** TS01 has 3, so only the primary search ran (E1 + E2, H1 held out).
2. **Searches built on a suspect fly-over are dropped.** A fly-over is suspect when every primary-search finalist that
   confirms it needs a pitch step, i.e. a power change makes its fitted speed wrong. H1 is flagged in both runs. The
   audio alone cannot show this: H1's own fit says 82 m/s (the plane flew 52 m/s), and a refit of its trace with a pitch step (a scratch diagnostic, not logged) found the same speed and only a 1.5 % step.
3. **Evidence on one scale.** Answers are ranked by p_luck, the chance that luck alone gives their evidence over their
   own hold-outs. E[others] is now the expected number of other answers that luck makes as unlikely.
4. **Agreement counts.** An answer found by several searches takes the union of its members' confirmed hold-outs. This
   was not exercised on TS01 (one search).
5. **Pitch loophole closed.** The mean pitch scale stays within ±8 %; only the step between the halves may reach 25 %.
   v3 accepted a constant pitch up to 20.5 % off whenever the power gate opened.
6. **Luck shifts that land on another fly-over are skipped.** One of H1's 20 shifts put it within 15 s of E1, so at every
   primary finalist the luck check matched E1's own plane. H1's luck rate fell from 0.096 (v3) to 0.069 with fixes 5 and 6.

Also new: a clock option (`START_UTC=... CLOCK_TOL=3 ./run.sh ...`, picker `--start-utc`). With it, step 2 keeps only
pairs whose planes are heard at the given moments, and step 5 only finalists whose start is within tol + 4 s.

## v3.1 without a clock

- Pairs 9,503 → quiet check 5,770 → fine pass 100 pairs (unchanged from v3; same fly-overs).
- 25 finalists from 1 search; 4 confirm H1, each with evidence 2.7 (p_luck 0.0693); 1.66 other answers expected to do as
  well by luck. Verdict: **ambiguous, 4 tied**: #1, #9 and #16 are 300 km or more from the site with clocks 35 min to 3 h
  off; **#11 is the truth (0.1 km, clock +2.0 s)**. The grader scores the first one.
- Two of the three wrong confirmations needed the full 25 % pitch step (#1, #9); the truth needed 18 %.
- Steps 1-5 took 11.7 min (23:40:43-23:52:27; the ADS-B day was cached); the whole run 14.7 min.

## v3.1 with the true start time (± 3 s)

- Step 2: **10 flight pairs** (9,503 without the clock), from 185,180 nearby sample pairs instead of 282 million. The pair
  check took under a second; step 2 took 15 s, mostly loading flight pieces (5 min 12 s without the clock). Quiet check: 8 pass. Fine pass: 23 hypotheses, 6 consistent, 3 within 7 s of the clock.
- 2 finalists: the true pair (audio score 13.29) and a pair of two DA40s (10.37): an audio margin of 22 %.
- Hold-out H1 confirms the truth (plane C, a C172, 0.9 km, 1.07 Hz, pitch step -18 %). Luck rate 0.0513 (38 tries), and 0.051 other
  answers expected to match by luck. Verdict: **located**, 110 m from the site, clock +2.0 s.
- Steps 1-5 took 1.5 min (23:36:25-23:37:54); the whole run, with picker and reports, 3.8 min.

## What it shows

- **Knowing the start time is decisive on TS01.** It turns 9,503 candidate pairs into 10. The wrong finalists that tie
  without a clock all have clocks 35 min to 3 h off, so a clock removes them before any hold-out is needed.
- **Without a clock, one hold-out is still too little.** With three fly-overs and 25 finalists, three wrong pairs
  confirm H1 by chance (each about 7 % likely). The truth reaches the top tie but cannot win it.
- **Fix 1 is what helps here.** With only 3 fly-overs no search is built on the misfitted H1, so the truth is back in
  the finalists' tie (v3 had it 8th). Fix 2 flagged H1 as suspect but had nothing to drop, and the merge (fix 4) never
  ran, so TS01 does not test those two.
- **A realistic clock is the next question.** A recorder's clock that is off by a minute or more (TS01's was) needs a
  wider tolerance. Pairs and lucky matches grow with it. A run with the file's timestamp and ±2 min would measure that.

## Files

- `result.json` (no-clock run, grader format) and `logs/` (every TS01_v31 log), here.
- `../TS01_pipeline-v3.1_clock/logs/` (every TS01_v31_clock log). In all committed logs, coordinates within 50 km of the
  site, the true pair's and plane C's identifiers, and absolute start times are redacted. Both runs' holdout.json and
  ranked.json stay in `$WALK_DATA/us/`, because they hold the site's coordinates. The clock run has no result.json; its
  110 m and +2.0 s were computed from its holdout.json against the key.
- Picker outputs: `walkthrough/oyster_bay/us/recordings/TS01_v31/` and `TS01_v31_clock/`.
- Code: branch `claude/compassionate-dijkstra-4i1agn`, commit f61c6f8 (v3.1).
