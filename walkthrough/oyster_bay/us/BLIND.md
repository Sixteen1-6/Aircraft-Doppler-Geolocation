# Blind test protocol

The pipeline in this folder is frozen at the commit that adds this file. The first blind recording runs
through it unchanged; any later fix is a new version and needs a new blind recording.

## Who knows what

- A separate agent chose the recording: a public, licensed, outdoor recording made in the continental US
  in 2023 or later, at a precisely known spot. It stripped the file's metadata and wrote the answer key
  (location, start time, source) to a sealed file.
- The person running the pipeline is given only the audio, its UTC date and its length.
- The sealed key is opened after the verdict below is committed.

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

## v3 (after TS01; dev, not blind)

v3 adds the TS01 list: a pitch step for power changes in the hold-out check, a multi-pair search, stricter picking
(10 km limit, a tighter same-pass rule, merged boxes only when they fit better), a wider fine pass, and abstentions
graded as no answer. On TS01 (answer known) it says **ambiguous**: the true pair now confirms its hold-out, but with
three fly-overs each search has only one hold-out, and wrong finalists from the other searches tie or beat it. See
`test-suite/runs/TS01_pipeline-v3/RUN.md`. Measuring v3 needs a fresh sealed clip.
