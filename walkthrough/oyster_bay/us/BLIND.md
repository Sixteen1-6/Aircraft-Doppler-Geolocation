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
  limits and where each setting came from). It was debugged on TS01-TS03, and they decided between variants: the
  brightness cap, the tail of the p-values, counting every pass (leaving out the best one was tried and dropped
  after TS03), and the second family of candidates from further down the coarse ranking (added after TS02, whose
  true pair ranked 594th of 20,673 and never reached the fine pass; its depth, 1,000, was set with that in view).
- **Picker rules written from the TS02-TS06 gradings:** grade B fly-overs (residual up to 2 %; the gradings showed
  real passes dropped at 1.2-1.4 %), the 150-160 m/s band (a real pass fitted at 154 m/s had been called
  implausible), unions of touching boxes whose parts were unusable (passes split across closest approach), and
  three searches instead of one. The 60 s minimum gap between a search pair's fly-overs was added after the first
  v4 picker run on TS01 paired two fly-overs 2 s apart.
- **Unchanged:** steps 1, 3, 4 and 5 and every setting in `common.py`. Step 2 gives the same pairs in four
  processes (checked array by array against the serial version on one search).

v4 was run on TS01-TS06 only, with the audio and UTC date and no start time, and then again with the true start
time given (v3.1's clock option); both are recorded in `test-suite/runs/TS01-TS06_pipeline-v4_SUMMARY.md`. These
are development results: every one of the six had been graded before v4 was written. **TS07-TS10 were not run or
graded on v4**, and neither were TS11-TS20, so they remain available as a first real test of it. (The session
that wrote v4 held the answer key for TS01-TS06 and had read the suite's original README, which labels each
clip's grid and difficulty; it did not open the key entries of TS07-TS10.)

When publishing results of a test clip, coordinates are not the only leak: the true pair's identifiers plus the
absolute start time locate the site through public ADS-B, and graded distances next to logged finalist coordinates
allow trilateration. Keep those out of committed files.
