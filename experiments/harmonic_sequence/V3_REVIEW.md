# V3 context and diagnostic results

Reviewed 2026-11-28. Experiment branch at the time of this review:
`experiment/harmonic-sequence-diagnostics`, based on existing v3 commit
`ce756d87edb2af96eb925959397395f5fc548324` from
`origin/claude/compassionate-dijkstra-4i1agn`.

At that time the experiment branch was fast-forwarded from f0eae27; no new
commit was created and the v3 branch was not changed or pushed. Experimental
scripts and this review were then uncommitted. The publication branch is now
`experiment/harmonic`; the user authorized its push separately from `main`.
No location answer keys were read for these diagnostics. Statements about the
next experiment below describe the earlier review; the closing note and README
cover the subsequently completed shared-event replay.

## What v3 actually changes

- **Picker:** still examines up to 25 strong descending detections. Fitted
  maximum distance is 10 km instead of 15 km. Same-pass deduplication now needs
  proximity in both time (8 seconds) and speed (25%), instead of time alone
  within 60 seconds. Adjacent boxes can be merged if the merged fit is better.
- **Several proposals:** the primary pair is retained and additional pairs are
  tried, up to six separate searches. Each search withholds its omitted events.
- **Larger shortlist:** 100 flight pairs are refined instead of 40; 25 distinct
  finalists per search get confirmation instead of 15.
- **Power changes:** final holdout checking can allow a pitch step of up to 25%
  near closest approach. Eligibility requires a vertical-speed change of at
  least 1.5 m/s OR an audio-fitted speed at least 1.25 times the aircraft speed.
  Each holdout can still adjust its own timing by up to 5 seconds. Shifted-time
  null trials receive the same additional fitting freedom.
- **Combining searches:** near-duplicate answers within 2 km and 10 seconds are
  grouped; the best member's holdout evidence represents a group, not a sum of
  independent confirmations. A reported `explains` union is not a joint fit.

Relevant source: `walkthrough/oyster_bay/us/pick_events.py`, `common.py`,
`run.sh`, and `step5_holdout.py`.

## What v3 does not change

The entire `audio-flyover-geolocation/` subtree and US steps 2, 3 and 4 are
unchanged from f0eae27. The coarse scorer still averages brightness along its
first requested harmonic, with detailed trace checks after shortlisting.
Pair generation still uses hard speed/curvature bounds from the audio fit.
The new power-step model is only in final confirmation, not those early gates.

V3 therefore does not implement the proposed early multi-harmonic scorer or
compare all candidates against the same complete event set with one joint score.
Our experiment is still separate from production; no new scorer is wired into
the national pipeline.

## Published TS01 v3 evaluation (not rerun here)

Source: `test-suite/runs/TS01_pipeline-v3/RUN.md`. This is development material:
the answer was known while v3 was designed.

- The true primary flight pair survived to finalist 11, about 110 m and 2 s
  from truth. The power-step check now confirmed its third event, H1.
- Three searches produced 75 distinct answers, without cross-search agreement.
- Wrong candidates from other searches earned larger holdout-only scores.
  Two wrong answers tied at the top, and the verdict remained **ambiguous**.
  The first was about 3,110 km from truth. The report places truth eighth overall.
- H1's source-pitch change inflated its straight-pass speed estimate to about
  82 m/s, versus roughly 52 m/s for the actual aircraft. Searches using H1 as
  an anchor excluded the correct association before confirmation.
- E2 confirmation earned 3.17 versus H1's 2.35. These are different omitted
  evidence subsets; winning this comparison does not establish the best fit
  to the complete recording.
- H1's accidental match rate rose from 0.0066 to about 0.096 when the pitch-step
  model was introduced. Flexibility helped both the truth and false matches.
- A fourth audible passage close to E2 was not independently detected.

Do not describe the ambiguous verdict as a confident 3,110 km error. The grader
reports a supplied finalist's distance for ambiguity; that is different from
the pipeline declaring the answer located.

