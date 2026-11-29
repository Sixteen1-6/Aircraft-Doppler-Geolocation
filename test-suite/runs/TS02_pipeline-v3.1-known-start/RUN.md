# TS02 on pipeline v3.1, known start (dev run, not blind)

**This is a known-start development evaluation, not a blind test.** The run was given one piece of answer-key
information: the clip's true recording start time, ±3 s (`true_start_utc` from the answer key, read with a
one-liner that printed nothing else). Running and grading it uses TS02 up as a blind clip: after this run
TS01-TS10 are all development data. The guard ran with `--allow-known-history` (TS01-TS10's answers are in git
history, unencrypted; see REPO_MAP.md, "History decision").

- Code: `main` at `06de84a` (contains pipeline v3.1, PR #8 merge `9a4cbfc`); pipeline frozen, same settings for
  every clip TS02-TS10, each clip run once, no tuning between clips.
- Machine: 4 CPUs (nproc 4), 15 GB RAM (free -g), 60 GB free on / (df -h ~), Python 3.13.18; numpy 2.5.3, scipy 1.18.1, matplotlib 3.11.2, pillow 13.0.0; ffmpeg and git-lfs 3.4.1 already installed (cloud container)
- Guard: `test-suite/tools/blind_check.sh --allow-known-history` → `0 failure(s), 2 warning(s)`, `ok` (27 of 31
  answer blobs and 5 commits reachable from refs, allowed by the flag); run once before the key was copied out.
- Command (from `walkthrough/oyster_bay/us`, `WALK_DATA=~/walk-data`):
  ```bash
  START_UTC=<true start from the key, ±3 s> CLOCK_TOL=3 ./run.sh TS02_v31ks "$(git rev-parse --show-toplevel)/test-suite/clips/TS02.flac" 2024-04-06
  ```
  No answer-key argument.

## Step timings

| Step | Time |
| --- | --- |
| pick | 1 min 24 s |
| extract | 3 min 40 s |
| pairs | 0 min 16 s |
| quiet | 0 min 22 s |
| score | 2 min 02 s |
| holdout | 0 min 21 s |
| trace | 0 min 16 s |
| slides | 0 min 42 s |
| **total** | **9 min 03 s** |
(The first clip's extract step includes downloading the 2024-04-06 ADS-B day, terrain tiles and the type table.)

## Counts

- Picker: 7 detections tried, **3 fly-overs kept**: 2 search + 1 hold-out(s); no extra searches (fewer than 5 fly-overs).

| Search | Flight pairs (step 2) | of which strips | Quiet check survivors (step 3) | Spots | Fine hypotheses | Reproduce traced curves | Step-4 margin over next pair |
| --- | --- | --- | --- | --- | --- | --- | --- |
| primary (E1 + E2) | 44 | 14 | 36 | 2285 | 82 | 7 | 12 % |

Step 5 (clock and hold-outs):
- search 1: 2 of 7 consistent hypotheses start within 7 s of the given clock
- search 1 (E1 + E2): 2 finalists

| Candidate | Search | Audio rank | Score | Hold-outs confirmed | Evidence | p_luck | Finalist |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | E1+E2 | 1 | 16.25 | 1/1 (H1) | 1.92 | 0.1463 | yes |
| 2 | E1+E2 | 2 | 12.17 | 1/1 (H1, with pitch step) | 1.92 | 0.1463 | yes |

- Luck rates (chance a random plane confirms a hold-out): H1 0.1463 (40 tries)
- Best p_luck 0.1463; E[others] (other answers expected to do as well by luck) **0.146**; audio margin #1 over #2 (primary) 25.1 %

## VERDICT

VERDICT: ambiguous: 2 candidates have the same hold-out evidence

## Committed with this record

`walkthrough/oyster_bay/us/recordings/TS02_v31ks/` (the picker's fly-over fits, traces and config). The `clock` entry was
removed from its `config.json` before committing, because `given` and
`rec_start_utc` are the answer key's start time. Not committed: result.json, logs, gradings, slide decks, trace
reports, maps, spectrograms (kept outside git).

## Checksums

```
9c598297646195ceb6f8ca65df8141dd20bc22b84782b6f77467103a7820df05  result.json (review/TS02/, not committed)
f1eb3aa52fb86e403b602c70317bb8c725c4171c699fc5b69e0240edff670199  TS02_v31ks.extract.log
12c419e0d5e1dad11f2bf65dc23598089c96c85f5f33409f942d19c815351399  TS02_v31ks.holdout.log
d1bd2ca71c795b5a853c63cf072f93e6218ba87bd4f6cc2ae7653b93b120bd65  TS02_v31ks.pairs.log
6652996e24e64899942b7fad2910f7521f91287052775666f6bad7264b2b254b  TS02_v31ks.pick.log
34901ae3d56c6fc06e3e7e8ab1e42b42b81c0ae08122949a997e4910ed1c0abd  TS02_v31ks.quiet.log
21ebd63a968607182a12d0449c9f4e5715c96cf53bbdc51bc31fbff176739ea9  TS02_v31ks.run.log
6006e38a26624fe466b6a609a5eb302d5a8f2a6bd64506c0cf5ed3183a388ce6  TS02_v31ks.score.log
0d671ebd4d04dc57408c361adc8ef75ec7f3f10cb71e74bd9f783e2d254e8825  TS02_v31ks.slides.log
d1b5702864f7860cf96ac01404881d30d0a55bb129d3a249816a05b8540c167c  TS02_v31ks.trace.log
```

## Deviations

None.
