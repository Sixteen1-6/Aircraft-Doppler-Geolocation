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

The numbers in this table are the v2 Oyster Bay run above; what v3.1 and v4 changed in each step follows the table.

| Step | Question it answers | Oyster Bay numbers (v2) | Time (4 cores) |
|---|---|---|---|
| 1 `step1_extract.py` | Where was every aircraft over the US that day? | 46,314 aircraft | 5 min |
| 2 `step2_pairs.py` | Which two real planes could have made fly-overs 1 and 2, and where would the microphone be? A plane is closest when it is abeam you, so the microphone sits on the line through the plane at right angles to its heading. Two planes' lines cross at one spot; keep it if the timing (918.6 ± 12 s) and the steepness of both curves fit there. | 126,249 propeller flight pieces, 32 million sample pairs checked → **3,190 flight pairs** | 1 min |
| 3 `step3_quiet.py` | Quiet check: while the recording hears nothing, did a propeller plane pass within 3 km (helicopter 2.5 km)? It would have been heard, so that spot is wrong. Jets are not counted: an airliner roars but makes no propeller tone. | **1,204 pairs** pass | 1 min |
| 4 `step4_score.py` | The audio test: for 81 spots around each crossing, `afg` models the exact curves a microphone there would hear from the two planes' real paths, including turns, climbs and the sound's travel time. It measures how bright the spectrogram is along both curves on one shared clock, then refines the best 40 pairs to 25 m and checks the model follows the traced ridge. | 90,477 spots scored; true pair 4th after the coarse pass, **1st after the fine pass** | 3 min |
| 5 `step5_holdout.py` | Hold-out: the recording has a faint third fly-over at ~1,409 s that steps 2–4 never used. At each top spot, on its own clock, does a real non-jet plane pass within 10 km at that moment? | **only #1 passes**: N7681Y (PA-30) 8.2 km away, heard at 1,406 s | 1 min |

### What pipeline v3.1 changed

v3 and v3.1 were written after test-suite clip TS01 (its history is in [BLIND.md](BLIND.md)). The Oyster Bay
numbers above are from v2 and have not been re-run for this page.

- **0, picking fly-overs (`pick_events.py`).** Fly-overs fitted beyond 10 km are refused. Two kept candidates are
  the same pass only if they are heard closest within 8 s at speeds within 25 %. Two detection boxes that touch
  are also tried as one, and the merge replaces a part only if it fits better.
