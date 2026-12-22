# TS15 on pipeline v3.3, blind (audio and UTC date only)

A blind run: the pipeline got the audio, its UTC date and nothing else. This record was committed before anyone graded it. It makes no claim about whether the answer is right.

## Result

`located: 32.96589, -97.23367, recording started 2024-04-06 12:51:03 UTC (the best match by sound alone; no third fly-over confirms it)`

- Verdict as step 5 (or the step that ended the run) wrote it: `located (audio only)`
- Best candidate, for the grader: 32.96589, -97.23367, recording start 2024-04-06T12:51:03Z (taken from: step 5 finalist). Read it with the verdict: only a `located` verdict claims a place.
- Fly-overs the picker kept: 2
- Searches made: 1; predicted 12.2 of 25 minutes

## How it was run

- Code: `25905e47887796b049e289ed5ffeca00de318a26` (pipeline v3.3, the last commit of PR 41, merged into main during the batch). Nothing was changed or tuned during or after the batch, and each clip ran once.
- Command: `python3 test-suite/tools/run_blind.py --allow-known-history`, which ran `./locate test-suite/clips/TS15.flac 2024-04-06 --name TS15_v33` with `FROZEN=1`.
- Guard: `blind_check: ok`, with 3 warnings allowed by the flag (TS01 to TS10's old answers in git history, and a shallow clone).
- Clip SHA-256: `8e4b5c5f28993d5771555ec27805ed833a189b58a982dfe22a88b1c7220c03fa`
- Machine: cloud container, 4 cores, 15 GB. Python 3.13.18, numpy 2.5.5, scipy 1.18.1, numba 0.68.1, matplotlib 3.11.2. Up to two clips ran at the same time, so the wall times are longer than a clip on its own.

## Time

| Step | Seconds | Status |
| --- | --- | --- |
| pick | 90 | ok |
| extract.download | 0 | part |
| extract.extract | 0 | part |
| extract | 1 | ok |
| pairs | 48 | ok |
| quiet | 20 | ok |
| score | 315 | ok |
| holdout | 9 | ok |
| trace | 28 | ok |
| slides | 72 | ok |
| **whole run** | **586** | exit 0 |

Peak memory of the whole process tree: 2.06 GB.

## Files

- `result.json`: the outcome and the best candidate
- `steps/`: what the steps wrote, unedited. `holdout.json` is step 5's full output with every candidate; `ranked.json` is step 4's; `S<k>/` are the later searches
- `picks/`: the fly-overs the picker kept, with their fits
- `logs/`: every step's log
