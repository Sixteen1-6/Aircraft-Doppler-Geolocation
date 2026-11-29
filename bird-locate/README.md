# bird-locate

A second, independent location cue for this repository. Given a recording and its date, `birdloc` identifies the
bird species heard and scores every place in the contiguous United States (CONUS) by how well those species fit
what occurs there in that week of the year. It writes a probability map, a best cell, a 50 % and a 90 % region with
their areas, and a verdict. When the date is not given it searches place and week together.

It narrows a recording to a region. It never claims a point, and it says "no usable bird cue" when the birds do
not narrow anything.

Status: v0.1. The constants below are uncalibrated defaults. They were set while developing on one recording
(Oyster Bay, whose true place is public) and were frozen before any test case was run. The test run on 14
real recordings is in "Results" at the end: the cue names a part of the country, not a place, and the regions
are wider than they claim.

There is a second, optional range source, `--range gbif`: eBird checklist frequencies fetched from GBIF instead of
the range model. The default is unchanged by it. It is described in "Second range source" below.

Responsible use: this is for research, teaching how sound leaks location, verifying public footage, and checking
your own media before you post it. Do not use it to locate or follow people without their consent. A result is a
hypothesis with an error bar, not proof.

## Install

Python 3.11 or newer (tested on 3.13), and `ffmpeg` on `PATH` for `fetch-case`.

```
cd bird-locate
python -m venv .venv                      # or any virtual environment outside the repository
pip install -r requirements.txt           # requirements-dev.txt adds pytest and ruff
```

Data never goes in the repository. Everything is under `$FLYOVER_DATA` (default `~/flyover-data`), the same
folder the rest of the repository uses:

| Folder | Holds |
|---|---|
| `$FLYOVER_DATA/birdloc/models/` | the identifier and range model files (394 MB), fetched once |
| `$FLYOVER_DATA/birdloc/cache/` | range scores for all 48 weeks, one small file per class; under `gbif/`, every answer GBIF gave |
| `$FLYOVER_DATA/audio/birdloc/` | test recordings |
| `$FLYOVER_DATA/work/birdloc/` | run outputs and gradings |

The models are downloaded by the `birdnet` package the first time, and only when you allow it:
`python -m birdloc identify AUDIO --out DIR --allow-download`. Without that flag every command runs offline and
stops with an error if a model file is missing.

## Commands

Run from the `bird-locate/` folder.

```
python -m birdloc identify AUDIO --out DIR
python -m birdloc locate AUDIO --date YYYY-MM-DD [--out DIR]       # main mode: audio and date only
python -m birdloc locate AUDIO --no-date [--out DIR]               # date unknown: place and week together
python -m birdloc locate AUDIO --date YYYY-MM-DD --range gbif      # second range source; needs the network once
python -m birdloc grade RUN_DIR --lat LAT --lon LON [--date YYYY-MM-DD] [--out DIR]
python -m birdloc fetch-case ID... | all
python -m birdloc run-cases [ID...] [--no-date] [--range gbif]
python -m birdloc baseline-cases [ID...]                           # the no-audio map of each case's month
python -m birdloc grade-cases RUNS_DIR [--truth FILE] --out DIR [--paired RUNS_DIR] [--maps]
python -m birdloc config
```

- `--range geomodel` (the default) uses the range model and runs offline. `--range gbif` asks GBIF for checklist
  counts the first time a species and month are needed, then reads them from the cache; it needs `--date`.

- `locate` must be told `--date` or `--no-date`. It takes no place, no truth and no case metadata, and no code on
  its side opens the truth file. `--detections CSV` reuses a saved `detections.csv` instead of running the
  identifier. `--dev-override key=value` changes a constant for development and marks the result
  `config_modified: true`; `run-cases` has no such option.
- `run-cases` starts one `locate` process per case and passes it the WAV and the date (or `--no-date`), nothing
  else. A failing case gets a `result.json` with `status: "failed"` and the exact error text; the loop goes on and
  the command exits 1 at the end.
- `grade` and `grade-cases` are separate commands and the only readers of a true place.
- Exit codes: 0 done, 1 something failed, 2 wrong usage.

A run folder holds `result.json` (schema `birdloc.result/1`), `detections.csv`, `species.csv`,
`regions.geojson`, `map.png`, `posterior.npy` (probability per cell, read by the grader) and, when the date is
known, `range_used.npy`. `result.json` records the tool version, the code commit, the configuration and its
SHA-256, the model versions and file names, the input (file name, SHA-256, duration, date, week, mode), the grid,
every detected class with its status and reason, the verdict, the best cell, both regions (km² and share of
CONUS), the week and month distribution in date-unknown mode, and the time per step. It holds no true place, no
error distance and no machine path.

