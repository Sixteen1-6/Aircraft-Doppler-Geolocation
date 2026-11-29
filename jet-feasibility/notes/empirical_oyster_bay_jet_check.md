# Empirical check: do jets leave a usable signature in the real Oyster Bay recording?

Date of analysis: 2026-11-28. Real data only (the recording, the adsb.lol day on disk, the SRTM tile on disk).
Nothing was simulated. No web access was used.

## Blockers and things not obtained

- **Surface temperature on 2026-09-08: not obtained.** No METAR or weather file is on disk and web use was
  restricted to an aircraft-type table (which was found locally). The only temperature evidence on disk is
  readsb-derived OAT inside the ADS-B traces, and it exists only above 3,000 ft (10 C at 3,000-6,000 ft, n = 3
  samples; 4 C at 6,000-12,000 ft, n = 26). **c = 343.0 m/s (20 C) was assumed.** A 3 m/s error moves a heard
  time by 0.08 s at 3 km, so it does not affect any conclusion.
- **Microphone height: not known.** Geometry used ground 1.2 m MSL + 2 m. The brief said ground is "20-40 m";
  the SRTM1 tile `N40W074.hgt.gz` gives **1.2 m** at the recorder (all cells within 100 m are 1-3 m). The fringe
  result below says the microphone is about 13 m above the reflecting surface, so the camera is probably on a
  bluff or building above the water. A 10-20 m height error moves slant ranges by about 10 m: no effect here.
- Wind was ignored in the Doppler templates (ground speed used as speed through the air).
- ADS-B trace points near closest approach are 4-20 s apart (column `max_gap_s`); positions and velocities
  were interpolated linearly between them.
- Jets at 5-10 km: only the first-pass statistics were run; their PNGs exist but were not individually inspected.
- No exact error text to report: no step failed.

## Headline

**The assumption "a jet roars but makes no tone" is false for this recording.** Within about 2-3 km, jets leave
three separate signatures, and the strongest is not a tone:

