# TS11 to TS20 on pipeline v3.3, blind (audio and UTC date only)

One batch, run once, ungraded. The records were committed before anyone graded them, so nothing here says whether an answer is right. Each clip's own record is in `../<clip>_pipeline-v3.3/`.

- Code: `25905e47887796b049e289ed5ffeca00de318a26` (the last commit of PR 41, merged into main during the batch)
- Batch: 2026-12-22T04:16:46+00:00 to 2026-12-22T05:18:06+00:00, 61 minutes, up to two clips at a time on 4 cores and 15 GB
- Guard: `blind_check.sh --allow-known-history`, 0 failures (`guard.txt`)

| Clip | Fly-overs kept | Result line | Minutes | Peak GB |
| --- | --- | --- | --- | --- |
| TS11 | 6 | located: 32.55397, -97.08899, recording started 2024-04-06 17:21:25 UTC (the flights match the sound, and another fly-over confirms the place) [2 of the searches left out to stay within the run limit] | 14.3 | 3.35 |
| TS12 | 6 | ambiguous: one place fits best, but the match could be luck (best guess 29.04099, -80.99432) [4 of the searches left out to stay within the run limit] | 13.1 | 2.31 |
| TS13 | 3 | ambiguous: 2 places fit equally well (33.60900, -117.39888; 33.87988, -117.29622) | 10.9 | 2.21 |
| TS14 | 5 | ambiguous: one place fits best, but the match could be luck (best guess 29.08013, -81.34980) [4 of the searches left out to stay within the run limit] | 26.3 | 3.4 |
| TS15 | 2 | located: 32.96589, -97.23367, recording started 2024-04-06 12:51:03 UTC (the best match by sound alone; no third fly-over confirms it) | 9.8 | 2.06 |
| TS16 | 4 | ambiguous: 2 places fit equally well (28.68094, -81.71490; 35.00313, -120.47329) | 9.3 | 3.18 |
| TS17 | 2 | not located: only two fly-overs to go by, and no pair of flights clearly fits best | 7.0 | 2.4 |
| TS18 | 0 | not located: too few usable fly-overs (the sound holds 0, and the search needs 2) | 1.3 | 1.11 |
| TS19 | 2 | not located: only two fly-overs to go by, and no pair of flights clearly fits best | 15.8 | 2.7 |
| TS20 | 3 | not located: too many flights to search (2,795,501 spots to compare with the sound, a predicted 26 minutes; the limit is 25) | 5.8 | 2.31 |

`results.json` is in the format `test-suite/tools/grade.py` reads. It holds the best candidate of every clip that has one, also where the verdict isn't `located`, so read each place with its verdict. `summary.json` is the runner's own summary.

The maps in the run reports had no background, because the cloud container can't reach the map tile server. That changes no result.
