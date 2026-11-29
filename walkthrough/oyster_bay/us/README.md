# Oyster Bay: searching every flight in the US, from the real audio

Given only the recording and its date (2026-09-08), find where it was made. The search covers every
aircraft adsb.lol saw over the continental US that day; the answer key is read only at the end, to grade.

**Result (pipeline v2, fly-overs traced by hand):** the pipeline's top answer is the true pair, N22NY (Pilatus PC-12) and N93CQ (King Air 350).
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

The numbers in this table are the v2 Oyster Bay run above; what v3.1 changes in each step follows the table.

| Step | Question it answers | Oyster Bay numbers (v2) | Time (4 cores) |
|---|---|---|---|
| 1 `step1_extract.py` | Where was every aircraft over the US that day? | 46,314 aircraft | 5 min |
| 2 `step2_pairs.py` | Which two real planes could have made fly-overs 1 and 2, and where would the microphone be? A plane is closest when it is abeam you, so the microphone sits on the line through the plane at right angles to its heading. Two planes' lines cross at one spot; keep it if the timing (918.6 ± 12 s) and the steepness of both curves fit there. | 126,249 propeller flight pieces, 32 million sample pairs checked → **3,190 flight pairs** | 1 min |
| 3 `step3_quiet.py` | Quiet check: while the recording hears nothing, did a propeller plane pass within 3 km (helicopter 2.5 km)? It would have been heard, so that spot is wrong. Jets are not counted: an airliner roars but makes no propeller tone. | **1,204 pairs** pass | 1 min |
| 4 `step4_score.py` | The audio test: for 81 spots around each crossing, `afg` models the exact curves a microphone there would hear from the two planes' real paths, including turns, climbs and the sound's travel time. It measures how bright the spectrogram is along both curves on one shared clock, then refines the best 40 pairs to 25 m and checks the model follows the traced ridge. | 90,477 spots scored; true pair 4th after the coarse pass, **1st after the fine pass** | 3 min |
| 5 `step5_holdout.py` | Hold-out: the recording has a faint third fly-over at ~1,409 s that steps 2–4 never used. At each top spot, on its own clock, does a real non-jet plane pass within 10 km at that moment? | **only #1 passes**: N7681Y (PA-30) 8.2 km away, heard at 1,406 s | 1 min |

### What pipeline v3.1 changes (the current code)

v3 and v3.1 were written after test-suite clip TS01 (its history is in [BLIND.md](BLIND.md)). The Oyster Bay
numbers above are from v2 and have not been re-run for this page.

- **0, picking fly-overs (`pick_events.py`).** Fly-overs fitted beyond 10 km are refused. Two kept candidates are
  the same pass only if they are heard closest within 8 s at speeds within 25 %. Two detection boxes that touch
  are also tried as one, and the merge replaces a part only if it fits better.
- **Multi-pair search (steps 2-4).** With 5 or more kept fly-overs, up to 6 pairs of fly-overs are searched, each
  holding out all the others. Each extra search gets its own config in `recordings/<name>/S<k>/` and its own work
  folder `$WALK_DATA/us/<name>/S<k>/`; `run.sh` runs steps 2-4 once per search. With fewer than 5 fly-overs only the
  primary pair (the two strongest, as in v2) is searched, because one hold-out per search is too little evidence.
- **4, audio score.** The fine pass refines the best 100 pairs (v2: 40), and step 5 checks the best 25 distinct
  pairs of each search (v2: 15).
- **5, hold-out check.** A pilot can change engine power during a pass (TS01's hold-out did), so the pitch drops
  more than Doppler allows. When the candidate plane's ADS-B shows a climb-rate change of 1.5 m/s or more, or the
  fly-over's fitted speed is at least 1.25 × the plane's real speed, the check allows one pitch step of up to 25 %
  at closest approach. The mean pitch still stays within ±8 %. The luck check uses the same rule, and skips any
  wrong time that would land the hold-out on another measured fly-over. A fly-over that the primary search's
  finalists confirm only with a pitch step is suspect, and searches built on it are dropped.
- **5, verdict.** Answers are ranked by **p_luck**, the chance that luck alone gives their evidence over their own
  hold-outs. E[others] is the expected number of other answers that luck would make as unlikely. "Located" needs one
  answer on top, alone, with E[others] < 0.5. Finalists of different searches that agree (within 2 km and 10 s) are
  one answer and pool their confirmed hold-outs.
- **Clock option.** When the recording's start time is known, pass it in: step 2 keeps only pairs whose planes are
  heard at those UTC moments, and step 5 keeps only finalists whose start is within the tolerance + 4 s. On TS01 this
  cut 9,503 flight pairs to 10.

### What pipeline v4 adds: the traffic check (step 6)

v4 was written after the graded TS02-TS06 runs of v3.1 ([BLIND.md](BLIND.md)). Two things had gone wrong there.
Where the true pair was found, one hold-out fly-over was too little evidence to name it. And in three of five
clips the picker never offered the true pair at all.

- **6, traffic check (`step6_traffic.py`), which now gives the verdict.** A candidate is a spot and a clock. The
  flight archive then says which other propeller planes and helicopters passed within 10 km during the recording,
  when, and what Doppler curve each would draw there. Step 6 looks for every one of those curves in the
  spectrogram itself, with the engine pitch left free. It does not use the picker's traces, so a pass the picker
  missed or mismeasured still counts.
  - Each pass gets a p-value from the same curve laid at every other time of the recording.
  - A candidate's passes are combined into one number, Z. (Z2, the same without its best pass, is reported too: it
    says whether the answer rests on one aircraft.)
  - Every candidate's whole set of passes is then moved together to every other time. "Located" needs the best
    candidate at its own clock to beat the best of all candidates in at least 99 % of those shifts (family-wise
    p ≤ 0.01), with no rival answer elsewhere. Between 1 % and 10 % the best candidate is reported as "ambiguous".
  - Candidates come from step 4's fine pass (its best 100 pairs per search) and, as a second family tested on its
    own, from the pairs down to rank 1,000 of step 4's coarse ranking, each refined quickly. Brightness under two
    curves cannot order twenty thousand pairs finely enough for a cut at 100: true pairs have ranked 40th and
    594th. Both families are paid for together (Bonferroni).
  - The answer's spot and start time come from one last fit over its two search fly-overs and every clearly found
    pass together, so the start time is set by every aircraft heard, not by two.
