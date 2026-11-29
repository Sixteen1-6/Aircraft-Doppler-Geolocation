# Blind test protocol

The pipeline in this folder is frozen at the commit that adds this file. The first blind recording runs
through it unchanged; any later fix is a new version and needs a new blind recording.

## Who knows what

- A separate agent chose the recording: a public, licensed, outdoor recording made in the continental US
  in 2023 or later, at a precisely known spot. It stripped the file's metadata and wrote the answer key
  (location, start time, source) to a sealed file.
- The person running the pipeline is given only the audio, its UTC date and its length.
- The sealed key is opened after the verdict below is committed.

## Before anything runs (added 2026-11-29; a protocol step, not a pipeline change)

Start from a fresh clone, then run the guard from the repository root and stop if it fails:
```bash
test-suite/tools/blind_check.sh
```
It fails if the working tree holds a plaintext answer path, any `GRADED.md`, a test-clip `answer_key.json`, a
answer archive or the grader's site cache, or if any ref of the clone reaches a commit or blob holding
them. The answers are not in the tree and only the grader keeps a copy; see
[test-suite/README.md](../../../test-suite/README.md). A clone of `main` still reaches the TS01-TS10 answers in
history (they are not encrypted): a run that accepts this uses `--allow-known-history` and records
that in its write-up. Oyster Bay's own `answer_key.json` files are public and do not trip the guard.

## What runs

1. `pick_events.py AUDIO --name blind1 --date YYYY-MM-DD`: spectrograms, detection, and the two search
   fly-overs plus hold-outs by the fixed rule in its docstring.
2. `step1_extract.py` to `step5_holdout.py` with `RECORDING=recordings/blind1`, settings as in `common.py`.
3. Step 5's verdict (`located` / `ambiguous` / `not located`), its finalists, spots and recording start times
   are committed before grading.

v4: also `step6_traffic.py` after step 5 (or `run.sh`, which runs the picker and steps 1-6, with steps 2-4 once
per search). The verdict committed before grading is then step 6's (`traffic.json`: verdict, answer spot and
start time); step 5's is recorded beside it as a cross-check. For a test-suite clip, what may be committed is set
by [test-suite/README.md](../../../test-suite/README.md) ("What a committed record may hold"): the answer's spot
and start time stay outside git.

## Dev results on Oyster Bay (the only recording the settings were tuned on)

| Version | Verdict | Truth |
|---|---|---|
| Fly-overs traced by hand, hold-out E3 only | located | 110 m from the answer, clock 0.4 s off |
| Fully automatic (`recordings/oyster_bay_auto`) | ambiguous: 2 finalists | one finalist is the truth (120 m, clock 0 s); the other is 1,373 km away |

On the audio alone the true pair and a wrong pair 1,700 km away are within 1 %. The hold-out fly-overs decide,
and with four automatic hold-outs one wrong candidate also matched by chance.

Settings tuned after seeing Oyster Bay results (so Oyster Bay is not a blind result):
- jets left out of the quiet check;
- pitch sweep ±8 %;
- hold-outs judged by timing only;
- `pick_events.py` trying 25 detections;
- the verdict rule in `step5_holdout.py`.

## v3 and v3.1 (after TS01; dev, not blind)

TS01 (test suite) was run blind on v2 ("not located") and then graded, so v3 and v3.1 were written with its answer
known. Measuring them needs clips that were not used to tune them.

- **v3**: hold-out checks allow one engine-pitch step (up to 25 %) at closest approach when ADS-B shows a power change
  (a climb-rate change, or a fitted speed too high for the plane). Multi-pair search: several pairs of fly-overs are
  searched, each holding out the rest (`recordings/<name>/S<k>/`; run.sh loops them). The picker refuses fly-overs
  beyond 10 km, needs matching time and speed for "same pass", and tries touching boxes merged (kept only if they
  fit better). The fine pass covers 100 pairs, and 25 finalists per search are checked.
- **v3.1**: extra searches only with 5 or more fly-overs. A search built on a fly-over that the primary finalists
  confirm only with a pitch step is dropped. Answers are ranked by p_luck (the chance of their evidence by luck over
  their own hold-outs), with E[others] on that scale. Answers found by several searches combine their confirmations.
  The pitch step no longer widens a constant pitch beyond ±8 %. Luck shifts that land on another fly-over are skipped.
- **Clock option (v3.1)**: when the start time is known, `START_UTC=YYYY-MM-DDTHH:MM:SS[.s] CLOCK_TOL=3 ./run.sh ...`
  (picker `--start-utc`, config `clock`). Step 2 keeps only pairs heard at the given moments; step 5 keeps only
  finalists whose start is within the tolerance + 4 s.

