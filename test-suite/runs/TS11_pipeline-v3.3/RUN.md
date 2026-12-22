# TS11 on pipeline v3.3, blind (audio and UTC date only)

A blind run: the pipeline got the audio, its UTC date and nothing else. This record was committed before anyone graded it. It makes no claim about whether the answer is right.

## Result

`located: 32.55397, -97.08899, recording started 2024-04-06 17:21:25 UTC (the flights match the sound, and another fly-over confirms the place) [2 of the searches left out to stay within the run limit]`

- Verdict as step 5 (or the step that ended the run) wrote it: `located`
- Best candidate, for the grader: 32.55397, -97.08899, recording start 2024-04-06T17:21:25Z (taken from: step 5 finalist). Read it with the verdict: only a `located` verdict claims a place.
- Fly-overs the picker kept: 6
- Searches made: 4; predicted 19.3 of 25 minutes

## How it was run

- Code: `25905e47887796b049e289ed5ffeca00de318a26` (pipeline v3.3, the last commit of PR 41, merged into main during the batch). Nothing was changed or tuned during or after the batch, and each clip ran once.
- Command: `python3 test-suite/tools/run_blind.py --allow-known-history`, which ran `./locate test-suite/clips/TS11.flac 2024-04-06 --name TS11_v33` with `FROZEN=1`.
- Guard: `blind_check: ok`, with 3 warnings allowed by the flag (TS01 to TS10's old answers in git history, and a shallow clone).
- Clip SHA-256: `1003ba00c6be59216bb83a4e717d6da86fd3f4164859e316f92623c98bcaa304`
- Machine: cloud container, 4 cores, 15 GB. Python 3.13.18, numpy 2.5.5, scipy 1.18.1, numba 0.68.1, matplotlib 3.11.2. Up to two clips ran at the same time, so the wall times are longer than a clip on its own.

## Time

| Step | Seconds | Status |
| --- | --- | --- |
| pick | 86 | ok |
| extract.download | 11 | part |
| extract.extract | 34 | part |
| extract | 46 | ok |
| pairs | 40 | ok |
| quiet | 10 | ok |
| score | 59 | ok |
| S2.pairs | 17 | ok |
| S2.quiet | 10 | ok |
| S2.score | 73 | ok |
| S3.pairs | 18 | ok |
| S3.quiet | 15 | ok |
| S3.score | 186 | ok |
| S4.pairs | 9 | ok |
| S4.quiet | 8 | ok |
| S4.score | 47 | ok |
| S5.pairs | 53 | ok |
| S5.quiet | 48 | ok |
| S5.score | 1 | ok |
| holdout | 22 | ok |
| trace | 29 | ok |
| slides | 74 | ok |
| **whole run** | **856** | exit 0 |

Peak memory of the whole process tree: 3.35 GB.

## Files

- `result.json`: the outcome and the best candidate
- `steps/`: what the steps wrote, unedited. `holdout.json` is step 5's full output with every candidate; `ranked.json` is step 4's; `S<k>/` are the later searches
- `picks/`: the fly-overs the picker kept, with their fits
- `logs/`: every step's log
