# Grading

- Cases graded: 14 (0 failed runs, graded as the uniform map). Abstention rate: 21 %.
- Median distance from the best cell to the true place: 481 km (uniform map: 1333 km); closer than the uniform map in 11 of 14 cases.
- True place inside the 50 % region: 13 of 14; inside the 90 % region: 14 of 14.
- Mean area rank of the true place: 10.0 % (0 % = best, 50 % = no information). Mean log score: +2.12 bits against the uniform map.
- Calibration, one case per site cluster (n = 12): 12 inside 50 %, 12 inside 90 %: too wide.
- Skill test by site cluster (12 clusters): own-cluster mean area rank 0.092 against 0.473 for other clusters' places, p = 0.0001 (9999 random permutations, seed 20261128): the cue carries location information (p < 0.05, one-sided).

| case | status | verdict | species | error km | uniform km | in 50 % | in 90 % | 90 % region, share of CONUS | area rank % | bits |
|---|---|---|---|---|---|---|---|---|---|---|
| BL01 | ok | region | 19 | 62 | 1152 | yes | yes | 37.3 % | 4.01 | +1.72 |
| BL02 | ok | no_usable_bird_cue | 6 | 1406 | 1330 | no | yes | 72.2 % | 40.25 | +0.38 |
| BL03 | ok | region | 9 | 1074 | 1922 | yes | yes | 40.3 % | 5.69 | +1.38 |
| BL04 | ok | region | 18 | 455 | 1691 | yes | yes | 24.9 % | 2.63 | +2.77 |
| BL05 | ok | region | 11 | 747 | 1812 | yes | yes | 31.9 % | 13.25 | +1.57 |
| BL06 | ok | region | 17 | 184 | 1210 | yes | yes | 21.9 % | 2.08 | +2.35 |
| BL07 | ok | region | 11 | 696 | 181 | yes | yes | 37.0 % | 5.44 | +1.80 |
| BL08 | ok | no_usable_bird_cue | 1 | 301 | 301 | yes | yes | 98.0 % | 48.99 | +0.00 |
| BL09 | ok | region | 11 | 373 | 1336 | yes | yes | 37.2 % | 0.15 | +4.18 |
| BL10 | ok | region | 10 | 507 | 594 | yes | yes | 29.8 % | 10.59 | +2.01 |
| BL11 | ok | region | 13 | 116 | 2001 | yes | yes | 6.4 % | 0.36 | +4.93 |
| BL12 | ok | region | 5 | 816 | 2105 | yes | yes | 49.4 % | 0.76 | +2.85 |
| BL13 | ok | no_usable_bird_cue | 4 | 1953 | 2183 | yes | yes | 77.2 % | 1.14 | +1.39 |
| BL14 | ok | region | 9 | 250 | 405 | yes | yes | 29.8 % | 4.63 | +2.33 |
