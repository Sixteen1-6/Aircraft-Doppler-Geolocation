# bird-locate v0.1: results on 14 real test recordings

Run and graded on 2026-11-29. Code frozen at commit `21b59c9`, verdicts committed at `07ac2ce` before any of
them was graded. How it was run, what went wrong and the time per step: `RUN.md`. All numbers: `summary.json`.
The cases: `../../cases/README.md`.

**In one paragraph.** On these 14 recordings the bird cue tells which part of the country a recording is from,
and it is clearly better than the null: the true cell ranks at 10.0 % of CONUS by area on average (4.3 % in the
median) against 48.6 % when the same maps are graded against the other cases' places, and the pre-registered
permutation test gives p = 0.0001. It does not give a place. The best cell is 481 km from the true place in the
median, only 3 of 14 are within 250 km, and the regions are large and wider than they need to be: the median
90 % region is 37 % of CONUS. Three of the 14 cases got "no usable bird cue". Without the date the place result
is about the same, and the time of year is mostly not recovered.

## How to read the tables

- **Best cell to true place**: distance from the tool's single best cell to the true place.
- **Uniform map**: the same distance for a map that knows nothing (its best cell is near the middle of the
  country). This is the baseline with no audio.
- **Other places (null)**: the tool's map for this recording, graded against the true places of the other
  cases instead of its own (only cases of other site clusters, 12 or 13 per case, 178 map-place pairs in all).
  The column gives the median distance; "other places closer" counts how many of them are nearer to the best
  cell than the true place is. If the cue carried no place information, the true place would look like any of
  the others.
- **In 50 % / in 90 %**: whether the true cell is inside the tool's 50 % and 90 % regions. **Share of CONUS**:
  how large those regions are (CONUS land is 7,829,239 km²).
- **Rank of true cell**: the share of CONUS area that the map rates above the true cell. 0 % is best, 50 % is
  what a map with no information gets. "Other places ranked as well" counts the other cases' places that the
  map rates at least as high as the true one.
- **Bits**: log2 of the true cell's probability over the uniform map's. 0 is no information; +1 halves the area.

## Aggregate, both modes

| | Audio and date (main mode) | Audio only (extra mode) | No information |
|---|---|---|---|
| Cases run / failed | 14 / 0 | 14 / 0 | |
| Verdict "region" / "no usable bird cue" | 11 / 3 | 11 / 3 | |
| Median distance, best cell to true place | 481 km | 436 km | 1,333 km (uniform map) |
| Same maps against the other cases' places (null), median | 1,379 km | 1,421 km | |
| Closer than the uniform map | 11 of 14 | 11 of 14 | |
| Within 250 km | 3 of 14 (null: 3.4 % of pairs) | 3 of 14 (null: 3.9 %) | |
| Within 500 km | 7 of 14 (null: 8.4 %) | 7 of 14 (null: 8.4 %) | |
| No other case's place closer to the best cell | 5 of 14 | 7 of 14 | |
| True place inside the 50 % region | 13 of 14 (null: 23.6 %) | 13 of 14 (null: 23.6 %) | 50 % (note) |
| True place inside the 90 % region | 14 of 14 (null: 44.9 %) | 14 of 14 (null: 48.3 %) | 90 % (note) |
| Median size of the 50 % region | 13.5 % of CONUS (1.06 million km²) | 14.2 % | 50 % (note) |
| Median size of the 90 % region | 37.1 % of CONUS (2.90 million km²) | 39.0 % | 90 % (note) |
| Rank of the true cell, mean (median) | 10.0 % (4.3 %) | 12.6 % (4.3 %) | 50 % |
| Rank of the other cases' places (null), mean | 48.6 % | 47.7 % | |
| No other case's place ranked as well as the true one | 6 of 14 | 7 of 14 | |
| Mean log score | +2.12 bits | +2.03 bits | 0 |
| Permutation test by site cluster (pre-registered, 12 clusters) | own 0.092 against others 0.473, p = 0.0001 | own 0.106 against others 0.466, p = 0.0001 | |
| Coverage, one case per site cluster (n = 12) | 12 in 50 %, 12 in 90 %: "too wide" (p = 0.0002) | the same | 6 and 10.8 expected |

The permutation test is the one written into the README before the run: it shuffles which cluster's places
each cluster's maps are graded against, 9,999 times with a fixed seed. p = 0.0001 is the smallest value it can
give: no shuffle did as well as the true pairing.

