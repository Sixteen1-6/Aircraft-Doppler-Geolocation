# TS01-TS06 on pipeline v4: summary of the development runs

**Development runs, not blind tests.** TS01-TS06 were graded before v4 was written, and the session that wrote
v4 held their answers (`walkthrough/oyster_bay/us/BLIND.md`, "v4"). Step 6 was debugged on them and three rounds
of fixes to its null came from diagnosing these runs. Only clips outside TS01-TS06 can measure v4. TS07-TS10 and
TS11-TS20 were not run on v4.

This file holds verdicts, distances to the true site and start-time errors only: no coordinates, no aircraft, no
absolute times. The per-clip records are in `test-suite/runs/<clip>_pipeline-v4/RUN.md` (audio and date only) and
`test-suite/runs/<clip>_pipeline-v4-known-start/RUN.md` (true start time given), and every step's outputs are
fingerprinted in `test-suite/regression/<clip>_v4.json` and `<clip>_v4ks.json`.

## What was run

- **Audio and UTC date only** (`run_suite.sh v4`, which strips every start-time and key variable). The picker
  and steps 2-5 ran on earlier commits of this branch (step 1 and step 6 run again on every invocation). The later changes to those steps (memory handling in steps 2 and 3, the
  flight cache, a retry for terrain tiles) give identical output: checked by re-running TS03 from scratch (tag
  `v4b`, every step identical) and step 3 alone on TS03 (identical). The records name each step's commit where it
  was written down. Step 6, which gives v4's verdict, ran on commit `e2c01cc` for all six clips.