## Method

Everything here is implemented in `birdloc/score.py` (formulas), `birdloc/grid.py` (search area) and
`birdloc/grade.py` (grading), with every constant in `birdloc/config.py`. The configuration's SHA-256 is written
into every result; for v0.1 it is `29e77938847fedf39f28fb3697976b8fed0f6f6f6da3423a4e78e7022a96e0b4`.

### 1. Identify

- BirdNET+ V3.0 acoustic model (ONNX, 11,725 classes) through `birdnet` 1.6.0, one worker.
- 3 s windows, no overlap, default sensitivity (1.0), no band-pass, `top_k=None`: every class with confidence
  at least 0.10 in a window is listed.
- Per class: `n` = windows with confidence at least 0.25, `cmax` = highest confidence,
  `E` = sum of the confidences at or above 0.25. Confidences are stored and used at 4 decimals
  (`detections.csv` is the hand-over between the stages).

### 2. Which classes count

- Only bird classes are scored (taxon group `Aves` in the model's label table). Insects, frogs, mammals and
  non-animal classes are listed as `not_scored`.
- A bird class is matched to the range model by its exact label, else by its scientific name when exactly one
  range class has it. No match: `no_range_data`, ignored.
- `rbar` = area-weighted mean of the raw range score over the search area (and over the 48 weeks when the date is
  unknown). `rbar < 1e-4`: `not_expected_in_search_area`, ignored as a likely misidentification.
- `E_ctrl` = the largest `E` among the "not expected" bird classes of this recording. `E0 = max(1, E_ctrl)`.
- Trust `q = 0.95 * E / (E + E0)`.
- A class is `used` if and only if `E >= 0.5 * E0` (the same as `q >= 0.317`); otherwise `rejected`.

### 3. Range

- BirdNET+ Geomodel V3.0.4 (ONNX, 14,082 classes): `r(x, w)` in [0, 1] for latitude, longitude and week
  1 to 48. Run through onnxruntime with 4 threads in batches of 1,000 points; only the columns of the candidate
  classes are kept.
- Week of a date: `week = (month - 1) * 4 + min(4, (day - 1) // 7 + 1)`.
- The score is used as a soft mask: `rt = min(1, 2 * r)`.

### 4. Likelihood and posterior

- Per used species: `L(x, w) = (1 - q) + q * rt(x, w)`. The flat term `1 - q` is the chance that the
  identification (or the range model) is wrong; it does not depend on how rare the species is.
- `S_q = max(1, sum_s (q_s / 0.95) * (1 - mean rt_s))`, where `mean rt_s` is the area-weighted mean of `rt_s`
  over the search area (and weeks). `alpha = 1 / (1 + 0.1 * (S_q - 1))`.
- `log P(x, w) = log area(x) + alpha * sum_s log L_s(x, w)`, normalised over cells (and over weeks, with a
  uniform prior of 1/48, when the date is unknown). Only the likelihood is tempered. Undetected species are
  ignored. There are no rarity weights.

### 5. Search area

- 0.25 degree cells over CONUS. A cell is in the grid if any point of a 5 x 5 sample lattice inside it is on
  land (inside the committed outline, `birdloc/data/`). 13,566 cells.
- Cell area = exact area of the lat/lon rectangle, `R^2 * dlon * (sin lat2 - sin lat1)` with R = 6371.0088 km,
  times the share of sample points on land. The prior is proportional to this land area. Total: 7,829,239 km²;
  "share of CONUS" always means a share of this total.
- The range model is evaluated at the mean of a cell's land sample points.

### 6. Regions, best cell, verdict

- Density `d = P / area`; `log d` rounded to 6 decimals forms tie groups. The level-p region is the leading tie
  groups, taken whole, until their mass reaches p. Reported for 50 % and 90 % with actual mass, km² and share of
  CONUS. When the date is unknown the regions are computed on the place marginal `P(x) = sum_w P(x, w)`.
- Best cell = the cell of the 50 % region with the smallest expected great-circle distance
  `sum_y P(y) * dist(x, y)` (lowest cell number on ties; costs compared at 1e-6 km). The expected distance is
  reported. It is the middle of a region, not a claimed point.
- Verdict `no_usable_bird_cue` if any of: fewer than 2 species used; the 90 % region covers more than half of
  CONUS; or the species do not fit one place: `m > sum(1 - q_s) + 2 * sqrt(sum q_s * (1 - q_s))`, where `m` is
  the smallest number of used species with `rt < 0.5` at any one place (and week). Otherwise `region`. The map
  and the best cell are written either way.

### 7. Date unknown

- `P(w) = sum_x P(x, w)`; the 12 month totals are reported.
- Best week = the week with the smallest expected circular distance to the true week under `P(w)`. The 90 % week
  set uses the same tie rule. If that set has more than 24 weeks the result is `no_usable_date_cue` and no best
  week is given.
- `E0`, `rbar` and `alpha` are computed from the ranges of all 48 weeks in this mode, so they can differ from
  the date-known run of the same recording. For fixed `q` and `alpha`, the joint posterior sliced at a week and
  renormalised equals the date-known posterior (tested).

### 8. Grading (`grade`, `grade-cases`)

- True cell = the grid cell containing the true place, else the nearest cell with the snap distance recorded;
  a snap above 50 km is flagged `outside_search_area`.
- Per case: distance from the best cell to the true place, against the same distance for the uniform-over-land
  map (whose best cell is one fixed point, 39.625, -99.125); whether the true cell is inside each region (if and
  only if the mass strictly denser than its tie group is below the level); `u = M_denser + M_tied / 2`; area
  rank `a = (A_denser + A_tied / 2) / A_total` (0 = best, 0.5 = no information); log score
  `log2(P(true cell) / prior(true cell))` in bits. Every case is graded whatever its verdict. A failed run is
  graded as the uniform map and counted as failed.
- Site clusters: single linkage at 200 km on the true places.
- Calibration: one case per cluster (the first in manifest order). `k50`, `k90` with Clopper-Pearson 95 %
  intervals. "Over-confident" if `P(Bin(n, 0.9) <= k90) < 0.05`; "too wide" if `P(Bin(n, 0.5) >= k50) < 0.05`;
  otherwise "not shown to be miscalibrated (n = ...)".
- Skill test (the one pre-registered test): `M[c, c']` = mean area rank of the true places of cluster `c'` in the
  maps of cluster `c`; `T` = mean of the diagonal; `p` = share of cluster permutations with a mean no larger
  than `T`. Exact enumeration up to 8 clusters, otherwise 9,999 random permutations with seed 20261128 and +1 in
  numerator and denominator. "The cue carries location information" needs `p < 0.05`, one-sided; fewer than
  4 clusters is "not testable". The diagonal minus the off-diagonal mean is reported too.
- Also reported: results by verdict and the abstention rate; the share of used species with `rt >= 0.5` at the
  true cell by trust band (0.317 to 0.6, 0.6 to 0.8, 0.8 to 0.95), which is never fed back into v0.1; in
  date-unknown mode the circular week error against the 12 weeks of a uniform guess, and with `--paired` the
  change in area rank against the date-known run of the same case.

### Decisions on the two reviews of the brief

Review 1 (statistics):

| # | Amendment | Decision |
|---|---|---|
| 1 | constant false-positive term `(1 - q) + q * rt` | adopted |
| 2 | soft mask `rt = min(1, 2r)` | adopted |
| 3 | `q = 0.95 E / (E + E0)`, `E0 = max(1, E_ctrl)` | adopted |
| 4 | one monotone acceptance rule, birds only | adopted |
| 5 | `alpha` from the trust-weighted species count | adopted with one change, below |
| 6 | tie groups for regions and ranks | adopted |
| 7 | best cell = smallest expected distance inside the 50 % region | adopted |
| 8 | coastal cells by a 5 x 5 lattice, fractional area, snap rule | adopted |
| 9 | one permutation test by site cluster | adopted |
| 10 | calibration rules that can fail, grade every case | adopted |
| 11 | conflict check in the verdict | adopted |
| 12 | date-unknown mode frozen and graded with v0.1 | adopted |

The change to amendment 5: the review counts every used species by `q / 0.95`. A species that is in range
everywhere has `log L = 0` at every place, so it cannot carry a correlated error, yet under the plain count every
common, widespread bird that is correctly heard lowers `alpha` and flattens the map. More correct evidence then
gives a wider region. Here each species is counted by `q / 0.95` times the share of the search area it rules out
(`1 - mean rt`). The review's own tests still hold (S_q of 1, 11, 21 gives 1, 0.5, 1/3; total weight
`alpha * S_q` increases and stays below 10; a species with `q = 0` changes nothing; duplicating every species
less than doubles the contrast), and a species in range everywhere now changes nothing either. For the record,
on the development recording the plain count gave `alpha = 0.353`, a 90 % region of 57.7 % of CONUS and so the
verdict "no usable bird cue", with the best cell 1,111 km away; the weighted count gives `alpha = 0.600`, 21.9 %
and 349 km. The true cell is the third densest of 13,566 either way. This is one recording; the change was made
for the reason above, not to fit it, but it was seen on it.