- **0, picking fly-overs.** Fly-overs come in two grades. Grade A is the v3 rule. Grade B keeps what v3.1 dropped
  but the graded runs showed to be real: residual up to 2 %, a fitted speed between 150 and 160 m/s, or two
  touching boxes that only fit as one. Grade A always ranks first. A doubtful fly-over now costs search time, not
  correctness, because step 6 checks every candidate it leads to.
- **Three searches.** The primary pair, then the next two pairs of best-ranked fly-overs, at least 60 s apart. One
  mismeasured or untracked fly-over among the best three still leaves a pair of real ones. All searches hand their
  candidates (every spot step 4 kept for the best 100 pairs) to step 6.
- **5, hold-out check.** Unchanged, and still run: its verdict is reported next to step 6's as a cross-check.
- **2, pairing.** Same result, four processes (about 2 min instead of 5.5).

What step 6 does not cover is listed at the top of `step6_traffic.py`. TS01-TS06 are development data for v4.

## The top of the ranking (v2)

| # | Pair | Audio score | Held-out fly-over | Distance from the answer |
|---|---|---|---|---|
| 1 | N22NY PC-12 + N93CQ King Air 350 | 18.97 | N7681Y at 8.2 km, 1,406 s | **0.11 km** |
| 2 | N811KV P180 + N969TM SR22 (Florida) | 18.76 | nothing | 1,692 km |
| 3 | N526TW PC-12 + N69622 C310 (Long Island) | 18.33 | nothing | 102 km |
| 4 | N946RB PC-12 + N779C SR22 (Texas) | 18.28 | nothing | 2,291 km |
| 5 | N979CT BE20 + N970NA PC-12 (Colorado) | 18.25 | nothing | 2,674 km |

Each of the 15 checked had a 0–5 % chance of passing the hold-out by luck (how many slow planes pass that
spot in a day × 30 s ÷ 86,400 s). That adds up to about 0.25 lucky passes expected among them.

## What to be careful about (v2 run)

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
python step1_extract.py && python step2_pairs.py && python step3_quiet.py && python step4_score.py && python step5_holdout.py && python step6_traffic.py
```

Or run everything for one recording, ending with the reports below (the picker, then steps 1-6, with steps 2-4
once per search; `REPORTS=0` stops after step 6):

```bash
WALK_DATA=/path/with/space ./run.sh NAME path/to/audio YYYY-MM-DD [answer_key.json]
```

When the recording's start time is known (a trusted clock), pass it and a tolerance in seconds:

```bash
START_UTC=2024-01-01T12:00:00.0 CLOCK_TOL=3 WALK_DATA=/path/with/space ./run.sh NAME path/to/audio YYYY-MM-DD
```

The picker writes it to `recordings/NAME/config.json` as `clock`. A recording whose config already exists keeps
its settings, so delete `recordings/NAME/` (or use a new NAME) to change the clock. Extra searches appear as
`recordings/NAME/S2/`, `S3/` and `$WALK_DATA/us/NAME/S2/`, ...; their logs are
`$WALK_DATA/NAME.S2.pairs.log` and so on. Delete a step's output in `$WALK_DATA/us/NAME/` (or a search's folder) to
run it again.

## See what a run did

Every run ends with two reports in `$WALK_DATA/us/NAME/report/`, built from that run's own outputs:

- `slides/index.html`, the deck (`slides.py`). It starts with every aircraft over the US that day on a map and
  narrows down step by step: the fly-overs found in the spectrogram, every flight pair that fits them, the quiet
  check, the audio score, the finalists, the hold-out check, the other searches, the traffic check (the other
  aircraft found at the answer, and the one test that decides) and the verdict. It ends on a regional map, a
  street map and a satellite close-up of the answer. Each slide shows its equations, the numbers from this run, what it
  read and wrote, and (click **code**) the functions that did it. `run.kml` opens the answer, the finalists and
  both planes' 3-D paths in Google Earth. `--pdf` also prints the deck to `slides.pdf`.
- `trace/index.html`, the trace (`trace_report.py`): every step with all its equations, code and numbers.

The "by hand" slides (`by_hand.py`) put this run's numbers into each step's equations, so every result can be
redone with a calculator; they reproduce the pipeline's own values (the predicted-curve average matches the
scorer's score, the luck sum matches step 5). Both reports open by double-clicking `index.html`; keep its folder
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
