# TS20 on pipeline v3.3, blind (audio and UTC date only)

A blind run: the pipeline got the audio, its UTC date and nothing else. This record was committed before anyone graded it. It makes no claim about whether the answer is right.

## Result

`not located: too many flights to search (2,795,501 spots to compare with the sound, a predicted 26 minutes; the limit is 25)`

- Verdict as step 5 (or the step that ended the run) wrote it: `not located: too many flights to search (2,795,501 spots to compare with the sound, a predicted 26 minutes; the limit is 25)`
- No candidate place was written.
- Fly-overs the picker kept: 3
- Searches made: 0; predicted 8.0 of 25 minutes

## How it was run

- Code: `25905e47887796b049e289ed5ffeca00de318a26` (pipeline v3.3, the last commit of PR 41, merged into main during the batch). Nothing was changed or tuned during or after the batch, and each clip ran once.
- Command: `python3 test-suite/tools/run_blind.py --allow-known-history`, which ran `./locate test-suite/clips/TS20.flac 2024-04-06 --name TS20_v33` with `FROZEN=1`.
- Guard: `blind_check: ok`, with 3 warnings allowed by the flag (TS01 to TS10's old answers in git history, and a shallow clone).
- Clip SHA-256: `4b7d55aca4e6ff0d14853a4350d0557c17233c2dd4136c55b51e429082bfbbf5`
- Machine: cloud container, 4 cores, 15 GB. Python 3.13.18, numpy 2.5.5, scipy 1.18.1, numba 0.68.1, matplotlib 3.11.2. Up to two clips ran at the same time, so the wall times are longer than a clip on its own.

## Time

| Step | Seconds | Status |
| --- | --- | --- |
| pick | 92 | ok |
| extract.download | 0 | part |
| extract.extract | 0 | part |
| extract | 1 | ok |
| pairs | 140 | ok |
| quiet | 109 | ok |
| score | 1 | ok |
| **whole run** | **346** | exit 0 |

Peak memory of the whole process tree: 2.31 GB.

## Files

- `result.json`: the outcome and the best candidate
- `steps/`: what the steps wrote, unedited. `holdout.json` is step 5's full output with every candidate; `ranked.json` is step 4's; `S<k>/` are the later searches
- `picks/`: the fly-overs the picker kept, with their fits
- `logs/`: every step's log
