# Oyster Bay: searching every flight in the US, from the real audio

Given only the recording and its date (2026-09-08), find where it was made. The search covers every
aircraft adsb.lol saw over the continental US that day; the answer key is read only at the end, to grade.

**Result:** the pipeline's top answer is the true pair, N22NY (Pilatus PC-12) and N93CQ (King Air 350).
- The spot is **110 m** from the true microphone position.
- The recording start is **0.4 s** off.
- It wins out of 3,190 flight pairs that could geometrically have made the two fly-overs.

On the audio alone its lead is only 1 %. The held-out third fly-over is what separates it: of the top 15
candidates, only the true spot has a plane there at that moment.

## What is being measured, in plain words

1. **The sound.** A propeller plane hums at a steady pitch. Flying towards you it sounds higher, flying
   away lower, like a passing siren. On a spectrogram (a picture of sound: time left to right, pitch
   bottom to top, brightness = loudness) one pass draws a falling curve.
2. **What one curve tells us.**
   - *When* the plane was closest: the middle of the fall.
   - *How steep* the fall is: steepness = speed² ÷ distance, so close or fast planes fall sharply.
   - The plane's own *pitch*.
   - Its *speed*, in principle, from the gap between the high and low ends. Here those ends are too faint
     to read, so timing and steepness carry the search.
3. **Two curves fix a place.** Fly-over 1 is at 2155 s and fly-over 2 at 3074 s, 918.6 s apart. Somewhere,
   one real plane passed a spot making curve 1, and 918.6 s later another passed the same spot making
   curve 2. Almost nowhere in the country fits both.
4. **The flight data.** Every airliner and most small planes broadcast their GPS position (ADS-B).
   adsb.lol archives a whole day: 79,049 aircraft worldwide, 46,314 of them over the US on this day.

## The steps

| Step | Question it answers | Oyster Bay numbers | Time (4 cores) |
|---|---|---|---|
| 0 `step0_enf.py` | When was it recorded, from its mains hum? Rebuild the Eastern, Western and Texas grids' frequency for the whole date from public seismometers (`seismic-enf/`) and slide the recording's hum along both. Used only if it is clear ("dated"); a recording without hum is searched as before. | 360 Hz hum; **Eastern grid, start 20:17:29 UTC** (r 0.79; best other start 0.35, best Western 0.42, best Texas 0.38) | 11 min first time, 1 min cached |
| 1 `step1_extract.py` | Where was every aircraft over the US that day? | 46,314 aircraft | 5 min |
| 2 `step2_pairs.py` | Which two real planes could have made fly-overs 1 and 2, and where would the microphone be? A plane is closest when it is abeam you, so the microphone sits on the line through the plane at right angles to its heading. Two planes' lines cross at one spot; keep it if the timing (918.6 ± 12 s) and the steepness of both curves fit there. | 126,249 propeller flight pieces, 32 million sample pairs checked → **3,190 flight pairs** | 1 min |
| 3 `step3_quiet.py` | Quiet check: while the recording hears nothing, did a propeller plane pass within 3 km (helicopter 2.5 km)? It would have been heard, so that spot is wrong. Jets are not counted: an airliner roars but makes no propeller tone. | **1,204 pairs** pass | 1 min |
| 4 `step4_score.py` | The audio test: for 81 spots around each crossing, `afg` models the exact curves a microphone there would hear from the two planes' real paths, including turns, climbs and the sound's travel time. It measures how bright the spectrogram is along both curves on one shared clock, then refines the best 40 pairs to 25 m and checks the model follows the traced ridge. | 90,477 spots scored; true pair 4th after the coarse pass, **1st after the fine pass** | 3 min |
| 5 `step5_holdout.py` | Hold-out: the recording has a faint third fly-over at ~1,409 s that steps 2–4 never used. At each top spot, on its own clock, does a real non-jet plane pass within 10 km at that moment? | **only #1 passes**: N7681Y (PA-30) 8.2 km away, heard at 1,406 s | 1 min |

## The top of the ranking

| # | Pair | Audio score | Held-out fly-over | Distance from the answer |
|---|---|---|---|---|
| 1 | N22NY PC-12 + N93CQ King Air 350 | 18.97 | N7681Y at 8.2 km, 1,406 s | **0.11 km** |
| 2 | N811KV P180 + N969TM SR22 (Florida) | 18.76 | nothing | 1,692 km |
| 3 | N526TW PC-12 + N69622 C310 (Long Island) | 18.33 | nothing | 102 km |
| 4 | N946RB PC-12 + N779C SR22 (Texas) | 18.28 | nothing | 2,291 km |
| 5 | N979CT BE20 + N970NA PC-12 (Colorado) | 18.25 | nothing | 2,674 km |

Each of the 15 checked had a 0–5 % chance of passing the hold-out by luck (how many slow planes pass that
spot in a day × 30 s ÷ 86,400 s). That adds up to about 0.25 lucky passes expected among them.

## With the mains-hum clock (step 0)

Run on 2026-11-28 with fully automatic fly-over picks (`recordings/oyster_bay_auto`), `./run.sh` end to end:

| | Without the hum | With the hum |
|---|---|---|
| Pairs passing the quiet check | 3,056 | 3,056 |
| ... on the Eastern grid | | 2,138 |
| ... with a clock within ±10 s of the hum's start | | 3 |
| Both (what step 4 scores) | 3,056 | **2** |
| Verdict | located (earlier run, same picks) | **located: the true pair, 0.12 km off, clock 1.0 s from the hum** |