- **Multi-pair search (steps 2-4).** With 5 or more kept fly-overs, up to 6 pairs of fly-overs are searched, each
  holding out all the others. Each extra search gets its own config in `recordings/<name>/S<k>/` and its own work
  folder `$WALK_DATA/us/<name>/S<k>/`; `run.sh` runs steps 2-4 once per search. With fewer than 5 fly-overs only the
  primary pair (the two strongest, as in v2) is searched, because one hold-out per search is too little evidence.
  (v4: always up to 3 pairs, see below.)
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
  spectrogram itself, with the engine pitch left free. The search for these other aircraft uses none of the
  picker's traces, so a pass the picker missed or mismeasured still counts. (The traces and fits of the
  candidate's own two fly-overs are used to blank their ridges, for their traced half-spans in the own-stretch
  mask below, to filter the second family below, and in the final fit.)
  - Each pass gets a p-value from the same curve laid at every other time of the recording. Passes heard within
    8 s of each other count once. At most the 40 nearest passes are tested per candidate.
  - Evidence must come from audio that did not choose the candidate, and every rule about that is the same at the
    candidate's own clock as at every shifted one. The stretch of each of its own two search fly-overs (the time
    the candidate hears that plane closest ± the fly-over's traced half-span, 60 s if the fit file has none)
    counts as unusable audio for that candidate, and the own fly-overs' ridges are blanked. A pass's stretch of
    audio is its closest approach ± h, h = √3 × distance ÷ speed kept between 30 and 120 s. Wherever a pass is
    laid, at its own clock or at a shifted one, it is read on the clear part of its stretch only; with too little
    of it clear it has no value there. No pass is left out for where it lies: the passes whose stretch overlaps
    an own stretch are only counted (`n_overlap` in `traffic.json`; older files have `n_overlap_skipped`, from a
    rule that left them out at the own clock only).
  - The candidate's own two aircraft are not tested at all: their tracks and the clock were fitted together, so
    any other pass of theirs sits where that fit put it. Their passes are left out before the nearest 40 are
    taken (`n_own_plane_skipped`, usually with the two fly-overs themselves among them).
  - A candidate's passes are combined into one number, Z, at each clock shift counting only the passes that can
    be heard there (live); `n_tests` is that count at the candidate's best shift. (Z2, the same without its best
    pass, is reported too: it says whether the answer rests on one aircraft. A verdict whose best candidate has
    Z2 = 0 is marked "the evidence is one aircraft".)
  - Candidates come in two families. The first is step 4's fine pass (every spot it kept for its best 100 pairs
    per search). The second is the pairs further down step 4's coarse ranking, to rank 1,000 per search, each
    refined quickly at its best coarse spot and kept if its curves follow the traced ridges. Brightness under two
    curves cannot order many thousands of pairs finely enough for a cut at 100: on a development clip the true
    pair lay several hundred places down the coarse ranking. Only a pair that already has a candidate from step 4
    is skipped (the same two aircraft at other times are another pair), so a pair among step 4's best 100 whose
    every refined spot failed the ridge check there is tried again here and joins the second family if it passes.
  - Every candidate's whole set of passes is then moved together to every other clock shift, and the shifts are
    cut into blocks of ±4 s (8.8 s wide). Each family has its own null: the best Z of any of its candidates in
    each block. A family's p = (1 + blocks whose best reaches the family's best Z at its own clock) ÷ (blocks + 1).
    The family-wise p is the number of families times the smaller of their p (Bonferroni), so the second family
    costs step 4's candidates a factor of two in p, not a higher null. The best candidate is the one with the
    highest Z in the family with the smaller p.
  - Every candidate is judged against its own family's null: it stands out if its Z is above that null's
    1 − 0.01 ÷ families quantile (99.5 % with two families). Candidates within 2 km and 10 s of each other are one
    answer. An echo of the best candidate is a candidate within 20 km of it whose clock differs by at most 10 s
    plus the sound's travel time between the two spots (the same traffic heard from nearby). A rival is another
    answer with a candidate that stands out and is not an echo. The spread is the distance from the best
    candidate to the farthest candidate that stands out and is an echo or belongs to its answer.
  - "Located" needs family-wise p ≤ 0.01, no rival, a null that passes its self-check (next bullet), and at least
    200 blocks (about 31 min of audio). With two families and a recording under about an hour, p ≤ 0.01 means the
    best candidate must beat every other block. A spread over 2 km is reported as a region. With family-wise
    p ≤ 0.10 but not located, the best candidate is reported as "ambiguous" (with one candidate of each rival
    answer, when p ≤ 0.01 and there are rivals). Above 0.10 the verdict is "not located".
  - The self-check. Every answer away from the best should be wrong, so its own value at its own clock should beat
    95 % of its own other blocks only by chance. With B blocks that chance is at most rate = floor(0.05 × (B + 1)) ÷
    (B + 1), 5 % or a little under. One candidate is counted per answer, the first in the list, a choice that does
    not look at its traffic. Not counted are the best candidate's own answer, its echoes, and any answer whose
    counted candidate has no pass to test. The null is said to leak if more answers are lucky than the 99 %
    binomial bound for that rate allows, or if in any one search more of its answers are lucky than that search's
    own binomial bound at 1 − 0.01 ÷ S allows (S searches with an answer counted; a leak that hangs on one search's
    geometry can be cancelled in the pooled count by another search). Then "located" is withheld, and every
    verdict that reports a candidate says "the null fails its self-check". It is a coarse alarm, not a proof.
    The bound takes the answers as independent, and answers that share traffic are not. It tests the 5 % level
    while the verdict acts in the far tail, where a leak can be much larger. With few other answers it sees
    little; `traffic.json` says whether the check was "informative" (whether twice the nominal rate would trip the
    pooled alarm at least half the time).
  - The answer's spot and start time come from one last fit over its two search fly-overs and every clearly found
    pass together. It is not part of the test and cannot change the verdict. It moves the spot by at most 400 m
    and the clock by about 4 s at most. The two loud search fly-overs weigh most in it, it searches the clock
    around step 4's clock and not around the shift the traffic check found, and its result replaces the tested
    spot and clock without a check that the two agree (`traffic.json` keeps both).
  - Known limits, as stated at the top of `step6_traffic.py`:
    - Step 3's quiet check threw out candidates with a close plane in a silent stretch. For a wrong candidate that
      survived, this raises its chance of a match at its own clock, per pass step 3 tested, by at most
      1 ÷ (1 − quiet seconds ÷ recording length), and that to the power k for evidence that needs k such passes.
      From the development clips' search configs the bound is 1.4 for three searches and at most 1.16 for the
      other fifteen. Each run prints its own and stores it in `traffic.json` (`step3_selection`). The statistic
      is not corrected for it, and the null does not see the selection. Where the only stretch between two quiet
      ones holds a loud third fly-over, it pushes the surviving candidates' close passes onto that fly-over at
      their own clock; the per-search alarm is what catches such a search.
    - The mask assumes that other traffic is placed independently of the own fly-over times. That was measured on
      the development clips but cannot be enforced.
    - The mask uses each own fly-over's traced half-span, but a fly-over can be heard beyond it, and step 4's
      score reads 60 s either side of each fly-over whatever the traced span. That audio stays readable at every
      clock shift alike, so it does not favour the own clock, but a real pass there can be dimmed. Masked audio is
      lost as evidence even for a true candidate.
    - At a site where a plane circles, the other laps of the candidate's own two aircraft are real evidence, and
      they are lost.
    - An echo is told by distance and clock only, not by shared aircraft. A wrong spot that keeps one true plane
      lies along that plane's track with its clock moved by distance ÷ plane speed; at 50 m/s it falls outside the
      echo rule beyond about 590 m, so it counts as a different answer (it can turn "located" into "ambiguous",
      and it is counted in the self-check). The other way round, an answer within 20 km whose clock differs by up
      to 68 s counts as an echo even if it shares no aircraft with the best.
    - "Located" says the traffic around the spot is in the recording. A wrong spot near the true one that shares
      its traffic is an echo, not a rival; only spots that are candidates can show up in the spread.
    - A candidate of the second family is modelled at the ground height of its pair's nominal point, not of its
      own spot, which can lie 1.6 km or more away. How much that matters on sloping ground has not been measured.
