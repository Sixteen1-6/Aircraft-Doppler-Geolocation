# TS01 on pipeline v4: audio and UTC date only

The pipeline was given the audio file and its UTC date (from `test-suite/clips.json`). No start time, no region, no answer key. This record is written from the run's own logs and outputs and reads no answer.

- Code: commit `8694a67` (branch `timestampaudioclipeval`), run from a clean checkout of that commit (the run recorded it as `719af26`: the same files, before the branch's commit messages were edited).
- Command (through `test-suite/tools/run_suite.sh`, which strips start-time and key variables from the environment):
  ```bash
  REPORTS=0 walkthrough/oyster_bay/us/run.sh TS01_v4 test-suite/clips/TS01.flac 2024-04-06
  ```

## Step timings

| Step | Time |
| --- | --- |
| extract | 0 min 01 s |
| traffic | 9 min 16 s |
| **total** | **9 min 17 s** |

(Only the steps of the last invocation are timed; steps finished earlier were skipped.)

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

- 1364 candidates from all searches, 1280 distinct answers.
- Null of the best candidate's family (best Z of any of its candidates in 272 other blocks of clock shifts): median 12.8, 99.5 % 23.8, max 24.3.
- Best candidate: search E1+E2, audio rank 12; 4 of 7 predicted passes found; Z 37.9, **family-wise p 0.0073** over 2 families of candidates (without each candidate's best pass: Z2 17.5, p 0.0073).
- Self-check: 76 of 1208 other answers look lucky at their own clock (79 allowed).
- Final fit over 4 curves: spot moved 71 m, start time -0.59 s from step 4's.

Predicted passes at the best candidate (aircraft by type only):

| Heard closest (s into the clip) | Type | Distance | Pitch found | p | Found |
| --- | --- | --- | --- | --- | --- |
| 32 | C82T | 5.5 km | 327 Hz | 1.6e-02 | yes |
| 237 | C82T | 5.5 km | 308 Hz | 3.0e-01 |  |
| 662 | C172 | 8.4 km | 376 Hz | 7.0e-01 |  |
| 733 | BE36 | 5.9 km | 116 Hz | 1.0e-12 | yes |
| 1807 | DA40 | 9.7 km | 264 Hz | 1.7e-01 |  |
| 1922 | C172 | 0.9 km | 78 Hz | 2.8e-03 | yes |
| 2160 | DA40 | 1.9 km | 280 Hz | 9.1e-08 | yes |

## VERDICT

VERDICT: located

## Committed with this record

`walkthrough/oyster_bay/us/recordings/TS01_v4/` (the picker's fly-over fits, traces and configs). Not committed: the result file with the answer's coordinates and start time, logs, gradings, slide decks, trace reports, maps and spectrograms (kept outside git).