Review 2 (engineering):

| # | Amendment | Decision |
|---|---|---|
| 1 | module boundaries, lazy model imports, `__main__` guard | adopted; two more modules than the brief lists: `pipeline.py` (the locate steps) and `net.py` (downloads) |
| 2 | command-line surface, exit codes | adopted; a single run is graded with `grade`, all cases with `grade-cases` |
| 3 | one frozen configuration with its SHA-256; open constants fixed | adopted: `top_k=None`, exact-then-scientific-name join, birds only, exact cell areas |
| 4 | `result.json` and `grade.json` schemas | adopted, with extra blocks (`trust`, `conflict`, `range_stats`). The permutation test keeps review 1's rule (seeded draws above 8 clusters); the off-diagonal mean is exhaustive |
| 5 | offline tests on frozen real tables | adopted; the 48-week table is on a 3 degree grid to stay under 400 KB. Hand-written numbers are used only for the arithmetic of a formula and for geometry |
| 6 | `pytest.ini`, markers, no network in tests | adopted; connections to this machine itself are allowed (the download tests use a local server) |
| 7 | manifest split: `cases.json` and `truth.json` | adopted |
| 8 | checksum handling, zip members by range requests | adopted; the module is `net.py` because a file named `http.py` shadows the standard library when a script is run from inside the package folder |
| 9 | Windows paths, encodings, line endings | adopted |
| 10 | onnxruntime threads and memory, cache | adopted; the 48-week cache is one `.npy` per class |
| 11 | Census outline, coastal-cell rule | adopted, with the 5 x 5 lattice of review 1 instead of 3 x 3 |
| 12 | conflicts with the repository's rules | followed: no file named `GRADED.md` or `answer_key.json`, gradings are written under `$FLYOVER_DATA/work/birdloc/`, results carry the code commit, no machine paths, no `work` or `dist` folder. Committing gradings and adding `bird-locate/` to `REPO_MAP.md` are left to the repository owner |

