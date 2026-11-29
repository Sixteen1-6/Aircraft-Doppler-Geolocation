# bird-locate with the second range source (`--range gbif`): results on the 14 test recordings

Run and graded on 2026-11-29, main mode only (audio and date). Code and constants frozen at commit `d31f026`,
verdicts committed at `066d2e4` before any of them was graded. How it was run and what went wrong: `RUN.md`. All
numbers: `summary.json`. The cases: `../../cases/README.md`. The default source's results: `../v0.1/summary.md`.

**In one paragraph.** With eBird checklist frequencies in place of the range model, the same 14 recordings give
smaller regions and a better score: the true cell ranks at 7.8 % of CONUS by area on average (2.0 % in the
median) against 10.0 % (4.3 %) for the default source, the mean log score is +3.35 bits against +2.12, the
median 90 % region is 18 % of CONUS against 37 %, and the best cell is 402 km from the true place in the median
against 481 km. The true place is inside the 90 % region in all 14 cases and inside the 50 % region in 7. The
map that uses no audio at all (where that month's eBird checklists were made) does much worse than either on
average (22.8 %, +0.71 bits, 953 km) and shows no place skill in the permutation test (p = 0.82), but it ranks
the true cell better than this source in 3 of the 14 cases (and better than the default source in 4). These
cases had been graded with the default source before this source was written: this run is a second use of a
test set already seen (see "What this does not show"). The answer is still a region, not a place: 5 of 14
best cells are within 250 km. These are fourteen cases; no success rate should be read from them.

## How to read the tables

As in `../v0.1/summary.md`. In short: **best cell to true place** is the distance from the tool's single best
cell; **uniform map** is that distance for a map that knows nothing; **other places (null)** grades the same map
against the true places of the other cases (other site clusters only, 12 or 13 per case); **rank of true
cell** is the share of CONUS area the map rates above the true cell (0 % best, 50 % no information); **bits**
is log2 of the true cell's probability over the uniform map's.

The three columns of the side-by-side tables:

- **gbif**: the locator with `--range gbif`.
- **default**: the locator with the range model, v0.1, unchanged. Same audio, same detections.
- **no audio**: the checklist-density baseline. For each case, a map whose only input is the month: a geohash
  cell's share of the map is its share of that month's eBird checklists. It is graded by the same grader.

In the per-case side-by-side table, km = best cell to the true place; in 50/90 = true place inside the 50 % /
90 % region; 90 % share = size of the 90 % region in % of CONUS; rank % = area rank of the true cell; bits =
log score. For the no-audio column the "verdict" is only the label `checklist baseline`.

### Per case: `--range gbif`, audio and date

| case | place (for the reader) | date | verdict | species used | best cell to true place, km | uniform map, km | other places (null), km | in 50 % | in 90 % | 50 % region, share of CONUS | 90 % region, share of CONUS | rank of true cell, % | other places ranked as well | bits |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BL01 | Nashville TN | 2024-10-26 | region | 19 | 299 | 1152 | 1178 | yes | yes | 5.4 % | 17.3 % | 4.54 | 0 of 12 | +2.77 |
| BL02 | Blythe Ferry TN | 2011-01-16 | no usable bird cue | 6 | 606 | 1330 | 1323 | yes | yes | 14.4 % | 54.2 % | 0.71 | 0 of 12 | +2.81 |
| BL03 | Ithaca NY | 2017-02-25 | region | 9 | 1121 | 1922 | 832 | no | yes | 13.1 % | 30.7 % | 26.37 | 4 of 13 | +0.86 |
| BL04 | Rector PA | 2018-05-08 | region | 18 | 130 | 1691 | 1421 | yes | yes | 2.2 % | 10.0 % | 0.15 | 0 of 13 | +5.26 |
| BL05 | Savannah GA | 2018-01-04 | region | 11 | 478 | 1812 | 1072 | no | yes | 6.1 % | 17.9 % | 17.18 | 2 of 13 | +0.98 |
| BL06 | Lowell MI | 2019-07-11 | region | 17 | 482 | 1210 | 1557 | no | yes | 2.7 % | 9.0 % | 3.43 | 1 of 13 | +3.31 |
| BL07 | Quivira KS | 2022-06-19 | region | 11 | 326 | 181 | 1468 | no | yes | 2.5 % | 13.2 % | 3.26 | 0 of 13 | +3.15 |
| BL08 | Topeka KS | 2025-01-29 | no usable bird cue | 1 | 75 | 301 | 1420 | no | yes | 39.5 % | 84.4 % | 45.89 | 8 of 13 | +0.12 |
| BL09 | Tucson AZ | 2026-01-03 | region | 11 | 28 | 1336 | 2054 | yes | yes | 0.3 % | 0.8 % | 0.15 | 0 of 13 | +7.42 |
| BL10 | Jackson Co. CO | 2016-04-21 | region | 10 | 919 | 594 | 1842 | no | yes | 4.5 % | 25.3 % | 4.68 | 0 of 13 | +2.66 |
| BL11 | Moraga CA | 2020-10-03 | region | 13 | 220 | 2001 | 2234 | no | yes | 0.3 % | 1.6 % | 0.60 | 0 of 13 | +5.57 |
| BL12 | Anderson Lake WA | 2026-01-17 | region | 4 | 482 | 2105 | 2250 | yes | yes | 2.6 % | 38.6 % | 0.48 | 0 of 12 | +4.66 |
| BL13 | Hoh Rainforest WA | 2015-02-19 | no usable bird cue | 4 | 1476 | 2183 | 1572 | yes | yes | 27.5 % | 78.7 % | 0.62 | 0 of 12 | +2.40 |
| BL14 | Tallgrass Prairie OK | 2013-05-11 | region | 9 | 195 | 405 | 1439 | yes | yes | 1.9 % | 11.0 % | 0.45 | 0 of 13 | +4.92 |

### Side by side, per case

| case | place | km: gbif | km: default | km: no audio | in 50/90: gbif | default | no audio | 90 % share: gbif | default | no audio | rank %: gbif | default | no audio | bits: gbif | default | no audio |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BL01 | Nashville TN | 299 | 62 | 526 | y/y | y/y | n/y | 17.3 | 37.3 | 41.0 | 4.54 | 4.01 | 15.29 | +2.77 | +1.72 | +0.79 |
| BL02 | Blythe Ferry TN | 606 | 1406 | 644 | y/y | n/y | n/y | 54.2 | 72.2 | 37.7 | 0.71 | 40.25 | 28.99 | +2.81 | +0.38 | -0.31 |
| BL03 | Ithaca NY | 1121 | 1074 | 736 | n/y | y/y | y/y | 30.7 | 40.3 | 37.9 | 26.37 | 5.69 | 2.94 | +0.86 | +1.38 | +2.74 |
| BL04 | Rector PA | 130 | 455 | 689 | y/y | y/y | y/y | 10.0 | 24.9 | 44.5 | 0.15 | 2.63 | 5.57 | +5.26 | +2.77 | +1.94 |
| BL05 | Savannah GA | 478 | 747 | 1114 | n/y | y/y | y/y | 17.9 | 31.9 | 37.7 | 17.18 | 13.25 | 2.70 | +0.98 | +1.57 | +2.75 |
| BL06 | Lowell MI | 482 | 184 | 314 | n/y | y/y | y/y | 9.0 | 21.9 | 46.0 | 3.43 | 2.08 | 7.17 | +3.31 | +2.35 | +1.69 |
| BL07 | Quivira KS | 326 | 696 | 990 | n/y | y/y | n/n | 13.2 | 37.0 | 48.1 | 3.26 | 5.44 | 58.76 | +3.15 | +1.81 | -1.76 |
| BL08 | Topeka KS | 75 | 301 | 738 | n/y | y/y | n/y | 84.4 | 98.0 | 37.7 | 45.89 | 48.99 | 15.85 | +0.12 | +0.00 | +0.80 |
| BL09 | Tucson AZ | 28 | 373 | 2298 | y/y | y/y | n/y | 0.8 | 37.2 | 37.7 | 0.15 | 0.15 | 32.66 | +7.42 | +4.18 | -0.56 |
| BL10 | Jackson Co. CO | 919 | 507 | 1569 | n/y | y/y | n/y | 25.3 | 29.9 | 42.2 | 4.68 | 10.59 | 32.45 | +2.66 | +2.01 | -0.42 |
| BL11 | Moraga CA | 220 | 116 | 2989 | n/y | y/y | y/y | 1.6 | 6.4 | 41.0 | 0.60 | 0.36 | 1.48 | +5.57 | +4.93 | +3.21 |
| BL12 | Anderson Lake WA | 482 | 816 | 2894 | y/y | y/y | y/y | 38.6 | 49.4 | 37.7 | 0.48 | 0.76 | 2.48 | +4.66 | +2.85 | +2.86 |
| BL13 | Hoh Rainforest WA | 1476 | 1953 | 3271 | y/y | y/y | n/n | 78.7 | 77.3 | 37.9 | 0.62 | 1.14 | 46.15 | +2.40 | +1.39 | -1.50 |
| BL14 | Tallgrass Prairie OK | 195 | 250 | 916 | y/y | y/y | n/n | 11.0 | 29.8 | 44.5 | 0.45 | 4.63 | 66.50 | +4.92 | +2.33 | -2.36 |

### Side by side, all 14 cases

| | gbif | default | no audio |
|---|---|---|---|
| Verdicts | 3 no usable bird cue, 11 region | 3 no usable bird cue, 11 region | 14 checklist baseline |
| Median best-cell distance, km | 402 | 481 | 953 |
| ... to the other cases' places (null), km | 1556 | 1379 | 976 |
| Closer than the uniform map | 12 of 14 | 11 of 14 | 6 of 14 |
| Within 250 km / 500 km | 5 / 10 | 3 / 7 | 0 / 1 |
| ... null | 5.6 % / 9.0 % | 3.4 % / 8.4 % | 0.0 % / 10.7 % |
| Inside the 50 % region | 7 of 14 | 13 of 14 | 6 of 14 |
| ... null | 8.4 % | 23.6 % | 43.8 % |
| Inside the 90 % region | 14 of 14 | 14 of 14 | 11 of 14 |
| ... null | 29.2 % | 44.9 % | 82.6 % |
| Median 50 % / 90 % region, share of CONUS | 3.6 % / 17.6 % | 13.5 % / 37.1 % | 8.2 % / 39.5 % |
| Mean (median) rank of the true cell | 7.8 % (1.98 %) | 10.0 % (4.32 %) | 22.8 % (15.57 %) |
| ... null, mean | 49.1 % | 48.6 % | 21.5 % |
| Mean (median) log score, bits | +3.35 (+2.98) | +2.12 (+1.91) | +0.71 (+0.79) |
| Permutation test by site cluster, p | 0.0001 | 0.0001 | 0.8191 |
| Calibration, one case per cluster | 5 and 12 of 12 in 50 % and 90 %: not shown to be miscalibrated (n = 12) | 12 and 12 of 12 in 50 % and 90 %: too wide | 6 and 10 of 12 in 50 % and 90 %: not shown to be miscalibrated (n = 12) |

### Case by case

| | better rank of the true cell | closer best cell | higher log score | mean rank difference, points | mean log-score difference, bits |
|---|---|---|---|---|---|
| gbif against default | 8 of 14 | 9 of 14 | 12 of 14 | -2.25 | +1.23 |
| gbif against no audio | 11 of 14 | 12 of 14 | 11 of 14 | -15.03 | +2.64 |
| default against no audio | 10 of 14 | 12 of 14 | 10 of 14 | -12.79 | +1.41 |

Figures: `figures/maps_gbif.png` (the 14 maps with the true place marked after grading) and
`figures/compare_sources.png` (rank of the true cell and best-cell distance for the three columns, per case).

## Findings

1. **Against the default source: smaller regions, about the same ranking, a higher score.** The 90 % region is
   smaller in 13 of 14 cases (median 17.6 % of CONUS against 37.1 %). The true cell's rank is better in 8 cases,
   equal in 1 and worse in 5, so the ranking itself is not clearly better; the log score is higher in 12 of 14
   because a similar ranking is stated with less area. The maps no longer have plateaus: no true cell is tied
   with another cell, where six of the default's maps tie it with 104 to 13,270 cells.
2. **The regions are not shown to be too wide or too narrow on these 12 sites.** One case per site cluster: 5 of
   12 true places inside the 50 % region (95 % interval 15 % to 72 %) and 12 of 12 inside the 90 % region. The
   default source had 12 of 12 inside the 50 % region ("too wide", p = 0.0002 against `Bin(12, 0.5)`). Twelve
   cases cannot show calibration: the 95 % interval for the 50 % coverage is 15 % to 72 %.
3. **Against the no-audio baseline: the audio adds a lot on average, but not in every case.** The baseline's
   mean rank of the true cell is 22.8 %, much better than the 50 % of a map with no information, because these
   recordings were made where birders go. It has no place skill of its own: its maps rank the other cases'
   places just as well (21.5 %), p = 0.82. What is clear against it: both sources have place skill it lacks
   (p = 0.0001 against 0.82) and put the best cell much closer, by 918 km (gbif) and 768 km (default) on
   average, closer in 12 of 14 cases each. The mean rank moves from 22.8 % to 7.8 % (gbif) or 10.0 % (default),
   but on 14 cases that gain is suggestive only: the rank is better in 11 and 10 of 14 cases, and an exact
   paired sign-flip test gives p = 0.074 (gbif) and 0.10 (default) two-sided, 0.037 and 0.050 one-sided, and
   0.21 and 0.15 two-sided with one case per site. The log-score gain is clearer for gbif (p = 0.005; 0.019 with
   one case per site) than for the default (p = 0.022; 0.055). In three cases the baseline ranks the true cell
   better than this source: BL03 (2.9 % against 26.4 %), BL05 (2.7 % against 17.2 %) and BL08 (15.8 % against
   45.9 %; first printed 15.9 %); and in four better than the default source: BL02 (29.0 % against 40.3 %), BL03
   (2.9 % against 5.7 %), BL05 (2.7 % against 13.2 %) and BL08 (15.8 % against 49.0 %). BL03 and BL05 are
   eastern winter recordings, where checklists are dense; BL08 is the one-species case. So the warning of the
   research check holds in part: a good rank in a well-birded place is not by itself evidence that the bird cue
   worked.
4. **Where it failed.** BL03 (Ithaca, February): verdict "region", best cell 1,121 km away, true cell at rank
   26 %; the default source put the same case at 5.7 %. BL05 (Savannah, January): rank 17 %. BL10 (Colorado,
   April): best cell 919 km away although the rank is 4.7 %; most of the map's mass is in the north-west and
   the true place is in a smaller lobe. BL13 (Hoh Rainforest): abstained, best cell 1,476 km away, rank 0.6 %.
   In 7 of 14 cases the true place is outside the 50 % region, which a 50 % region should do about half the
   time.
5. **Where it did well.** BL09 (Tucson, January): best cell 28 km away, 90 % region 0.8 % of CONUS. BL04, BL11
   and BL14: 130 to 220 km with 90 % regions of 1.6 % to 11 %. BL02 (winter cranes), which the default source
   could not place (rank 40 %), is at rank 0.7 % here, with the verdict "no usable bird cue" because its 90 %
   region is 54 % of CONUS.
6. **Verdicts.** The same three cases abstain as with the default source (BL02, BL08, BL13). In BL02 and BL13
   the map was informative all the same (rank under 1 %); the abstention rule, taken over from the default
   source, looks only at the size of the 90 % region.
7. **Names.** 98 distinct candidate names: 92 found under the identifier's own name, 1 under GBIF's species key,
   5 known to the dataset but not US birds, none unknown. Goldcrest, which the default source accepted in a
   Washington recording (BL12), is set aside here. The only other differences in the species used are in BL06:
   Winter Wren is used here (the range model has a column for it, under `Troglodytes hiemalis`, which the
   default's join by label and scientific name does not find: README, "Known issues in v0.1", item 1; this was
   first written "the range model has no column for it", see `RUN.md`) and Grey-cheeked Thrush is set aside here
   (it is on fewer than 1 in 100,000 July checklists) where the default used it.
8. **Species in range at the true place** (after the fact, not fed back): of 143 used species, 136 are on at
   least 0.3 % of that month's checklists at the true place; by trust band 40 of 46 (q 0.32 to 0.6), 37 of 38
   (0.6 to 0.8) and 59 of 59 (0.8 to 0.95).

## What this does not show

- **A blind test.** This source was written after v0.1 had been graded on the same 14 cases (commit `f651d37`,
  in the order the brief set: the second source came after everything else). Its constants and its verdicts were
  committed before its own grading, but whoever chose them had seen the true places and v0.1's errors case by
  case. `fbar_min` and the two 100-record floors were set after that grading; `a = 20`, the 30-checklist floor
  and `tau = 0.5` come from the research notes written before any test audio existed. No GBIF answer for a test
  case was fetched before the freeze. This is a second use of a seen test set: the comparison of the two
  sources needs fresh cases to count as a test, and BL01 to BL14 are spent for any later version.
- Fourteen cases at twelve sites, one run. The differences between the two sources could be reversed by a
  different set of 14. Against the null and the no-audio baseline, what is clear is the place skill
  (permutation test) and the closer best cell; the gain in the rank of the true cell over the baseline is not
  established on 14 cases (finding 3).
- The exponent 0.5 and the smoothing constants were not fitted. The interpolation between cells was chosen on
  the development recording.
- A checklist frequency is not an acoustic detection rate. Nothing here corrects for birds that are heard more
  than they are reported.
- The identifications were not checked by ear, for either source.
- The date-unknown mode does not exist for this source.
