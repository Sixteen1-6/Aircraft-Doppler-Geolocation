# TS04 on pipeline v4: audio and UTC date only (dev run, not blind)

Development run, not blind. TS04 was graded before v4 was written, and the session that wrote v4 held its answer (`walkthrough/oyster_bay/us/BLIND.md`, "v4"). The picker's rules were written from its grading. The run itself was given only the audio and its UTC date (from `test-suite/clips.json`): no start time, no region, no answer key. This record is written from the run's own logs and outputs and reads no answer.

- Guard: `run_suite.sh` does not call `test-suite/tools/blind_check.sh`, and no guard run is recorded for this run.
- Code, step by step. `run.sh` writes down the commit when a step starts; step 6 also stamps its own output.
  - pick: reused from an earlier invocation of this tag (commit not recorded); the picker's config already existed.
  - extract, traffic: commit `e2c01cc`.
  - pairs, quiet, score, S2.pairs, S2.quiet, S2.score, S3.pairs, S3.quiet, S3.score, holdout: reused from an earlier invocation of this tag (commit not recorded).
- Command (through `test-suite/tools/run_suite.sh`, which strips start-time and key variables from the environment):
  ```bash
  REPORTS=0 walkthrough/oyster_bay/us/run.sh TS04_v4 test-suite/clips/TS04.flac 2024-04-06
  ```

## Step timings

| Step | Time |
| --- | --- |
| extract | 0 min 00 s |
| traffic | 14 min 07 s |
| **total** | **14 min 07 s** |

Only the last logged invocation is timed. Finished before it, so not timed: pick, pairs, quiet, score, S2.pairs, S2.quiet, S2.score, S3.pairs, S3.quiet, S3.score, holdout.

## Picker

44 detection boxes; **4 fly-overs kept**.

| Fly-over | Heard closest (s into the clip) | Grade | Fitted speed | Fitted distance |
| --- | --- | --- | --- | --- |
| E1 | 416 | A | 62 m/s | 1001 m |
| E2 | 1464 | B | 98 m/s | 1671 m |
| H2 | 1507 | B | 64 m/s | 513 m |
| H1 | 1750 | B | 84 m/s | 3630 m |

## Searches

| Search | Flight pairs (step 2) | of which strips | Quiet check survivors | Spots scored | Hypotheses | Reproduce the traced curves |
| --- | --- | --- | --- | --- | --- | --- |
| 1: E1 + E2 | 3212 | 1155 | 2629 | 146943 | 255 | 161 |
| 2: E1 + H1 | 29383 | 10624 | 16377 | 919156 | 214 | 205 |
| 3: E1 + H2 | 7692 | 3537 | 5216 | 253787 | 253 | 99 |

## Step 5: hold-out check (v3.1's rule, kept as a cross-check)

75 finalists, 2 named by the rule. **ambiguous: 2 candidates have the same hold-out evidence**

## Step 6: traffic check (v4's verdict)

- 2326 candidates from all searches, 2132 distinct answers.
- Null of the best candidate's family (best Z of any of its candidates in each of the 271 other tiles of clock shifts, the candidates' own window being one tile; a tile counts only if it is the highest within 7 tiles either side, else 0): 18 tiles count, 99.5 % 19.7, max 22.6.
- Best candidate: search E1+E2, audio rank 993; 5 of 11 predicted passes found; Z 10.3, **family-wise p 1.0000** over 2 families of candidates (without each candidate's best pass: Z2 6.7, p 1.0000).
- p-values of the predicted passes, smallest first (no aircraft, time or distance is given here): 5.4e-03, 6.8e-03, 1.0e-02, 1.6e-02, 3.5e-02, 2.7e-01, 4.0e-01, 4.6e-01, 6.8e-01, 7.0e-01, 7.2e-01.
- At the best candidate, 3 of its nearest predicted passes have a stretch of audio that overlaps one of the candidate's own two search fly-overs. That audio chose the candidate, so it is masked at every clock shift alike, and those passes are tested on their clear part only. 2 pass(es) of the candidate's own two aircraft (usually the two fly-overs themselves among them) are not tested: their tracks were fitted together with the clock.
- Self-check of the null: 89 of 2008 answers away from the best look lucky at their own clock (own-shift p of 0.05 or less). About 93.9 expected by luck (the sum of each answer's exact chance, 4.68 % on average), 119 allowed at 99.5 %; 9 at the floor of their own p (own tile above every other tile it keeps), about 9.7 expected, 19 allowed: **passed**. By search, each against its own bound at 99.83 % (part of the check: one search over its bound fails it; the pooled count alone passed): E1+E2: 28 of 648 (48 allowed; at the floor 0, 9 allowed); E1+H1: 42 of 941 (64 allowed; at the floor 8, 13 allowed); E1+H2: 19 of 419 (33 allowed; at the floor 1, 7 allowed).
- Step 3's selection effect. Step 3 dropped candidates with a nearby aircraft in a quiet stretch of the recording. Step 6 applies that check again for each candidate at the centre of every tile of clock shifts, from step 3's own samples at the pair's point and clock, and each candidate's own-shift p and the self-check count only the tiles it lets through. The family test does not, so it can still favour a wrong candidate's own clock, by up to 1 / (1 - v) per pass step 3 tested, v the share of the candidate's tiles the check removes. v by search (median, 90th percentile, max): E1+E2: 0.07, 0.29, 0.88; E1+H1: 0.14, 0.48, 0.96; E1+H2: 0.08, 0.35, 0.93. Candidates matched to their step 3 pair: 465 of step 4's (102 by the nearest point, 0 unmatched) and 1861 of the second family; 0 wrongly matched (vetoed at their own clock) and left unvetoed.

## VERDICT

VERDICT: not located: no answer stands out from luck (family-wise p 1.00)

## Committed with this record

`walkthrough/oyster_bay/us/recordings/TS04_v4/` (the picker's fly-over fits, traces and configs). Not committed: the result file with the answer's coordinates and start time, the table of predicted passes, logs, gradings, slide decks, trace reports, maps and spectrograms (kept outside git).