## Second range source: eBird checklist frequency through GBIF (`--range gbif`)

The default range model answers "has this species ever been recorded here"; its score saturates, so maps are
plateaus. This source answers "on what share of birders' checklists is this species reported here, in this
month". It is an option; nothing in the default path, its configuration or its SHA-256 changed. Code:
`birdloc/gbif.py` (requests, cache, counts), `score_frequency` in `birdloc/score.py` (formulas), `GbifConfig` in
`birdloc/config.py` (constants, SHA-256 `94189c72ae9b9488d6c1dd166e1e6b54fc8765f3bb93e1135478bc5dd4a8af84`).
The constants were committed before any test case was run with this source. They come from the research notes
written before the build, not from a calibration, and v0.1's test results were not used to choose any of them.

### Data

- Dataset: EOD, the eBird Observation Dataset, as published on GBIF (DOI 10.15468/aomfnb, CC BY 4.0, records to
  2025-12-31). No account and no key.
- Per species and month, two requests to GBIF's ad-hoc occurrence tiles (`/v2/map/occurrence/adhoc/1/{0,1}/0.mvt`,
  `srs=EPSG:4326`, `bin=square`, `squareSize=64`) give `k`, the species' records per geohash-3 cell (1.40625
  degrees both ways, about 120 x 156 km at 40 N). Two requests per month to the experimental event tiles
  (`/v2/map/experimental/event/adhoc/...`) give `n`, the checklists per cell. Filters on all of them: the
  dataset, `country=US`, `year=2015,2025`, the month of the recording date.
- A tile with no matching record is answered by GBIF either with HTTP 204 or with HTTP 400 and the text "Tile is
  missing the expected layer: occurrence". Both are read as zero. Any other refusal is an error.
- Names. The identifier's own scientific name is sent as `verbatimScientificName`; its label table follows the
  eBird taxonomy, which is what the dataset stores. If that finds fewer than 100 US records, GBIF's species key
  for the name is tried (`/v1/species/match`, strict, birds only). If neither finds 100, the whole dataset is
  asked: 100 records or more anywhere means the bird is known but is not a US bird (`not_expected_in_search_area`);
  fewer means the dataset does not know the name (`no_range_data`, listed, ignored). A zero is never taken
  silently. The eBird API is not used.
- Requests go out one at a time, at least 1 s apart, with a generic client name, and wait and retry on HTTP 429
  and 5xx. Every answer is cached under `$FLYOVER_DATA/birdloc/cache/gbif/` (a file per request, and
  `requests.tsv` listing them) and is never asked for twice. A species new to the cache costs 3 requests, a new
  month 2.

