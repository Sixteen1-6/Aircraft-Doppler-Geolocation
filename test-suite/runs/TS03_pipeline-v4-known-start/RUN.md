# TS03 on pipeline v4-known-start: audio, UTC date and start time given (dev run, not blind)

Development run, not blind. TS03 was graded before v4 was written, and the session that wrote v4 held its answer (`walkthrough/oyster_bay/us/BLIND.md`, "v4"). Step 6 was debugged on this clip and its outcome chose between variants. The picker's rules were written from its grading. The run itself was given the audio, its UTC date (from `test-suite/clips.json`) and its start time (v3.1's clock option, the run's `START_UTC` and `CLOCK_TOL`), and no region and no answer-key file. **The start time is the clip's true start from the answer key, so this is a known-start development evaluation, not a blind test.** The committed copy of the picker's config leaves the given start time out. This record is written from the run's own logs and outputs and reads no answer.

- Guard: `run_suite.sh` does not call `test-suite/tools/blind_check.sh`, and no guard run is recorded for this run.
- Code, step by step. `run.sh` writes down the commit when a step starts; step 6 also stamps its own output.
  - pick, pairs, quiet: commit `e2c01cc`.
  - extract, score, S2.pairs, S2.quiet, S2.score, S3.pairs, S3.quiet, S3.score, holdout, traffic: commit `e750518`.
- Command (`run.sh` itself; the start time and its tolerance are not written here):
  ```bash
  START_UTC=... CLOCK_TOL=... REPORTS=0 walkthrough/oyster_bay/us/run.sh TS03_v4ks test-suite/clips/TS03.flac 2024-04-06
  ```

## Step timings

| Step | Time |
| --- | --- |
| extract | 0 min 01 s |
| S2.pairs | 0 min 06 s |
| S2.quiet | 0 min 10 s |
| S2.score | 0 min 13 s |
| S3.pairs | 0 min 06 s |
| S3.quiet | 0 min 10 s |
| S3.score | 0 min 13 s |
| holdout | 0 min 13 s |
| traffic | 0 min 32 s |
| **total** | **1 min 44 s** |

Only the last logged invocation is timed. Finished before it, so not timed: pick, pairs, quiet, score.

## Picker

20 detection boxes; **5 fly-overs kept**.

| Fly-over | Heard closest (s into the clip) | Grade | Fitted speed | Fitted distance |
| --- | --- | --- | --- | --- |
| E1 | 92 | A | 95 m/s | 1224 m |
| H2 | 452 | B | 154 m/s | 1866 m |
| E2 | 796 | B | 106 m/s | 2622 m |
| H1 | 1780 | A | 53 m/s | 492 m |
| H3 | 2045 | B | 80 m/s | 715 m |

## Searches

| Search | Flight pairs (step 2) | of which strips | Quiet check survivors | Spots scored | Hypotheses | Reproduce the traced curves |
| --- | --- | --- | --- | --- | --- | --- |
| 1: E1 + E2 | 2 | 2 | 2 | 30 | 2 | 2 |
| 2: E1 + H1 | 2 | 2 | 1 | 20 | 3 | 0 |
| 3: E1 + H2 | 1 | 0 | 1 | 81 | 2 | 2 |

## Step 5: hold-out check (v3.1's rule, kept as a cross-check)

2 finalists, 1 named by the rule. **located**

## Step 6: traffic check (v4's verdict)

- 3 candidates from all searches, 1 distinct answers.
- Null of the best candidate's family (best Z of any of its candidates in each of the 271 other tiles of clock shifts, the candidates' own window being one tile; a tile counts only if it is the highest within 7 tiles either side, else 0): 11 tiles count, 99 % 7.3, max 12.2.
- Best candidate: search E1+H2, audio rank 1; 2 of 5 predicted passes found; Z 18.8, **family-wise p 0.0037** over 1 families of candidates (without each candidate's best pass: Z2 4.9, p 1.0000).
- p-values of the predicted passes, smallest first (no aircraft, time or distance is given here): 1.9e-10, 4.9e-03, 7.6e-02, 7.7e-01, 9.5e-01.
- At the best candidate, 3 of its nearest predicted passes have a stretch of audio that overlaps one of the candidate's own two search fly-overs. That audio chose the candidate, so it is masked at every clock shift alike, and those passes are tested on their clear part only. 2 pass(es) of the candidate's own two aircraft (usually the two fly-overs themselves among them) are not tested: their tracks were fitted together with the clock.
- Self-check of the null: 0 of 0 answers away from the best look lucky at their own clock (own-shift p of 0.05 or less). About 0.0 expected by luck (the sum of each answer's exact chance, 0.00 % on average), 0 allowed at 99.5 %; 0 at the floor of their own p (own tile above every other tile it keeps), about 0.0 expected, 0 allowed: **passed**. The check is weak on this run: with this few answers it would catch a leak of twice the nominal rate less than half the time.
- Step 3's selection effect. Step 3 dropped candidates with a nearby aircraft in a quiet stretch of the recording. Step 6 applies that check again for each candidate at the centre of every tile of clock shifts, from step 3's own samples at the pair's point and clock, and each candidate's own-shift p and the self-check count only the tiles it lets through. The family test does not, so it can still favour a wrong candidate's own clock, by up to 1 / (1 - v) per pass step 3 tested, v the share of the candidate's tiles the check removes. v by search (median, 90th percentile, max): E1+E2: 0.28, 0.28, 0.28; E1+H1: not applied; E1+H2: 0.21, 0.21, 0.21. Candidates matched to their step 3 pair: 3 of step 4's (0 by the nearest point, 0 unmatched) and 0 of the second family; 0 wrongly matched (vetoed at their own clock) and left unvetoed.

## VERDICT

VERDICT: located

## Committed with this record

`walkthrough/oyster_bay/us/recordings/TS03_v4ks/` (the picker's fly-over fits, traces and configs). Not committed: the result file with the answer's coordinates and start time, the table of predicted passes, logs, gradings, slide decks, trace reports, maps and spectrograms (kept outside git).
