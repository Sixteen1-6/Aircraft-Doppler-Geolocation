# TS03 on pipeline v4: audio and UTC date only (dev run, not blind)

Development run, not blind. TS03 was graded before v4 was written, and the session that wrote v4 held its answer (`walkthrough/oyster_bay/us/BLIND.md`, "v4"). Step 6 was debugged on this clip and its outcome chose between variants. The picker's rules were written from its grading. The run itself was given only the audio and its UTC date (from `test-suite/clips.json`): no start time, no region, no answer key. This record is written from the run's own logs and outputs and reads no answer.

- Guard: `run_suite.sh` does not call `test-suite/tools/blind_check.sh`, and no guard run is recorded for this run.
- Code, step by step. `run.sh` writes down the commit when a step starts; step 6 also stamps its own output.
  - pick: reused from an earlier invocation of this tag (commit not recorded); the picker's config already existed.
  - extract, traffic: commit `e2c01cc`.
  - pairs, quiet, score, S2.pairs, S2.quiet, S2.score, S3.pairs, S3.quiet, S3.score, holdout: reused from an earlier invocation of this tag (commit not recorded).
- Command (through `test-suite/tools/run_suite.sh`, which strips start-time and key variables from the environment):
  ```bash
  REPORTS=0 walkthrough/oyster_bay/us/run.sh TS03_v4 test-suite/clips/TS03.flac 2024-04-06
  ```

## Step timings

| Step | Time |
| --- | --- |
| extract | 0 min 01 s |
| traffic | 2 min 26 s |
| **total** | **2 min 27 s** |

Only the last logged invocation is timed. Finished before it, so not timed: pick, pairs, quiet, score, S2.pairs, S2.quiet, S2.score, S3.pairs, S3.quiet, S3.score, holdout.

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
| 1: E1 + E2 | 1627 | 555 | 973 | 54138 | 231 | 71 |
| 2: E1 + H1 | 1327 | 526 | 307 | 16102 | 269 | 80 |
| 3: E1 + H2 | 30 | 12 | 20 | 1320 | 48 | 10 |

## Step 5: hold-out check (v3.1's rule, kept as a cross-check)

58 finalists, 1 named by the rule. **located**

## Step 6: traffic check (v4's verdict)

- 304 candidates from all searches, 268 distinct answers.
- Null of the best candidate's family (best Z of any of its candidates in each of the 271 other tiles of clock shifts, the candidates' own window being one tile; a tile counts only if it is the highest within 7 tiles either side, else 0): 15 tiles count, 99.5 % 15.3, max 18.3.
- Best candidate: search E1+H2, audio rank 1; 2 of 5 predicted passes found; Z 18.8, **family-wise p 0.0074** over 2 families of candidates (without each candidate's best pass: Z2 5.7, p 1.0000).
- p-values of the predicted passes, smallest first (no aircraft, time or distance is given here): 1.9e-10, 4.9e-03, 7.6e-02, 7.7e-01, 9.5e-01.
- At the best candidate, 3 of its nearest predicted passes have a stretch of audio that overlaps one of the candidate's own two search fly-overs. That audio chose the candidate, so it is masked at every clock shift alike, and those passes are tested on their clear part only. 2 pass(es) of the candidate's own two aircraft (usually the two fly-overs themselves among them) are not tested: their tracks were fitted together with the clock.
- Self-check of the null: 11 of 236 answers away from the best look lucky at their own clock (own-shift p of 0.05 or less). About 10.7 expected by luck (the sum of each answer's exact chance, 4.53 % on average), 20 allowed at 99.5 %; 2 at the floor of their own p (own tile above every other tile it keeps), about 1.6 expected, 6 allowed: **passed**. By search, each against its own bound at 99.83 % (part of the check: one search over its bound fails it; the pooled count alone passed): E1+E2: 6 of 146 (15 allowed; at the floor 0, 4 allowed); E1+H1: 4 of 84 (10 allowed; at the floor 2, 4 allowed); E1+H2: 1 of 6 (3 allowed; at the floor 0, 1 allowed).
- Step 3's selection effect. Step 3 dropped candidates with a nearby aircraft in a quiet stretch of the recording. Step 6 applies that check again for each candidate at the centre of every tile of clock shifts, from step 3's own samples at the pair's point and clock, and each candidate's own-shift p and the self-check count only the tiles it lets through. The family test does not, so it can still favour a wrong candidate's own clock, by up to 1 / (1 - v) per pass step 3 tested, v the share of the candidate's tiles the check removes. v by search (median, 90th percentile, max): E1+E2: 0.16, 0.55, 0.82; E1+H1: 0.00, 0.69, 0.95; E1+H2: 0.21, 0.32, 0.69. Candidates matched to their step 3 pair: 161 of step 4's (4 by the nearest point, 0 unmatched) and 143 of the second family; 0 wrongly matched (vetoed at their own clock) and left unvetoed.

## VERDICT

VERDICT: located

## Committed with this record

`walkthrough/oyster_bay/us/recordings/TS03_v4/` (the picker's fly-over fits, traces and configs). Not committed: the result file with the answer's coordinates and start time, the table of predicted passes, logs, gradings, slide decks, trace reports, maps and spectrograms (kept outside git).