Note (added after the review, see `RUN.md`, "Corrections"). The "No information" values for region membership and
size are those of a map whose regions hold exactly 50 % and 90 % of its mass. The grader takes tied cells whole,
so a uniform map is one tie group: its regions are all of CONUS and always contain the true place (a failed run
is graded that way; there were none). For the same reason two of the 13 "inside the 50 % region" are regions
that hold far more than half of their map's mass: BL05's 79 %, BL08's 98 %. The coverage p = 0.0002 is the
grader's, against `Bin(12, 0.5)`; against the actual masses of the twelve 50 % regions it is about 0.0008 with the
date and 0.0005 without. "Too wide" stands (README, "Known issues in v0.1", item 3).

## Per case: audio and date (main mode)

| case | place (for the reader) | date | verdict | species used | best cell to true place, km | uniform map, km | other places (null), km | other places closer | in 50 % | in 90 % | 50 % region, share of CONUS | 90 % region, share of CONUS | rank of true cell, % | other places ranked as well | bits |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BL01 | Nashville TN | 2024-10-26 | region | 19 | 62 | 1152 | 1079 | 0 of 12 | yes | yes | 16.0 % | 37.3 % | 4.01 | 1 of 12 | +1.72 |
| BL02 | Blythe Ferry TN | 2011-01-16 | no usable bird cue | 6 | 1406 | 1330 | 1595 | 6 of 12 | no | yes | 33.8 % | 72.2 % | 40.25 | 6 of 12 | +0.38 |
| BL03 | Ithaca NY | 2017-02-25 | region | 9 | 1074 | 1922 | 828 | 8 of 13 | yes | yes | 19.8 % | 40.3 % | 5.69 | 4 of 13 | +1.38 |
| BL04 | Rector PA | 2018-05-08 | region | 18 | 455 | 1691 | 1108 | 1 of 13 | yes | yes | 7.6 % | 24.9 % | 2.63 | 0 of 13 | +2.77 |
| BL05 | Savannah GA | 2018-01-04 | region | 11 | 747 | 1812 | 961 | 2 of 13 | yes | yes | 26.5 % | 31.9 % | 13.25 | 4 of 13 | +1.57 |
| BL06 | Lowell MI | 2019-07-11 | region | 17 | 184 | 1210 | 1147 | 0 of 13 | yes | yes | 9.9 % | 21.9 % | 2.08 | 1 of 13 | +2.35 |
| BL07 | Quivira KS | 2022-06-19 | region | 11 | 696 | 181 | 1231 | 4 of 13 | yes | yes | 14.6 % | 37.0 % | 5.44 | 2 of 13 | +1.81 |
| BL08 | Topeka KS | 2025-01-29 | no usable bird cue | 1 | 301 | 301 | 1336 | 1 of 13 | yes | yes | 98.0 % | 98.0 % | 48.99 | 11 of 13 | +0.00 |
| BL09 | Tucson AZ | 2026-01-03 | region | 11 | 373 | 1336 | 1836 | 0 of 13 | yes | yes | 8.8 % | 37.2 % | 0.15 | 0 of 13 | +4.18 |
| BL10 | Jackson Co. CO | 2016-04-21 | region | 10 | 507 | 594 | 1438 | 0 of 13 | yes | yes | 12.4 % | 29.9 % | 10.59 | 0 of 13 | +2.01 |
| BL11 | Moraga CA | 2020-10-03 | region | 13 | 116 | 2001 | 2183 | 0 of 13 | yes | yes | 1.7 % | 6.4 % | 0.36 | 0 of 13 | +4.93 |
| BL12 | Anderson Lake WA | 2026-01-17 | region | 5 | 816 | 2105 | 1963 | 1 of 12 | yes | yes | 11.2 % | 49.4 % | 0.76 | 0 of 12 | +2.85 |
| BL13 | Hoh Rainforest WA | 2015-02-19 | no usable bird cue | 4 | 1953 | 2183 | 1392 | 10 of 12 | yes | yes | 30.5 % | 77.3 % | 1.14 | 0 of 12 | +1.39 |
| BL14 | Tallgrass Prairie OK | 2013-05-11 | region | 9 | 250 | 405 | 1463 | 2 of 13 | yes | yes | 5.7 % | 29.8 % | 4.63 | 2 of 13 | +2.33 |

## Per case: audio only, date not given (extra mode)

