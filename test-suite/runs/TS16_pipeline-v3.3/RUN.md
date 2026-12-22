# TS16 on pipeline v3.3, blind (audio and UTC date only)

A blind run: the pipeline got the audio, its UTC date and nothing else. This record was committed before anyone graded it. It makes no claim about whether the answer is right.

## Result

`ambiguous: 2 places fit equally well (28.68094, -81.71490; 35.00313, -120.47329)`

- Verdict as step 5 (or the step that ended the run) wrote it: `ambiguous: 2 candidates have the same hold-out evidence`
- Best candidate, for the grader: 28.68094, -81.71490, recording start 2024-04-06T20:41:07Z (taken from: step 5 finalist). Read it with the verdict: only a `located` verdict claims a place.
- Fly-overs the picker kept: 4
- Searches made: 1; predicted 18.0 of 25 minutes

## How it was run

- Code: `25905e47887796b049e289ed5ffeca00de318a26` (pipeline v3.3, the last commit of PR 41, merged into main during the batch). Nothing was changed or tuned during or after the batch, and each clip ran once.
- Command: `python3 test-suite/tools/run_blind.py --allow-known-history`, which ran `./locate test-suite/clips/TS16.flac 2024-04-06 --name TS16_v33` with `FROZEN=1`.
- Guard: `blind_check: ok`, with 3 warnings allowed by the flag (TS01 to TS10's old answers in git history, and a shallow clone).
- Clip SHA-256: `b3d64ac4d43f62bcd863dc609b1d6ce0e6001081e6391093fcef6d74d62fbfca`
- Machine: cloud container, 4 cores, 15 GB. Python 3.13.18, numpy 2.5.5, scipy 1.18.1, numba 0.68.1, matplotlib 3.11.2. Up to two clips ran at the same time, so the wall times are longer than a clip on its own.

## Time

| Step | Seconds | Status |
| --- | --- | --- |
| pick | 84 | ok |
| extract.download | 0 | part |
| extract.extract | 0 | part |
| extract | 0 | ok |
| pairs | 30 | ok |
| quiet | 33 | ok |
| score | 296 | ok |
| holdout | 10 | ok |
| trace | 28 | ok |
| slides | 72 | ok |
| **whole run** | **556** | exit 0 |

Peak memory of the whole process tree: 3.18 GB.

## Files

- `result.json`: the outcome and the best candidate
- `steps/`: what the steps wrote, unedited. `holdout.json` is step 5's full output with every candidate; `ranked.json` is step 4's; `S<k>/` are the later searches
- `picks/`: the fly-overs the picker kept, with their fits
- `logs/`: every step's log
