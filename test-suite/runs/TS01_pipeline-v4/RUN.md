# TS01 on pipeline v4: audio and UTC date only (dev run, not blind)

Development run, not blind. TS01 was graded before v4 was written, and the session that wrote v4 held its answer (`walkthrough/oyster_bay/us/BLIND.md`, "v4"). Step 6 was debugged on this clip and its outcome chose between variants. The run itself was given only the audio and its UTC date (from `test-suite/clips.json`): no start time, no region, no answer key. This record is written from the run's own logs and outputs and reads no answer.

- Guard: `run_suite.sh` does not call `test-suite/tools/blind_check.sh`, and no guard run is recorded for this run.
- Code, step by step. `run.sh` writes down the commit when a step starts; step 6 also stamps its own output.
  - pick: reused from an earlier invocation of this tag (commit not recorded); the picker's config already existed.
  - extract, traffic: commit `e2c01cc`.
  - pairs, quiet, score, S2.pairs, S2.quiet, S2.score, S3.pairs, S3.quiet, S3.score, holdout: reused from an earlier invocation of this tag (commit not recorded).
- Command (through `test-suite/tools/run_suite.sh`, which strips start-time and key variables from the environment):
  ```bash
  REPORTS=0 walkthrough/oyster_bay/us/run.sh TS01_v4 test-suite/clips/TS01.flac 2024-04-06
  ```

## Step timings

| Step | Time |
| --- | --- |
| extract | 0 min 01 s |
| traffic | 9 min 02 s |
| **total** | **9 min 03 s** |

Only the last logged invocation is timed. Finished before it, so not timed: pick, pairs, quiet, score, S2.pairs, S2.quiet, S2.score, S3.pairs, S3.quiet, S3.score, holdout.

## Picker

31 detection boxes; **5 fly-overs kept**.

| Fly-over | Heard closest (s into the clip) | Grade | Fitted speed | Fitted distance |
| --- | --- | --- | --- | --- |
| H3 | 125 | B | 103 m/s | 1689 m |
| E1 | 1095 | A | 62 m/s | 762 m |
| H1 | 1925 | A | 82 m/s | 884 m |
| E2 | 2147 | A | 84 m/s | 2084 m |
| H2 | 2150 | B | 151 m/s | 4813 m |

## Searches

| Search | Flight pairs (step 2) | of which strips | Quiet check survivors | Spots scored | Hypotheses | Reproduce the traced curves |
| --- | --- | --- | --- | --- | --- | --- |
| 1: E1 + E2 | 9503 | 3754 | 6380 | 343187 | 228 | 108 |
| 2: H1 + E2 | 3032 | 1196 | 2342 | 123927 | 214 | 133 |
| 3: E1 + H1 | 1817 | 804 | 1048 | 52580 | 243 | 104 |

## Step 5: hold-out check (v3.1's rule, kept as a cross-check)

75 finalists, 4 named by the rule. **ambiguous: 4 candidates have the same hold-out evidence**

## Step 6: traffic check (v4's verdict)

- 1367 candidates from all searches, 1283 distinct answers.
- Null of the best candidate's family (best Z of any of its candidates in each of the 271 other tiles of clock shifts, the candidates' own window being one tile; a tile counts only if it is the highest within 7 tiles either side, else 0): 18 tiles count, 99.5 % 23.0, max 25.7.
- Best candidate: search E1+E2, audio rank 12; 3 of 5 predicted passes found; Z 25.3, **family-wise p 0.0147** over 2 families of candidates (without each candidate's best pass: Z2 7.0, p 1.0000).
- p-values of the predicted passes, smallest first (no aircraft, time or distance is given here): 5.6e-12, 3.2e-03, 2.3e-02, 3.6e-01, 7.9e-01.
- At the best candidate, 0 of its nearest predicted passes have a stretch of audio that overlaps one of the candidate's own two search fly-overs. That audio chose the candidate, so it is masked at every clock shift alike, and those passes are tested on their clear part only. 4 pass(es) of the candidate's own two aircraft (usually the two fly-overs themselves among them) are not tested: their tracks were fitted together with the clock.
- Self-check of the null: 47 of 1183 answers away from the best look lucky at their own clock (own-shift p of 0.05 or less). About 52.1 expected by luck (the sum of each answer's exact chance, 4.40 % on average), 71 allowed at 99.5 %; 4 at the floor of their own p (own tile above every other tile it keeps), about 5.6 expected, 13 allowed: **passed**. By search, each against its own bound at 99.83 % (part of the check: one search over its bound fails it; the pooled count alone passed): E1+E2: 18 of 454 (34 allowed; at the floor 1, 7 allowed); H1+E2: 20 of 441 (33 allowed; at the floor 3, 7 allowed); E1+H1: 9 of 288 (23 allowed; at the floor 0, 6 allowed).
- Step 3's selection effect. Step 3 dropped candidates with a nearby aircraft in a quiet stretch of the recording. Step 6 applies that check again for each candidate at the centre of every tile of clock shifts, from step 3's own samples at the pair's point and clock, and each candidate's own-shift p and the self-check count only the tiles it lets through. The family test does not, so it can still favour a wrong candidate's own clock, by up to 1 / (1 - v) per pass step 3 tested, v the share of the candidate's tiles the check removes. v by search (median, 90th percentile, max): E1+E2: 0.10, 0.39, 0.84; H1+E2: 0.06, 0.28, 0.67; E1+H1: 0.19, 0.53, 0.97. Candidates matched to their step 3 pair: 345 of step 4's (35 by the nearest point, 0 unmatched) and 1022 of the second family; 0 wrongly matched (vetoed at their own clock) and left unvetoed.
- Final fit over 3 curves: spot moved 137 m, start time -1.79 s from step 4's.

## VERDICT

VERDICT: ambiguous: the best answer could be luck (family-wise p 0.015)

## Committed with this record

`walkthrough/oyster_bay/us/recordings/TS01_v4/` (the picker's fly-over fits, traces and configs). Not committed: the result file with the answer's coordinates and start time, the table of predicted passes, logs, gradings, slide decks, trace reports, maps and spectrograms (kept outside git).
