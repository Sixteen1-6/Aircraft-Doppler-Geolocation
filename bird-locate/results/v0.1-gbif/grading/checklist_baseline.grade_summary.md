# Grading

- Cases graded: 14 (0 failed runs, graded as the uniform map). Abstention rate: 100 %.
- Median distance from the best cell to the true place: 953 km (uniform map: 1333 km); closer than the uniform map in 6 of 14 cases.
- True place inside the 50 % region: 6 of 14; inside the 90 % region: 11 of 14.
- Mean area rank of the true place: 22.8 % (0 % = best, 50 % = no information). Mean log score: +0.71 bits against the uniform map.
- Calibration, one case per site cluster (n = 12): 6 inside 50 %, 10 inside 90 %: not shown to be miscalibrated (n = 12).
- Skill test by site cluster (12 clusters): own-cluster mean area rank 0.227 against 0.216 for other clusters' places, p = 0.8191 (9999 random permutations, seed 20261128): not shown to carry location information (p >= 0.05).

| case | status | verdict | species | error km | uniform km | in 50 % | in 90 % | 90 % region, share of CONUS | area rank % | bits |
|---|---|---|---|---|---|---|---|---|---|---|
| BL01 | ok | checklist_baseline | 0 | 526 | 1152 | no | yes | 41.0 % | 15.29 | +0.79 |
| BL02 | ok | checklist_baseline | 0 | 644 | 1330 | no | yes | 37.7 % | 28.99 | -0.30 |
| BL03 | ok | checklist_baseline | 0 | 736 | 1922 | yes | yes | 37.9 % | 2.94 | +2.74 |
| BL04 | ok | checklist_baseline | 0 | 689 | 1691 | yes | yes | 44.5 % | 5.57 | +1.94 |
| BL05 | ok | checklist_baseline | 0 | 1114 | 1812 | yes | yes | 37.7 % | 2.70 | +2.75 |
| BL06 | ok | checklist_baseline | 0 | 314 | 1210 | yes | yes | 46.0 % | 7.17 | +1.69 |
| BL07 | ok | checklist_baseline | 0 | 990 | 181 | no | no | 48.1 % | 58.76 | -1.76 |
| BL08 | ok | checklist_baseline | 0 | 738 | 301 | no | yes | 37.7 % | 15.85 | +0.80 |
| BL09 | ok | checklist_baseline | 0 | 2298 | 1336 | no | yes | 37.7 % | 32.66 | -0.56 |
| BL10 | ok | checklist_baseline | 0 | 1569 | 594 | no | yes | 42.2 % | 32.45 | -0.42 |
| BL11 | ok | checklist_baseline | 0 | 2989 | 2001 | yes | yes | 41.0 % | 1.48 | +3.21 |
| BL12 | ok | checklist_baseline | 0 | 2894 | 2105 | yes | yes | 37.7 % | 2.48 | +2.86 |
| BL13 | ok | checklist_baseline | 0 | 3271 | 2183 | no | no | 37.9 % | 46.15 | -1.50 |
| BL14 | ok | checklist_baseline | 0 | 916 | 405 | no | no | 44.5 % | 66.50 | -2.36 |