### Method

Identification, the trust formula, the acceptance rule, the grid, the regions, the best cell and the verdict
rules are the default's. What differs:

- Candidates: every bird class with `E >= 0.5`.
- `fbar = sum k / sum n` over the 484 geohash cells that hold part of the search grid.
- Smoothed frequency per geohash cell: `f = (k + 20 * fbar) / (n + 20)`, at most 1. A cell with fewer than 30
  checklists takes the mean `f` of those of its 8 neighbours that have 30 or more, or `fbar` if none has.
- On the 0.25 degree grid, `f(x)` is interpolated bilinearly between the centres of the four nearest geohash cells.
- `fbar < 1e-5` (the species is on fewer than 1 in 100,000 of that month's checklists in the search area, or is
  not a US bird): `not_expected_in_search_area`. As in the default, the largest `E` among these classes is
  `E_ctrl`, `E0 = max(1, E_ctrl)`, `q = 0.95 * E / (E + E0)`, and a class is used if and only if `E >= 0.5 * E0`.
- `b` = area-weighted mean of `f(x)` over the search area. Likelihood `L(x) = (1 - q) + q * f(x) / b`, that is
  `(q * f + (1 - q) * b) / b`: a wrong identification says nothing about the place. Its mean over the search
  area is 1 for any `q`, and a species absent from a place costs at most a factor `1 - q`.
- `log P(x) = log area(x) + 0.5 * sum_s log L_s(x)`, normalised. The exponent is fixed at 0.5; the default's
  `alpha` rule is not used.
- Conflict check as in the default, with "out of range" meaning `f(x) < 0.003` (0.3 % of checklists).
- Month only: every date in a month gives the same map. Date-unknown mode is not built for this source;
  `--range gbif --no-date` is refused.

A result made with this source has a `range_source` block (dataset, DOI, licence, the constants and their
SHA-256, the month, and for each candidate how its name was found and its record counts). `trust.alpha` is 0.5,
`trust.S_q` is null, `rbar` in the species table is `b`, and `range_used.npy` holds `f` for the used species.

### Where this departs from the research notes

| Notes | Here | Why |
|---|---|---|
| name -> `species/match` -> `taxonKey`, exact matches only | name as `verbatimScientificName` first, key second, and a check against the whole dataset | the check of the notes found that the key rule returns zero for common US birds whose genus changed |
| trust from the best confidence, noisy-OR over three windows | the default's `q` from `E` and `E0` | the two sources then differ only in the range step |
| `b` = grid-and-year mean of `f` | grid mean in the recording's month | one month is fetched when the date is known |
| each cell optionally blended with its neighbours, weight 0.5 | bilinear interpolation between cell centres | no free constant. Chosen on the development recording, whose true place is 10 km from a cell edge: without it the true place fell outside the 90 % region |
| `tau` fitted on a calibration split | `tau = 0.5`, the notes' trial value | there is no calibration split |
| verdict "narrow / broad / no information" at 10 % and 60 % | the default's verdict rules | results stay comparable |
| `year=2015,2025` "to consider" | used | recent ranges; the same window on records and checklists |
| quarter-month windows, unknown date, geohash-4 refinement, range-model fallback | not built | out of scope for an optional source |

`fbar_min = 1e-5`, `in_range_freq = 0.003` (the frequency the next range model's documentation ties to its score
0.1) and the two 100-record floors are not in the notes' formula; they were set before the test run.

### The no-audio baseline

`python -m birdloc baseline-cases` writes, for each case, the map that uses no audio at all: the probability of a
grid cell is its land area times the checklists of its geohash cell in the case's month, divided by that geohash
cell's land area. So a geohash cell's share of the map is its share of that month's checklists (a cell with none
counts as one). It is "where the birders are". The folders it writes are graded by `grade-cases` like any run.
The check of the research notes found that this map alone ranked the true cell of the notes' one trial as well
as the method did, so every result of this source is reported next to it.

### Development recording with this source

Oyster Bay, date given (September), same detections as the default run in the next section, code and constants as frozen.

| | `--range gbif` | default |
|---|---|---|
| Species used | 34 | 33 |
| Best cell to the true place | 133 km | 349 km |
| 50 % region | 17,889 km² (0.2 % of CONUS) | 202,213 km² (2.6 %) |
| 90 % region | 65,778 km² (0.8 % of CONUS) | 1,715,611 km² (21.9 %) |
| True place inside the 50 % / 90 % region | no / yes | yes / yes |
| Cells denser than the true cell (of 13,566) | 53 | 2 |
| Area rank of the true cell | 0.24 % | 0.01 % |
| Log score against the uniform map | +7.22 bits | +5.53 bits |
| Time for the range step | 138 s the first time (136 requests), 3 s from the cache | 1.6 s |