| case | place (for the reader) | date | verdict | species used | best cell to true place, km | uniform map, km | other places (null), km | other places closer | in 50 % | in 90 % | 50 % region, share of CONUS | 90 % region, share of CONUS | rank of true cell, % | other places ranked as well | bits | best month | true month | P(true month) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BL01 | Nashville TN | 2024-10-26 | region | 19 | 79 | 1152 | 1062 | 0 of 12 | yes | yes | 16.1 % | 37.7 % | 9.76 | 2 of 12 | +1.52 | Dec (0.12) | Oct | 0.11 |
| BL02 | Blythe Ferry TN | 2011-01-16 | no usable bird cue | 6 | 1601 | 1330 | 1574 | 6 of 12 | no | yes | 34.7 % | 77.2 % | 72.05 | 10 of 12 | -0.43 | Nov (0.10) | Jan | 0.09 |
| BL03 | Ithaca NY | 2017-02-25 | region | 9 | 1044 | 1922 | 869 | 8 of 13 | yes | yes | 19.8 % | 39.8 % | 1.76 | 0 of 13 | +1.43 | Nov (0.10) | Feb | 0.09 |
| BL04 | Rector PA | 2018-05-08 | region | 18 | 271 | 1691 | 1273 | 0 of 13 | yes | yes | 7.2 % | 26.4 % | 1.22 | 0 of 13 | +3.15 | May (0.29) | May | 0.29 |
| BL05 | Savannah GA | 2018-01-04 | region | 11 | 702 | 1812 | 1031 | 2 of 13 | yes | yes | 15.5 % | 32.0 % | 12.93 | 3 of 13 | +1.57 | Dec (0.12) | Jan | 0.12 |
| BL06 | Lowell MI | 2019-07-11 | region | 17 | 292 | 1210 | 1108 | 0 of 13 | yes | yes | 11.0 % | 28.0 % | 4.14 | 1 of 13 | +2.22 | May (0.22) | Jul | 0.14 |
| BL07 | Quivira KS | 2022-06-19 | region | 11 | 669 | 181 | 1150 | 5 of 13 | yes | yes | 18.0 % | 46.5 % | 4.39 | 2 of 13 | +1.52 | May (0.17) | Jun | 0.16 |
| BL08 | Topeka KS | 2025-01-29 | no usable bird cue | 1 | 301 | 301 | 1336 | 1 of 13 | yes | yes | 97.5 % | 97.5 % | 48.77 | 11 of 13 | +0.00 | Apr (0.08) | Jan | 0.08 |
| BL09 | Tucson AZ | 2026-01-03 | region | 11 | 365 | 1336 | 1822 | 0 of 13 | yes | yes | 9.2 % | 38.1 % | 0.19 | 0 of 13 | +4.26 | Jan (0.11) | Jan | 0.11 |
| BL10 | Jackson Co. CO | 2016-04-21 | region | 10 | 507 | 594 | 1438 | 0 of 13 | yes | yes | 13.0 % | 29.7 % | 10.37 | 0 of 13 | +1.91 | Aug (0.09) | Apr | 0.07 |
| BL11 | Moraga CA | 2020-10-03 | region | 13 | 126 | 2001 | 2178 | 0 of 13 | yes | yes | 1.8 % | 7.6 % | 0.10 | 0 of 13 | +5.02 | Jan (0.11) | Oct | 0.10 |
| BL12 | Anderson Lake WA | 2026-01-17 | region | 4 | 717 | 2105 | 2061 | 0 of 12 | yes | yes | 8.7 % | 45.1 % | 1.33 | 0 of 12 | +3.10 | Dec (0.10) | Jan | 0.10 |
| BL13 | Hoh Rainforest WA | 2015-02-19 | no usable bird cue | 4 | 1695 | 2183 | 1579 | 8 of 12 | yes | yes | 29.7 % | 77.9 % | 0.87 | 0 of 12 | +1.47 | Jan (0.09) | Feb | 0.09 |
| BL14 | Tallgrass Prairie OK | 2013-05-11 | region | 9 | 223 | 405 | 1451 | 2 of 13 | yes | yes | 10.1 % | 40.6 % | 8.47 | 2 of 13 | +1.70 | May (0.23) | May | 0.23 |

## Accepted species against the source's list (date-known run; for information only)

| case | listed by the source | of those, accepted | of those, detected but not accepted | of those, not detected | accepted, not on the list |
|---|---|---|---|---|---|
| BL01 | 12 | 12 | 0 | 0 | 7 |
| BL02 | 4 | 4 | 0 | 0 | 2 |
| BL03 | 8 | 7 | 0 | 1 | 2 |
| BL04 | 13 | 13 | 0 | 0 | 5 |
| BL05 | 11 | 8 | 1 | 2 | 3 |
| BL06 | 9 | 7 | 1 | 1 | 10 |
| BL07 | 7 | 7 | 0 | 0 | 4 |
| BL08 | 1 | 1 | 0 | 0 | 0 |
| BL09 | 8 | 7 | 1 | 0 | 4 |
| BL10 | 8 | 6 | 1 | 1 | 4 |
| BL11 | 11 | 10 | 1 | 0 | 3 |
| BL12 | 4 | 4 | 0 | 0 | 1 |
| BL13 | 0 | 0 | 0 | 0 | 4 |
| BL14 | 0 | 0 | 0 | 0 | 9 |

