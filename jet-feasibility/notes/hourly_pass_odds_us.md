# Measured: how often an aircraft passes near a US location in an hour (propeller vs jet)

Measurement on real data, made 2026-11-28 by the coordinating session (not a literature note).
The user asked this directly: "how likely in the US do we have a propeller plane fly in an hour".

## Method
- **Flights:** the project's cache of the adsb.lol archive for the UTC day 2026-09-08 (a Tuesday, the day after
  Labor Day): 46,314 aircraft over the continental US, 53.3 million track points
  (`$FLYOVER_DATA/adsb/v2026.09.08-planes-readsb-prod-0/region_8a1c860900.npz`, written by `flyloc`).
- **Classes:** the repo's own classifier (`flyloc.adsb.classify`, tar1090-db type table): prop = piston + turboprop
  fixed-wing; helicopter; jet; unknown = no type code (includes TIS-B radar fragments of non-equipped traffic).
  Aircraft with usable airborne samples: 20,259 prop, 6,422 unknown, 2,728 helicopter, 12,900 jet.
- **Places:** every 2020 census tract in the lower 48 states plus DC.
  - "Where people are": 83,776 tract population centres, weighted by population (329.3 million people).
    Source: US Census `CenPop2020_Mean_TR.txt`.
  - "Anywhere on land": 83,482 tract internal points, weighted by land area (7.65 million km2).
    Source: US Census 2020 Gazetteer tracts file. Large rural tracts are represented by one point each.
- **Distance:** true slant distance from the place (on the ground, terrain height from AWS Terrarium tiles at zoom 7,
  about 1 km pixels) to the aircraft (GNSS height where reported, otherwise barometric shifted by the flight's own
  median GNSS-baro offset). Tracks were resampled every 5 s (2.5 s for jets); gaps over 45 s split a track and are not
  bridged; on-ground points are excluded; only aircraft below 6.5 km above ground were considered.
- **Hours:** the 24 UTC clock hours of the day, each split into 10-minute bins. "Daytime" = 08:00-20:00 local
  daylight time, with the time zone approximated from longitude.
- **A "pass within 3 km"** means at least one aircraft of that class came within 3 km slant distance during the hour.
  3 km is the audible range the project's tools assume for propeller aircraft (their quiet-check radius).
- Scripts: [`../pass_odds/`](../pass_odds/) (`pass_odds.py`, then `summarize.py`). Summary and log:
  [`../pass_odds/results/`](../pass_odds/results/). The per-tract table (`near.npz`) stays in
  `$FLYOVER_DATA/work/pass-odds/`. Run time 8 min 19 s.

## Results: chance of at least one aircraft within the stated slant distance in one hour

### Where people are (population-weighted)

| Class | Daytime, 1.5 km | Daytime, 3 km | Daytime, 6 km | Night, 3 km | All 24 h, 3 km |
|---|---|---|---|---|---|
| Propeller (piston + turboprop) | 28.4 % | **51.5 %** | 73.7 % | 14.4 % | 33.0 % |
| Propeller + unknown type | 30.0 % | 54.0 % | 75.9 % | 15.4 % | 34.7 % |
| Propeller + unknown + helicopter ("tonal") | 36.1 % | **60.0 %** | 79.5 % | 21.6 % | 40.8 % |
| Helicopter | 10.9 % | 19.6 % | 32.7 % | 9.3 % | 14.4 % |
| Jet | 14.9 % | **39.4 %** | 67.9 % | 18.7 % | 29.0 % |
| Any aircraft | 43.2 % | 70.2 % | 86.4 % | 32.2 % | 51.2 % |

### Anywhere on land (area-weighted)

| Class | Daytime, 1.5 km | Daytime, 3 km | Daytime, 6 km | Night, 3 km | All 24 h, 3 km |
|---|---|---|---|---|---|
| Propeller (piston + turboprop) | 4.8 % | **12.8 %** | 25.4 % | 2.5 % | 7.6 % |
| Propeller + unknown + helicopter ("tonal") | 5.5 % | **14.1 %** | 27.2 % | 3.2 % | 8.7 % |
| Jet | 1.1 % | **4.0 %** | 15.3 % | 1.5 % | 2.8 % |
| Any aircraft | 6.1 % | 15.9 % | 32.8 % | 4.3 % | not computed |

