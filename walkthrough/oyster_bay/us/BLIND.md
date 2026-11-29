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
decrypted answer bundle or the grader's site cache, or if any ref of the clone reaches a commit or blob holding
them. Answers live encrypted in `test-suite/sealed/answers.tar.age` and only the grader holds the key; see
[test-suite/README.md](../../../test-suite/README.md). A clone of `main` still reaches the TS01-TS10 answers in
history (they were committed before sealing): a run that accepts this uses `--allow-known-history` and records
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
