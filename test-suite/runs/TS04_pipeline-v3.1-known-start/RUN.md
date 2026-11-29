# TS04 on pipeline v3.1, known start (dev run, not blind)

**This is a known-start development evaluation, not a blind test.** The run was given one piece of answer-key
information: the clip's true recording start time, ±3 s (`true_start_utc` from the answer key, read with a
one-liner that printed nothing else). Running and grading it uses TS04 up as a blind clip: after this run
TS01-TS10 are all development data. The guard ran with `--allow-known-history` (TS01-TS10's answers are in git
history, unencrypted; see REPO_MAP.md, "History decision").

- Code: `main` at `06de84a` (contains pipeline v3.1, PR #8 merge `9a4cbfc`); pipeline frozen, same settings for
  every clip TS02-TS10, each clip run once, no tuning between clips.
- Machine: 4 CPUs (nproc 4), 15 GB RAM (free -g), 60 GB free on / (df -h ~), Python 3.13.18; numpy 2.5.3, scipy 1.18.1, matplotlib 3.11.2, pillow 13.0.0; ffmpeg and git-lfs 3.4.1 already installed (cloud container)
- Guard: `test-suite/tools/blind_check.sh --allow-known-history` → `0 failure(s), 2 warning(s)`, `ok` (27 of 31
  answer blobs and 5 commits reachable from refs, allowed by the flag); run once before the key was copied out.
- Command (from `walkthrough/oyster_bay/us`, `WALK_DATA=~/walk-data`):
  ```bash
  START_UTC=<true start from the key, ±3 s> CLOCK_TOL=3 ./run.sh TS04_v31ks "$(git rev-parse --show-toplevel)/test-suite/clips/TS04.flac" 2024-04-06
  ```
  No answer-key argument.

## Step timings

| Step | Time |
| --- | --- |
| pick (stopped here) | 1 min 27 s |
| **total** | **1 min 27 s** |



## Counts

- Picker: 25 detections tried, **1 fly-overs kept**: 0 search + 0 hold-out(s).

| Search | Flight pairs (step 2) | of which strips | Quiet check survivors (step 3) | Spots | Fine hypotheses | Reproduce traced curves | Step-4 margin over next pair |
| --- | --- | --- | --- | --- | --- | --- | --- |
| primary (E1 + E2) | - | - | - | - | - | - | - |

Step 5: -. No finalists, no
hold-out checks (no hold-outs were picked), so no luck rates or E[others].

## VERDICT

VERDICT: not located: only 1 usable fly-over(s): two are needed to search without a known clock (the picker stops; no search runs)

## Committed with this record

Nothing else: the picker stopped before writing `recordings/TS04_v31ks/`. Not committed: result.json, logs, gradings, slide decks, trace
reports, maps, spectrograms (kept outside git).

## Checksums

```
e91d3732fd90cba27722fdbf9ab52c6d4cdeee13c449bb4d574e50c3c8171e2d  result.json (review/TS04/, not committed)
67782b7d53f560aee367ec8a72ad56f68724d2c9213eaadb0d6f073a70571d68  TS04_v31ks.pick.log
c2067578ce2a12d6bdb56700b75147cc7a087246760998d93493b182a49e3dbe  TS04_v31ks.run.log
```

## Deviations

No code changes. The picker kept 1 fly-over and stopped by design (`pick_events.py` needs two, also with a given clock), so `run.sh` exited after the pick step: steps 1-5, the trace report and the slide deck did not run, and `recordings/TS04_v31ks/` was left empty. result.json has no candidate (null lat/lon).
