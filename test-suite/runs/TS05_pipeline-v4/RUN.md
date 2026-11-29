# TS05 on pipeline v4: audio and UTC date only (dev run, not blind)

Development run, not blind. TS05 was graded before v4 was written, and the session that wrote v4 held its answer (`walkthrough/oyster_bay/us/BLIND.md`, "v4"). The picker's rules were written from its grading. The run itself was given only the audio and its UTC date (from `test-suite/clips.json`): no start time, no region, no answer key. This record is written from the run's own logs and outputs and reads no answer.

- Guard: `run_suite.sh` does not call `test-suite/tools/blind_check.sh`, and no guard run is recorded for this run.
- Code, step by step. `run.sh` writes down the commit when a step starts; step 6 also stamps its own output.
  - pick: reused from an earlier invocation of this tag (commit not recorded); the picker's config already existed.
  - extract, traffic: commit `e2c01cc`.
  - pairs, quiet: reused from an earlier invocation of this tag (commit not recorded).
  - score, S2.pairs, S2.quiet, S2.score, S3.pairs, S3.quiet: commit `8727e60`.
  - S3.score, holdout: commit `431033c`.
- Command (through `test-suite/tools/run_suite.sh`, which strips start-time and key variables from the environment):
  ```bash
  REPORTS=0 walkthrough/oyster_bay/us/run.sh TS05_v4 test-suite/clips/TS05.flac 2024-04-06
  ```

## Step timings

| Step | Time |
| --- | --- |
| extract | 0 min 00 s |
| traffic | 13 min 10 s |
| **total** | **13 min 10 s** |

Only the last logged invocation is timed. Finished before it, so not timed: pick, pairs, quiet, score, S2.pairs, S2.quiet, S2.score, S3.pairs, S3.quiet, S3.score, holdout.

## Picker

37 detection boxes; **4 fly-overs kept**.

| Fly-over | Heard closest (s into the clip) | Grade | Fitted speed | Fitted distance |
| --- | --- | --- | --- | --- |
| E1 | 1050 | A | 47 m/s | 1115 m |
| H2 | 1186 | B | 67 m/s | 1322 m |
| H1 | 1820 | A | 45 m/s | 266 m |
| E2 | 1884 | A | 67 m/s | 1093 m |

## Searches

| Search | Flight pairs (step 2) | of which strips | Quiet check survivors | Spots scored | Hypotheses | Reproduce the traced curves |
| --- | --- | --- | --- | --- | --- | --- |
| 1: E1 + E2 | 99116 | 40630 | 56453 | 3136367 | 214 | 147 |
| 2: E1 + H1 | 20324 | 9877 | 8727 | 430189 | 241 | 68 |
| 3: E1 + H2 | 103865 | 43547 | 103865 | 5228202 | 209 | 1 |

## Step 5: hold-out check (v3.1's rule, kept as a cross-check)

51 finalists, 1 named by the rule. **located**

## Step 6: traffic check (v4's verdict)

- 1245 candidates from all searches, 1193 distinct answers.
- Null of the best candidate's family (best Z of any of its candidates in each of the 271 other tiles of clock shifts, the candidates' own window being one tile; a tile counts only if it is the highest within 7 tiles either side, else 0): 20 tiles count, 99.5 % 16.5, max 16.7.
- Best candidate: search E1+E2, audio rank 267; 2 of 3 predicted passes found; Z 13.2, **family-wise p 1.0000** over 2 families of candidates (without each candidate's best pass: Z2 5.8, p 1.0000).
- p-values of the predicted passes, smallest first (no aircraft, time or distance is given here): 1.2e-06, 1.8e-02, 7.5e-01.
- At the best candidate, 1 of its nearest predicted passes have a stretch of audio that overlaps one of the candidate's own two search fly-overs. That audio chose the candidate, so it is masked at every clock shift alike, and those passes are tested on their clear part only. 2 pass(es) of the candidate's own two aircraft (usually the two fly-overs themselves among them) are not tested: their tracks were fitted together with the clock.
- Self-check of the null: 43 of 1159 answers away from the best look lucky at their own clock (own-shift p of 0.05 or less). About 53.5 expected by luck (the sum of each answer's exact chance, 4.61 % on average), 73 allowed at 99.5 %; 4 at the floor of their own p (own tile above every other tile it keeps), about 6.0 expected, 13 allowed: **passed**. By search, each against its own bound at 99.83 % (part of the check: one search over its bound fails it; the pooled count alone passed): E1+E2: 32 of 830 (57 allowed; at the floor 3, 11 allowed); E1+H1: 10 of 324 (27 allowed; at the floor 1, 7 allowed); E1+H2: 1 of 5 (2 allowed; at the floor 0, 1 allowed).
- Step 3's selection effect. Step 3 dropped candidates with a nearby aircraft in a quiet stretch of the recording. Step 6 applies that check again for each candidate at the centre of every tile of clock shifts, from step 3's own samples at the pair's point and clock, and each candidate's own-shift p and the self-check count only the tiles it lets through. The family test does not, so it can still favour a wrong candidate's own clock, by up to 1 / (1 - v) per pass step 3 tested, v the share of the candidate's tiles the check removes. v by search (median, 90th percentile, max): E1+E2: 0.14, 0.48, 0.90; E1+H1: 0.20, 0.54, 0.96; E1+H2: 0.00, 0.00, 0.00. Candidates matched to their step 3 pair: 216 of step 4's (121 by the nearest point, 0 unmatched) and 1029 of the second family; 0 wrongly matched (vetoed at their own clock) and left unvetoed.

## VERDICT

VERDICT: not located: no answer stands out from luck (family-wise p 1.00)

## Committed with this record

`walkthrough/oyster_bay/us/recordings/TS05_v4/` (the picker's fly-over fits, traces and configs). Not committed: the result file with the answer's coordinates and start time, the table of predicted passes, logs, gradings, slide decks, trace reports, maps and spectrograms (kept outside git).
