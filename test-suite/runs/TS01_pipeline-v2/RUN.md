# TS01, pipeline v2: blind run record

The verdict was written before any grading. **test-suite/answers/ was never opened, listed, searched or
shown (in the working tree or in git history), and neither was test-suite/README.md.** Both were hidden
with sparse checkout before anything else ran. No web search or Zenodo/Eclipse Soundscapes lookup was made,
test-suite/tools/build/ was not read, and test-suite/tools/grade.py was not run.

**VERDICT: not located: no candidate confirms a hold-out**

The top candidate is put in `result.json` as instructed: 32.427569, -111.152664, recording start
2024-04-06T17:07:31.731Z. The pipeline gives it no confidence, and neither do I.

## Code and machine

- Commit: `f0eae27af449f3954a91181ef7d79805bf744005` (`git rev-parse HEAD`; branch `blind/ts01-pipeline-v2`
  made from f0eae27, the default branch after PR #4).
- `nproc`: 4
- `free -g`: Mem total 15, used 0, free 14, available 15; no swap.
- `df -h ~`: /dev/vda 252G size, 9.5G used, 60G available (14 %).
- `python3 --version`: Python 3.13.18 (`python` → /usr/local/bin/python, the same 3.13.18).
- Installed for the run: scipy 1.18.1, matplotlib 3.11.2 (pip); numpy 2.5.3 and pillow 13.0.0 were
  already present, as were ffmpeg 6.1.1 and git-lfs 3.4.1.
- Peak memory in use (sampled every 15 s with `free -m`): pick 1.8 GB, extract 4.6 GB, pairs 5.9 GB,
  quiet 5.3 GB, score 3.5 GB, holdout 5.4 GB, trace 2.6 GB, slides 3.6 GB. No out-of-memory problem.

## Exact commands

```bash
git sparse-checkout set --no-cone '/*' '!/test-suite/answers/' '!/test-suite/README.md'
git fetch origin && git switch -c blind/ts01-pipeline-v2 f0eae27
pip install numpy scipy matplotlib pillow
git lfs install --local && git lfs pull --include test-suite/clips/TS01.flac
sha256sum test-suite/clips/TS01.flac
#   107a22183295895f66e924f23a4c2866b96d6122b6c3e4e6987c7e919abcce40  = TS01 in test-suite/clips.json
export WALK_DATA=~/walk-data
cd walkthrough/oyster_bay/us
./run.sh TS01 "$(git rev-parse --show-toplevel)/test-suite/clips/TS01.flac" 2024-04-06 2>&1 | tee $WALK_DATA/TS01.run.log
```

No answer key (4th argument) was given. The pipeline ran once, with the settings as committed.

## Timings (UTC, 2026-11-28, from run.sh's step stamps)

| Step | Start | End | Duration |
|---|---|---|---|
| pick (spectrogram, detection, fly-over picking) | 18:21:22 | 18:22:56 | 1 min 34 s |
| 1 extract (download 1.78 GB adsb.lol day, keep US) | 18:22:56 | 18:27:21 | 4 min 25 s |
| 2 pairs (flight pairs and strips) | 18:27:21 | 18:32:39 | 5 min 18 s |
| 3 quiet check | 18:32:39 | 18:33:25 | 46 s |
| 4 audio score | 18:33:25 | 18:37:03 | 3 min 38 s |
| 5 hold-outs and verdict | 18:37:03 | 18:37:29 | 26 s |
| trace report | 18:37:29 | 18:38:04 | 35 s |
| slide deck | 18:38:04 | 18:39:06 | 1 min 2 s |
| **Total** | **18:21:22** | **18:39:06** | **17 min 44 s** |

## What each step found

**Pick** (`logs/TS01.pick.log`). 31 boxes detected; the 25 strongest falling ones were tried. Four were
kept as fly-overs:

| Box | Heard closest | Speed | Closest distance | f0 | Fit residual | Role |
|---|---|---|---|---|---|---|
| c3, 1072-1135 s, z 127 | 1095.4 s | 62 m/s | 762 m | 232.6 Hz | 1.49 Hz | search event E1 |
| c1, 2092-2152 s, z 129 | 2146.8 s | 84 m/s | 2084 m | 245.9 Hz | 1.63 Hz | search event E2 |
| c4, 1885-1950 s, z 124 | 1925.3 s | 82 m/s | 884 m | 138.2 Hz | 1.19 Hz | hold-out H1 |
| c5, 680-863 s, z 103 | 747.4 s | 113 m/s | 13395 m | 221.1 Hz | 1.84 Hz | hold-out H2 |

Search events: [1095.4, 2146.8] s; hold-outs: [1925.3, 747.4] s. The other 21 boxes were dropped: 17 by
the plausibility rules (mostly 3-35 m/s at 5-60 m; also 151, 227 and 292 m/s, and one fit at 60 km), and 4
because afg's fit failed ("traced curve does not decrease in frequency").

**Step 1, extract** (`logs/TS01.extract.log`). The GitHub API refused (HTTP 403), so the code fell back to
the release download URL, as designed. 51,263 aircraft scanned, 33,310 with points over the US box
(24-50 N, 125-66 W); 265 s including the download.

**Step 2, pairs** (`logs/TS01.pairs.log`). E1 heard closest at 1095.5 s (44-79 m/s, slant 293-1919 m); E2 at
2146.3 s (54-114 m/s, slant 449-5670 m); gap 1050.7 ± 12 s. 101,749 propeller/unknown flight pieces
(16,545,173 samples at 4 s); 7,865,894 samples fast enough for E1 and 8,091,289 for E2. 282,460,686 nearby
sample pairs checked, **9,503 flight pairs survive, of which 3,754 near-parallel pairs searched as strips**
(292 s).

**Step 3, quiet check** (`logs/TS01.quiet.log`). Quiet stretches: (1681-1717 s) and (2050-2053 s). 111,196
non-jet pieces below 7 km. **5,770 of 9,503 pairs pass** (46 s).

**Step 4, audio score** (`logs/TS01.score.log`). 5,368 of 5,770 pairs have afg tracks around both passes;
310,620 spots (1,963 pairs are strips); coarse pass 111 s; fine pass 90 hypotheses from 40 pairs in 71 s.
54 of the 90 reproduce the traced curves. Top 10:

| # | Score | Lat, lon | Flights | Start (UTC) |
|---|---|---|---|---|
| 1 | 14.33 | 32.4276, -111.1527 | a98d5f C182 N71405 + a346f0 C310 N310BF | 17:07:31 |
| 2 | 14.03 | 35.7377, -86.6743 | a5de1a P28R N47742 + a68078 S22T N518PM | 16:00:34 |
| 3 | 14.03 | 27.9799, -82.4951 | a56464 C182 N4468N + a393bd BE36 N33CW | 16:06:34 |
| 4 | 13.80 | 33.1525, -117.1707 | a5ac8a DA40 N465DS + acae6f BE35 N916RC | 18:00:17 |
| 5 | 13.78 | 28.5179, -81.6316 | a3040e C177 N29379 + a2645a GLAS N253TP | 15:14:19 |
| 6 | 13.36 | 48.1413, -122.5520 | a17c6a AC11 N195TC + a9a215 C208 N72KA | 01:07:37 |
| 7 | 13.35 | 42.6508, -84.1593 | ad69c8 C72R N9631B + a75960 M20P N57280 | 16:17:48 |
| 8 | 13.31 | 37.9862, -122.1851 | a32de9 P28B N3038B + a0dc46 BE35 N1546S | 20:34:11 |
| 9 | 13.29 | 39.7120, -84.1534 | a9a25e DA40 N72MZ + a65a72 C310 N5083J | 15:42:50 |
| 10 | 13.29 | 38.5750, -90.7982 | a51331 DV20 N426PC + ad62fb BE35 N9615Y | 18:21:06 |

Margin of #1 over the next distinct pair: 2 %.

**Step 5, hold-outs** (`logs/TS01.holdout.log`). Two hold-outs, both traced. A match needs a plane heard
within ±15 s, within 10 km, whose curve fits. Luck check: each hold-out was repeated at 20 wrong times at
all 15 finalists. The chance that a random plane confirms it is H1 0.0066 and H2 0.0631. **Hold-out matches:
0 of 2 at every one of the 15 finalists** (evidence 0.0 everywhere). Five finalists had a nearby plane
that was rejected because its curve was off by 12.3-33.2 Hz. Audio margin 2.1 %; best hold-out evidence
0.0; **other finalists expected to reach it by luck: 0.000.**

## Finalists (all 15 candidates step 5 checked; none confirmed)

`holdout.json` keeps them under `candidates`. Its `finalists` list is empty because nothing passed.
"Start" is the implied UTC time of the recording's first sample.

| # | Score | Lat | Lon | Start (UTC) | Hold-outs confirmed |
|---|---|---|---|---|---|
| 1 | 14.33 | 32.42757 | -111.15266 | 2024-04-06T17:07:31.73Z | 0/2 |
| 2 | 14.03 | 35.73775 | -86.67431 | 2024-04-06T16:00:34.02Z | 0/2 |
| 3 | 14.03 | 27.97993 | -82.49515 | 2024-04-06T16:06:34.82Z | 0/2 |
| 4 | 13.80 | 33.15246 | -117.17070 | 2024-04-06T18:00:17.56Z | 0/2 |
| 5 | 13.78 | 28.51793 | -81.63159 | 2024-04-06T15:14:19.03Z | 0/2 |
| 6 | 13.36 | 48.14133 | -122.55196 | 2024-04-06T01:07:37.64Z | 0/2 |
| 7 | 13.35 | 42.65080 | -84.15928 | 2024-04-06T16:17:48.32Z | 0/2 |
| 8 | 13.31 | 37.98618 | -122.18513 | 2024-04-06T20:34:11.68Z | 0/2 |
| 9 | 13.29 | 39.71204 | -84.15337 | 2024-04-06T15:42:50.35Z | 0/2 |
| 10 | 13.29 | 38.57504 | -90.79819 | 2024-04-06T18:21:06.24Z | 0/2 |
| 11 | 13.21 | 41.99248 | -85.55191 | 2024-04-06T15:45:13.90Z | 0/2 |
| 12 | 13.19 | 39.73989 | -86.06928 | 2024-04-06T19:16:21.44Z | 0/2 |
| 13 | 13.09 | 29.01487 | -80.90225 | 2024-04-06T17:31:27.00Z | 0/2 |
| 14 | 13.07 | 28.28975 | -81.69706 | 2024-04-06T15:19:36.84Z | 0/2 |
| 15 | 13.03 | 37.64231 | -121.99757 | 2024-04-06T01:49:06.08Z | 0/2 |

## Warnings, deviations, and things that looked wrong

**Deviations: none.** No file under walkthrough/oyster_bay/us/, audio-flyover-geolocation/ or flyover-locate/
was changed; `git diff` against f0eae27 is empty for tracked files. No step crashed, and every step ran once.
Installing scipy and matplotlib (both missing) was the only setup change.

Warnings printed:
- extract: "GitHub API unavailable (HTTP Error 403: Forbidden); using the release's download URLs". This is
  expected in this container and handled by the code.
- pick: four "afg fit failed: ValueError: traced curve does not decrease in frequency" (boxes c9, c10, c11,
  c19). Those boxes were dropped.

Things that looked odd (noted only; nothing was changed because of them):
- Search event E2 (c1, closest at 2146.8 s) overlaps a second strong box, c2 (2154-2240 s, closest at
  2150.1 s, 151 m/s, 4.8 km), dropped as implausible. Two sounds 3 s apart could mean E2's trace mixes two
  sources, or that c2 is the same pass misfitted.
- Hold-out H2's fitted closest distance is 13.4 km (± 3.2 km), but a hold-out match requires a plane within
  10 km. If the fit is right, H2 could hardly be confirmed anywhere. Its luck rate (0.063) was the higher of
  the two.
- Most boxes in the first ~560 s of the clip fit as tiny speeds at a few metres (3-18 m/s at 5-60 m). They are
  probably non-aircraft sounds near the microphone; the picker dropped them.
- The audio ranking is flat (2 % margin, top 15 within 1.3 dB) and spread over the whole country, from
  Washington State to Florida.
- `ranked.json` is ordered with the 54 hypotheses that reproduce the traced curves first (by score), then
  the 36 that don't. `ranked_top50.json` keeps the pipeline's own order (its first 50 entries).

## Files here

- `result.json`: the grader-format answer (top candidate, verdict "not located").
- `holdout.json`: step 5's full output, from $WALK_DATA/us/TS01/.
- `ranked_top50.json`: the first 50 entries of $WALK_DATA/us/TS01/ranked.json.
- `logs/`: every $WALK_DATA/TS01.*.log (pick, extract, pairs, quiet, score, holdout, trace, slides, run).
- The picker's config and event fits are committed in walkthrough/oyster_bay/us/recordings/TS01/.

Not committed, as instructed: the slide deck, the trace report, maps/KML, the spectrogram .npz, ADS-B data and
the audio.
