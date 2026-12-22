# TS12 on pipeline v3.3, blind (audio and UTC date only)

A blind run: the pipeline got the audio, its UTC date and nothing else. This record was committed before anyone graded it. It makes no claim about whether the answer is right.

## Result

`ambiguous: one place fits best, but the match could be luck (best guess 29.04099, -80.99432) [4 of the searches left out to stay within the run limit]`

- Verdict as step 5 (or the step that ended the run) wrote it: `ambiguous: the evidence could be luck (0.09 other finalists expected to reach it)`
- Best candidate, for the grader: 29.04099, -80.99432, recording start 2024-04-06T22:57:46Z (taken from: step 5 finalist). Read it with the verdict: only a `located` verdict claims a place.
- Fly-overs the picker kept: 6
- Searches made: 2; predicted 18.8 of 25 minutes

## How it was run

- Code: `25905e47887796b049e289ed5ffeca00de318a26` (pipeline v3.3, the last commit of PR 41, merged into main during the batch). Nothing was changed or tuned during or after the batch, and each clip ran once.
- Command: `python3 test-suite/tools/run_blind.py --allow-known-history`, which ran `./locate test-suite/clips/TS12.flac 2024-04-06 --name TS12_v33` with `FROZEN=1`.
- Guard: `blind_check: ok`, with 3 warnings allowed by the flag (TS01 to TS10's old answers in git history, and a shallow clone).
- Clip SHA-256: `977f28d0e8ab334cfeb708e162c5a1c55eebf9e34c67313f1b9ac0f45253e07c`
- Machine: cloud container, 4 cores, 15 GB. Python 3.13.18, numpy 2.5.5, scipy 1.18.1, numba 0.68.1, matplotlib 3.11.2. Up to two clips ran at the same time, so the wall times are longer than a clip on its own.

## Time

| Step | Seconds | Status |
| --- | --- | --- |
| pick | 80 | ok |
| extract.download | 0 | part |
| extract.extract | 0 | part |
| extract | 0 | ok |
| pairs | 23 | ok |
| quiet | 43 | ok |
| score | 135 | ok |
| S2.pairs | 48 | ok |
| S2.quiet | 59 | ok |
| S2.score | 188 | ok |
| S3.pairs | 31 | ok |
| S3.quiet | 57 | ok |
| S3.score | 1 | ok |
| holdout | 16 | ok |
| trace | 29 | ok |
| slides | 73 | ok |
| **whole run** | **786** | exit 0 |

Peak memory of the whole process tree: 2.31 GB.

## Files

- `result.json`: the outcome and the best candidate
- `steps/`: what the steps wrote, unedited. `holdout.json` is step 5's full output with every candidate; `ranked.json` is step 4's; `S<k>/` are the later searches
- `picks/`: the fly-overs the picker kept, with their fits
- `logs/`: every step's log
