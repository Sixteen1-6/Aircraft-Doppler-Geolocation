# TS19 on pipeline v3.3, blind (audio and UTC date only)

A blind run: the pipeline got the audio, its UTC date and nothing else. This record was committed before anyone graded it. It makes no claim about whether the answer is right.

## Result

`not located: only two fly-overs to go by, and no pair of flights clearly fits best`

- Verdict as step 5 (or the step that ended the run) wrote it: `not located: no hold-out and audio margin < 10 %`
- Best candidate, for the grader: 33.40811, -112.80228, recording start 2024-04-06T21:15:48Z (taken from: step 5 best candidate (no finalist)). Read it with the verdict: only a `located` verdict claims a place.
- Fly-overs the picker kept: 2
- Searches made: 1; predicted 16.0 of 25 minutes

## How it was run

- Code: `25905e47887796b049e289ed5ffeca00de318a26` (pipeline v3.3, the last commit of PR 41, merged into main during the batch). Nothing was changed or tuned during or after the batch, and each clip ran once.
- Command: `python3 test-suite/tools/run_blind.py --allow-known-history`, which ran `./locate test-suite/clips/TS19.flac 2024-04-06 --name TS19_v33` with `FROZEN=1`.
- Guard: `blind_check: ok`, with 3 warnings allowed by the flag (TS01 to TS10's old answers in git history, and a shallow clone).
- Clip SHA-256: `c57bd1d9de07c9797ac6c01215252d3f1156662e933fe98a0d9e79fd29af724f`
- Machine: cloud container, 4 cores, 15 GB. Python 3.13.18, numpy 2.5.5, scipy 1.18.1, numba 0.68.1, matplotlib 3.11.2. Up to two clips ran at the same time, so the wall times are longer than a clip on its own.

## Time

| Step | Seconds | Status |
| --- | --- | --- |
| pick | 84 | ok |
| extract.download | 0 | part |
| extract.extract | 0 | part |
| extract | 0 | ok |
| pairs | 33 | ok |
| quiet | 21 | ok |
| score | 700 | ok |
| holdout | 7 | ok |
| trace | 27 | ok |
| slides | 71 | ok |
| **whole run** | **946** | exit 0 |

Peak memory of the whole process tree: 2.7 GB.

## Files

- `result.json`: the outcome and the best candidate
- `steps/`: what the steps wrote, unedited. `holdout.json` is step 5's full output with every candidate; `ranked.json` is step 4's; `S<k>/` are the later searches
- `picks/`: the fly-overs the picker kept, with their fits
- `logs/`: every step's log
