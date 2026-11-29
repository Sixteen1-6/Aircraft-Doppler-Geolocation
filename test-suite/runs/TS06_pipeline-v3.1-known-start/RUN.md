# TS06 on pipeline v3.1, known start (dev run, not blind)

**This is a known-start development evaluation, not a blind test.** The run was given one piece of answer-key
information: the clip's true recording start time, ±3 s (`true_start_utc` from the answer key, read with a
one-liner that printed nothing else). Running and grading it uses TS06 up as a blind clip: after this run
TS01-TS10 are all development data. The guard ran with `--allow-known-history` (TS01-TS10's answers are in git
history, unencrypted; see REPO_MAP.md, "History decision").

- Code: `main` at `06de84a` (contains pipeline v3.1, PR #8 merge `9a4cbfc`); pipeline frozen, same settings for
  every clip TS02-TS10, each clip run once, no tuning between clips.
- Machine: 4 CPUs (nproc 4), 15 GB RAM (free -g), 60 GB free on / (df -h ~), Python 3.13.18; numpy 2.5.3, scipy 1.18.1, matplotlib 3.11.2, pillow 13.0.0; ffmpeg and git-lfs 3.4.1 already installed (cloud container)
- Guard: `test-suite/tools/blind_check.sh --allow-known-history` → `0 failure(s), 2 warning(s)`, `ok` (27 of 31
  answer blobs and 5 commits reachable from refs, allowed by the flag); run once before the key was copied out.
- Command (from `walkthrough/oyster_bay/us`, `WALK_DATA=~/walk-data`):
  ```bash
  START_UTC=<true start from the key, ±3 s> CLOCK_TOL=3 ./run.sh TS06_v31ks "$(git rev-parse --show-toplevel)/test-suite/clips/TS06.flac" 2024-04-06
  ```
  No answer-key argument.

## Step timings

| Step | Time |
| --- | --- |
| pick | 1 min 27 s |
| extract | 0 min 00 s |
| pairs | 0 min 16 s |
| quiet | 0 min 21 s |
| score | 1 min 41 s |
| holdout | 0 min 21 s |
| trace | 0 min 16 s |
| slides | 0 min 28 s |
| **total** | **4 min 50 s** |



## Counts

- Picker: 19 detections tried, **3 fly-overs kept**: 2 search + 1 hold-out(s); no extra searches (fewer than 5 fly-overs).

| Search | Flight pairs (step 2) | of which strips | Quiet check survivors (step 3) | Spots | Fine hypotheses | Reproduce traced curves | Step-4 margin over next pair |
| --- | --- | --- | --- | --- | --- | --- | --- |
| primary (E1 + E2) | 43 | 12 | 26 | 1500 | 49 | 8 | 6 % |

Step 5 (clock and hold-outs):
- search 1: 4 of 8 consistent hypotheses start within 7 s of the given clock
- search 1 (E1 + E2): 4 finalists

| Candidate | Search | Audio rank | Score | Hold-outs confirmed | Evidence | p_luck | Finalist |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | E1+E2 | 1 | 25.62 | 0/1 | 0.00 | 1.0000 |  |
| 2 | E1+E2 | 2 | 24.10 | 0/1 | 0.00 | 1.0000 |  |
| 3 | E1+E2 | 3 | 19.38 | 0/1 | 0.00 | 1.0000 |  |
| 4 | E1+E2 | 4 | 19.24 | 0/1 | 0.00 | 1.0000 |  |

- Luck rates (chance a random plane confirms a hold-out): H1 0.0123 (80 tries)
- Best p_luck 1.0000; E[others] (other answers expected to do as well by luck) **0.000**; audio margin #1 over #2 (primary) 5.9 %

## VERDICT

VERDICT: not located: no candidate confirms a hold-out

## Committed with this record

`walkthrough/oyster_bay/us/recordings/TS06_v31ks/` (the picker's fly-over fits, traces and config). The `clock` entry was
removed from its `config.json` before committing, because `given` and
`rec_start_utc` are the answer key's start time. Not committed: result.json, logs, gradings, slide decks, trace
reports, maps, spectrograms (kept outside git).

## Checksums

```
a82a5399392e11b78b0f34eb5775316cf06de9775b0e65036070b6d5a855ea66  result.json (review/TS06/, not committed)
c8ed70ed536c662186698ae856dfa08de7825a7a39fd1e60b7061ec535b4b7bd  TS06_v31ks.extract.log
42cdc59e7c734a5a88c4a1e80bf2176436ac7fc1ab0e4422ea60f019972fe073  TS06_v31ks.holdout.log
91c8e4c74666555dcedcbd7a2f81e6d3fd8e028e494d56c4f413a56ffffac654  TS06_v31ks.pairs.log
58c5365de677918d147828d04e98cfde5a5098c4017bdf7abadd7950fede8ab0  TS06_v31ks.pick.log
efa6185ae1f6cec04df81faab5c2e3d0bc1b0c7fb187863201bb0bdb35563c25  TS06_v31ks.quiet.log
64c03e1aa52751438c223dd783127b66ba0e6b9fd276c7c0f9b33eace36db969  TS06_v31ks.run.log
756f1f77b2fba369f7fc7060af3c80fafad23c76ce6a346b76f7e51d66e8936a  TS06_v31ks.score.log
533fe8231d0ceaf8e85b7d81ab54c4124f9199b848baf69e0cc642d291b62586  TS06_v31ks.slides.log
0cd9025bd7cef0fca3f3d86f66a425e1eaa264f86d7b7ec03eaf8e75ca390734  TS06_v31ks.trace.log
```

## Deviations

None.