- **0, picking fly-overs.** Fly-overs come in two grades. Grade A is the v3 rule. Grade B keeps what v3.1 dropped
  but the graded runs showed to be real: residual up to 2 %, a fitted speed between 150 and 160 m/s, or two
  touching boxes that only fit as one. Grade A ranks ahead of grade B, with two exceptions: a stronger grade B
  fly-over can absorb a weaker grade A one as "the same pass", and the primary partner is the best-ranked
  fly-over 60 s to 20 min from the first, so a grade B partner inside that window is preferred to a grade A one
  outside it. A doubtful fly-over now costs search time, not correctness, because step 6 checks every candidate
  it leads to.
- **Three searches.** The primary pair, then the next two pairs of best-ranked fly-overs, at least 60 s apart. One
  mismeasured or untracked fly-over among the best three still leaves a pair of real ones. All searches hand their
  candidates (every spot step 4 kept for the best 100 pairs) to step 6.
- **5, hold-out check.** Unchanged, and still run: its verdict is reported next to step 6's as a cross-check.
- **2, pairing.** Same result, four processes (about 2 min instead of 5.5).

The full rule, its known limits and where each setting came from are at the top of `step6_traffic.py`. TS01-TS06
are development data for v4; what was run on them, and when, is in [BLIND.md](BLIND.md).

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
export WALK_DATA=/path/with/space SPEC=$PWD/work/oyster_bay.spec.npz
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
plausible passes); the rule is in its docstring. `recordings/oyster_bay_auto/` holds the output of its v2 version
on Oyster Bay.