TS01 on v3.1 (dev): without a clock, ambiguous (the true pair is one of 4 tied finalists); with the true start
time ±3 s, located 110 m from the site, clock +2.0 s (10 flight pairs instead of 9,503).

## v4 (after TS02-TS06; dev, not blind)

TS02-TS06 were run on v3.1 with their true start times and graded (0 located, 1 ambiguous, 4 not located; the
redacted summary is in `test-suite/runs/`). v4 was written with those gradings and TS01's answer known, so
**TS01-TS06 are development data for v4**.

- **Step 6, the traffic check, gives the verdict** (`step6_traffic.py`; its header states the rule, its known
  limits and where each setting came from, and the walkthrough [README](README.md) gives the same in plain words).
  It was debugged on TS01-TS03, and they decided between variants: the brightness cap, the tail of the p-values,
  counting every pass (leaving out the best one was tried and dropped after TS03), and the second family of
  candidates from further down the coarse ranking (added after TS02, whose true pair lay several hundred places
  down the coarse ranking and never reached the fine pass; its depth, 1,000, was set with that in view).
- **Step 6's rule, in short.** Candidates come in two families: step 4's best 100 pairs per search, and the pairs
  further down its coarse ranking, to 1,000 per search. Every rule about the candidate's own audio is the same at
  its own clock as at every shifted one: the stretch of each of its own two search fly-overs (fly-over time ± its
  traced half-span) counts as unusable audio, so a predicted pass laid there at any shift is read on its clear part
  only, and Z at each shift counts only the passes that can be heard there; the passes of the candidate's own two
  aircraft are not tested. The circle of clock shifts is cut into 8.8 s tiles, edge to edge, with the own clock
  window as one of them, and a tile keeps its value only if it is the highest within ±7 tiles (about 60 s), the
  same rule at every tile. Each family has its own null (its best Z in each tile, suppressed that way); the
  family-wise p is the number of families times the smaller p, and the best candidate is the highest Z of the
  family with the smaller p. Every candidate is judged against its own family's null, and a rival is another
  answer with a candidate above that bar that is not an echo of the best. "Located" needs family-wise p ≤ 0.01,
  no rival, a self-check that passes, and at least 200 other tiles (about 30 min of audio). Each candidate's own
  p ranks its own tile among the tiles that pass step 3's quiet check again at their centre (step 3's samples, at
  its pair's point and clock). The self-check counts the answers away from the best whose own p is at most 0.05,
  and those whose own p is at its floor, each against the sum of the answers' exact chances under a random clock
  and its 99.5 % binomial bound, and also each search's two counts against their own bounds at 1 − 0.005 ÷ S for
  S searches. It is a coarse alarm: it takes the answers as independent, its floor count sees single candidates'
  far tail but not a family's maximum, and it sees little when there are few answers.
- **Step 6's known limits, with their sizes** (in full in the README and the step's header): the family test is
  not conditioned on step 3's quiet check (each candidate's own p and the self-check are), so it can favour a
  wrong candidate's own clock by up to 1 ÷ (1 − v) per pass step 3 tested, v the share of that candidate's tiles
  the check removes (stored by search in `traffic.json`; the bound stated before, 1 ÷ (1 − quiet share), was too
  small), a selection of unmeasured size in the far tail; step 4's candidates are matched to their step 3 pair by
  fly-over times and the nearest point, as `ranked.json` keeps no pair index; the own-stretch mask assumes other
  traffic is placed independently of the own fly-over times, and uses the traced half-span, while step 4 scored
  60 s either side of each fly-over; the own two aircraft's other laps at a circling site are lost as evidence;
  echoes are told by
  distance and clock only (a wrong spot along one true plane's track is a separate answer beyond about 590 m at
  50 m/s, and an answer within 20 km and 68 s is an echo without sharing aircraft); the second family is modelled
  at its pair's nominal ground height (how much that matters has not been measured); the final fit of the spot and
  clock is not part of the test.