## Diagnostics rerun on the v3 base

```powershell
python experiments/harmonic_sequence/diagnose.py --seeds 20 --out work/harmonic_sequence/v3/results.json
python experiments/harmonic_sequence/real_audio.py --ref HEAD --recording TS01_v3 --out work/harmonic_sequence/v3/real_audio.json
python -m unittest discover -s experiments/harmonic_sequence -p 'test_*.py' -v
```

### Unchanged synthetic comparison

| Scoring | Known answer rank in first fixture | Unique wins across noise seeds |
|---|---:|---:|
| Existing brightness primitive | 3 | 0/20 |
| Experimental harmonic pair | 2 | 0/20 |
| Experimental harmonic sequence | 1 | 20/20 |

The deliberately stronger two-event harmonic decoy still beats the true pair
until the third event is included. Results are expected to be unchanged because
v3 did not change the imported brightness primitive. Twenty seeds change only
noise: this is not 20 independent recordings or a measurement of national-search
accuracy. No candidate geography, event extraction, or v3 verdict is reproduced.
The saved per-candidate results were compared with the previous run and are
identical. All nine focused diagnostic tests passed again on this v3 checkout.

### Real TS01 v3 audio

All three configured measured ridges were checked against 40 frequency-shifted
controls. The baseline and experimental score see identical audio views.

| Event | Baseline reference rank | Harmonic reference rank | Harmonic support, orders 1 / 2 / 3 |
|---|---:|---:|---|
| E1 | 1/41 | 1/41 | 74% / 67% / 32% |
| E2 | 1/41 | 1/41 | 74% / 24% / 18% |
| H1 | 1/41 | 1/41 | 83% / 63% / 49% |

A second check moves all event traces by the same offset (-30, -20, -10, 0,
10, 20, 30 s). Zero offset ranks first under baseline pair, harmonic pair, and
harmonic all-event aggregation. Assignments are fixed and diagonal: this tests
shared-offset consistency, not discovery of event/flight associations.

The reference curves were extracted from this very audio. These checks show
that the proposed score responds to real tones and preserves good local
alignment, but show **no ranking improvement over baseline** on these controls.
They do not identify a flight pair, recover UTC, or locate the microphone.

The diagnostic computes a 1,200 Hz spectrum with local 20 Hz background removal
and no transient gating. This is not an exact production scoring replay. The
wider bandwidth allows three harmonics of the roughly 233-246 Hz anchor ridges;
v3's default 600 Hz spectrum does not cover all of those harmonics.

## Updated interpretation and next decision

1. V3 broadens the search but does not resolve the early brightness-ranking
   weakness. The harmonic experiment remains relevant at that stage.
2. H1 has coherent harmonic support despite its misleading physical speed fit.
   Harmonics follow both Doppler and source-RPM changes. Coherence alone cannot
   separate those causes or repair the anchor speed gate.
3. A useful next sequence scorer should evaluate the SAME available events for
   every candidate, rather than rank each search only on a different omission.
   It needs one shared clock, bounded source-pitch models, explicit unmatched
   events, and calibration across the entire multi-search selection procedure.
4. The old Blind1 rank-3,310 failure and TS01 v3's finalist-ranking failure are
   different cases. Neither has been fixed or reproduced by these diagnostics.
5. Next meaningful performance test: obtain/regenerate the national candidate
   and track caches, reproduce the baseline ranking, and rerank the same pool
   with harmonics and common-event scoring. Do not tune to hidden test answers.
   Final confidence needs fresh recordings and full-search negative controls.

At the time of the initial diagnostics above, the national replay artifacts
were unavailable locally. The subsequent shared-event experiment now downloads
the historical archive and regenerates all three v3 searches. See the
[shared-event experiment](README.md#real-ts01-shared-event-reranking) for its
implementation, commands, and results. That experiment is separate from the
ridge-control checks reported here.