The lists are what the recordist or annotator chose to write down, so "accepted, not on the list" is not a count
of mistakes. Over the 12 cases that have a list: 96 species listed, 86 of them accepted, 5 detected but below
the acceptance rule, 5 not detected at all; 45 more species accepted that the lists do not have. BL13 and BL14
have no list at the source.

## Figures

- `figures/maps_date_known.png`, `figures/maps_date_unknown.png`: the 14 maps of each mode, with the best cell,
  the two regions and (added after grading) the true place.
- `figures/distance_vs_null.png`: per case, the distance from the best cell to the true place, to each other
  case's place, and the uniform map's distance.
- `figures/months_date_unknown.png`: per case, the probability of each month when the date is not given.

## Findings

### Where it worked

- **It separates the parts of the country.** All 11 cases with the verdict "region" have the true place inside
  the 50 % region, with the true cell at 4.5 % area rank on average and a median best-cell distance of 455 km.
  In 6 of 14 cases (7 without the date) the map rates no other case's place as high as the true one.
- **It is sharpest where the birds are regional.** BL11 (California, October): 90 % region 6.4 % of CONUS,
  best cell 116 km away, +4.9 bits, from Wrentit, California Towhee, California Thrasher and others. BL09
  (Arizona, January): true cell at 0.15 % rank, 373 km, from Gila Woodpecker, Rufous-winged Sparrow, Verdin.
- **It worked on a recording with no species list.** BL14 (Oklahoma prairie, an Internet Archive ambience):
  250 km, 90 % region 30 % of CONUS, nine species accepted.
- **Closest best cells**: BL01 62 km (Tennessee, 19 species), BL11 116 km, BL06 184 km (Michigan, 17 species),
  BL14 250 km.
- **The identifier agreed with the sources.** 86 of the 96 listed species were accepted. Of the 144 species
  the tool accepted over all 14 cases, 138 (96 %) are in range at the true place according to the range model;
  in the lowest trust band it is 42 of 47 (89 %).

### Where it failed, and why

- **BL02 (Sandhill Cranes, Tennessee, January): no place information.** The tool said "no usable bird cue"
  (90 % region 72 % of CONUS), which was the right thing to say: the true cell ranks at 40 % with the date
  and 72 % without it, no better than chance, and the best cell is 1,406 km away, farther than the uniform
  map's. All six accepted species are in range at the true place, but five of them are widespread (mean
  range score over the country 0.59 to 0.97), and the one informative species, the crane, still has 0.42. The
  model scores the true place 0.43 for the crane that week, just under the 0.5 at which the tool counts a
  species as fully in range and which much of the Plains and the West reach, so the map leans away from the
  Southeast. A person would use the size of a winter crane flock; a
  range map that only says "occurs here" cannot.
- **BL08 (one Mourning Dove on a phone): no cue, as intended.** One species, map equal to the uniform map,
  0.00 bits. Its "inside the 50 % region: yes" means nothing: the region is 98 % of CONUS.
- **BL13 (owls and jets, Washington): abstained, and the best cell is 1,953 km away.** Four species; the 90 %
  region is 77 % of CONUS. The true cell is in the map's highest group (rank 1.1 %), so the map was not
  wrong, but it is too flat to use, and the tool said so.
- **"Region" verdicts whose best cell is far off**: BL03 (New York, February) 1,074 km, with 8 of 13 other
  places closer to the best cell than the true one; BL12 (Washington, January) 816 km; BL05 (Georgia, January)
  747 km; BL07 (Kansas, June) 696 km, farther than the uniform map's 181 km because the true place happens to
  lie near the middle of the country. In each the true place is inside the 50 % region.
- **The winter cases did worse, and on 14 cases that cannot be put down to the season.** The seven winter
  cases include all three abstentions and three of the four far-off best cells above (3 of 7 abstentions against
  0 of 7: Fisher p = 0.19 two-sided). They are also the shorter clips (median 133 s against 349 s) with fewer
  species used (1 to 11 against 9 to 19), and two of the three abstentions are a one-species phone clip (BL08)
  and a four-species clip (BL13). Fewer birds call in winter, so fewer species may be the season's own effect,
  but clip length and recording type are confounded with it. The median rank of the true cell is 5.7 % in
  winter against 4.0 % otherwise; the larger gap in the means (15.7 % against 4.2 %) comes from BL02 and
  BL08.

