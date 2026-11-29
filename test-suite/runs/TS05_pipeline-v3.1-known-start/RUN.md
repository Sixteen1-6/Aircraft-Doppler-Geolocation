# TS05 on pipeline v3.1, known start (dev run, not blind)

**This is a known-start development evaluation, not a blind test.** The run was given one piece of answer-key
information: the clip's true recording start time, ±3 s (`true_start_utc` from the answer key, read with a
one-liner that printed nothing else). Running and grading it uses TS05 up as a blind clip: after this run
TS01-TS10 are all development data. The guard ran with `--allow-known-history` (TS01-TS10's answers are in git
history, unencrypted; see REPO_MAP.md, "History decision").

- Code: `main` at `06de84a` (contains pipeline v3.1, PR #8 merge `9a4cbfc`); pipeline frozen, same settings for
  every clip TS02-TS10, each clip run once, no tuning between clips.
- Machine: 4 CPUs (nproc 4), 15 GB RAM (free -g), 60 GB free on / (df -h ~), Python 3.13.18; numpy 2.5.3, scipy 1.18.1, matplotlib 3.11.2, pillow 13.0.0; ffmpeg and git-lfs 3.4.1 already installed (cloud container)
- Guard: `test-suite/tools/blind_check.sh --allow-known-history` → `0 failure(s), 2 warning(s)`, `ok` (27 of 31
  answer blobs and 5 commits reachable from refs, allowed by the flag); run once before the key was copied out.
- Command (from `walkthrough/oyster_bay/us`, `WALK_DATA=~/walk-data`):
  ```bash
  START_UTC=<true start from the key, ±3 s> CLOCK_TOL=3 ./run.sh TS05_v31ks "$(git rev-parse --show-toplevel)/test-suite/clips/TS05.flac" 2024-04-06
  ```
  No answer-key argument.

## Step timings

| Step | Time |
| --- | --- |
| pick | 1 min 32 s |
| extract | 0 min 00 s |
| pairs | 0 min 19 s |
| quiet | 0 min 21 s |
| score | 4 min 22 s |
| holdout | 0 min 20 s |
| trace | 0 min 16 s |
| slides | 0 min 28 s |
| **total** | **7 min 38 s** |



## Counts

- Picker: 25 detections tried, **3 fly-overs kept**: 2 search + 1 hold-out(s); no extra searches (fewer than 5 fly-overs).

| Search | Flight pairs (step 2) | of which strips | Quiet check survivors (step 3) | Spots | Fine hypotheses | Reproduce traced curves | Step-4 margin over next pair |
| --- | --- | --- | --- | --- | --- | --- | --- |
| primary (E1 + E2) | 184 | 85 | 95 | 5013 | 228 | 32 | 2 % |

Step 5 (clock and hold-outs):
- search 1: 14 of 32 consistent hypotheses start within 7 s of the given clock
- search 1 (E1 + E2): 10 finalists

| Candidate | Search | Audio rank | Score | Hold-outs confirmed | Evidence | p_luck | Finalist |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | E1+E2 | 1 | 9.79 | 0/1 | 0.00 | 1.0000 |  |
| 2 | E1+E2 | 2 | 8.98 | 0/1 | 0.00 | 1.0000 |  |
| 3 | E1+E2 | 3 | 8.95 | 0/1 | 0.00 | 1.0000 |  |
| 4 | E1+E2 | 4 | 8.75 | 0/1 | 0.00 | 1.0000 |  |
| 5 | E1+E2 | 5 | 8.67 | 0/1 | 0.00 | 1.0000 |  |
| 6 | E1+E2 | 6 | 8.62 | 0/1 | 0.00 | 1.0000 |  |
| 7 | E1+E2 | 7 | 8.51 | 0/1 | 0.00 | 1.0000 |  |
| 8 | E1+E2 | 8 | 8.23 | 0/1 | 0.00 | 1.0000 |  |
| 9 | E1+E2 | 9 | 8.20 | 0/1 | 0.00 | 1.0000 |  |
| 10 | E1+E2 | 10 | 6.95 | 0/1 | 0.00 | 1.0000 |  |

- Luck rates (chance a random plane confirms a hold-out): H1 0.0746 (200 tries)
- Best p_luck 1.0000; E[others] (other answers expected to do as well by luck) **0.000**; audio margin #1 over #2 (primary) 8.3 %

## VERDICT

VERDICT: not located: no candidate confirms a hold-out

## Committed with this record

`walkthrough/oyster_bay/us/recordings/TS05_v31ks/` (the picker's fly-over fits, traces and config). The `clock` entry was
removed from its `config.json` before committing, because `given` and
`rec_start_utc` are the answer key's start time. Not committed: result.json, logs, gradings, slide decks, trace
reports, maps, spectrograms (kept outside git).

## Checksums

```
1481a60b50578e7b3fd1385785bc34833b03bacb6f9c0cd5f0021302ff489c5e  result.json (review/TS05/, not committed)
c8ed70ed536c662186698ae856dfa08de7825a7a39fd1e60b7061ec535b4b7bd  TS05_v31ks.extract.log
ba6a5110fe1184c4ec8afa93f1fafc269a8be3624fba87af3d45d6681f34f00a  TS05_v31ks.holdout.log
e730e8dec84ff5d11e91657300079b07769de49c1407c196ceb2270127da819e  TS05_v31ks.pairs.log
805bdbfb68fb258485396a63397be74c683be0b3b4a1a77c8275d4acd35e8307  TS05_v31ks.pick.log
9000422289073b83dacb683c34d3f8ab13c552258c77505989384b93e59967ed  TS05_v31ks.quiet.log
a3b03d75efa59333c609f56608faefea19f41c782e74e34e9d9f698f9f4d061d  TS05_v31ks.run.log
7c8fb0ac07a12eb1a175b31e3c2f811fd466028da1ff45417cf5b6b711b576ef  TS05_v31ks.score.log
b0d4984efefc2b3daf1483a769a873ac9b3289b6577544cdae4d6965d38cf990  TS05_v31ks.slides.log
2ac65a982173b77aeaef4ce16fe53e1f4d940a1323e4a6222bae1c4463d9b568  TS05_v31ks.trace.log
```

## Deviations

None.
