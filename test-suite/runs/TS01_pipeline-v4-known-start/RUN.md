# TS01 on pipeline v4-known-start: audio, UTC date and start time given (dev run, not blind)

Development run, not blind. TS01 was graded before v4 was written, and the session that wrote v4 held its answer (`walkthrough/oyster_bay/us/BLIND.md`, "v4"). Step 6 was debugged on this clip and its outcome chose between variants. The run itself was given the audio, its UTC date (from `test-suite/clips.json`) and its start time (v3.1's clock option, the run's `START_UTC` and `CLOCK_TOL`), and no region and no answer-key file. **The start time is the clip's true start from the answer key, so this is a known-start development evaluation, not a blind test.** The committed copy of the picker's config leaves the given start time out. This record is written from the run's own logs and outputs and reads no answer.

- Guard: `run_suite.sh` does not call `test-suite/tools/blind_check.sh`, and no guard run is recorded for this run.
- Code, step by step. `run.sh` writes down the commit when a step starts; step 6 also stamps its own output.
  - pick, extract, pairs, quiet, score, S2.pairs, S2.quiet, S2.score, S3.pairs, S3.quiet, holdout, traffic: commit `e2c01cc`.
  - S3.score: commit `e2c01cc`; the step left no output (it failed, was stopped or is still running).
- Command (`run.sh` itself; the start time and its tolerance are not written here):
  ```bash
  START_UTC=... CLOCK_TOL=... REPORTS=0 walkthrough/oyster_bay/us/run.sh TS01_v4ks test-suite/clips/TS01.flac 2024-04-06
  ```

## Step timings

| Step | Time |
| --- | --- |
| pick | 2 min 14 s |
| extract | 0 min 00 s |
| pairs | 0 min 05 s |
| quiet | 0 min 12 s |
| score | 0 min 37 s |
| S2.pairs | 0 min 05 s |
| S2.quiet | 0 min 11 s |
| S2.score | 0 min 15 s |
| S3.pairs | 0 min 05 s |
| S3.quiet | 0 min 11 s |
| S3.score | 0 min 01 s |
| holdout | 0 min 12 s |
| traffic | 0 min 57 s |
| **total** | **5 min 05 s** |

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
| 1: E1 + E2 | 10 | 3 | 9 | 531 | 25 | 6 |
| 2: H1 + E2 | 4 | 1 | 4 | 258 | 11 | 0 |
| 3: E1 + H1 | 0 | 0 | 0 | – | – | – |

## Step 5: hold-out check (v3.1's rule, kept as a cross-check)

2 finalists, 1 named by the rule. **located**

## Step 6: traffic check (v4's verdict)

- 3 candidates from all searches, 2 distinct answers.
- Null of the best candidate's family (best Z of any of its candidates in each of the 271 other tiles of clock shifts, the candidates' own window being one tile; a tile counts only if it is the highest within 7 tiles either side, else 0): 12 tiles count, 99 % 7.7, max 10.7.
- Best candidate: search E1+E2, audio rank 1; 3 of 5 predicted passes found; Z 25.3, **family-wise p 0.0037** over 1 families of candidates (without each candidate's best pass: Z2 7.0, p 0.0037).
- p-values of the predicted passes, smallest first (no aircraft, time or distance is given here): 5.6e-12, 3.2e-03, 2.3e-02, 3.6e-01, 7.9e-01.
- At the best candidate, 0 of its nearest predicted passes have a stretch of audio that overlaps one of the candidate's own two search fly-overs. That audio chose the candidate, so it is masked at every clock shift alike, and those passes are tested on their clear part only. 4 pass(es) of the candidate's own two aircraft (usually the two fly-overs themselves among them) are not tested: their tracks were fitted together with the clock.
- Self-check of the null: 0 of 1 answers away from the best look lucky at their own clock (own-shift p of 0.05 or less). About 0.0 expected by luck (the sum of each answer's exact chance, 4.94 % on average), 1 allowed at 99.5 %; 0 at the floor of their own p (own tile above every other tile it keeps), about 0.0 expected, 0 allowed: **passed**. The check is weak on this run: with this few answers it would catch a leak of twice the nominal rate less than half the time. By search, each against its own bound at 99.50 % (part of the check: one search over its bound fails it; the pooled count alone passed): E1+E2: 0 of 1 (1 allowed; at the floor 0, 0 allowed).
- Step 3's selection effect. Step 3 dropped candidates with a nearby aircraft in a quiet stretch of the recording. Step 6 applies that check again for each candidate at the centre of every tile of clock shifts, from step 3's own samples at the pair's point and clock, and each candidate's own-shift p and the self-check count only the tiles it lets through. The family test does not, so it can still favour a wrong candidate's own clock, by up to 1 / (1 - v) per pass step 3 tested, v the share of the candidate's tiles the check removes. v by search (median, 90th percentile, max): E1+E2: 0.06, 0.10, 0.11; H1+E2: not applied; E1+H1: not applied. Candidates matched to their step 3 pair: 3 of step 4's (0 by the nearest point, 0 unmatched) and 0 of the second family; 0 wrongly matched (vetoed at their own clock) and left unvetoed.
- Final fit over 3 curves: spot moved 137 m, start time -1.79 s from step 4's.

## VERDICT

VERDICT: located

## Committed with this record

`walkthrough/oyster_bay/us/recordings/TS01_v4ks/` (the picker's fly-over fits, traces and configs). Not committed: the result file with the answer's coordinates and start time, the table of predicted passes, logs, gradings, slide decks, trace reports, maps and spectrograms (kept outside git).
