# TS02 on pipeline v4: audio and UTC date only (dev run, not blind)

Development run, not blind. TS02 was graded before v4 was written, and the session that wrote v4 held its answer (`walkthrough/oyster_bay/us/BLIND.md`, "v4"). Step 6 was debugged on this clip and its outcome chose between variants. The picker's rules were written from its grading. The run itself was given only the audio and its UTC date (from `test-suite/clips.json`): no start time, no region, no answer key. This record is written from the run's own logs and outputs and reads no answer.

- Guard: `run_suite.sh` does not call `test-suite/tools/blind_check.sh`, and no guard run is recorded for this run.
- Code, step by step. `run.sh` writes down the commit when a step starts; step 6 also stamps its own output.
  - pick: reused from an earlier invocation of this tag (commit not recorded); the picker's config already existed.
  - extract, traffic: commit `e2c01cc`.
  - pairs, quiet, score, S2.pairs, S2.quiet, S2.score, S3.pairs, S3.quiet, S3.score, holdout: reused from an earlier invocation of this tag (commit not recorded).
- Command (through `test-suite/tools/run_suite.sh`, which strips start-time and key variables from the environment):
  ```bash
  REPORTS=0 walkthrough/oyster_bay/us/run.sh TS02_v4 test-suite/clips/TS02.flac 2024-04-06
  ```

## Step timings

| Step | Time |
| --- | --- |
| extract | 0 min 00 s |
| traffic | 11 min 07 s |
| **total** | **11 min 07 s** |

Only the last logged invocation is timed. Finished before it, so not timed: pick, pairs, quiet, score, S2.pairs, S2.quiet, S2.score, S3.pairs, S3.quiet, S3.score, holdout.

## Picker

7 detection boxes; **3 fly-overs kept**.

| Fly-over | Heard closest (s into the clip) | Grade | Fitted speed | Fitted distance |
| --- | --- | --- | --- | --- |
| H1 | 972 | A | 72 m/s | 1475 m |
| E1 | 1966 | A | 79 m/s | 3347 m |
| E2 | 2253 | A | 55 m/s | 1492 m |

## Searches

| Search | Flight pairs (step 2) | of which strips | Quiet check survivors | Spots scored | Hypotheses | Reproduce the traced curves |
| --- | --- | --- | --- | --- | --- | --- |
| 1: E1 + E2 | 26676 | 8276 | 20673 | 1210601 | 168 | 126 |
| 2: H1 + E1 | 12279 | 3937 | 4992 | 290093 | 137 | 120 |
| 3: H1 + E2 | 18487 | 6591 | 4570 | 257806 | 177 | 129 |

## Step 5: hold-out check (v3.1's rule, kept as a cross-check)

75 finalists, 1 named by the rule. **located**

## Step 6: traffic check (v4's verdict)

- 2446 candidates from all searches, 2385 distinct answers.
- Null of the best candidate's family (best Z of any of its candidates in each of the 271 other tiles of clock shifts, the candidates' own window being one tile; a tile counts only if it is the highest within 7 tiles either side, else 0): 24 tiles count, 99.5 % 27.6, max 27.6.
- Best candidate: search H1+E2, audio rank 682; 2 of 6 predicted passes found; Z 18.5, **family-wise p 1.0000** over 2 families of candidates (without each candidate's best pass: Z2 4.2, p 1.0000).
- p-values of the predicted passes, smallest first (no aircraft, time or distance is given here): 1.0e-10, 3.0e-03, 1.0e-01, 2.5e-01, 4.2e-01, 9.4e-01.
- At the best candidate, 2 of its nearest predicted passes have a stretch of audio that overlaps one of the candidate's own two search fly-overs. That audio chose the candidate, so it is masked at every clock shift alike, and those passes are tested on their clear part only. 2 pass(es) of the candidate's own two aircraft (usually the two fly-overs themselves among them) are not tested: their tracks were fitted together with the clock.
- Self-check of the null: 82 of 2117 answers away from the best look lucky at their own clock (own-shift p of 0.05 or less). About 94.3 expected by luck (the sum of each answer's exact chance, 4.45 % on average), 120 allowed at 99.5 %; 13 at the floor of their own p (own tile above every other tile it keeps), about 13.1 expected, 23 allowed: **passed**. By search, each against its own bound at 99.83 % (part of the check: one search over its bound fails it; the pooled count alone passed): E1+E2: 30 of 821 (58 allowed; at the floor 3, 10 allowed); H1+E1: 24 of 596 (41 allowed; at the floor 3, 11 allowed); H1+E2: 28 of 700 (47 allowed; at the floor 7, 14 allowed).
- Step 3's selection effect. Step 3 dropped candidates with a nearby aircraft in a quiet stretch of the recording. Step 6 applies that check again for each candidate at the centre of every tile of clock shifts, from step 3's own samples at the pair's point and clock, and each candidate's own-shift p and the self-check count only the tiles it lets through. The family test does not, so it can still favour a wrong candidate's own clock, by up to 1 / (1 - v) per pass step 3 tested, v the share of the candidate's tiles the check removes. v by search (median, 90th percentile, max): E1+E2: 0.07, 0.31, 0.89; H1+E1: 0.30, 0.67, 0.94; H1+E2: 0.32, 0.73, 0.99. Candidates matched to their step 3 pair: 375 of step 4's (84 by the nearest point, 0 unmatched) and 2071 of the second family; 0 wrongly matched (vetoed at their own clock) and left unvetoed.

## VERDICT

VERDICT: not located: no answer stands out from luck (family-wise p 1.00)

## Committed with this record

`walkthrough/oyster_bay/us/recordings/TS02_v4/` (the picker's fly-over fits, traces and configs). Not committed: the result file with the answer's coordinates and start time, the table of predicted passes, logs, gradings, slide decks, trace reports, maps and spectrograms (kept outside git).