- **True start time given** (`START_UTC`, ±3 s, v3.1's clock option): the whole pipeline on commits `e2c01cc`
  and `e750518` (the records name each step's commit; `e750518` only fixes a print line in step 4 that stopped
  TS03's run).
  The start time comes from the answer key, so these are known-start evaluations.
- **Grading**: `test-suite/tools/grade.py` with the development key (TS01-TS06 entries only), after the runs.
- **Regression check of the new code on real data**: TS03 run again from scratch on the memory changes of step 2
  and the flight cache (tag `v4b`, commit `a744e51`) gave every step's output identical to the recorded run, in
  15.5 minutes instead of about 26.

## Results

Step 6 is v4's verdict. Step 5 is v3.1's hold-out rule, kept as a cross-check. Each cell gives the distance to
the true site and the start-time error of the answer reported; in brackets when the verdict is "not located" (the
best candidate, not claimed). An "ambiguous" answer is reported but not claimed.

| Clip | v3.1 rule (step 5), date only | **v4 (step 6), date only** | v4 (step 6), true start given | v3.1 rule (step 5), true start given |
| --- | --- | --- | --- | --- |
| TS01 | ambiguous, 2,547 km | ambiguous, 180 m, +0.2 s | **located, 180 m, +0.2 s** | located, 110 m, +2.0 s |
| TS02 | **located, 2,788 km (wrong)** | not located [903 km] | not located [48 m] | ambiguous, 48 m, +1.2 s |
| TS03 | located, 726 m, +4.8 s | **located, 142 m, +1.5 s** | **located, 142 m, +1.5 s** | located, 61 m, +0.5 s |
| TS04 | ambiguous, 1,369 km | not located [1,311 km] | ambiguous, 201 m, +3.3 s | ambiguous, 1,434 km |
| TS05 | **located, 2,662 km (wrong)** | not located [1,622 km] | not located [1,314 km] | **located, 2,711 km (wrong)** |
| TS06 | **located, 764 km (wrong)** | **located, 189 m, -2.7 s** | **located, 269 m, -2.2 s** | located, 302 m, -4.8 s |

- With audio and date only, v3.1's rule claims four locations and three are wrong (hundreds to thousands of km).
  v4 claims two, both right (142 m and 189 m, start within 3 s), and abstains on three clips; on TS01 its best
  answer is the true site but just misses the bar (family-wise p 0.015 against 0.01).
- Given the true start time, v4 claims three, all right; v3.1's rule claims four, one wrong.
- v4 makes no wrong claim on these twelve runs.

## Why the other clips are not located

- **TS05: the picker traced the wrong sounds.** Of its four traced fly-overs, two match no aircraft in the key,
  and one is a real aircraft that was not audible, with a wrong fit. No search had the true flight pair; the one
  real pair with the fit-off fly-over was dropped by step 2. Two clearly heard passes were not traced.
- **TS02: the true pair is too deep in the audio ranking.** With audio and date only it lies several hundred
  places down step 4's coarse ranking and does not become a strong candidate. Given the start time, a candidate
  48 m from the site is found, but too little other traffic is heard there to beat luck.
- **TS04 and TS01: little other traffic is heard.** Step 6's evidence is the other aircraft passing; with two or
  three found passes the true site can fall just short (TS01 date only), or not stand out at all (TS04 date only).
  Given the start time, TS04's best answer is 201 m from the site but stays at p 0.029.

## How step 6 changed during these runs, and what each change did

Each change was made on validity grounds (the null must treat the candidate's own clock like any other clock
shift), not to locate a clip; constants were not tuned. The verdicts of the four versions, audio and date only:

| Clip | First v4 (`8694a67`) | Second review's fixes (`8727e60`) | Leak fix (`431033c`) | Tiled null (`e2c01cc`, final) |
| --- | --- | --- | --- | --- |
| TS01 | located, 148 m | ambiguous, 180 m (self-check fails) | ambiguous, 180 m (self-check fails) | ambiguous, 180 m (p 0.015) |
| TS02 | not located [903 km] (self-check fails) | ambiguous, 903 km (self-check fails) | not located [903 km] | not located [903 km] |
| TS03 | ambiguous, 142 m; a rival 2,480 km away | ambiguous, the same two | located, 142 m | located, 142 m |
| TS04 | ambiguous, 2,318 km (self-check fails) | ambiguous, 2,318 km (self-check fails) | not located [249 m] | not located [1,311 km] |
| TS05 | (not finished: out of memory) | (not finished) | not located [1,622 km] | not located [1,622 km] |
| TS06 | located, 178 m | ambiguous, 178 m | ambiguous, 189 m (self-check fails) | located, 189 m |

In the first column the self-check counted at a flat 5 %, and TS06's was run on a later commit with the same step 6
code. TS04's best candidate changes between the last two versions; neither is claimed.

1. **Second code review** (`8727e60`): passes whose audio overlaps the candidate's own two fly-overs no longer
   count; rivals are judged against their own family's null; the self-check's 5 % rate is replaced by the exact share of
   null blocks it allows. TS01's first
   "located" rested partly on a pass 13 s after its own fly-over, and lost it.
2. **Leak fix** (`431033c`): the self-check then found 6.4-9.3 % of the answers away from the best lucky at their
   own clock on TS01-TS04, against 5 % (TS06 passed, at 5.2 %). A diagnosis traced most of it to the overlap rule acting at the candidate's clock only. Now the own
   fly-overs' stretches are unusable at every clock shift, each shift counts only its audible passes, and the
   candidate's own two planes are not tested. The wrong evidence behind TS02's and TS04's best candidates and
   behind TS03's rival went away.
3. **Tiled null** (`e2c01cc`): a second diagnosis found about 55 s on each side of the candidate's clock in no
   null block, which let the own window win first place about 2.5 times too often, and step 3's quiet check
   favouring some candidates' own clocks. Now every clock shift belongs to one of 272 equal tiles held to the
   same local-maximum rule, and step 3's check is applied at every tile for the own-shift test. The self-check now
   uses each answer's exact chance and also counts answers at the floor of their own p, where the verdict acts.

The self-check of the final runs (answers away from the best that look lucky at their own clock, against the
number expected by chance; these are taken as wrong, which is not certain where the best answer is itself wrong):

| | TS01 | TS02 | TS03 | TS04 | TS05 | TS06 | all |
| --- | --- | --- | --- | --- | --- | --- | --- |
| own p at most 0.05 | 47 / 52.1 | 82 / 94.3 | 11 / 10.7 | 89 / 93.9 | 43 / 53.5 | 54 / 63.5 | 326 / 367.8 |
| own p at its floor | 4 / 5.6 | 13 / 13.1 | 2 / 1.6 | 9 / 9.7 | 4 / 6.0 | 11 / 10.2 | 43 / 46.2 |

Every clip passes, pooled and per search, at both levels.

## Known limits

- These six clips shaped v4, so the numbers above are not a measure of it.
- Step 6's family test does not yet account for step 3's quiet check (that needs step 4 to score the pairs step
  3 removes); the own-shift test and the self-check do.
- The self-check watches the 5 % level and the floor of p, not the whole far tail.
- With audio and date only, TS03's and TS06's located answers rest mostly on one clearly heard other aircraft
  plus a weaker one: without the best pass neither is significant. With the start time given, TS06's (three passes
  found, two strong) and TS01's stay significant without their best pass; TS03's does not.
- Runs take about 15 minutes (TS03) to about two and a half hours (TS05, with about 100,000 flight pairs in two
  of its searches) on four cores with audio and date only, and about 4 to 17 minutes with the start time given.

## Not committed

The result files (answer coordinates and start times), logs, gradings, slide decks, trace reports, maps and
spectrograms of these clips stay outside git.