- 39 of the 43 candidate names were found under the identifier's own name and one (Winter Wren) under GBIF's key.
  The other three are not US birds for the dataset; they are the same three the range model sets aside. None was
  unknown to the dataset.
- 27 of the 34 used species are on at least 0.3 % of September checklists at the true place. The seven that are
  not have trust 0.35 to 0.69.
- `u = 0.52`: the true place is outside the 50 % region and inside the 90 % region. The 90 % region is 26 times
  smaller than the default's. One recording says nothing about calibration.
- This recording was used to develop the source (the interpolation was chosen on it), so this is not a test result.

### Limits of this source

- It needs the network the first time, and it depends on an endpoint GBIF labels experimental and on filters
  (`month` on event tiles) that the endpoint's documentation does not list. If GBIF changes them, this source
  stops with an error and the default still works.
- A checklist frequency is how often birders report a species, not how often a microphone hears it. Owls, rails
  and other birds that are heard more than seen are on few checklists even where they are common.
- Cells are 1.4 degrees. A cell with few checklists has a noisy frequency: one record on 30 checklists is 2 %.
- An event of the dataset is one checklist. Shared checklists may be counted once per observer, and incomplete
  checklists are included; neither was checked.
- eBird records are densest where people live. Dividing by checklists corrects for effort in the frequency, but a
  place with almost no checklists still has almost no information.
- The exponent 0.5 is a trial value. With many species the regions may be too narrow.

## Development recording: Oyster Bay

One hour, recorded 2026-09-08 at 40.876466, -73.524951 (public: `audio/clips.json`). Run on 2026-11-28 with the
frozen v0.1 code and configuration; outputs under `$FLYOVER_DATA/work/birdloc/dev_oyster_bay/`. This recording
was used to develop the method, so these numbers are not a test result.

| | Date given (week 34) | Date not given |
|---|---|---|
| Window detections, classes | 1,703, 147 | 1,703, 147 |
| Species used | 33 | 33 |
| Verdict | region | region; no usable date cue |
| Best cell | 39.38, -77.12 | 38.63, -77.38 |
| Distance from best cell to the true place | 349 km | 414 km |
| Same for the uniform map | 2,169 km | 2,169 km |
| 50 % region | 202,213 km² (2.6 % of CONUS) | 220,567 km² (2.8 %) |
| 90 % region | 1,715,611 km² (21.9 % of CONUS) | 1,700,134 km² (21.7 %) |
| True place inside the 50 % / 90 % region | yes / yes | yes / yes |
| Cells denser than the true cell (of 13,566) | 2 | 16 |
| Area rank of the true cell (0 % = best) | 0.01 % | 0.10 % |
| Log score against the uniform map | +5.53 bits | +5.07 bits |
| `E0`, `alpha`, `S_q` | 1.25, 0.600, 7.66 | 1.25, 0.564, 8.74 |
| Time: identify, range, score, total | 128.9 s, 1.6 s, 0.3 s, 132.5 s | 138.8 s, 47.4 s, 1.4 s, 189.0 s |

- 29 of the 33 used species are in range (`rt >= 0.5`) at the true cell. The four that are not have low trust:
  Black-bellied Whistling Duck (q 0.61), Great Kiskadee (0.41), Couch's Kingbird (0.39), Limpkin (0.35).
- Three bird classes were set aside as not expected anywhere in CONUS that week: Yellow-legged Gull, Black
  Woodpecker (one window at 0.88) and Swainson's Flycatcher. Winter Wren has no range column under its label.
  Fall Field Cricket (88 windows) is not a bird class and is not scored.
- Without the date the week posterior is broad: the 90 % week set has 39 weeks, September holds 10.8 % of the
  mass, and no best week is given.
- The true cell is near the top of the map while the best cell is 349 km away. The map is a band along the
  Atlantic and Gulf coasts; the best cell is the middle of that band's densest half.
- `u = 0.006` with the date: the true place sits in the densest 1 % of the map's mass. On one recording that
  proves nothing about calibration, but it is what a too-wide map looks like.
- The identify step took 76 s to 139 s for the same hour in different runs on this laptop (one worker, other
  load varying).

## Tests

```
cd bird-locate
python -m pytest                    # 87 tests, offline, no model needed, about half a minute
python -m pytest -m model           # 5 tests that run the real models (about 30 s); skipped if files are missing
python -m pytest -m network         # 1 test, one HEAD request to the outline's source
```