The hum alone removes all but 2 of 3,056 candidate pairs before any audio scoring, because a wrong pair implies
a recording start that differs from the true one by minutes or hours. The date was given; the hum searched all
82,801 possible starts that day on each grid. Step 0's outputs (both day records, their per-station tracks, the
match curves) are kept in `recordings/oyster_bay_auto/enf/`, about 11 MB, so they survive the container
(`seismic-enf/DATA.md`).

Limits: only recordings that carry mains hum (mains-powered or near mains wiring) benefit;
the "dated" rule (r ≥ 0.5, leads ≥ 0.2) was set on this recording and two wrong-day controls, so it needs a blind
test with hum before it can be trusted.

## What to be careful about

This is **not a blind test**. The settings were fixed before this nationwide run, but three of them were
chosen after seeing earlier results on this same recording:
- **Jets don't count in the quiet check.** A regional run with `afg`'s default (jets within 2.5 km count)
  threw out the true spot: it sits under the LaGuardia approach, with 22 jets inside 3.5 km during the hour.
  dopplertrack and doppler-locate both count only non-jets, but the change was made after seeing that.
- **Pitch sweep ±8 %.** The straight-line fit of fly-over 2 says 132 Hz; the real, descending King Air
  needs 125.6 Hz. `afg`'s default ±0.6 % could not reach that. doppler-locate uses ±8 % for the same reason.
- **Hold-out rule.** Timing only, any non-jet within 10 km and ±15 s. It was set in an earlier session
  after seeing the answer.

Other limits:
- The two fly-overs' boxes were traced by hand. The detector does rank them first and second, but it is
  not yet automatic end to end.
- The audio alone gives only a 1 % lead; without a third fly-over the honest verdict would be "ambiguous".
- 87 of the 1,204 pairs could not be scored because their ADS-B has gaps around one of the passes.

The real test is a new recording run with these settings frozen.

## Run it

Needs ~10 GB free in `WALK_DATA` and network access to github.com (the day's flight archive), the AWS terrain
tiles and the tar1090-db type table. Step 1 downloads the day's adsb.lol archive (`adsblol/globe_history_YYYY`,
release `vYYYY.MM.DD-planes-readsb-prod-0`, about 4 GB) into `$WALK_DATA/adsb/` if it is not there yet, resuming
a part that was cut off; it lists the parts through GitHub's API and, where that is refused, by trying the
release's download links (`.tar.aa`, `.tar.ab`, ...). For the steps run one by one, the spectrogram comes from
`afg_cli.py spectrogram audio/oyster_bay.webm --out work/oyster_bay` (default settings); `run.sh` makes its own.

```bash
export WALK_DATA=/path/with/space OYSTER_SPEC=$PWD/work/oyster_bay.spec.npz
cd walkthrough/oyster_bay/us
python step0_enf.py AUDIO && python step1_extract.py && python step2_pairs.py && python step3_quiet.py && python step4_score.py && python step5_holdout.py
```

Or run everything for one recording, ending with the reports below:

```bash
WALK_DATA=/path/with/space ./run.sh NAME path/to/audio YYYY-MM-DD [answer_key.json]
```

## See what a run did

Every run ends with two reports in `$WALK_DATA/us/NAME/report/`, built from that run's own outputs:

- `slides/index.html`, the deck (`slides.py`). It starts with every aircraft over the US that day on a map and
  narrows down step by step: the fly-overs found in the spectrogram, every flight pair that fits them, the quiet
  check, the audio score, the finalists, the hold-out check and the verdict. It ends on a regional map, a street
  map and a satellite close-up of the answer. Each slide shows its equations, the numbers from this run, what it
  read and wrote, and (click **code**) the functions that did it. `run.kml` opens the answer, the finalists and
  both planes' 3-D paths in Google Earth. `--pdf` also prints the deck to `slides.pdf`.
- `trace/index.html`, the trace (`trace_report.py`): every step with all its equations, code and numbers.

The "by hand" slides (`by_hand.py`) put this run's numbers into each step's equations, so every result can be
redone with a calculator; they reproduce the pipeline's own values (the predicted-curve average matches the
scorer's score, the luck sum matches step 5). Every deck is also written as one self-contained file, `report/slides/NAME-slides.html` (figures and maths inside, about 13 MB), to download or send and open with a double-click anywhere. Both reports also open by double-clicking `index.html`; keep its folder
together (`fig/`, `mathjax.js`). The equations render offline from the bundled `mathjax.js`; without a network
only the fonts and map tiles fall back (the maps are already drawn into the figures).

The maps use Esri basemap tiles, credited on each map, and are cached in `$WALK_DATA/tiles/`. An answer key with
`"private": true` is never drawn on a map. Keep the decks out of the repository: a correct answer for a
volunteer's recording is their location.

Each recording has a folder under `recordings/` with `config.json` (UTC date, length, the two search
fly-overs, hold-out times) and, for grading only, `answer_key.json`; pick one with `RECORDING=recordings/<name>`
(default `oyster_bay`). In `recordings/oyster_bay/` the fly-overs were traced by hand (`afg_cli.py trace --steady 20`
on the default spectrogram, then `fit`); `results/holdout.json` there holds the final top 15.

`pick_events.py` measures the fly-overs of a new recording by a fixed rule instead (detect, trace, fit, keep
plausible passes). It is being tuned on Oyster Bay (`recordings/oyster_bay_auto/`) before a blind test: so far it
finds E1 and E2 but keeps boat-like sounds as hold-outs and misses the faint plane at 1,409 s.