1. **Ground-reflection (Lloyd's mirror) fringes: yes, clear.** 8 jet passes show a delay track that follows
   tau(t) = 2 h sin(elevation(t)) / c computed from the real ADS-B track, all with the same microphone height
   h = 12.4-13.6 m (median 13.1 m). 6 of the 7 jets inside 2 km show it.
2. **Doppler-shifted tones: yes, for 6 of 18 jets inside 5 km** (4 pass the strict test; 2 more are plainly
   visible and agree with each other but fail the strict null test). Source frequencies 390-1340 Hz.
3. **Loudness bump at the right time: yes inside about 2.5 km** (+7 to +20 dB at the predicted time for 6 of 7
   jets inside 2 km); jet timing alone is detectable over the whole recording (z about 5, 0 of 118 clock
   shifts as good). Beyond 5 km: nothing.

## Method in brief

Scripts: [`../oyster_bay_jet_check/`](../oyster_bay_jet_check/). They write to `$FLYOVER_DATA/work/jet-check/`; the tables, logs and key figures are copied to [`../oyster_bay_jet_check/results/`](../oyster_bay_jet_check/results/).

| Step | Script | Parameters | Time |
|---|---|---|---|
| Find nearby aircraft | `01_scan_traces.py` | all 48,496 `trace_full_*.json` streamed one at a time (0 unreadable); kept 237 aircraft with a point within +-0.20 deg lat / +-0.27 deg lon during the recording +-10 min | 800 s |
| Pass table and templates | `02_pass_table.py` | recorder 40.876466, -73.524951; t0 = 2026-09-08 20:17:30 UTC (epoch 1788898650); recording 3600.2 s; geometric altitude (all 51 passes had it) minus (1.2 + 2 - 30 m geoid, the repo's constant); tracks split at gaps > 60 s, 0.5 s grid; velocity from reported ground speed, track and vertical rate; ratio = 1 / (1 + v_radial / c) at emission time te, heard at te + R / c; c = 343 m/s | 1.7 s |
| Envelope and timing | `03_envelope.py` | STFT 4096 / hop 2048 at 48 kHz; bands 50-200, 200-2000, 500-2000, 2000-6000 Hz; 3 s median then 1.5 s mean; floor = running 20th percentile over +-150 s; nulls = clock shifts every 10 s from -600 to +600 s excluding +-20 s (118) | 16 s |
| Pass 1 (as specified) | `04_pass_analysis.py` | audio +-100 s; "low" spectrogram 32768-point (1.46 Hz bins, 0.68 s), f0 80-800 Hz step 0.5; "high" 8192-point (5.86 Hz bins, 0.17 s), f0 600-6000 Hz step 2; whitening = dB minus per-frequency median over the 200 s, minus per-frame running median along frequency (41 / 51 bins), clipped 0-20 dB; score = mean along f0 x ratio(t) over +-60 s (also -60..+5 and +-25 s); nulls = curve shifted +-20..+-60 s in 5 s steps (18) and time-reversed at shifts 0, +-20..+-60 (19), 37 in all, with the specified 7 (+-20, 40, 60 and reversed) also reported separately; cepstrum of 100-5000 Hz with 2 s averaging | 1,178 s for 49 passes |
| Pass 2 (after looking at the PNGs) | `06_refine.py` | tones: f0 300-6000 Hz, best 20 s sub-window (centre -45..+30 s) and mean over -40..+25 s, 43 nulls (18 shifts + 25 reversed); fringes: cepstrum of 40-800 Hz at 0.34 s / 2.93 Hz, 0.5 s averaging, summed along 2 h sin(elev) / c for h = 2-60 m over +-40 s, 18 shift nulls | 560 s for 23 passes |
| Tables | `05_summarize.py`, `07_final_table.py` | | seconds |

z values are (best true score - mean of all null scores) / sd of all null scores. "Nulls >= true" counts null
curves whose own best f0 scores at least as high as the true curve's best. A tone counts only if no null beats
it **and** the ridge is visible in the PNG.

Pass 2 was designed after seeing pass 1's pictures, so treat its numbers as exploratory. Two things are
independent of that choice: the same h from 8 separate aircraft, and the same f0 from two separate B767-300s.

Python 3.13.5 (Anaconda), numpy 2.1.3, scipy 1.15.3, matplotlib 3.10.0. The WAV was
read through a memory map in windows; nothing else in flyover-data or the repo was changed.

## Pass table summary

`passes.csv` has 51 passes within 10 km slant; 49 are heard inside the recording (one jet is heard 15 s before
the start and one at 3609 s, after the end) and all 49 were analysed.
The two known propeller passes reproduce the walkthrough README: N22NY heard 2155.8 s at 6.12 km (README 2155.7 s,
6.07 km), N93CQ 3079.1 s at 3.64 km (3078.6 s, 3.63 km).

| Slant range | Jets | Types | Height above mic | Ground speed | Phase |
|---|---|---|---|---|---|
| <= 2 km | 7 | B38M x2, B763 x2, A333, BCS1, C56X | 621-856 m | 93-116 m/s | 4 descending, 3 level; all JFK arrivals |
| <= 3.5 km | 16 | + B763, B772, B789, A339, A321, A21N, A320, BCS3, C68A | 620-1236 m | 91-116 m/s | 12 descending, 4 level; all JFK arrivals |
| <= 5 km | 18 | + CRJ9 x2 | 620-1236 m | 91-116 m/s | all JFK arrivals |
| <= 10 km | 42 | + 6 climbing departures at 3.6-5.1 km height (A35K x2, A21N x2, A320, C700), 4 LaGuardia arrivals at 1.26 km height 8-9 km away, one B738 overflight at 7.4 km | 620-7380 m | 89-223 m/s | 27 descending, 9 level, 6 climbing |

Counted by horizontal distance instead: 8 / 18 / 21 / 42. The README's "22 jets inside 3.5 km under the
LaGuardia approach" does not match: the close jets are **JFK arrivals** at about 2,000-2,800 ft heading west
(track 235-300 deg). The airport label means the same track later (or earlier) came below 600 m within 6 km of
the airport's reference point (coordinates typed from memory, used only for this label).

Non-jets within 10 km: B350 N93CQ 3.64 km, R44 N829RP 4.07 km, PC12 N22NY 6.12 km, B350 N360NY 7.26 km,
PA30 N7681Y 8.19 km, C208 N501EX 8.42 km, one aircraft with no type (hex a45a19, category A1) 9.33 km.

## Every jet examined in detail (<= 5.7 km), nearest first

Tone columns are pass 2 (best 20 s sub-window). "rev" = reversed-curve nulls only. Bump = level at the heard
CPA (+-3 s mean, 200-2000 Hz) above the running floor, then the largest value within -20..+30 s and its offset.
For scale: at random clock shifts the at-CPA figure averages 2.4 dB and the max-in-window figure 6.7 dB.

| Heard s | Reg | Type | Slant km | Height m | m/s | Phase | Tone f0 Hz | z | Nulls >= true | Ridge visible | Fringe h m | Fringe z | Nulls >= | Fringe visible | At-CPA dB | Max dB (offset s) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 692 | XA-AMH | B38M | 0.88 | 856 | 94 | level arr JFK | 566 | 7.2 | 0/43 (rev 0/25) | **yes** | 13.37 | 10.0 | 0/18 | **yes** | 19.8 | 20.8 (-2) |
| 370 | N491AZ | B763 | 1.19 | 621 | 93 | level arr JFK | 1332 | 8.7 | 11/43 (rev 2/25) | **yes**, fails nulls | 12.39 | 7.4 | 0/18 | **yes** | 14.3 | 14.8 (+5) |
| 805 | C-GYMC | C56X | 1.27 | 642 | 116 | desc arr JFK | 3191 | 3.8 | 32/43 | no | 13.63 | 9.7 | 0/18 | **yes** | 7.8 | 10.2 (-7) |
| 532 | N137DU | BCS1 | 1.36 | 809 | 93 | desc arr JFK | 5280 | 4.0 | 26/43 | faint fragments only | 13.63 | 5.7 | 0/18 | **yes** | 8.6 | 9.3 (+2) |
| 179 | N816NW | A333 | 1.73 | 754 | 96 | desc arr JFK | 3449 | 6.3 | 1/43 (rev 0/25) | no | 13.12 | 3.1 | 4/18 (0/11 clean) | **yes** | 9.0 | 10.4 (+2) |
| 291 | N174DZ | B763 | 1.76 | 623 | 94 | level arr JFK | 1338 | 7.0 | 3/43 (rev 0/25) | **yes**, fails nulls | 13.12 | 4.6 | 1/18 (0 clean) | **yes** | 7.3 | 8.6 (+5) |
| 462 | N329SL | B38M | 1.88 | 629 | 94 | desc arr JFK | 764 | 9.5 | 10/43 | fragment (false lock on a steady 1050 Hz line) | 6.62 | 1.9 | 18/18 | no | 0.8 | 6.1 (+18) |
| 316 | N780AN | B772 | 2.08 | 1236 | 111 | desc arr JFK | 587 | 8.5 | 0/43 (rev 0/25) | **yes** | 12.87 | 5.5 | 0/18 | **yes** | 6.7 | 8.6 (-20) |
| 3284 | N3118J | BCS3 | 2.34 | 636 | 109 | desc arr JFK | 366 | 2.7 | 37/43 | no | 2.56 | 2.2 | 8/18 | no | 9.0 | 11.8 (+8) |
| 601 | N199DN | B763 | 2.47 | 621 | 95 | desc arr JFK | 3648 | 4.4 | 23/43 | no | 12.63 | 3.6 | 3/18 | faint | 1.2 | 13.6 (+8) |
| 1132 | N623JB | A320 | 2.60 | 770 | 104 | desc arr JFK | 4855 | 6.3 | 6/43 | no | 12.16 | 2.1 | 14/18 | no | 2.6 | 5.9 (+12) |
| 1958 | N437DX | A339 | 2.78 | 636 | 112 | desc arr JFK | 460 | 4.0 | 32/43 | no | 8.80 | 1.9 | 16/18 | no | 8.2 | 8.5 (+2) |
| 114 | VH-ZNC | B789 | 2.94 | 659 | 94 | desc arr JFK | 4509 | 2.2 | 40/43 | no | 50.57 | 1.8 | 18/18 | no | 2.4 | 5.6 (+27) |
| 53 | N996JL | A321 | 2.99 | 629 | 91 | desc arr JFK | 315 | 3.3 | 43/43 | no | 5.80 | 2.2 | 2/18 | no | 4.5 | 4.7 (+1) |
| 957 | N303NY | A21N | 3.15 | 780 | 110 | desc arr JFK | 534 | 9.6 | 0/43 (rev 0/25) | **yes** | 8.64 | 3.0 | 0/18 | no (h inconsistent, nothing visible) | 3.7 | 3.9 (-1) |
| 878 | N955QS | C68A | 3.41 | 620 | 104 | level arr JFK | 4864 | 4.2 | 27/43 | no | 57.76 | 3.3 | 4/18 | no | 1.9 | 2.9 (-2) |
| 3447 | N920XJ | CRJ9 | 4.53 | 629 | 115 | level arr JFK | 300 | 5.6 | 31/43 | no | 12.63 | 1.8 | 13/18 | no | 2.6 | 4.0 (+16) |
| 1279 | N325PQ | CRJ9 | 4.91 | 714 | 96 | desc arr JFK | 391 | 7.6 | 0/43 (rev 0/25) | **yes** | 43.44 | 4.0 | 0/18 | no (h inconsistent, nothing visible) | 0.7 | 2.2 (-18) |
| 149 | JA02WJ | A35K | 5.56 | 4442 | 165 | climb dep JFK | 2613 | 3.6 | 29/43 | not inspected | 13.12 | 4.6 | 2/18 | **yes** (55-61 ms track seen in the A333 figure) | 4.1 | 10.3 (+26) |
| 1058 | LN-RKS | A333 | 5.70 | 735 | 104 | desc arr JFK | 5093 | 5.5 | 29/43 | not inspected | 8.48 | 1.7 | 16/18 | not inspected | 1.2 | 2.1 (+20) |

The full table for all 49 passes, including the pass-1 numbers for the 22 jets at 5.7-10 km (none beat its
nulls in the high band; none has a bump that stands out), is `final_table.csv`.

### Tones

- **Strictly confirmed (beats all 43 nulls and visible): 4 jets.**
  - B737 MAX 8 XA-AMH, 0.88 km: f0 566 Hz, ridge 720 -> 470 Hz through CPA, plus a second parallel ridge about
    25 % higher (770 -> 620 Hz).
  - B777-200 N780AN, 2.08 km: f0 587 Hz, ridge 800 -> 480 Hz, visible for about 40 s.
  - A321neo N303NY, 3.15 km: f0 534 Hz, ridge 770 -> 430 Hz over 50 s; z 10.1 on the full -40..+25 s window too.
    This is in the band of the known A320-family whistle (about 500-700 Hz).
  - CRJ-900 N325PQ, **4.91 km**: f0 392 Hz, a clean S-curve 510 -> 315 Hz over 60 s with no other aircraft in
    the window. It also beats all nulls in pass 1 (z 10.0 vs null max 9.2; inner window z 15.9 vs 6.8).
- **Visible but failing the strict null test: both close B767-300s**, N491AZ (1.19 km, f0 1332 Hz) and N174DZ
  (1.76 km, f0 1338 Hz). Each shows an unmistakable ridge, about 2000 Hz on approach falling to about 1100 Hz,
  and a fainter second harmonic. Two different aircraft of one type giving f0 within 0.5 % is good evidence the
  tone is real (fan blade-pass tone, most likely). They fail the null test for two reasons seen in the PNGs:
  the source frequency is not constant (the approach plateau sits about 8 % above the constant-f0 template and
  wobbles, consistent with thrust changes), and another jet's tone is in the same window 25-80 s away, which a
  shifted template can lock onto.
- **No tone: 12 of 18** (including the third B763 at 2.47 km, the second B38M, the second CRJ9, the A321 and
  A320 without the whistle, both A330s, B789, both A220s, both Citations).
- The specified pass-1 search (+-60 s, constant f0) confirmed only the B772 and the CRJ9. It is too blunt for
  jets: their tones last 20-60 s and drift. Against the specified 7 nulls only, the same two pass clearly; four
  other passes edge past their 7 nulls by 0.2 sd or less with no visible ridge and are not counted.
- Not found: buzz-saw combs (no departure came closer than 5.6 km), fan tones above 2 kHz at source.
- Things in the windows that are **not** jets: the 65-75 Hz pump, boat tones and their harmonic stacks near
  180 Hz and 1050 / 1230 Hz, and short harmonic bursts (323 s, 386 s, 3284-3294 s). Pass 1's "best low f0"
  below 200 Hz for jets is these, not the aircraft.

### Fringes

- 8 passes show a delay track that follows the predicted elevation-angle history: B38M 0.88 km, B763 1.19 km,
  C56X 1.27 km, BCS1 1.36 km, A333 1.73 km, B763 1.76 km, B772 2.08 km, and the A35K climbing at 4.4 km height
  (5.56 km slant, 53 deg elevation). Fitted h: 13.37, 12.39, 13.63, 13.63, 13.12, 13.12, 12.87, 13.12 m.
- The delay runs from about 10 ms at 10 deg elevation to 75 ms overhead (fringe spacing 100 Hz down to 13 Hz),
  visible only in roughly 50-600 Hz. That is why pass 1 (100-5000 Hz, 2 s averaging, h <= 40 m) missed it: its
  only exceedances were marginal (for example h = 0.78 m, z 3.1 against a null maximum of 2.8) and wrong.
- Jets beyond about 2.5 km and below about 15 deg elevation show no fringes.
- This is a direct geometric measurement (sin of elevation versus time), independent of any tone, and it comes
  from the broadband roar that the tools currently discard.

### Envelope

- Inside 2 km, 6 of 7 jets are 7-20 dB above the floor at the predicted heard CPA; the peak falls within -7..+5 s
  of it. The exception is B38M N329SL (0.8 dB at CPA, later peak not its own).
- 2-3.5 km: mixed (1.2-9 dB). Beyond 3.5 km: 0.7-4 dB, not distinguishable one at a time.

## Propeller calibration (same pass-1 tone search)

| Reg | Type | Slant km | Best f0 Hz (README truth) | z | Max null z | Nulls >= true | z vs the 7 specified nulls (max null) |
|---|---|---|---|---|---|---|---|
| N22NY | PC12 | 6.12 | 113.5 (113.8) | 34.0 | 14.7 | 0/37 | 30.8 (13.3) |
| N93CQ | B350 | 3.64 | 126.0 (125.6) | 28.2 | 7.5 | 0/37 | 25.9 (6.9) |
| N7681Y | PA30 | 8.19 | 84.0 (84.0) | 21.5 | 9.7 | 0/37 | 20.2 (9.1) |

Also N501EX C208 8.42 km: 94.0 Hz, z 22.5 vs 20.8 (0/37); R44 N829RP 4.07 km: 135.5 Hz, z 10.9 vs 10.5 (0/37);
B350 N360NY 7.26 km: not confirmed (z 8.1 vs 12.9). In the high band (600-6000 Hz) no propeller aircraft shows
anything. For comparison the best jet tones score z 7-10 against null maxima of 5.6-8.4: real, but on these
(not identical) statistics 3-4 times weaker than the two known propeller passes.

## Timing alignment over the whole recording (200-2000 Hz)

Mean level above the running floor at the predicted jet heard-CPA times, against 118 clock shifts:

| Set | n | At true clock | Shifted clocks (mean +- sd) | z | Shifts as good | Envelope peak within -5..+15 s (true vs shifted) |
|---|---|---|---|---|---|---|
| Jets <= 2 km | 7 | 9.65 dB | 2.53 +- 1.36 | 5.3 | 0/118 | 86 % vs 23 +- 19 % (1/118) |
| Jets <= 3.5 km | 16 | 6.60 dB | 2.36 +- 0.83 | 5.1 | 0/118 | 75 % vs 22 +- 12 % (0/118) |
| Jets <= 5 km | 18 | 6.04 dB | 2.25 +- 0.79 | 4.8 | 0/118 | 67 % vs 21 +- 12 % (0/118) |
| Jets <= 10 km | 42 | 3.79 dB | 1.95 +- 0.45 | 4.1 | 0/118 | 38 % vs 21 +- 7 % (0/118) |
| Jets 5-10 km only | 24 | 2.11 dB | 1.75 +- 0.51 | 0.7 | 31/118 | 17 % vs 21 +- 9 % |
| Non-jets <= 10 km | 7 | 2.41 dB | 1.85 +- 0.94 | 0.6 | 26/118 | 43 % vs 20 +- 14 % |

Scanning the clock in 1 s steps, the jets <= 3.5 km curve peaks at **+1 s** with a width of about 25 s
(`timing_alignment.png`). So jet timing alone is detectable here and pins the clock to a few seconds, entirely
from jets inside 3.5 km. The 50-200 Hz band is weaker (z 4.1), 2000-6000 Hz weaker still (z 2.9).

An earlier run of this statistic was wrong: the file ends in a fade to digital silence, which corrupted the
running floor for the last 90 s. Fixed by never sampling the last 2 s; the numbers above are after the fix.

## Files

- Pass table: [`passes.csv`](../oyster_bay_jet_check/results/passes.csv)
- Final merged table: [`final_table.csv`](../oyster_bay_jet_check/results/final_table.csv) (also `summary.csv`, `envelope_bumps.csv`, same folder)
- Raw results, in [`results/`](../oyster_bay_jet_check/results/): `results.jsonl` (pass 1), `refine.jsonl` (pass 2), `timing_alignment.json`, `oat_report.txt`. Too big for the repo, so only in `$FLYOVER_DATA/work/jet-check/` (script 01 and 02 rebuild them): `curves.npz` (templates), `nearby_traces.json` (raw ADS-B points of the 237 kept aircraft)
- Scripts: `common.py`, `01_scan_traces.py`, `02_pass_table.py`, `03_envelope.py`, `04_pass_analysis.py`, `05_summarize.py`, `06_refine.py`, `07_final_table.py` in [`../oyster_bay_jet_check/`](../oyster_bay_jet_check/); logs `01_scan.log`, `03_run.log`, `04_run.log`, `06_run.log` in [`results/`](../oyster_bay_jet_check/results/)
- Figures: `$FLYOVER_DATA/work/jet-check/png/` (not in the repo; script 04 and 06 redraw them) holds `<pass>_spec.png` and `<pass>_fringe.png` for all 49 passes and `<pass>_refine.png` for 23. Four of them, plus the two overview figures, are in the repo under [`results/`](../oyster_bay_jet_check/results/) as 256-colour copies. Most informative:
  - [`0d113a_0692_refine.png`](../oyster_bay_jet_check/results/figures/0d113a_0692_refine.png) (B38M 0.88 km: full fringe track and tone)
  - `$FLYOVER_DATA/work/jet-check/png/aa9093_0316_refine.png` (B772: tone, plus the fringe tracks of three successive jets)
  - `$FLYOVER_DATA/work/jet-check/png/a32bba_0957_refine.png` (A321neo 534 Hz whistle at 3.15 km)
  - [`a38237_1279_spec.png`](../oyster_bay_jet_check/results/figures/a38237_1279_spec.png) (CRJ9 392 Hz S-curve at 4.91 km)
  - [`a613e7_0370_spec.png`](../oyster_bay_jet_check/results/figures/a613e7_0370_spec.png) (B763: 2 kHz fan tone and fringes)
  - `$FLYOVER_DATA/work/jet-check/png/a1286c_0291_spec.png` (the other B763, same f0)
  - `$FLYOVER_DATA/work/jet-check/png/a09590_0532_refine.png`, `ab20e7_0179_refine.png` (fringes without a tone)
  - [`a1dfeb_2156_spec.png`](../oyster_bay_jet_check/results/figures/a1dfeb_2156_spec.png) (N22NY calibration)
  - [`envelope_overview.png`](../oyster_bay_jet_check/results/envelope_overview.png), [`timing_alignment.png`](../oyster_bay_jet_check/results/timing_alignment.png)

## Conclusion

In this recording jets are not silent for our purposes. Sixteen jets pass within 3.5 km in the hour, against
two usable propeller passes, and the close ones carry three kinds of information:

- **Timing** (loudness): reliable inside about 2.5 km, good to a few seconds, and enough on its own to fix the
  clock offset against ADS-B.
- **Elevation-angle history** (ground-reflection fringes): clear for 7 jets inside about 2 km plus one
  high-elevation departure, with one consistent microphone height of about 13 m. It needs no tone at all.
- **Doppler curve** (tones): present for a third of the jets inside 5 km, at 390-1340 Hz, out to 4.9 km in one
  case. Weaker than the propeller tones (z 7-10 against 28-34) and harder to use, because the tone lasts only
  20-60 s and its source frequency can drift by several percent.

What jets do not give here: anything beyond 5 km, and a tone on demand (12 of 18 close jets had none). One
recording at one site; the 13 m microphone height over water probably helps the fringes, and a low microphone
would push them to higher frequencies and wider spacing.