The default tests run on real tables frozen from the Oyster Bay recording (`tests/data/PROVENANCE.md`,
rebuilt by `tests/data/make_frozen.py`): the window detections of the whole hour and of a 3-minute excerpt, the
match of every detected class to the range model, range scores for week 34 on a 1 degree grid and for all 48
weeks on a 3 degree grid. There is no synthetic audio and no invented detection or range value. Hand-written
numbers appear only where a test checks the arithmetic of a formula or a piece of geometry.

The tests of the second range source (`tests/test_gbif.py`) run on GBIF's real answers for the same recording,
frozen on 2026-11-29 (`tests/data/PROVENANCE_GBIF.md`, rebuilt by `tests/data/make_frozen_gbif.py`): how the
dataset holds each of the 43 candidate names, checklists and records of 15 species per geohash cell in
September, and two whole tiles whose decoded sum equals the count the search API gives (9,621). The request code
is exercised against a server on this machine that replays those answers.

## Limits

- One species can never give a usable region, however well it is detected, and two species with wide ranges
  usually cannot either. Short clips with one or two birds will mostly return "no usable bird cue". That is the
  honest answer for this range model, not a failure to tune away.
- The range score is close to "has this species ever been recorded here", not how common it is. It follows
  where birders go as well as where birds are. The grading's skill test compares each map with the other cases'
  true places for that reason.
- The constants are uncalibrated and were chosen with one recording in view. v0.1's grading is the first
  evidence about them. Anything that changes scores after the first test run is a new version.
- The best cell is the middle of a region. Its distance to the true place can be hundreds of kilometres when the
  region is a long coast, even when the true cell is among the densest on the map.
- The search area is CONUS land. A recording from elsewhere still gets an answer inside CONUS. A place on a
  small island or offshore can lie outside every cell; the grader then uses the nearest cell and records the
  distance.
- Species identification is the identifier's. It was trained largely on xeno-canto and similar archives, so
  identification on test clips from those archives is probably optimistic. That does not leak the place.
- Only birds are scored. Insect, frog and mammal classes have thinner range data and are ignored in v0.1.
- Time of year without the date is weak: resident birds say nothing about the week.
- The second range source has its own limits, listed in its section.

## Data sources and licences

- `birdnet` Python package 1.6.0: MIT. https://github.com/birdnet-team/birdnet
- BirdNET+ V3.0 acoustic model weights: Apache 2.0 (Zenodo record 24362980, DOI 10.5281/zenodo.24362980).
  BirdNET+ Geomodel V3.0.4 weights and labels: Apache 2.0 (https://github.com/birdnet-team/geomodel, release
  v3.0.4). Requested citation: Kahl, Wood, Eibl, Klinck (2021), Ecological Informatics 61, 101236.
- Both models come with an Acceptable Use Policy (shipped with the weights in the Zenodo record and in the
  geomodel repository). It names covert surveillance of people among the unacceptable uses, including combining
  the geomodel with other systems for that purpose, asks users to respect privacy when occurrence predictions
  are combined with recordings or precise locations, and asks derivative tools not to use the BirdNET name in a
  way that implies endorsement. This tool is therefore not named after it, and the responsible-use line at the
  top of this page applies.
- CONUS outline: US Census Bureau cartographic boundary file `cb_2023_us_nation_20m`, public domain. Provenance
  and checksums: `birdloc/data/README.md`.