- **Changed after a second code review, and chosen before the changed code was first run.** Three rules, on validity
  grounds: which passes are left out as overlapping the candidate's own fly-overs (before: only passes heard within
  8 s of them); judging every candidate against its own family's null (the best candidate, rivals and spread;
  before, each answer was judged by its best member only); and the exact rate in the self-check, with one candidate
  per answer chosen without looking at its traffic (before: 5 %, and each answer's best member). In the same round
  the clock shifts were made to go round the recording's own length instead of the padded one, and the second family
  no longer skips a pair of the same two aircraft as a step 4 candidate at other times. None of these were swept.
- **Changed after a diagnosis of the self-check on the date-only runs of TS01-TS04 made after that review** (so
  those four are development data for these changes too). The rule that left out passes overlapping the
  candidate's own fly-overs acted at its own clock only, while at every shifted clock the same passes were moved
  into the blanked own stretches. It became a mask of those stretches at every placement, with each shift's Z
  counting only the passes that can be heard there. The candidate's own two aircraft are no longer tested, and
  the self-check got a per-search alarm. These were chosen on exchangeability grounds (every rule the same at the
  own clock and at every shifted one), not swept, and no setting was changed.
- **Changed after a diagnosis of the self-check on the date-only runs of TS01-TS04 and TS06 made after that third
  round** (so those five are development data for these changes too). The null's blocks left about 55 s on each
  side of the own clock window in no block, so a broad ridge there competed with nothing; the null became the
  tiles with suppression above, for the family test, for Z2 and for each candidate's own p. Each candidate's own
  p and the self-check became conditioned on step 3's quiet check, run again at every tile's centre. The
  self-check takes each answer's exact chance instead of one rate for all, and gained the count at the floor,
  the two counts sharing the 1 %. Conditioning the family test on step 3's check needs steps 3 and 4 changed and
  was not done. These were chosen on exchangeability grounds, not swept, and no setting was changed (the
  suppression reuses the 60 s guard).
- **Picker rules written from the TS02-TS06 gradings:** grade B fly-overs (residual up to 2 %; the gradings showed
  real passes dropped at 1.2-1.4 %), the 150-160 m/s band (a real pass fitted at 154 m/s had been called
  implausible), unions of touching boxes whose parts were unusable (passes split across closest approach), and
  three searches instead of one. The 60 s minimum gap between a search pair's fly-overs was added after the first
  v4 picker run on TS01 paired two fly-overs 2 s apart.
- **Unchanged:** what steps 1, 3, 4 and 5 compute, and every setting in `common.py`. Step 2 gives the same pairs
  in four processes (checked array by array against the serial version on one search). Step 3 now asks its search
  tree for 2,000 pairs at a time, to fit in memory; on TS03 the pairs it keeps came out identical.

Status. v4 is run on TS01-TS06 only, with the audio and UTC date and no start time. These are development results,
not blind ones: every one of the six had been graded before v4 was written, and step 6 was debugged on TS01-TS03.
Before the second code review, date-only runs of TS01-TS04 were made, and on two of those four (TS02 and TS04) step
6's self-check fired (it was then set at 5 %). The review then changed three rules on validity grounds (above).
TS01-TS04 were run again on the reviewed code (those runs are not recorded here), and a diagnosis of the self-check
on them led to a third round of changes (above). TS01-TS04 and TS06 were run on that code (not recorded here),
and a diagnosis of their self-check led to a fourth round (above). Step 6 of all six clips was then run on the
final code (commit `e2c01cc`), and the whole pipeline once more with the true start time given (a known-start
development evaluation). Both are recorded (`test-suite/runs/TS0x_pipeline-v4/` and `..._pipeline-v4-known-start/`)
and summed up, with the step 6 verdicts of every round, in `test-suite/runs/TS01-TS06_pipeline-v4_SUMMARY.md`.
**TS07-TS10 were not run or graded on v4**, and neither were TS11-TS20, so they remain
available as a first real test of it. (The session that wrote v4 held the answer key for TS01-TS06 and had read the
suite's original README, which labels each clip's grid and difficulty; it did not open the key entries of
TS07-TS10.)

When publishing results of a test clip, coordinates are not the only leak: the true pair's identifiers plus the
absolute start time locate the site through public ADS-B, and graded distances next to logged finalist coordinates
allow trilateration. Keep those out of committed files. A committed record may hold what comes from the audio
alone (the picker's fly-overs) and aggregate statistics (counts, p-values, Z values, verdicts), but no per-pass
data derived from ADS-B at a candidate spot (an aircraft type together with a time or a distance): with the clip
date, a few such passes find the spot and start time again. Nor may it give a true pair's search together with
its exact rank in a run made from the audio and date alone: the run can be repeated, and the rank then names the
pair. Use bands instead ("top 100", "101-1,000", "below 1,000"). The full rule is in
[test-suite/README.md](../../../test-suite/README.md), "What a committed record may hold".
