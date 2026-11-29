# TS03 on pipeline v4: audio and UTC date only

The pipeline was given the audio file and its UTC date (from `test-suite/clips.json`). No start time, no region, no answer key. This record is written from the run's own logs and outputs and reads no answer.

- Code: commit `8694a67` (branch `timestampaudioclipeval`), run from a clean checkout of that commit (the run recorded it as `719af26`: the same files, before the branch's commit messages were edited).
- Command (through `test-suite/tools/run_suite.sh`, which strips start-time and key variables from the environment):
  ```bash
  REPORTS=0 walkthrough/oyster_bay/us/run.sh TS03_v4 test-suite/clips/TS03.flac 2024-04-06
  ```

## Step timings

| Step | Time |
| --- | --- |
| extract | 0 min 00 s |
| traffic | 2 min 51 s |
| **total** | **2 min 51 s** |

(Only the steps of the last invocation are timed; steps finished earlier were skipped.)

## Picker

20 detection boxes; **5 fly-overs kept**.

| Fly-over | Heard closest (s into the clip) | Grade | Fitted speed | Fitted distance |
| --- | --- | --- | --- | --- |
| E1 | 92 | A | 95 m/s | 1224 m |
| H2 | 452 | B | 154 m/s | 1866 m |
| E2 | 796 | B | 106 m/s | 2622 m |
| H1 | 1780 | A | 53 m/s | 492 m |
| H3 | 2045 | B | 80 m/s | 715 m |

## Searches

| Search | Flight pairs (step 2) | of which strips | Quiet check survivors | Spots scored | Hypotheses | Reproduce the traced curves |
| --- | --- | --- | --- | --- | --- | --- |
| 1: E1 + E2 | 1627 | 555 | 973 | 54138 | 231 | 71 |
| 2: E1 + H1 | 1327 | 526 | 307 | 16102 | 269 | 80 |
| 3: E1 + H2 | 30 | 12 | 20 | 1320 | 48 | 10 |

## Step 5: hold-out check (v3.1's rule, kept as a cross-check)

58 finalists, 1 named by the rule. **located**

## Step 6: traffic check (v4's verdict)

- 304 candidates from all searches, 268 distinct answers.
- Null of the best candidate's family (best Z of any of its candidates in 272 other blocks of clock shifts): median 8.3, 99.5 % 14.1, max 15.2.
- Best candidate: search E1+H2, audio rank 1; 2 of 5 predicted passes found; Z 18.8, **family-wise p 0.0073** over 2 families of candidates (without each candidate's best pass: Z2 5.7, p 0.2491).
- Self-check: 16 of 241 other answers look lucky at their own clock (21 allowed).

Predicted passes at the best candidate (aircraft by type only):

| Heard closest (s into the clip) | Type | Distance | Pitch found | p | Found |
| --- | --- | --- | --- | --- | --- |
| 794 | BE35 | 2.2 km | 122 Hz | 1.9e-11 | yes |
| 846 | PC12 | 7.0 km | 254 Hz | 4.7e-02 | yes |
| 1125 | P28A | 2.9 km | 360 Hz | 1.5e-01 |  |
| 1544 | C72R | 7.1 km | 346 Hz | 6.0e-01 |  |
| 1778 | BE33 | 2.8 km | 228 Hz | 1.0e-01 |  |

## VERDICT

VERDICT: ambiguous: 2 different answers stand out from luck

## Committed with this record

`walkthrough/oyster_bay/us/recordings/TS03_v4/` (the picker's fly-over fits, traces and configs). Not committed: the result file with the answer's coordinates and start time, logs, gradings, slide decks, trace reports, maps and spectrograms (kept outside git).
