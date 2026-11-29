# TS05 on pipeline v4-known-start: audio, UTC date and start time given (dev run, not blind)

Development run, not blind. TS05 was graded before v4 was written, and the session that wrote v4 held its answer (`walkthrough/oyster_bay/us/BLIND.md`, "v4"). The picker's rules were written from its grading. The run itself was given the audio, its UTC date (from `test-suite/clips.json`) and its start time (v3.1's clock option, the run's `START_UTC` and `CLOCK_TOL`), and no region and no answer-key file. **The start time is the clip's true start from the answer key, so this is a known-start development evaluation, not a blind test.** The committed copy of the picker's config leaves the given start time out. This record is written from the run's own logs and outputs and reads no answer.

- Guard: `run_suite.sh` does not call `test-suite/tools/blind_check.sh`, and no guard run is recorded for this run.
- Code, step by step. `run.sh` writes down the commit when a step starts; step 6 also stamps its own output.
  - pick, extract, pairs, quiet, score, S2.pairs, S2.quiet, S2.score, S3.pairs, S3.quiet, S3.score, holdout, traffic: commit `e750518`.
- Command (`run.sh` itself; the start time and its tolerance are not written here):
  ```bash
  START_UTC=... CLOCK_TOL=... REPORTS=0 walkthrough/oyster_bay/us/run.sh TS05_v4ks test-suite/clips/TS05.flac 2024-04-06
  ```

## Step timings

| Step | Time |
| --- | --- |
| pick | 2 min 12 s |
| extract | 0 min 00 s |
| pairs | 0 min 06 s |
| quiet | 0 min 12 s |
| score | 5 min 25 s |
| S2.pairs | 0 min 06 s |
| S2.quiet | 0 min 12 s |
| S2.score | 1 min 02 s |
| S3.pairs | 0 min 09 s |
| S3.quiet | 0 min 14 s |
| S3.score | 6 min 08 s |
| holdout | 0 min 16 s |
| traffic | 1 min 16 s |
| **total** | **17 min 18 s** |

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
| 1: E1 + E2 | 184 | 85 | 95 | 5013 | 228 | 32 |
| 2: E1 + H1 | 35 | 21 | 16 | 778 | 42 | 9 |
| 3: E1 + H2 | 218 | 104 | 218 | 10449 | 243 | 78 |

## Step 5: hold-out check (v3.1's rule, kept as a cross-check)

31 finalists, 1 named by the rule. **located**

## Step 6: traffic check (v4's verdict)

- 45 candidates from all searches, 35 distinct answers.
- Null of the best candidate's family (best Z of any of its candidates in each of the 271 other tiles of clock shifts, the candidates' own window being one tile; a tile counts only if it is the highest within 7 tiles either side, else 0): 18 tiles count, 99.5 % 13.3, max 14.8.
- Best candidate: search E1+E2, audio rank 7; 3 of 12 predicted passes found; Z 6.6, **family-wise p 1.0000** over 2 families of candidates (without each candidate's best pass: Z2 3.2, p 1.0000).
- p-values of the predicted passes, smallest first (no aircraft, time or distance is given here): 2.9e-04, 7.2e-03, 3.6e-02, 5.6e-02, 9.0e-02, 2.0e-01, 2.8e-01, 3.6e-01, 5.0e-01, 5.4e-01, 5.8e-01, 8.2e-01.
- At the best candidate, 5 of its nearest predicted passes have a stretch of audio that overlaps one of the candidate's own two search fly-overs. That audio chose the candidate, so it is masked at every clock shift alike, and those passes are tested on their clear part only. 2 pass(es) of the candidate's own two aircraft (usually the two fly-overs themselves among them) are not tested: their tracks were fitted together with the clock.
- Self-check of the null: 1 of 34 answers away from the best look lucky at their own clock (own-shift p of 0.05 or less). About 1.6 expected by luck (the sum of each answer's exact chance, 4.61 % on average), 5 allowed at 99.5 %; 0 at the floor of their own p (own tile above every other tile it keeps), about 0.1 expected, 2 allowed: **passed**. The check is weak on this run: with this few answers it would catch a leak of twice the nominal rate less than half the time. By search, each against its own bound at 99.83 % (part of the check: one search over its bound fails it; the pooled count alone passed): E1+E2: 1 of 9 (3 allowed; at the floor 0, 1 allowed); E1+H1: 0 of 3 (2 allowed; at the floor 0, 1 allowed); E1+H2: 0 of 22 (5 allowed; at the floor 0, 2 allowed).
- Step 3's selection effect. Step 3 dropped candidates with a nearby aircraft in a quiet stretch of the recording. Step 6 applies that check again for each candidate at the centre of every tile of clock shifts, from step 3's own samples at the pair's point and clock, and each candidate's own-shift p and the self-check count only the tiles it lets through. The family test does not, so it can still favour a wrong candidate's own clock, by up to 1 / (1 - v) per pass step 3 tested, v the share of the candidate's tiles the check removes. v by search (median, 90th percentile, max): E1+E2: 0.09, 0.28, 0.38; E1+H1: 0.44, 0.44, 0.44; E1+H2: 0.00, 0.00, 0.00. Candidates matched to their step 3 pair: 38 of step 4's (30 by the nearest point, 0 unmatched) and 7 of the second family; 0 wrongly matched (vetoed at their own clock) and left unvetoed.

## VERDICT

VERDICT: not located: no answer stands out from luck (family-wise p 1.00)

## Committed with this record

`walkthrough/oyster_bay/us/recordings/TS05_v4ks/` (the picker's fly-over fits, traces and configs). Not committed: the result file with the answer's coordinates and start time, the table of predicted passes, logs, gradings, slide decks, trace reports, maps and spectrograms (kept outside git).