Two causes explain most of this:

1. **The range model says "occurs here", not "how common".** Inside a species' range its score is flat. The
   map is then a plateau where all the accepted ranges overlap. In 6 of the 14 main-mode maps the true cell
   sits in the map's single highest group of tied cells, and that group has 104 (BL11), 357, 1,519, 1,525,
   3,354 (BL05, a quarter of the country) or 13,270 (BL08) of the 13,566 cells. The best cell is the middle of
   that plateau. This is why a map can be right about the region and 1,000 km off with its point.
2. **The regions are wider than they need to be.** With one case per site cluster, 12 of 12 true places are
   inside the 50 % region where about 6 are expected (p = 0.0002 against `Bin(12, 0.5)`; about 0.0008 against
   the regions' actual masses, two of which hold 79 % and 98 %). The constants that set the width (the trust
   curve, the correlation discount alpha) are uncalibrated defaults. They were not touched after seeing this:
   it is a finding of v0.1, not something fixed in it.

Identifications that look wrong, and that the method absorbed: a Goldcrest (a European species) accepted in
Washington (BL12, where the source lists Golden-crowned Kinglet), a Connecticut Warbler in a Pennsylvania dawn
chorus (BL04), a Grey-cheeked Thrush in Michigan in July (BL06), a Willow Flycatcher in Colorado in April
(BL10). All four had low trust and are out of range at the true place; none pushed the true place out of the
50 % region. One high-trust species is out of range at the true place according to the range model: Greater
Prairie Chicken in BL14 (trust 0.92, range score 0.05, soft mask 0.10). Whether the bird is in the recording
was not checked by ear, so this may be a gap in the range model and not a misidentification.

### Without the date

- **The place result barely changes.** Mean rank of the true cell 12.6 % against 10.0 % with the date; worse
  in 6 cases, better in 8; same verdicts; same coverage.
- **The time of year is mostly not recovered.** The tool itself said "no usable date cue" in 12 of 14 cases.
  The most probable month is the true month in 3 of 14 (BL04, BL09, BL14; a blind guess would get about 1),
  the true month is among the top three in 7 of 14, and its mean probability is 0.13 against 0.083 for a
  uniform guess. In the winter cases the month curve is nearly flat from October to April. In the two cases
  where the tool named a week, it was exact once (BL06) and 5 weeks off once (BL04).

### What this does and does not show

It shows:

- On 14 real recordings from 12 site clusters, chosen without listening and run once with frozen settings,
  the birds heard carry information about the region: about +2.1 bits on average, the same as cutting the
  area to a quarter, and far from the null in every aggregate measure above.
- The three abstentions were reasonable. "No usable bird cue" went to BL08 and BL02, whose maps carry almost
  no information (0.00 and +0.38 bits), and to BL13, whose best cell is 1,953 km off. No case with a best cell
  within 250 km was abstained.

It does not show:

- **A point.** Half the best cells are more than 480 km off. The cue narrows to a region of hundreds of
  thousands to millions of km². It is a check on, or a prior for, another cue, not a locator.
- **Calibrated regions.** They contain the truth more often than they claim, so they are larger than needed.
- **How often it works.** Fourteen cases is a small sample; no rate can be read from it. The null uses the
  other cases' places, which are spread across the whole country, so beating it shows "which part of the
  country", not "which county".
- **Independence from the identifier's training data.** Nine cases are from xeno-canto, which the acoustic
  model was largely trained on. BL03 is close to it too: it comes from a soundscape collection by two of the
  identifier's authors that was test data in the BirdCLEF 2019 to 2021 competitions (whether the V3.0 weights
  were trained on it is not known). Those ten have a mean rank of 8.3 % and 9 of 10 "region" verdicts; the four
  others (BL04, BL08, BL13, BL14) 14.3 % and 2 of 4. That is too few to say whether the difference is real.
  (Corrected: this was first written with BL03 among the independent cases; see `RUN.md`.) Separately, the
  range model is trained on GBIF occurrence records, which include xeno-canto and iNaturalist records: for BL02
  and BL08 the recording's own record may be among them (negligible; both abstained).
- **Anything about recordings without birds, night recordings, or places outside CONUS.**
- **That the identified species are right.** Nothing was listened to. The comparison with the sources' lists
  is for information only.
