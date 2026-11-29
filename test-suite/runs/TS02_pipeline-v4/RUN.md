# TS02 on pipeline v4: audio and UTC date only

The pipeline was given the audio file and its UTC date (from `test-suite/clips.json`). No start time, no region, no answer key. This record is written from the run's own logs and outputs and reads no answer.

- Code: commit `8694a67` (branch `timestampaudioclipeval`), run from a clean checkout of that commit (the run recorded it as `719af26`: the same files, before the branch's commit messages were edited).
- Command (through `test-suite/tools/run_suite.sh`, which strips start-time and key variables from the environment):
  ```bash
  REPORTS=0 walkthrough/oyster_bay/us/run.sh TS02_v4 test-suite/clips/TS02.flac 2024-04-06
  ```

## Step timings

| Step | Time |
| --- | --- |
| extract | 0 min 00 s |
| traffic | 11 min 26 s |
| **total** | **11 min 26 s** |

(Only the steps of the last invocation are timed; steps finished earlier were skipped.)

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
- Null of the best candidate's family (best Z of any of its candidates in 272 other blocks of clock shifts): median 15.4, 99.5 % 27.7, max 31.3.
- Best candidate: search H1+E2, audio rank 682; 2 of 6 predicted passes found; Z 21.4, **family-wise p 0.1685** over 2 families of candidates (without each candidate's best pass: Z2 9.8, p 0.0733).
- Self-check: 164 of 2166 other answers look lucky at their own clock (133 allowed).

Predicted passes at the best candidate (aircraft by type only):

| Heard closest (s into the clip) | Type | Distance | Pitch found | p | Found |
| --- | --- | --- | --- | --- | --- |
| 238 | C172 | 5.9 km | 327 Hz | 3.6e-01 |  |
| 1976 | S22T | 3.9 km | 114 Hz | 3.7e-12 | yes |
| 1999 | C72R | 7.2 km | 335 Hz | 2.1e-01 |  |
| 2032 | C172 | 5.3 km | 372 Hz | 2.2e-03 | yes |
| 2151 | BE36 | 9.0 km | 368 Hz | 8.6e-01 |  |
| 2182 | C172 | 7.2 km | 362 Hz | 3.9e-01 |  |

## VERDICT

VERDICT: not located: no answer stands out from luck (family-wise p 0.17)

## Committed with this record

`walkthrough/oyster_bay/us/recordings/TS02_v4/` (the picker's fly-over fits, traces and configs). Not committed: the result file with the answer's coordinates and start time, logs, gradings, slide decks, trace reports, maps and spectrograms (kept outside git).