- eBird checklist counts (`--range gbif`, and the frozen tables `tests/data/gbif_*.csv`): EOD, the eBird
  Observation Dataset, read through GBIF's API. Licence CC BY 4.0
  (https://creativecommons.org/licenses/by/4.0/legalcode). The frozen tables and any count this tool writes into a
  result are derived from it and carry the same licence and this citation (GBIF's own, with the access date):
  > Imani J, Audette C, Auer T, Barker S, Barry J, Charnoky M, Crowley C, Curtis J, Davies I, Davis C, Diaz R, Feinberg S, Fink D, Ganger J, Garrett J, Hanks C, Hayes M, Hochachka W, Iliff M, Jordan A, Ligocki S, Long T, Morris W, Morrow S, Oldham L, Padilla Obregon F, Robinson O, Rodewald A, Schloss M, Sims B, Smith A, Smith J, Smith M, Stillman A, Stokowski M, Strimas-Mackey M, Sullivan B, Tedeschi A, Weber D, Wolf H, Wood C (2026). EOD – eBird Observation Dataset. Cornell Lab of Ornithology. Sampling event dataset https://doi.org/10.15468/aomfnb accessed via GBIF.org on 2026-11-29.
  GBIF asks clients to identify themselves with a URL or an email address; this tool sends a generic client name
  instead, so that nothing about the person running it leaves the machine. GBIF does not promise any request
  rate; a heavy user should use GBIF's download service, not this code.
- Development recording: Oyster Bay, see `audio/README.md` and `audio/clips.json`.
- Test recordings belong to their recordists. Each case in `cases/cases.json` carries its own credit and
  licence. The audio is downloaded at test time and never redistributed. xeno-canto's terms on automated
  downloads were not verified.

## Results

v0.1 was run once on 14 real recordings from across CONUS (`cases/README.md`) on 2026-11-29, with the code
frozen at commit `21b59c9` and the verdicts committed (`07ac2ce`) before grading. Everything is under
`results/v0.1/`:

- `results/v0.1/summary.md`: one table per mode, then the findings. Start here.
- `results/v0.1/RUN.md`: problems first, commit ids, what was run, time per step.
- `results/v0.1/summary.json`, `results/v0.1/grading/`: every number.
- `results/v0.1/date_known/`, `results/v0.1/date_unknown/`: the tool's `result.json` for each case.
- `results/v0.1/figures/`: all maps with the true place marked, the comparison with the null, the months.

In short, for the main mode (audio and date): 11 cases got a region and 3 got "no usable bird cue". The true
cell ranks at 10.0 % of CONUS area on average (median 4.3 %) against 48.6 % when the same maps are graded
against the other cases' places; the pre-registered permutation test gives p = 0.0001. The best cell is 481 km
from the true place in the median (uniform map: 1,333 km) and within 250 km in 3 of 14 cases. The true place
is inside the 50 % region in 13 of 14 cases and inside the 90 % region in all 14, and the median 90 % region
is 37 % of CONUS: the regions are wider than they claim to be. So the cue says which part of the country, not
which place, and v0.1's regions are not calibrated. Without the date the place result is about the same; the
month is the most probable one in 3 of 14 cases. These are 14 cases; no success rate should be read from
them.

### Second range source (`--range gbif`), same 14 recordings, audio and date

Run on 2026-11-29 with the source frozen at commit `d31f026` and the verdicts committed (`066d2e4`) before
grading. Everything is under `results/v0.1-gbif/`: `summary.md` (tables and findings), `RUN.md` (problems first,
commits, requests, times), `summary.json`, `grading/`, `date_known/` (the tool's `result.json` per case),
`checklist_baseline/` (the no-audio map's record per case) and `figures/`.

| 14 cases, audio and date | `--range gbif` | default (v0.1) | no audio (checklist density) |
|---|---|---|---|
| Verdicts | 11 region, 3 no usable bird cue | 11 region, 3 no usable bird cue | none |
| Median distance, best cell to true place | 402 km | 481 km | 953 km |
| Best cell within 250 km / 500 km | 5 / 10 | 3 / 7 | 0 / 1 |
| True place inside the 50 % region / the 90 % region, of 14 | 7 / 14 | 13 / 14 | 6 / 11 |
| Median 90 % region, share of CONUS | 17.6 % | 37.1 % | 39.5 % |
| Mean (median) area rank of the true cell | 7.8 % (2.0 %) | 10.0 % (4.3 %) | 22.8 % (15.6 %) |
| Mean log score against the uniform map | +3.35 bits | +2.12 bits | +0.71 bits |
| Permutation test by site cluster | p = 0.0001 | p = 0.0001 | p = 0.82 |
| Calibration, one case per cluster (12) | 5 in 50 %, 12 in 90 %: not shown to be miscalibrated | 12 and 12: too wide | 6 and 10: not shown to be miscalibrated |

In short: with checklist frequencies the regions are about half the size and no longer wider than they claim,
and the log score is higher in 12 of 14 cases; the rank of the true cell is better in 8 cases, equal in 1 and
worse in 5, so the two sources order places about equally well. Both are far better than the map that uses no
audio, which has no place skill of its own but still ranks the true cell better than `--range gbif` in 3 of 14
cases (two eastern winter recordings and the one-species case), because these recordings were made where
birders go. It is still a region, not a place. All 98 candidate names were found in the dataset or shown not to
be US birds, and no request failed. Fourteen cases; the difference between the two sources could be reversed by
another fourteen.

Order of a test run: commit the code and configuration; run
`bash test-suite/tools/blind_check.sh --allow-known-history` from the repository root (it must report 0
failures); `fetch-case all`; `run-cases` and `run-cases --no-date`; commit the verdicts; only then `grade-cases`.
Each result records the code commit it was made with. A fix made after the first test run that does not change
scores is logged in the run record and its runs are labelled v0.1.1; a change that does is a new version.
