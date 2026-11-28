# TS01 with a known start time: frozen result

Blind run `ts01_known_start`. Nothing was graded and nothing was unsealed. This file holds no coordinates, place
names or aircraft identities; those went to the owner in private chat only.

## Result

| | |
|---|---|
| Verdict | **not located** |
| Step 5 printed | `VERDICT: not located: no candidate confirms a hold-out` |
| Number of finalists | **0** |
| `results.json` (outside the repository) | `lat` and `lon` are `null`, as METHOD.md fixes for this verdict |
| SHA-256 of `results.json` | `4ae8705743a52af5e215bdad240323a0f8b4431e6cf01be4bc888324b9939159` |
| Given start time | `2024-04-06T15:42:48.375Z`, written to `config.json` by `pick_events.py --start-utc` |

Two candidate spots (two different aircraft pairs) passed steps 2 to 4 on the given clock, but neither confirmed
either hold-out fly-over. By the rule METHOD.md fixed in advance ("A candidate confirms no hold-out although
hold-outs exist"), that is "not located": the clock match is not counted as a hold-out, and the two candidates
are listed in chat as "not confirmed", outside the answer.

## Commits

| What | Commit |
|---|---|
| METHOD.md, first version | `f4a7b3711b497948798b8aa73bcf8319c1c24cad` |
| METHOD.md, final (the version this run followed) | `cf4fb812eb35455e6ee1aa7d97d56163408bff86` |
| Start-time intake in the code | `d11598e24f87caa13eba87cbf31282287a37f712` |
| Repository before the run | `f0eae27af449f3954a91181ef7d79805bf744005` |

All three were committed before the flight archive was downloaded. METHOD.md was not edited by the run stage.

## Fly-overs picked by the fixed rule

`pick_events.py`, unchanged rule, no hand-picking, dropping or re-ordering. The start time played no part in it.

| Fly-over | Role | Heard closest (s into the recording) | UTC on the given clock | Pitch f0 |
|---|---|---|---|---|
| E1 | search | 1095.4 | 16:01:04 | 232.6 Hz |
| E2 | search | 2146.8 | 16:18:35 | 245.9 Hz |
| H1 | hold-out | 1925.3 | 16:14:54 | 138.2 Hz |
| H2 | hold-out | 747.4 | 15:55:16 | 221.1 Hz |

## Counts at each step

| Step | Count |
|---|---|
| Picker | 31 detection boxes; the 25 strongest falling ones traced and fitted; 4 kept (2 search, 2 hold-outs) |
| 1 extract | 51,263 aircraft in the day's archive; 33,310 with positions over the continental US |
| 2 pairs | 101,749 propeller/unknown flight pieces (16,545,173 samples at 4 s) |
| 2 pairs, after the time and speed windows | 13,670 samples (1,052 pieces) for E1; 17,293 samples (1,123 pieces) for E2 |
| 2 pairs, result | 452,545 nearby sample pairs checked; **10 flight pairs** kept (3 of them near-parallel strips) |
| 3 quiet check | **7 of 10** pairs pass (clock: the given start for every pair) |
| 4 audio score | 7 pairs (12 aircraft), 501 spots in the coarse pass; 17 hypotheses from the fine pass |
| 4 trace check | 3 of 17 hypotheses reproduce the traced curves; they belong to **2 distinct aircraft pairs** |
| 5 clock filter | 0 of 3 hypotheses dropped for a clock more than 3.0 s from the given start |
| 5 hold-out check | 2 candidates checked against 2 hold-outs (both with traces): **0 of 2 confirmed at each** |
| Finalists | **0** |

Other numbers step 5 printed:

- Candidate clocks minus the given start: +1.66 s (audio #1) and -1.22 s (audio #2).
- Audio score: 13.34 (#1) and 10.41 (#2); margin of #1 over #2: 21.9 %.
- Luck rates measured at 20 wrong times: H1 0.0488, H2 0.1220.
- At audio #1 one aircraft was heard within the timing limit of H1, but its curve missed the traced ridge by
  12.5 Hz (the limit for H1 is 4.8 Hz). No aircraft met the timing, distance and speed limits for H2 at #1, or
  for either hold-out at #2.

## How the start time was used

As METHOD.md says, with no deviation:

- Step 2: each fly-over's flight samples limited to its UTC window; a crossing point kept only if both aircraft
  are heard closest within 15 s of their fly-over's time on the given clock. Log line:
  `known start 2024-04-06T15:42:48.375 UTC: E1 heard closest at 2024-04-06T16:01:04, E2 at 2024-04-06T16:18:35, each +-15 s`.
- Step 3: the given start is the clock for every pair.
- Step 4: `clock = (T0, 3.0 s)` in the coarse and the fine pass. Log line: `time shifts held within +-3.0 s of it`.
- Step 5: hypotheses more than 3.0 s from the given start are dropped (none were).
- Hold-outs are matched within 5 s of the candidate's clock by the unchanged rule (`curve_fits` tries shifts of
  -5 to +5 s around the candidate's clock). Because the candidate's clock may itself be up to 3.0 s from the
  given start, a hold-out could be confirmed on a clock up to 8 s from the given start. The timing gate before
  it is the unchanged 15 s. No hold-out was confirmed in this run, so this did not affect the outcome.

## Code changes outside the start-time intake

One, made in commit `d11598e`, before any flight data was opened:

- `step4_score.py`, the "margin over the next distinct pair" print near the end of `main()`. Before, it raised
  `StopIteration` when every consistent hypothesis was the same aircraft pair (the usual case with a known
  start); this happened after `ranked.json` was already written. Now it prints "none, every hypothesis is the
  same pair". This guard is not gated on the start time, so METHOD.md's sentence "With no start time in the
  recording's config, every step runs exactly as before" is not literally true for this one print. It changes
  no number, ranking or verdict. In this run it was not reached: two distinct pairs were consistent.

Every other change in `d11598e` runs only when the config holds `start_utc`.

## Changes after candidates were visible

none

No code, setting, tolerance or rule was changed by the run stage at any point, before or after candidates were
visible. Nothing crashed. Each step was run once.

## How it was run

- Each step was started by a small launcher script kept outside the repository, which sets `WALK_DATA` and
  `RECORDING` itself and stops if either is empty, so no step could fall back to another recording or date.
- The archive was the day's own release `v2024.04.06-planes-readsb-prod-0` (one file, 1.78 GB), downloaded by
  the pipeline's own code. The GitHub API answered 403, so the pipeline used its built-in fallback to the
  release's plain download URL. No data was fetched from anywhere else.
- The slide deck, the trace report and `run.sh` were not run. No map was drawn.
- Committed from this stage: this file, `config.json`, and the `E1`, `E2`, `H1`, `H2` fit and trace files (times
  and pitches only). Rankings, hold-out results, logs and spectrograms stay outside the repository.

Launch note: the session that launched this run had earlier read test-suite/README.md. The agents that chose the method, ran the search and reached the verdict received only the test prompt and the start time.
