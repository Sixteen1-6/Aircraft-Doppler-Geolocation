# TS06 on pipeline v4: audio and UTC date only (dev run, not blind)

Development run, not blind. TS06 was graded before v4 was written, and the session that wrote v4 held its answer (`walkthrough/oyster_bay/us/BLIND.md`, "v4"). The picker's rules were written from its grading. The run itself was given only the audio and its UTC date (from `test-suite/clips.json`): no start time, no region, no answer key. This record is written from the run's own logs and outputs and reads no answer.

- Guard: `run_suite.sh` does not call `test-suite/tools/blind_check.sh`, and no guard run is recorded for this run.
- Code, step by step. `run.sh` writes down the commit when a step starts; step 6 also stamps its own output.
  - pick: reused from an earlier invocation of this tag (commit not recorded); the picker's config already existed.
  - extract, traffic: commit `e2c01cc`.
  - pairs, quiet, score, S2.pairs, S2.quiet, S2.score, S3.pairs, S3.quiet, S3.score, holdout: reused from an earlier invocation of this tag (commit not recorded).
- Command (through `test-suite/tools/run_suite.sh`, which strips start-time and key variables from the environment):
  ```bash
  REPORTS=0 walkthrough/oyster_bay/us/run.sh TS06_v4 test-suite/clips/TS06.flac 2024-04-06
  ```

## Step timings

| Step | Time |
| --- | --- |
| extract | 0 min 00 s |
| traffic | 11 min 44 s |
| **total** | **11 min 44 s** |

Only the last logged invocation is timed. Finished before it, so not timed: pick, pairs, quiet, score, S2.pairs, S2.quiet, S2.score, S3.pairs, S3.quiet, S3.score, holdout.

## Picker

19 detection boxes; **4 fly-overs kept**.

| Fly-over | Heard closest (s into the clip) | Grade | Fitted speed | Fitted distance |
| --- | --- | --- | --- | --- |
| H2 | 530 | B | 150 m/s | 5241 m |
| E1 | 1232 | A | 74 m/s | 2331 m |
| E2 | 1998 | A | 84 m/s | 3523 m |
| H1 | 2201 | A | 82 m/s | 2511 m |

## Searches

| Search | Flight pairs (step 2) | of which strips | Quiet check survivors | Spots scored | Hypotheses | Reproduce the traced curves |
| --- | --- | --- | --- | --- | --- | --- |
| 1: E1 + E2 | 36025 | 11114 | 20403 | 1221720 | 157 | 132 |
| 2: E1 + H1 | 28595 | 9253 | 15288 | 902643 | 155 | 117 |
| 3: H2 + E1 | 3355 | 1034 | 2049 | 125575 | 204 | 92 |

## Step 5: hold-out check (v3.1's rule, kept as a cross-check)

75 finalists, 1 named by the rule. **located**

## Step 6: traffic check (v4's verdict)

- 2167 candidates from all searches, 2084 distinct answers.
- Null of the best candidate's family (best Z of any of its candidates in each of the 271 other tiles of clock shifts, the candidates' own window being one tile; a tile counts only if it is the highest within 7 tiles either side, else 0): 16 tiles count, 99.5 % 27.6, max 28.7.
- Best candidate: search E1+E2, audio rank 314; 2 of 2 predicted passes found; Z 29.9, **family-wise p 0.0074** over 2 families of candidates (without each candidate's best pass: Z2 4.3, p 1.0000).
- p-values of the predicted passes, smallest first (no aircraft, time or distance is given here): 8.3e-12, 4.3e-04, 1.0e+00, 1.0e+00, 1.0e+00.
- At the best candidate, 2 of its nearest predicted passes have a stretch of audio that overlaps one of the candidate's own two search fly-overs. That audio chose the candidate, so it is masked at every clock shift alike, and those passes are tested on their clear part only. 3 pass(es) of the candidate's own two aircraft (usually the two fly-overs themselves among them) are not tested: their tracks were fitted together with the clock.
- Self-check of the null: 54 of 1778 answers away from the best look lucky at their own clock (own-shift p of 0.05 or less). About 63.5 expected by luck (the sum of each answer's exact chance, 3.57 % on average), 84 allowed at 99.5 %; 11 at the floor of their own p (own tile above every other tile it keeps), about 10.2 expected, 19 allowed: **passed**. By search, each against its own bound at 99.83 % (part of the check: one search over its bound fails it; the pooled count alone passed): E1+E2: 28 of 814 (50 allowed; at the floor 5, 12 allowed); E1+H1: 19 of 762 (41 allowed; at the floor 5, 12 allowed); H2+E1: 7 of 202 (14 allowed; at the floor 1, 5 allowed).
- Step 3's selection effect. Step 3 dropped candidates with a nearby aircraft in a quiet stretch of the recording. Step 6 applies that check again for each candidate at the centre of every tile of clock shifts, from step 3's own samples at the pair's point and clock, and each candidate's own-shift p and the self-check count only the tiles it lets through. The family test does not, so it can still favour a wrong candidate's own clock, by up to 1 / (1 - v) per pass step 3 tested, v the share of the candidate's tiles the check removes. v by search (median, 90th percentile, max): E1+E2: 0.14, 0.55, 0.97; E1+H1: 0.15, 0.53, 0.94; H2+E1: 0.00, 0.50, 0.85. Candidates matched to their step 3 pair: 341 of step 4's (113 by the nearest point, 0 unmatched) and 1826 of the second family; 0 wrongly matched (vetoed at their own clock) and left unvetoed.
- Final fit over 4 curves: spot moved 108 m, start time +1.43 s from step 4's.

## VERDICT

VERDICT: located

## Committed with this record

`walkthrough/oyster_bay/us/recordings/TS06_v4/` (the picker's fly-over fits, traces and configs). Not committed: the result file with the answer's coordinates and start time, the table of predicted passes, logs, gradings, slide decks, trace reports, maps and spectrograms (kept outside git).
