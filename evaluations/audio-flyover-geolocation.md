# Evaluation: `audio-flyover-geolocation` on the Oyster Bay clip

Evaluator: automated agent, blind run (answer key used only for grading at the end).
Project: `audio-flyover-geolocation/` (AlanBacker, MIT). The English and zh-CN skill copies hold the same scripts; the English one was used:
`skills/en/audio-flyover-geolocation/scripts/afg_cli.py` + package `afg/`.
Work dir: `C:\Users\shubh\flyover-data\work\afg\` (no repo files were modified; no pipeline code was patched).

## 1. What the project is and how it works

An agent skill (`SKILL.md` plus 8 reference docs) wrapped around a plain-numpy/scipy CLI pipeline. The agent is meant to look at PNGs at each step and choose boxes and anchors by hand. The pipeline does the physics. Stages:

| Stage | CLI | Code | What it does |
|---|---|---|---|
| Spectrogram | `spectrogram` | `afg/audio.py: load_audio, stft_power, whiten, gate_transients, compute_spectrogram` | Resamples to 4 kHz and computes a 1 s / 0.2 s STFT over 20–600 Hz. Each bin is whitened by a 120 s running median and every frame is flattened. Speech and knock frames are gated by bin occupancy. |
| Detection | `detect` | `audio.py: detect_events, noise_ridge_level, _ridge_trend, _turning_points` | Monotone-descending Viterbi ridge in 60 s windows (10 s step). Each window is judged against the recording median, or against a synthetic-noise "null" level for short or tonal clips. Hit windows are chained and split at loss of support and at turning points. Rising ridges are rejected. Warnings are raised for drops of more than 45 %. |
| Ridge tracing | `trace` | `audio.py: trace_curve, _trace_pass, track_ridge, harmonic_sum` | Two passes. (1) Stacked-harmonic monotone Viterbi in the user's box, kept only where it beats a null path built from time-shuffled frames (99th percentile). (2) Linear-pass fit of that segment, then re-trace in a corridor around the model (90th-percentile threshold). Optional manual `--anchors t:f,...`. |
| Doppler fit | `fit` | `afg/physics.py: doppler_linear, fit_linear, fit_split, search_constraints, plausibility` | Closed-form emission-time constant-velocity model (f0, v, d, tCPA_rx). Robust least squares, with sigmas inflated for residual autocorrelation (`corr_time`, `n_eff`). A split fit (v_in ≠ v_out) catches acceleration or climb. Search windows: a wide v window, a tight **k = v²/d** window, and d = [v_min²/k_max, v_max²/k_min], all with ±4 % sound-speed uncertainty. |
| ADS-B ingest | `adsb-ingest` | `afg/adsb.py: ingest_readsb, classify, finalize` | Reads readsb `trace_full_*` (gzip auto) and OpenSky/generic CSV. Splits at the new-leg flag, the stale flag or gaps over 45 s, and drops ground points. Altitude is geometric HAE − N or QNH-corrected baro. Classes come from the tar1090-db ICAO type table (downloaded from GitHub) plus the emitter category: prop/rotor/jet/glider/balloon/unknown. |
| Search funnel | `search` | `afg/search.py: run_search, corridor_nodes, cpa_events, _pair, _silence_violations`, `afg/tracks.py: Resampled`, `afg/geo.py: Grid` | 1 s PCHIP-resampled tracks in ECEF and a global 200 m grid. (A) Corridor nodes within d_max of event-1 class/speed samples, then KD-tree sparse-distance CPAs with a parabolic sub-second tCPA. Matches are kept by d, gs and k = gs²/d, and must not fall at a track edge. (B) Event-2 CPAs at the surviving nodes, paired when \|Δt_rx − ΔT\| ≤ tol. (C) Optional silence filter: no other aircraft within 2.5–3 km during quiet spans of the recording. |
| Scoring | `score` | `afg/scoring.py: CurveModel, score_point, score_candidates, trace_check, rank_consistent, pass_geometry, ambiguity, heatmap` | Exact emission-time model curve from the real track (`physics.doppler_from_track`), sampled along the whitened spectrogram (harmonics 1, 2). Both events share one clock shift δ ("locked"). Each event's f0 scale is free within ±0.6 %. Top flight pairs are refined by a 100→25 m hill-climb. A trace-check compares each model with the traced points; with two events, inconsistent hypotheses are ranked last. The 0.9 heat-map region gives the error bar. |
| Verdict | `score` → `_verdict` in `afg_cli.py` | | `NO CONSISTENT SITE` / `STRIP ONLY` (crossing < 25°) / `DEGENERATE` / `AMBIGUOUS` / `unique within scored set`, plus margin and robust z. `references/verification.md` gives a High/Medium/Low/Unusable rubric. |

Also in the repo: `simulate` and `selftest` (synthetic scenarios; not used for any result here), `thunder`, `audit` (privacy self-check), `dem-fetch` (Copernicus GLO-30; needs `rasterio`).

Claims from the project's own docs, quoted and **not** verified here: synthetic blind tests with two events and unknown clock reach 24–53 m in 5 of 6 seeds, and 477 m with a warning in 1 seed (README table, `references/verification.md` §E).

## 2. What I ran

All commands used `S=.../skills/en/audio-flyover-geolocation/scripts` and cwd `C:\Users\shubh\flyover-data\work\afg`, with Python 3.13.

1. `python $S/afg_cli.py spectrogram oyster_bay_48k_mono.wav --out rec`: defaults (win 1 s, hop 0.2 s, 20–600 Hz). 3600.2 s, df 0.244 Hz, 17,996 frames. **2 min 30 s.**
2. `python $S/afg_cli.py detect rec.spec.npz --out boxes.json`: defaults. **1 min 32 s.**
3. `plot` zooms (`zoomA.png` 2000–2320 s, `zoomB.png` 2850–3250 s, `zoomB2.png`). I then chose the two clearest Doppler curves by eye, as SKILL.md §3.2 instructs.
4. Tracing:
   - `trace rec.spec.npz --t0 2088 --t1 2235 --fmin 80 --fmax 182 --out eA.csv`: 729 points, 3 harmonics stacked, coverage 99.9 %.
   - `trace ... --t0 3025 --t1 3140 --fmin 98 --fmax 180 --out eB.csv`: the tail after about 3100 s wandered onto noise near 110 Hz. I re-traced with manual anchors read off `zoomB2.png`: `trace ... --t0 3030 --t1 3122 --fmin 98 --fmax 180 --anchors "3035:175,3050:166,3060:152,3070:137,3080:125,3090:116,3100:110,3110:106,3120:103" --out eB2.csv` (443 points).
5. `fit eA.csv --name eA --out eA.json` and `fit eB2.csv --name eB2 --out eB2.json`: defaults (c = 343 m/s, ±4 %; no temperature given).
6. ADS-B. The real adsb.lol `v2026.09.08-planes-readsb-prod-0` archive is 2 tar parts, 3.87 GB, 79,049 `trace_full_*` files. The pipeline's ingest only globs files already extracted on disk. So I streamed the split tar with my own pre-filter (`extract_bbox.py`, then the parallel `extract_bbox_par.py`, 3 workers). It copied **unmodified** every trace with at least one point inside the search box padded by 0.5° (lat 39.95–41.85, lon −74.85 to −72.55): **4,588 files**. This took about 25 min serial for the first 20k traces plus 10.5 min in parallel for the rest.
7. `adsb-ingest --src adsb_traces --start 2026-09-08T00:00Z --end 2026-09-09T00:00Z --bbox 40.45,41.35,-74.35,-73.05 --geoid-n -32 --out tracks.npz`:
   - 12,180 segments and 1,689,476 samples (jet 6,333, prop 4,164, rotor 1,109, unknown 574). **6 min 27 s.**
   - Only the date is known, so the whole UTC day was used.
   - QNH was left at 1013.25 (METAR not fetched). `auto` altitude prefers geometric altitude.
   - N = −32 m is a generic value for the NY area, not derived from the answer.
8. Search, first attempt (as documented): `search --tracks tracks.npz --events eA.json eB2.json --bbox 40.45,41.35,-74.35,-73.05 --ground-elev 20 --out cands_nosil.npy`.
   - No `--rec-duration`, so the silence filter was off.
   - **Crashed after 84 min 40 s with a MemoryError** (see §4).
   - Funnel before the crash: 350 flights matched event-1 class/speed; 273,998 corridor nodes (practically the whole box); 3,085,019 event-1 CPA matches at 273,170 nodes.
9. Search, workaround: time tiling (`run_tiles.sh`). The same command was run once per 3 h tile with `--start/--end`, stepping 2.5 h (30 min overlap, more than ΔT = 923 s plus margins), over 00:00–25:30 UTC. Two lanes ran sequentially, with no code change. Tile candidate arrays were concatenated with `merge_tiles.py`. `score` de-duplicates candidates itself.
10. Score: see §3.

`--ground-elev 20` (constant) was used because `rasterio` is not installed, so no DEM could be read. The search box is mostly coastal lowland at 0–100 m.

## 3. Results on the Oyster Bay clip

### 3.1 Detection (automatic)
`detect` with defaults returned **61 "events" that tile almost the whole hour**. Their peaks were 1.7–16.2 dB over the noise model. 19 rising ridges were set aside, and 8 events carried "falls by more than one pass can" warnings. The status was `limited`: "the median window already sits 4.5 dB above the noise model (tonal content through most of the recording), so the recording's own median is not background".
- The recording is full of tonal lines: stepped engine-like tones, 60–80 Hz lines, and many short curves.
- On this real clip, automatic detection does not tell fly-overs apart from other tones by itself.
- The two strongest descending events were #39 (2084–2223 s, 76–181 Hz, peak 16.2 dB, the highest) and #53/#54 (2938–3117 s, 13.6/11.8 dB). These match the two clean Doppler curves I picked by eye on the zoomed plots.
- The event list was only a pointer. Event boxes were chosen by hand from `plot` zooms, as SKILL.md prescribes.

### 3.2 Traced events and fits (real clip, `fit` defaults, c = 343 m/s)

| Event | Box / trace | f0 (Hz) | v (m/s) | d (m) | tCPA_rx (rec s) | k = v²/d | rms (Hz) | Split fit | Search windows |
|---|---|---|---|---|---|---|---|---|---|
| A (`eA`) | 2088–2235 s, 80–182 Hz, automatic trace, 729 pts | 112.86 | 140.7 ± 0.4 | 6442 ± 57 | 2155.7 ± 0.1 | 3.07 | 0.27 | v_in 140.8 / v_out 140.5, d 6458 | v 107–174, k 2.02–4.11, d 2783–15044 m, t ± 4.0 s |
| B (`eB2`) | 3030–3122 s, 98–180 Hz, 9 manual anchors, 443 pts | 129.39 | 105.8 ± 4.1 | 3128 ± 376 | 3076.6 ± 1.1 | 3.58 | 1.05 | v_in 112.2 / v_out 99.6, d 3390 (note: speed/climb change) | v 63–149, k 2.18–4.43, d 897–10134 m, t ± 9.9 s |

- ΔT between the two CPAs (event-2 window centre minus event-1) is **922.9 s**, with a pairing tolerance of ±10.7 s.
- Neither fit was flagged `implausible`. Event A's v = 141 m/s is close to the 150 m/s plausibility cap.
- The overlays `eA.fit.png` and `eB2.fit.png` show the fitted curve on the bright line through both asymptotes and the CPA.
- The first, un-anchored trace of B (`eB.png`) ran onto noise after about 3100 s. Manual anchors were needed.

Grading-only check, done after the blind run with ADS-B values from `grade_check.py`:
- N22NY (PC-12) passed about 2.77 km horizontally from the answer point at 5,556 m MSL and 136.8 m/s gs. That gives a slant distance of about 6.2 km, consistent with event A (v 140.7, d 6.44 km).
- N93CQ (B350) passed about 3.49 km horizontally at 1,091 m and 102.5 m/s, about 3.65 km slant, consistent with event B (v 105.8, d 3.1–3.4 km).
- The fits are physically right.

### 3.3 ADS-B and funnel
- 4,588 trace files touched the padded box, giving 12,180 track segments (4,164 prop).
- Funnel summed over the 10 time tiles: 278 distinct flight pairs and 30,202 unique candidates after the offset filter (34,182 before de-duplication). No silence filter was used.
- Per tile, event-1 matches covered most of the box: for example tile 10–13 UTC had 695,731 event-1 CPA matches at 243,953 of 273,998 nodes. The k/v/d windows barely restrict anything over a whole day of NYC-area traffic.
- **The true pair survived the funnel** (grading check): 87 candidates pair N22NY (event 1) with N93CQ (event 2). The nearest such grid node is 77 m from the answer, with an implied recording start 0.4 s from the key.

### 3.4 Score (locked two-event, defaults, `--ground-elev 20`): **wrong answer**

`result.json` (runtime 31 min 53 s):

| Field | Value |
|---|---|
| best | **40.657555, −74.080694** (Staten Island/Bayonne area), flights N849CA (aba17b, type unknown) + N63TP (TBM7) |
| best rec_start | 2026-09-08T11:57:29Z |
| **error vs key** | **52,754 m**; recording start off by **−30,001 s (−8 h 20 min)** |
| trace_check (best) | consistent: ratio 1.42 (event A), 0.93 (event B) |
| n_hypotheses / n_consistent | 73 / 25 |
| margin_vs_2nd | 0.012 (weak) |
| robust_z | 1.33 (not significant; > 5 is needed) |
| geometry | crossing 5.7° gives a warning |
| verdict | "STRIP ONLY: tracks cross at only 6 deg …; 5 alternative(s) elsewhere (ambiguous_alternatives); f0 scale for event 1 sits at the ±0.006 limit …; re-run score with a larger --f-rel" |
| 0.9 region | radius 228 m, area 0.099 km², around the wrong point |
| truth inside the error region? | **No** (52.8 km away) |

**Rank of the true pair: 4th of 73 hypotheses.**
- Rank 4 is N22NY + N93CQ at 40.874739, −73.520012: **458 m from the key**, recording start **+1.8 s** from 20:17:30Z.
- Total 17.54 (event A 13.65, event B 3.89) against 18.76 for the best, a score ratio of 0.935. Trace check consistent (ratio 1.33 / 2.51).
- It is listed as the 3rd of the 5 `ambiguous_alternatives`, so the pipeline did surface it, but only as one of 5 alternatives spread 40–80 km apart.
- Ranks 1–3 (N849CA+N63TP, N234FX+C-GKQF, N433TW+N940EM) all pass the trace check and fit event A about equally well (13.4–13.7). They score *higher* on event B (4.6–5.2 against 3.89).
- The true pair's event-B model sits at d_cpa 4,077 m against a fitted 3,128 m (split fit 3,390 m). Its trace-check residual (2.24 Hz robust rms) is the worst of the top 4.
- Likely contributors, not proven:
  - the King Air's speed or climb change during the pass (the split fit shows v_in 112 against v_out 100);
  - QNH left at standard;
  - constant 20 m ground elevation instead of a DEM;
  - no temperature given, so c = 343 m/s.

Pipeline's own grade, by the `verification.md` rubric: margin < 0.05, a strip warning, and 5 alternatives give **Low / Unusable**. The pipeline did not claim a confident location. Its verdict was correctly hedged, but its top-ranked point was wrong by 52.8 km.

### 3.5 Re-run with a wider `--f-rel` (the pipeline's own advice)

The default verdict said the f0 scale for event 1 sat at its ±0.006 limit and told the user to "re-run score with a
larger --f-rel". The desktop ran out of time before doing this, so the session moved to a cloud container:
Linux, 4 cores, 16 GB RAM, nothing else running. There I rebuilt every input with the same commands as §2, using the
same audio, the same archive and the same anchors. Before scoring, I checked that the rebuild matched the desktop:

- the fits came out the same (eA 112.865 Hz / 140.66 m/s / 6,442 m; eB2 129.387 Hz / 105.84 m/s / 3,128 m);
- the box filter again kept 4,588 trace files, and ingest again gave 12,180 segments;
- the 10 time tiles again gave 34,181 candidates, 30,202 of them unique;
- the default score again gave the same wrong answer (40.657555, -74.080694; N849CA + N63TP; 73 hypotheses;
  margin 0.012), with the true pair 4th, 458 m off.

I chose the two new values before seeing any result: **0.03**, a middle value, and **0.08**, the ±8 % that fixed fly-over 2's
straight-line f0 bias in the walkthrough. Nothing else was changed.

| `--f-rel` | Top answer | Error of top answer | True pair rank | True pair error / clock | True vs best score | Margin | robust z | 0.9 region radius | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| 0.006 (default) | N849CA + N63TP | 52.75 km, clock −8 h 20 min | 4 / 73 | 458 m / +1.8 s | 17.54 vs 18.76 (93.5 %) | 0.012 | 1.33 | 228 m | STRIP ONLY, 5 alternatives |
| 0.03 | N433TW + N940EM | 36.41 km, clock −6 h 12 min | **2 / 64** | **90 m / +0.1 s** | 19.26 vs 19.36 (99.5 %) | 0.005 | 3.13 | 484 m | STRIP ONLY, 5 alternatives; event-2 scale at the ±0.03 limit |
| 0.08 | N849CA + N63TP | 52.65 km, clock −8 h 20 min | **2 / 74** | **70 m / +0.2 s** | 19.23 vs 19.30 (99.6 %) | 0.004 | 2.58 | 875 m | STRIP ONLY, 7 alternatives |

What this shows:
- The wider pitch range is what the true pair needed. At the truth the best event-2 scale is 0.970–0.973, so the
  fitted f0 for the King Air is about 3 % high. This is the same straight-line bias the walkthrough found (5 % there).
  Freeing it raised the true pair's event-B score from 3.89 to 6.78, the highest event-B score of any hypothesis, and
  brought its position to within 70–90 m.
- The freedom helps the wrong pairs too. They also move their scales to the new limits and gain about 0.5–0.6, so
  they stay level. Over a whole NYC-area day, three or four wrong turboprop pairs fit both curves within 0.5 % of
  the truth. The score alone cannot separate them.
- The pipeline stayed honest. Margin 0.004–0.005 and z < 5 mean it would not claim a location, and it listed the
  true pair among its alternatives each time. But its heat-map region is drawn around the wrong winner, so the error
  region does not contain the truth in any of the three runs.
- Unlike dopplertrack and the walkthrough, afg has no third check (a hold-out fly-over, a quiet check that counts
  only non-jets, or a null-distribution p-value) that could break the tie. A third fly-over (N7681Y at about 1,409 s)
  is the obvious next input, but I did not run it here, because SKILL.md does not describe using a third event this way.

Timings on the cloud machine (not comparable with the desktop's): archive box filter **95 s** (4 workers; the desktop
took about 35 min), ingest 50 s, spectrogram 35 s, tiled search **16 min 45 s** (2 lanes), each score run 13–14 min.

## 4. Blockers

1. **Memory in `search`.** On the desktop, the whole-day search crashed after 84 min 40 s:
   `numpy._core._exceptions._ArrayMemoryError: Unable to allocate 1.40 GiB for an array with shape (62442829, 3)`.
   On the 16 GB cloud machine, the same whole-day command passed 8.7 GB in stage B and was then killed for lack of
   memory after 31 min. (Two tile searches were running beside it at about 1 GB each.) The 3 h time-tiling workaround
   (§2 step 9) is required in both places. It needs no code change and gives the same candidates.
2. **No DEM.** `rasterio` is not installed in either place, so ground height was a constant 20 m.
3. **Ingest cannot read the split tar.** A pre-filter outside the repo was needed (§2 step 6).
4. **Automatic detection is not usable on this clip.** It returned 61 boxes covering the whole hour (§3.1), so curve
   picking is manual, as SKILL.md intends.
5. **Side files share a stem.** `score --out score_f0.03` writes `score_f0.heatmap.png` and the like, because the side
   files' names are cut at the first dot. Parallel runs with dotted names overwrite each other's plots. The main JSON
   result is not affected.

## 5. Verdict

- **Ranking: wrong.** In the box with the date only, the top answer is 36–53 km off with the default and with both
  wider settings. The true pair is found every time, at rank 4 (458 m) by default and rank 2 (70–90 m, clock within
  0.2 s) with `--f-rel` 0.03–0.08.
- **Honesty: good.** The verdict is always STRIP ONLY / ambiguous, with the truth among the listed alternatives. It
  never says "located".
- **Effort:** curves are hand-picked with one hand-anchored re-trace, a whole-day search needs tiling, and there is no
  DEM. Compute is moderate once tiled: about 35 min end to end on 4 cores.
- **Use for regression testing:** its fit, trace and spectrogram stages are solid. The walkthrough already reuses them.
  Its search and score would need a tie-breaking check (hold-out or quiet check) before it could be a pass/fail oracle.