### Two or more different aircraft within 3 km in the same hour (what a two-pass location needs)

| | Where people are, daytime | Where people are, night | On land, daytime |
|---|---|---|---|
| 2+ propeller | 29.8 % | 5.0 % | 4.4 % |
| 2+ tonal (propeller, unknown, helicopter) | **38.3 %** | 8.3 % | 5.2 % |
| 2+ jet | 26.0 % | 11.1 % | 1.7 % |
| 2+ of tonal and jet combined | **53.4 %** | 18.2 % | 6.7 % |

Average number of different aircraft within 3 km per daytime hour where people are: 1.73 tonal, 2.17 jet.
(These counts look at the 96 nearest track samples per place, so a place with one aircraft circling for a long time
can hide a second aircraft: the 2+ figures are slight under-counts.)

### What jets would add (within 3 km, per hour)

| Hour contains | Where people are, daytime | Where people are, night | On land, daytime |
|---|---|---|---|
| Tonal aircraft only | 30.8 % | 13.5 % | 11.9 % |
| Both tonal and jet | 29.2 % | 8.1 % | 2.3 % |
| **Jet only (no tonal aircraft)** | **10.2 %** | 10.6 % | 1.7 % |
| Neither | 29.8 % | 67.8 % | 84.2 % |
| Jet within 1.5 km and no tonal aircraft within 3 km | 3.6 % | 3.4 % | 0.4 % |

- Adding jets would raise the share of daytime hours with at least one usable aircraft within 3 km from 60.0 % to
  70.2 % where people are, and the share with two or more from 38.3 % to 53.4 %.
- If a jet must be within 1.5 km to give a trackable tone (the range the tonal-signature notes support), jets rescue
  only 3.6 % of daytime hours that have no tonal aircraft.

### A 10-minute clip instead of an hour (daytime)

| | Where people are | On land |
|---|---|---|
| Tonal aircraft within 3 km | 26.2 % | 4.2 % |
| Jet within 3 km | 19.0 % | 1.3 % |
| Jet within 1.5 km | 5.9 % | 0.3 % |

### How uneven it is (share of a place's 12 daytime hours that have an aircraft within 3 km)

| Share of daytime hours | Tonal, by population | Tonal, by land area | Jet, by population | Jet, by land area |
|---|---|---|---|---|
| Never, all day | 7.9 % | 55.4 % | 25.7 % | 84.6 % |
| Under a quarter of hours | 9.1 % | 21.3 % | 18.8 % | 9.7 % |
| A quarter to three quarters | 37.9 % | 18.4 % | 28.9 % | 4.2 % |
| Three quarters or more | 45.0 % | 5.0 % | 26.6 % | 1.5 % |

- People who had a jet but never a tonal aircraft within 3 km all daytime: 0.9 % of the population (1.7 % of land).
- People with neither all daytime: 7.0 % of the population (53.6 % of land).

### By local hour, where people are (tonal / jet within 3 km)
Peaks 09:00-13:00 at about 63-65 % tonal and 40-41 % jet; 06:00 is 26 % / 28 %; 20:00 is 41 % / 34 %; the minimum is
03:00-04:00 at about 6 % / 4-6 %. Jets are more common than propeller aircraft only around 04:00-06:00.

## Caveats
- **One day only**, a fair-weather-unknown Tuesday right after a public holiday. General-aviation traffic changes a
  lot with weather, weekday and season; no second day was measured.
- **"In the archive within 3 km" is not "clearly heard".** Audibility depends on the aircraft, background noise and
  the recorder.
- **Only aircraft in the archive are counted.** Propeller aircraft with no ADS-B, with UAT-only transmitters that
  feeders miss, or below receiver coverage are absent, so the true rate of propeller aircraft overhead is higher,
  but those aircraft cannot be matched anyway. For this project "in the archive" is the relevant count.
- Tracks with gaps over 45 s are not bridged, which removes some real passes.
- The time zone is approximated from longitude, and the western states' evening hours (00:00-03:00 UTC) belong to
  the local evening of 7 September, Labor Day.
- Tract points are where people live, not where videos are filmed; land-area weighting uses one point per tract.
