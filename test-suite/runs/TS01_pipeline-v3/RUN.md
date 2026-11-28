# TS01, pipeline v3: dev run (not blind)

**Not a blind result.** v3 was written after grading TS01's v2 run, so the answer was known while choosing its
rules. It shows what the v3 list changes on TS01; a fresh sealed clip is needed to measure v3.

**VERDICT: ambiguous: 2 candidates have the same hold-out evidence.** Graded: the top finalist (the first of the
two tied) is 3,110 km away, clock +19,892 s. The true pair (DA40 N72MZ + C310 N5083J) was finalist #11 in the
primary search: 110 m off, clock +2.0 s, and v3 now confirms its hold-out. But five wrong finalists from the other
two searches scored higher on hold-out evidence, so the truth came 8th.

## Code and commands

- Code: branch `claude/compassionate-dijkstra-4i1agn`, commit 5baf1a1 (v3), plus report fixes in the commit that
  adds this file. Same machine as the v2 run (4 cores, 15 GB, Python 3.13.18).
- `./run.sh TS01_v3 <repo>/test-suite/clips/TS01.flac 2024-04-06` with `WALK_DATA=~/walk-data`, no answer key.
  The picker ran first on its own (same command), then run.sh skipped it.
- Grading: `test-suite/tools/grade.py result.json --key <copy of the answer key>`.

## What v3 changed (the TS01 v3 list)

| Item | Change | Effect on TS01 |
|---|---|---|
| Power change in hold-outs | Step 5 allows one pitch step (up to 25 %) near closest approach. This applies only when ADS-B shows a climb-rate change of 1.5 m/s or more, or the fitted speed is at least 1.25 × the plane's. | **H1 now confirms N80254 at the true spot: 1.07 Hz, step -18 %.** H1's luck rate rose from 0.0066 to 0.096, so the confirmation is worth less. |
| Picker distance limit | Fly-overs beyond 10 km are refused (was 15 km) | H2 (13.4 km) is gone |
| Picker same-pass rule | Same pass only if heard within 8 s and speeds within 25 % (was any 60 s) | No change on TS01 |
| Picker touching boxes | c1 and c2 were tried merged; the merge replaces a part only if it fits better | The merge fitted worse (0.96 % vs 0.66 %), so c1 was kept. A looser first version had merged two junk boxes into a fake fly-over. |
| Fine pass | 100 pairs (was 40); 25 finalists per search (was 15) | True pair now #11 in the primary search |
| Multi-pair search | 3 searches: E1+E2 (primary), H1+E2 and E1+H1, each holding out the third fly-over | Wrong finalists from the H1 searches took the top evidence |
| Grading | A "not located" verdict scores as no answer | v2's TS01 run now grades as no answer instead of 2,547 km |

## Numbers

| Search | Pairs | Quiet check | Fine pass | Finalists |
|---|---|---|---|---|
| E1 + E2 (primary) | 9,503 | 5,770 | 226 hypotheses from 100 pairs, 105 consistent | 25 |
| H1 + E2 | 3,032 | 2,226 | | 25 |
| E1 + H1 | 1,817 | 1,048 | | 25 |

- Luck rates (20 wrong times × 25 finalists per hold-out = 500 tries): E1 0.0479, H1 0.0958, E2 0.0419.
- With 3 fly-overs each search has one hold-out, so the best evidence is one confirmation: ln(1/q) = 3.17 for E2.
  Nine finalists confirmed their hold-out. 75 finalists formed 75 distinct answers (no two searches agreed), and
  1.006 other answers were expected to reach the best evidence by luck.

| Finalist | Search, audio rank | Evidence | Off the true site | Clock |
|---|---|---|---|---|
| #57 (verdict's first) | E1+H1 #7 | 3.17 | 3,110 km | +19,892 s |
| #64 (tied) | E1+H1 #14 | 3.17 | 3,106 km | +17,788 s |
| #29, #44, #47 | H1+E2 #4, #19, #22 | 3.04 | 1,237-3,205 km | hours off |
| **#11 (true pair)** | **E1+E2 #11** | **2.35** | **0.11 km** | **+2.0 s** |
| #1, #9, #16 | E1+E2 #1, #9, #16 | 2.35 | 327-2,547 km | |

## Timings (UTC, 2026-11-28)

Picker: run on its own first (about 2 min). Extract 21:52:16 (cached), primary pairs 21:52-21:57, quiet 21:57-21:58, score
21:58-22:02; S2 22:02-22:08; S3 22:08-22:13; hold-outs 22:12:48-22:13:12; reports rebuilt 22:14-22:17 after two
report fixes. Steps 1-5 took about 21 minutes, against 15 for v2 (which included a 4.4-minute download).

## What went wrong, and what it says

1. **The H1 searches can't find the truth.** H1's power change makes its fit say 82 m/s, so N80254 (52 m/s) is
   outside both H1 searches' speed windows. Those searches only produce wrong pairs, and each wrong pair gets the
   same one-hold-out chance to confirm as the truth.
2. **One hold-out per search is too little evidence.** With 75 finalists and luck rates of 4-10 %, several wrong
   finalists confirm by chance (nine did). Evidence from different searches isn't comparable either: it depends
   on which fly-over was held out (E2 is worth 3.17, H1 only 2.35).
3. **The speed gate lets too many planes use the power step.** H1's fitted speed is inflated (82 m/s), so nearly
   every slower plane passes the "fitted speed ≥ 1.25 × real" test. H1's luck rate went from 0.0066 to 0.096.
   Diagnostic (not committed as a setting): with the climb-rate gate alone, H1's luck is 0.056 and E[others] 0.34.
   The verdict was still ambiguous (the same two E1+H1 finalists tied at 4.3; the truth 2.9).
4. **Fly-overs are the real limit.** TS01 has four heard passes, and the picker found three. The fourth, N72MZ's
   second pass at 2161 s, is 13 s after E2 and was not separated. More measured fly-overs would give each search
   two or more hold-outs, which is where the luck model has power.

v3 did not produce a confident wrong answer, but it did not locate TS01 either. It also graded worse than v2,
because "ambiguous" is scored at its first finalist while v2's "not located" now scores as no answer.

## Files

`result.json` (grader format) and `logs/` (every TS01_v3 log). `holdout.json` and `ranked.json` stay in
`$WALK_DATA/us/TS01_v3/`, because they hold the true pair's coordinates (a volunteer's site). The picker output
is in `walkthrough/oyster_bay/us/recordings/TS01_v3/`.
