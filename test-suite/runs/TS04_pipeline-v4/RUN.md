# TS04 on pipeline v4: audio and UTC date only

The pipeline was given the audio file and its UTC date (from `test-suite/clips.json`). No start time, no region, no answer key. This record is written from the run's own logs and outputs and reads no answer.

- Code: commit `8694a67` (branch `timestampaudioclipeval`), run from a clean checkout of that commit (the run recorded it as `719af26`: the same files, before the branch's commit messages were edited).
- Command (through `test-suite/tools/run_suite.sh`, which strips start-time and key variables from the environment):
  ```bash
  REPORTS=0 walkthrough/oyster_bay/us/run.sh TS04_v4 test-suite/clips/TS04.flac 2024-04-06
  ```

## Step timings

| Step | Time |
| --- | --- |
| extract | 0 min 00 s |
| quiet | 0 min 36 s |
| score | 5 min 02 s |
| S2.pairs | 2 min 15 s |
| S2.quiet | 1 min 13 s |
| S2.score | 10 min 39 s |
| S3.pairs | 1 min 54 s |
| S3.quiet | 0 min 43 s |
| S3.score | 5 min 29 s |
| holdout | 0 min 36 s |
| traffic | 14 min 34 s |
| **total** | **43 min 01 s** |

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
- Null of the best candidate's family (best Z of any of its candidates in 272 other blocks of clock shifts): median 9.3, 99.5 % 14.7, max 14.9.
- Best candidate: search E1+H2, audio rank 26; 2 of 2 predicted passes found; Z 13.7, **family-wise p 0.0440** over 2 families of candidates (without each candidate's best pass: Z2 7.2, p 0.2564).
- Self-check: 154 of 2038 other answers look lucky at their own clock (125 allowed).
- Final fit over 3 curves: spot moved 9 m, start time -0.28 s from step 4's.

Predicted passes at the best candidate (aircraft by type only):

| Heard closest (s into the clip) | Type | Distance | Pitch found | p | Found |
| --- | --- | --- | --- | --- | --- |
| 762 | unknown type | 3.6 km | 57 Hz | 1.2e-04 | yes |
| 882 | unknown type | 2.9 km | 57 Hz | 7.2e-04 | yes |

## VERDICT

VERDICT: ambiguous: the best answer could be luck (family-wise p 0.044)

## Committed with this record

`walkthrough/oyster_bay/us/recordings/TS04_v4/` (the picker's fly-over fits, traces and configs). Not committed: the result file with the answer's coordinates and start time, logs, gradings, slide decks, trace reports, maps and spectrograms (kept outside git).
