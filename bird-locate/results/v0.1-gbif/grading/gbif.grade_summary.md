# Grading

- Cases graded: 14 (0 failed runs, graded as the uniform map). Abstention rate: 21 %.
- Median distance from the best cell to the true place: 402 km (uniform map: 1333 km); closer than the uniform map in 12 of 14 cases.
- True place inside the 50 % region: 7 of 14; inside the 90 % region: 14 of 14.
- Mean area rank of the true place: 7.8 % (0 % = best, 50 % = no information). Mean log score: +3.35 bits against the uniform map.
- Calibration, one case per site cluster (n = 12): 5 inside 50 %, 12 inside 90 %: not shown to be miscalibrated (n = 12).
- Skill test by site cluster (12 clusters): own-cluster mean area rank 0.089 against 0.492 for other clusters' places, p = 0.0001 (9999 random permutations, seed 20261128): the cue carries location information (p < 0.05, one-sided).

| case | status | verdict | species | error km | uniform km | in 50 % | in 90 % | 90 % region, share of CONUS | area rank % | bits |
|---|---|---|---|---|---|---|---|---|---|---|
| BL01 | ok | region | 19 | 299 | 1152 | yes | yes | 17.2 % | 4.54 | +2.77 |
| BL02 | ok | no_usable_bird_cue | 6 | 606 | 1330 | yes | yes | 54.2 % | 0.71 | +2.81 |
| BL03 | ok | region | 9 | 1121 | 1922 | no | yes | 30.7 % | 26.37 | +0.85 |
| BL04 | ok | region | 18 | 130 | 1691 | yes | yes | 10.0 % | 0.15 | +5.26 |
| BL05 | ok | region | 11 | 478 | 1812 | no | yes | 17.9 % | 17.18 | +0.98 |
| BL06 | ok | region | 17 | 482 | 1210 | no | yes | 9.0 % | 3.43 | +3.31 |
| BL07 | ok | region | 11 | 326 | 181 | no | yes | 13.2 % | 3.26 | +3.15 |
| BL08 | ok | no_usable_bird_cue | 1 | 75 | 301 | no | yes | 84.4 % | 45.89 | +0.12 |
| BL09 | ok | region | 11 | 28 | 1336 | yes | yes | 0.9 % | 0.15 | +7.42 |
| BL10 | ok | region | 10 | 919 | 594 | no | yes | 25.3 % | 4.68 | +2.66 |
| BL11 | ok | region | 13 | 220 | 2001 | no | yes | 1.6 % | 0.60 | +5.57 |
| BL12 | ok | region | 4 | 482 | 2105 | yes | yes | 38.6 % | 0.48 | +4.66 |
| BL13 | ok | no_usable_bird_cue | 4 | 1476 | 2183 | yes | yes | 78.7 % | 0.62 | +2.40 |
| BL14 | ok | region | 9 | 195 | 405 | yes | yes | 11.0 % | 0.45 | +4.92 |
