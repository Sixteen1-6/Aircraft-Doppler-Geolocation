# TS03 on pipeline v3.1, known start (dev run, not blind)

**This is a known-start development evaluation, not a blind test.** The run was given one piece of answer-key
information: the clip's true recording start time, ±3 s (`true_start_utc` from the answer key, read with a
one-liner that printed nothing else). Running and grading it uses TS03 up as a blind clip: after this run
TS01-TS10 are all development data. The guard ran with `--allow-known-history` (TS01-TS10's answers are in git
history, unencrypted; see REPO_MAP.md, "History decision").

- Code: `main` at `06de84a` (contains pipeline v3.1, PR #8 merge `9a4cbfc`); pipeline frozen, same settings for
  every clip TS02-TS10, each clip run once, no tuning between clips.
- Machine: 4 CPUs (nproc 4), 15 GB RAM (free -g), 60 GB free on / (df -h ~), Python 3.13.18; numpy 2.5.3, scipy 1.18.1, matplotlib 3.11.2, pillow 13.0.0; ffmpeg and git-lfs 3.4.1 already installed (cloud container)
- Guard: `test-suite/tools/blind_check.sh --allow-known-history` → `0 failure(s), 2 warning(s)`, `ok` (27 of 31
  answer blobs and 5 commits reachable from refs, allowed by the flag); run once before the key was copied out.
- Command (from `walkthrough/oyster_bay/us`, `WALK_DATA=~/walk-data`):
  ```bash
  START_UTC=<true start from the key, ±3 s> CLOCK_TOL=3 ./run.sh TS03_v31ks "$(git rev-parse --show-toplevel)/test-suite/clips/TS03.flac" 2024-04-06
  ```
  No answer-key argument.

## Step timings

| Step | Time |
| --- | --- |
| pick | 1 min 28 s |
| extract | 0 min 01 s |
| pairs | 0 min 15 s |
| quiet | 0 min 21 s |
| score | 0 min 16 s |
| holdout | 0 min 01 s |
| trace (stopped here) | 0 min 13 s |
| **total** | **2 min 35 s** |



## Counts

- Picker: 20 detections tried, **2 fly-overs kept**: 2 search + 0 hold-out(s).

| Search | Flight pairs (step 2) | of which strips | Quiet check survivors (step 3) | Spots | Fine hypotheses | Reproduce traced curves | Step-4 margin over next pair |
| --- | --- | --- | --- | --- | --- | --- | --- |
| primary (E1 + E2) | 2 | 2 | 1 | 20 | 3 | 0 | - |

Step 5: search 1: 0 of 0 consistent hypotheses start within 7 s of the given clock; search 1 (E1 + E2): 0 finalists. No finalists, no
hold-out checks (no hold-outs were picked), so no luck rates or E[others].

## VERDICT

VERDICT: not located: no candidate reproduces the traced curves

## Committed with this record

`walkthrough/oyster_bay/us/recordings/TS03_v31ks/` (the picker's fly-over fits, traces and config). The `clock` entry was
removed from its `config.json` before committing, because `given` and
`rec_start_utc` are the answer key's start time. Not committed: result.json, logs, gradings, slide decks, trace
reports, maps, spectrograms (kept outside git).

## Checksums

```
dc267fdf3a1a989f2cc32bb677dbba6e5c1a4cce54755d345199ceaf3bad8eaa  result.json (review/TS03/, not committed)
c8ed70ed536c662186698ae856dfa08de7825a7a39fd1e60b7061ec535b4b7bd  TS03_v31ks.extract.log
aa1f7c3d51bf7c6698480fa7b415a1963ad4e6ebd946db61ca4a9ae5f61c8742  TS03_v31ks.holdout.log
5671e501310475c6cee18f6ba3c465b69e59a3e4017dedec6a919370ba44ed9d  TS03_v31ks.pairs.log
38ce438483a6ac22d1014e97986d00ede593d04e19a8dea7a2a4cf65b068043a  TS03_v31ks.pick.log
b6d7113a00be9039b7b8b6a7585af9bacbfa59bb10ddaadf523cc230e0378261  TS03_v31ks.quiet.log
00b42d51e6ec1e2a30ed391059d481e47d87ddfc194454b2ffa13df5bdadb984  TS03_v31ks.run.log
7e12a29249407ce981778376ca3495f1007a86d47b9c82e0cd00cce8aefa4bd5  TS03_v31ks.score.log
dcf2d58361f741ecbcdc979371e296e9d7e4f6c130ef6d845b1c870dee7ed95d  TS03_v31ks.trace.log
```

## Deviations

No code changes. After step 5 had printed the verdict, `trace_report.py` stopped with `FileNotFoundError` on `holdout.json`: step 5 returns without writing `holdout.json` when no candidate reproduces the traced curves, so `run.sh` exited and the trace report and slide deck were not built for this clip. This happens after the verdict and cannot change it; it was not fixed (reports are not committed). result.json takes the primary search's top step-4 candidate from `ranked.json` (it failed the trace check), since there is no `holdout.json`.
