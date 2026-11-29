# TS02, pipeline v3.1 with no clock, plus the shared-clock rerank: verdicts before grading

Committed on 2026-11-29, before anyone graded this run. **Status: development data, not a blind test.**
- TS02's answer was already used on `main` by the known-start v3.1 dev run (PR #12).
- This session had seen TS01's answers and TS01-bearing memory notes, but no TS02 answer material: not the key,
  not the PR #12 TS02 record and not its summary.
- The settings were fixed before this run, and nothing was designed on TS02.

## Code and inputs

- **Pipeline:** v3.1 from `main` at `5bdc8e7`, run from a detached read-only checkout. The pipeline steps are
  unchanged since `9a4cbfc`.
- **Reranker:** `experiments/harmonic_sequence/rerank_v31.py` frozen at `5a11c32`. That is `a4f02e8` plus a fix,
  made before the run, so the no-held-out-flyover case emits "not located". SHA-256 of the files:
  `rerank_v31.py` 02d8acc5…, `shared_curve.py` 28e38b0b…, `rerank_ts01.py` ebde3fc4….
- **Audio:** `test-suite/clips/TS02.flac` (SHA-256 matches `clips.json`), with the UTC date as the only other
  input. No start time was given.
- **Guard:** `test-suite/tools/blind_check.sh --allow-known-history` in the main checkout returned ok, with two
  warnings (answers in history). The same machine's `experiment/harmonic` checkout carries TS01 grading files;
  none of them is TS02's.

## v3.1 alone

- **Flyovers:** the picker kept three: H1 at 971.7 s, E1 at 1965.8 s and E2 at 2253.1 s. The search used E1 + E2,
  with H1 held out (picker outputs in `walkthrough/oyster_bay/us/recordings/TS02_v31/`).
- **Search:** 26,676 flight pairs → 20,673 after the quiet check → 1,210,601 scored spots → 25 finalists, from
  one search with none left out.
- **Luck check:** H1's chance rate is 0.0858 from 500 tries, and 2.06 other answers are expected to do as well
  by luck.
- **Verdict: ambiguous.** Finalists #13, #23 and #24 tie on hold-out evidence.
- **Runtime:** 40 minutes end to end on 4 cores; pairing took 16 min and scoring 18 min.

## Shared-clock rerank (same 25 finalists)

- **Verdict: located, finalist #24.**
- **Lead:** #24 leads #23 by 0.0395.
- **Luck:** 5 of the other 24 groups' 480 wrong-time luck samples reach #24's score, so
  E[others] = 24 × 6/481 = 0.299. #24's own wrong-time samples reach its score at a rate of 2/21.
- **Runtime:** 57 s, 30 s of it for the luck samples.

| Finalist | v3.1 | Shared score | H1 | E1 | E2 | H1 alone | Best wrong-time score |
|---|---|---:|---:|---:|---:|---:|---:|
| #24 | tied 1st | **0.878** | 0.739 | 0.952 | 0.941 | 0.852 | 0.906 |
| #23 | tied 1st | 0.838 | 0.595 | 0.962 | 0.957 | 0.601 | 0.879 |
| #3 | not confirmed | 0.751 | 0.434 | 0.894 | 0.925 | 0.490 | 0.900 |
| #1 | not confirmed | 0.639 | 0 | 0.952 | 0.965 | 0 | 0.792 |
| #13 | tied 1st | 0.532 (rank 22) | 0.644 | 0 | 0.952 | 0.662 | 0.532 |

- **#24's fit:** constant pitch on all three flyovers, a shared clock correction of −1 s relative to the
  finalist's start, and full coverage of both halves.
- **#23's fit:** H1 needs a −16.5 % pitch step.
- **#13's fit:** on one shared clock, #13 has no passage that fits E1. Its H1 fit uses a −15.2 % step.

| Variant | Top finalist | Gap |
|---|---:|---:|
| Primary (v3.1 pitch, shared clock, balanced halves, all flyovers) | #24 | +0.040 |
| v3 pitch model | #24 | +0.040 |
| Each flyover gets its own clock | #24 | +0.085 |
| All trace points pooled | #24 | +0.032 |
| No step charge | #24 | +0.023 |
| Anchors only | #24 | +0.001 |
| H1 only | #24 | +0.191 |

## Commitments

Full outputs stay outside the repo, because they hold finalist coordinates, absolute start times and aircraft
codes. These SHA-256 values fix them before grading:

| File (in `$WALK_DATA/us/TS02_v31/`) | SHA-256 |
|---|---|
| `result_v31.json` (v3.1: ambiguous, its first tied finalist) | `2f36e5c05657cc31d49b048f232b70ffac86d22b3a0e7ef90c5fd7f5b123bddd` |
| `result_shared.json` (rerank: located, finalist #24) | `3aab4fe1b507ed2e2d766d5da085ba3d15e14474db76f0f35bda2ebca20c8b70` |
| `holdout.json` (v3.1 finalist pool) | `f3c81f75d1558661509db0e97fc18ea7104da23c919b1262835fcc391a4950de` |
| `shared_ranking_v31.json` (rerank) | `b40e03c0164f1ec62291027743486b3228f0c87fbe11b5c962feda03064da59f` |
| `TS02_v31.holdout.log` | `0268905f9bea5f3214eb767b6a0f74648703ff5065201c085c5b1199e55ce399` |
| `TS02_v31.shared.log` | `10a50400995c151b76e64667f0ba4e7f90414d533ad413e8a41545287d8e9631` |

Grading comes after this commit, outside the repo. If a summary is committed later, it follows `main`'s rule for
dev-data summaries: no aircraft identifiers, site coordinates or absolute times.
