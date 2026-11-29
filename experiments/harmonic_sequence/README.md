# Harmonic and sequence scoring experiment

This is a diagnostic prototype on the separate `experiment/harmonic` branch. It does
not change production candidate generation, filtering, refinement, or verdicts.

**Current base:** `ce756d87edb2af96eb925959397395f5fc548324` (v3), on the
separate branch `experiment/harmonic`. It was developed locally as
`experiment/harmonic-sequence-diagnostics`; the user authorized publication
without merging with `main`. Main now contains v3.1 through merge #8 at
`9a4cbfc`, but this experiment retains its v3 base. The v3.1 reranker
(`rerank_v31.py`) runs against v3.1 code from a separate read-only checkout of
`main`; see [V3.1 integration on TS01](#v31-integration-on-ts01-2026-11-29). See
[V3_REVIEW.md](V3_REVIEW.md) for the historical code audit and
[REPO_MAP.md](../../REPO_MAP.md) for branch context.

## TS02 check, 2026-11-29: the rerank gave a confident wrong answer

TS02 was the first clip the rerank was not designed on, run with no clock and the settings frozen at `5a11c32`.
Both verdicts were committed before grading (`test-suite/runs/TS02_pipeline-v3.1-shared-rerank/RUN.md`), and
the graded summary is in `test-suite/runs/TS02_pipeline-v3.1-shared-rerank_SUMMARY.md`.
- **v3.1 alone:** ambiguous, a correct abstention.
- **The rerank:** "located", 2,740 km from the site, a confident wrong answer.
- **Cause:** the right pair never reached the 25 finalists. Its best spot was 78 m from the site, but it ranked
  594th of 20,673 at the coarse audio score, and only the top 100 go on.
- **What it shows:** the luck screen passed the best of 25 wrong answers. It asks whether other answers would
  match by luck, not whether the pool holds the right one.
- **Status:** treat the rerank's "located" as unvalidated. The TS01 result below is development evidence only.

## V3.1 integration on TS01 (2026-11-29)

**Result on this one development recording:** v3.1 alone ends in a four-way tie
(ambiguous). Rescoring the same 25 finalists on all three flyovers with one clock
puts the correct pair first (0.863 against 0.763 for the next answer). Under a
luck rule fixed before the run, the verdict is "located". TS01's answer was known
and the scorer was designed on it in the v3 experiment, so this is development
evidence, not a blind or calibrated accuracy claim.

### What was run

1. **v3.1 baseline, no clock.** v3.1 code from `main` at `9a4cbfc` ran in a detached
   read-only checkout under ignored `work/`. It started from the TS01 audio, with
   no start time given. The published run keeps only `RUN.md`, a one-row
   `result.json` and logs (archive tag `archive/claude/compassionate-dijkstra-4i1agn`,
   `b9fb5f3`), and they lack each finalist's location, start time and aircraft
   codes, so the finalist pool had to be regenerated. It reproduced the published
   run:
   - the picker's three traces are identical to the tag's `recordings/TS01_v31`
     (only the spectrum-path comment differs);
   - 9,503 pairs → 5,770 after the quiet check → 25 finalists;
   - H1 luck rate 0.0693 from 475 tries, E[others] 1.664;
   - verdict ambiguous: finalists #1, #9, #11 and #16 tie;
   - the luck-check log matches the published one except its redactions.
2. **Shared-event rerank.** `rerank_v31.py` uses the V31 preset of `shared_curve.py`:
   - v3.1's step model: scales 1 ± 0.25, a step of at most 25 %, geometric mean
     within ± 8 %;
   - finalists marked `left_out` are excluded (none were on TS01, which ran one
     search);
   - v3.1's own answer groups are kept.
3. **Verdict rule, fixed before the rerank ran.** The file hashes are recorded in
   ignored `work/shared_ts01/prereg_hashes.txt`. At each finalist the held-out
   flyovers are moved to v3.1's 20 wrong times (one skipped, as in v3.1) and the
   anchors stay at their real times. The answer is "located" only if one answer
   group has the top score, it explains a held-out flyover, and fewer than 0.5
   other groups are expected to reach that score by luck.
4. **Grading** by pair identity only, after the ranking was written (`grade_v31.py`).
   No coordinate key was read.

### Results (one-based v3.1 finalist numbers)

| Finalist | v3.1 baseline | Shared score | E1 | H1 | E2 | H1 alone | Best wrong-time score |
|---|---|---:|---:|---:|---:|---:|---:|
| **#11 (correct pair)** | tied 1st of 4 | **0.863** | 0.879 | **0.744** | 0.966 | **0.744** | 0.618 |
| #16 | tied 1st of 4 | 0.763 | 0.814 | 0.538 | 0.937 | 0.583 | 0.681 |
| #9 | tied 1st of 4 | 0.748 | 0.900 | 0.402 | 0.943 | 0.484 | 0.719 |
| #1 | tied 1st of 4 | 0.746 | 0.929 | 0.342 | 0.967 | 0.342 | 0.721 |
| #18 | not confirmed | 0.679 | 0.937 | 0.161 | 0.939 | 0.308 | 0.732 |

- **Verdict:** located, finalist #11. The gap to the second answer group is 0.0999.
- **Luck:** 1 of the 456 luck samples from the other 24 groups reached 0.863, at
  finalist #6, which has no real H1 match. That gives E[others] = 24 × 2/457 =
  0.105. #11's own wrong-time samples all stay below its real score (best 0.618).
- **Aircraft:** #11 keeps its intended E1/E2 aircraft, and H1 goes to the aircraft
  the published grading identified for H1.
- **Clock:** the shared correction is −1 s relative to the finalist's baseline start.
- **H1 pitch:** H1 uses a −15.6 % pitch step (scales 1.125/0.950, geometric mean
  1.034, inside v3.1's bound).
- **Coverage:** every fit covers both halves.
- **Unchanged scores:** the scores of #1, #9, #11, #16 and #18 are the same as the
  v3 replay's (the earlier 1st-of-25 subset prediction).
- **Runtime:** the rerank took 58.8 s, 30.5 s of it for the luck samples. That came
  after the v3.1 run, which took about 17 minutes.
- **Location:** the location error was not computed (no key read). Coordinates are
  not refined, so the location is that of v3.1 finalist #11.

### What made the difference (same passages, one ingredient changed)

| Variant | Rank of #11 | Gap to the next group |
|---|---:|---:|
| Primary (v3.1 pitch, shared clock, balanced halves, all flyovers) | 1 | +0.100 |
| v3 pitch model (no geometric-mean bound) | 1 | +0.100 |
| Each flyover gets its own clock | 1 | +0.078 |
| All trace points pooled (no half balancing) | 1 | +0.105 |
| No 0.05 step charge | 1 | +0.090 |
| Anchors E1 + E2 only | 16 | −0.034 |
| H1 only | 1 | +0.162 |

- **What separates the tie is H1's continuous fit quality.** v3.1 records H1 as
  pass/fail, so all four tied answers "confirm" it equally. Scored continuously,
  the correct answer's H1 fit is clearly better. H1 alone ranks #11 first, with a
  larger gap than the all-flyover score.
- **The anchors don't discriminate.** Every finalist already fits E1 and E2, and
  #11's E1 fit is weaker than most. Adding the anchors narrows the gap.
- **The shared clock helps a little,** widening the gap from 0.078 to 0.100.
- **No effect here** from v3.1's pitch bound or from half balancing.

### Limits

- **One recording, not blind.** TS01's answer was known, and the scorer settings
  came from the v3 experiment on this same recording. One success says nothing
  about the error rate.
- **The luck model is v3.1's.** It samples wrong-time traffic at each finalist's
  spot. It does not model wrong locations chosen by the search.
- **The threshold is not calibrated.** The 0.5 cut-off is copied from v3.1.
- **Luck matches can beat the truth.** One wrong-time H1 match scored above the
  correct answer, so a lucky plane can beat it.
- **Proposals can miss repeat passes.** They still use the closest sample per
  flight piece, so a second pass by the same aircraft can be missed.
- **No harmonic evidence.** The harmonic spectrogram score is not used here.

### Next

Freeze these settings and compare v3.1 alone with v3.1 plus this rerank on clips
nobody has graded (TS02–TS10), with no clock given:
- run each clip once and apply both rules to the same finalists;
- commit both verdicts before grading;
- count, per clip: wrong "located" answers first, then correct ones, then the
  correct pair's rank.

Running TS02–TS10 this way uses them up as blind clips, so it waits for the user's
decision. It also needs a fresh session without TS01-bearing memory notes.

Reproduce (Linux; dependencies from `requirements.txt` plus `soundfile`, and
`git lfs pull --include test-suite/clips/TS01.flac`):

```bash
git worktree add --detach work/v31_main origin/main
FLYLOC_DATA=work/shared_ts01 python -c "import sys; sys.path.insert(0,'flyover-locate'); from flyloc.adsb import fetch; fetch('2024-04-06')"
(cd work/v31_main/walkthrough/oyster_bay/us && WALK_DATA=$PWD/../../../../shared_ts01 ./run.sh TS01_v31_rerun "$PWD/../../../../../test-suite/clips/TS01.flac" 2024-04-06)
WALK_DATA=$PWD/work/shared_ts01 RECORDING=$PWD/work/v31_main/walkthrough/oyster_bay/us/recordings/TS01_v31_rerun \
    python experiments/harmonic_sequence/rerank_v31.py --us work/v31_main/walkthrough/oyster_bay/us
python experiments/harmonic_sequence/grade_v31.py --input work/shared_ts01/us/TS01_v31_rerun/shared_ranking_v31.json --pair HEX1 HEX2
```

Outputs (ignored, coordinate-bearing):
`work/shared_ts01/us/TS01_v31_rerun/{holdout,shared_ranking_v31,shared_ranking_v31_grade}.json`.

## Real TS01 shared-event reranking

`shared_curve.py` and `rerank_ts01.py` add an experimental reranking stage after
the unchanged v3 baseline search. Every finalist from every search is evaluated
on E1, H1, and E2, with equal event weight and one global clock correction in
[-5, +5] seconds. Source-pitch parameters may differ between aircraft; event
clocks may not. One predicted passage cannot explain two events. Missing events
contribute zero and stay in the three-event denominator.

The fit uses v3's pitch bounds and power-step eligibility, continuous residual
quality with balanced approach/departure errors, and a fixed 0.05 complexity
charge for the step model. These settings were fixed before checking TS01's
new ranking. This comparison changes both evidence aggregation and residual
scoring; it does not isolate the clock restriction alone. It uses measured
frequency traces, not the earlier experimental harmonic spectrogram score.

```powershell
# From the repository root, with the repository's Python requirements installed:
python -m pip install --no-user --target work/harmonic_sequence/deps imageio-ffmpeg==0.8.2
# Download/resume the historical archive into the same local data directory.
python -c "import os,sys; os.environ['FLYLOC_DATA']='work/shared_ts01'; sys.path.insert(0,'flyover-locate'); from flyloc.adsb import fetch; fetch('2024-04-06')"
python experiments/harmonic_sequence/run_ts01.py prepare
python experiments/harmonic_sequence/run_ts01.py search
python experiments/harmonic_sequence/rerank_ts01.py
# Grade ONLY after shared_ranking.json has been written:
python experiments/harmonic_sequence/grade_shared.py --pair a9a25e a65a72
```

The known flight-pair identifiers are supplied only to the separate grading
command. Candidate generation and scoring read no answer key. All nationwide
caches, full candidate coordinates, logs and output JSON stay under ignored
`work/shared_ts01/`. The saved measured events are reused; the picker is not
retuned. The reranker can reassign events to eligible nearby passages, so its
output retains both the proposal pair and the actual chosen associations.

Windows support fixes add a guarded extraction entry point, explicit process
worker initialization, and an optional shared-memory thread backend for track
sets too large to transfer through Windows process pipes. Terrain loading is
locked per tile when threads share the cache. The optional `.arrays` cache is a byte-preserving
expansion of the original NPZ with a checked manifest, read through memory maps
to avoid loading all daily points into RAM. These changes do not change v3's
candidate scoring rules. `SCORE_WORKERS` controls worker count (default 4);
`SCORE_BACKEND=thread` selects shared-memory workers. The runner also uses the
production decoder path (`afg.audio.load_audio(..., fs=4000)`) and default
600 Hz scoring spectrum. A local `imageio-ffmpeg` installation provides ffmpeg
on machines where it is not on PATH.

The new result is a ranking within the regenerated v3 finalist pool, not an
end-to-end confidence verdict or evidence about candidates already eliminated
earlier in the search. All-event scoring consumes the old holdouts; they cannot
then be claimed as independent validation of this same score.

### TS01 result, 2026-11-28

**The correct pair moved up to third of 75 finalists, but two wrong candidates
still won.** Its original primary-search audio rank was 11. In v3's pooled
holdout ranking it shared places 6-9 (displayed eighth in the published report).
The new shared score gives it a unique rank of 3. No scoring settings were
changed after inspecting this result.

The national replay reproduced all three published filter counts and refined
hypothesis counts (226 / 213 / 243). All 75 printed finalist rows in the baseline
confirmation log matched the published v3 log exactly, including its displayed
audio scores, holdout outcomes and residuals. The baseline again returned
`ambiguous`, with the same two wrong leaders and the same event luck rates.
This compares the new score with a reproduced baseline on the same full pool.

Scores below are fit-quality summaries on a 0-1 scale, **not probabilities**.
Candidate numbers are the one-based numbers in the published v3 report.

| Candidate | Old pooled position | New rank | E1 | H1 | E2 | Mean score |
|---|---:|---:|---:|---:|---:|---:|
| Wrong #57 | Tied 1-2 | 1 | 0.929 | 0.958 | 0.779 | 0.889 |
| Wrong #64 | Tied 1-2 | 2 | 0.962 | 0.955 | 0.743 | 0.887 |
| **Correct #11** | **Tied 6-9** | **3** | **0.879** | **0.744** | **0.966** | **0.863** |

The correct candidate retains the correct associations: E1 is `a9a25e`
(N72MZ), H1 is `aaec6f` (N80254), and E2 is `a65a72` (N5083J). It uses one
-1 second correction to its baseline recording start. All three fits cover
both full trace halves; none is a trajectory-edge fit. H1 uses a -15.6% source
pitch step. Its raw RMS residual is 3.21 Hz, versus 1.44 / 1.48 Hz for the two
wrong leaders' H1 matches. Those wrong H1 matches use constant source pitch,
and both leading candidates need zero additional clock correction. Their
better E1/H1 fits outweigh the correct candidate's stronger E2 fit under the
equal-event mean. Thus a common clock and event set do not resolve this
recording's remaining curve ambiguity. Each of these three candidates uses
one penalized pitch step (H1 for the truth, E2 for each wrong leader), so the
fixed step charge alone does not account for the ordering.

The three wrong candidates previously tied at places 3-5 move to 65-67.
Interpret those exact demotions cautiously: the inherited closest-sample-per-
flight-piece proposal rule can omit a second visit in the same continuous
track; the reranker now applies it to anchors as well as former holdouts.
Two of these candidates have no proposed E2 match. Even granting their
missing E2 a perfect score, with the other available fits unchanged, bounds
their scores at 0.841 and 0.823, below the correct candidate's 0.863. This is a
conditional bound, not a full repeat-visit search. The third has all three
matches but weak E1/E2 scores (0.334 / 0.193).

The new reranking itself took about 20 seconds after the full baseline replay.
The replay ran with two shared-memory scoring workers on this Windows host;
the reusable runner defaults to four. A Windows inherited Git-config error
initially prevented the final report from being saved. Only the read-only
commit-metadata lookup was corrected, then the unchanged scorer was rerun and
the saved ranking graded. The focused scoring/runtime suite passed 26 tests;
the real output also passed checks for 75 finite scores, a common three-event
denominator, and unique passage assignments.

Local outputs are `work/shared_ts01/us/TS01_v3/shared_ranking.json` (full
auditable results), `shared_grade.json` (pair-identity grading), and the replay
logs under `work/shared_ts01/`. These remain ignored. No microphone-coordinate
answer key was read and no localization verdict was added. TS01 is development
data; these results do not establish accuracy on a fresh recording, isolate
the clock change alone, or test the earlier harmonic spectrogram prototype.

Run from the repository root:

```powershell
python experiments/harmonic_sequence/diagnose.py --seeds 20 --out work/harmonic_sequence/v3/results.json
python -m unittest discover -s experiments/harmonic_sequence -p 'test_*.py' -v
```

The command above preserves the previous report and writes the v3 rerun under
ignored `work/harmonic_sequence/v3/`.

## First results before moving onto v3 (2026-11-28)

The first seeded fixture ranked the known answer third under brightness,
second under harmonic-pair scoring, and first under harmonic-sequence scoring.
Across 20 noise seeds the truth was uniquely first 0/20, 0/20, and 20/20 times,
respectively. These deliberately constructed scenarios demonstrate the intended
mechanism, not generalization. Nine focused behavior tests pass, including
missing fundamental, broadband noise, gated frames, invalid bandwidth, and
preventing one predicted passage from confirming two different audio events.

An additional **real TS01 audio** check compared each published measured ridge
with 40 frequency-shifted controls. E1 and E2 both ranked 1/41 under both the
baseline and harmonic score. This shows no ranking improvement over baseline
on that easier task. Support fractions for harmonics 1/2/3 were approximately
74/67/32% for E1 and 74/24/18% for E2. Requiring all harmonics would be unhelpful.
The references were extracted from the audio itself; this is not independent
verification or a correct-versus-wrong flight-pair experiment.

To reproduce the real-audio check after fetching the remote branch:

```powershell
python -m pip install --no-user --target work/harmonic_sequence/deps soundfile==0.14.0
python experiments/harmonic_sequence/real_audio.py --ref origin/blind/ts01-pipeline-v2 --recording TS01 --out work/harmonic_sequence/v2_replay/real_audio.json
```

The original report is preserved at `work/harmonic_sequence/real_audio.json`.
The current script records both data and code commits, script hashes, and the
audio SHA-256. The command above uses the historical TS01 configuration (and
now also its configured holdouts); it does not merge a branch or read its keys.
The repository's 11 LFS audio files were successfully downloaded in this session.
The newer unmerged `claude/compassionate-dijkstra-4i1agn` branch also contains a
published v3 TS01 run: multi-pair searches still did not select the true answer.
That was the initial state of the experiment at f0eae27. The current branch is
now based on v3 as described above; those historical results remain preserved.

## What is compared

All methods receive identical fixed candidate frequency predictions:

1. **Baseline:** the existing `_event_scores` brightness calculation, one
   harmonic, first two events, without extra pitch/time optimization.
2. **Harmonic pair:** local on-curve versus flanking-bin contrast, capped per
   sample, averaged over time and three harmonics. Concurrent support in two
   harmonics adds evidence. Missing harmonics reduce support, never hard-veto it.
3. **Harmonic sequence:** those event scores assigned one-to-one to unique
   predicted passages, with an unmatched-event option. One candidate geometry
   and clock must produce all predictions; the matcher cannot shift events.

The association uses maximum-weight bipartite matching, allowing overlapping
passages. Arrival-time constraints must already be encoded in the predictions.
Unheard predicted passages are not penalized: there is no audibility model yet.
Scores and weights are experimental, not probabilities. No `located` verdict
is emitted. Events used in sequence scoring are not independent holdouts.

## Synthetic fixture and limits

Three faint harmonic flyovers compete with a bright single-tone distraction
and a stronger two-event harmonic distraction. Small source-frequency variation
is present in the generated spectrum but absent from the candidate predictions.
Changing seeds changes noise, not flights, geography, or recording equipment.
This is a deliberately constructed failure-mode check, not 20 independent
recordings or an estimate of real-world accuracy. It starts from a synthetic
spectrogram, not a waveform or newly extracted flight tracks.

All three methods see the same candidate pool. The baseline is the existing
scoring primitive, **not** a reproduction of the national coarse search. The
three-harmonic bandwidth must cover every compared candidate; invalid bandwidth
raises an error rather than silently favoring candidates with fewer harmonics.
The fixed flanking-bin spacing can conflict with close overlapping sources;
the prototype does not yet model that, harmonic-number uncertainty, or RPM drift.

## Replay real predictions when run artifacts are available

```powershell
python experiments/harmonic_sequence/diagnose.py --bundle path/to/replay.npz
```

Required NPZ arrays (no pickle):

- `t`, `f`, `W`: the existing spectrogram axes and whitened values; optional `gated`.
- `event_t`: recording-relative sample times, shape `(events, samples)`.
- `predicted_hz`: received fundamental-frequency predictions, shape
  `(candidates, events, unique_passages, samples)`; use NaN for unavailable
  predictions and impossible timing associations.
- `anchor_passages`: passage indices for the first two search events, shape
  `(candidates, 2)`.
- `names`: candidate labels, used only for reporting.

The exporter must predict every passage at the candidate's same location and
clock, retain one column per physical passage, and apply identical frequency
search rules across methods. Do not create separate columns for pitch aliases
of the same passage. This prototype does not export national search caches yet.

The repository includes Blind1 v2 traces/configuration and a graded report, but
not its spectrogram or nationwide candidate/track caches. LFS audio assets are
Oyster Bay and TS01-TS10, not the original three-hour Blind1 recording.
Thus the synthetic experiment cannot establish that Blind1's rank 3,310 is fixed.

## Next real evaluation

The v3.1 comparison is described above under "Next". For the early-loss problem,
recover or regenerate the Blind1 v2 spectrum and candidate/track caches. First
replay every candidate with the baseline and reproduce its reported ranking.
Then compare harmonic scoring before the top-40 cutoff; add sequence evidence
at the same stage and measure truth-compatible candidate survival and runtime.
Use the known answer only after scoring to grade ranks. Freeze the settings
before testing a new recording. Broader confidence calibration and production
integration come after that comparison.
