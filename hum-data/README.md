# Power grid records

How the pitch of the hum wandered on every day (UTC) of 2025 and 2026, on each of the three power grids of the lower 48
states. `./locate` compares the hum in a recording with them, which can tell when the recording began.

**You don't have to do anything.** `./locate` looks for the day here first and downloads it, 2 MB. A day that isn't
stored still works: the program then makes the records itself. That loads about 1.2 GB from the archives of public
seismometers, and the largest of them, EarthScope, gives an internet address without an account
[1 GiB a day](https://docs.earthscope.org/user-limits/). That limit, new since 15 December 2026, is why these days are
packed.

## Where the files are

In this repository's [Releases](https://github.com/Sixteen1-6/Aircraft-Doppler-Geolocation/releases), one release per
year: `hum-2025` and `hum-2026`. [`index.csv`](index.csv) lists every stored day with its size, its SHA-256 and its
address, and for each grid how much of the day its record covers (1 is all of it) and how many stations agreed on it
most of the time.

- `2025-07-12.zip` holds what `./locate` needs: for each grid a table with one line per second (`.csv.gz`), and a JSON
  file that says how much of the day it covers and which stations it was made from. A grid without any station that
  carried its hum has an empty file that ends in `.none` instead.
- `2025-07-12.tracks.zip` holds what each of these stations heard, second by second. Nothing here reads it. It is kept so
  that the records can be made again, if the rule for comparing stations ever changes, without loading everything again.

```python
import csv, gzip, io, zipfile

day = zipfile.ZipFile("2025-07-12.zip")
table = gzip.open(day.open("US-EAST_20250712T0000_20250713T0000.csv.gz"), "rt")
rows = list(csv.DictReader(table))
rows[0]     # time_utc, f_hz, n_sources (stations that agree), spread_mhz, quality
```

[`seismic-enf/`](../seismic-enf/) works the pitch out, from the stations in
[`stations.json`](../sound-cues/soundcues/stations.json).

## Adding days

The workflow [`hum-data.yml`](../.github/workflows/hum-data.yml) does it on GitHub's machines. It needs somebody with a
free account at [EarthScope](https://www.earthscope.org/user), which raises the limit to 1 TiB a day:

1. Under Actions choose *hum-data*, then *Run workflow*, and give the first and the last day. It skips what is stored
   already, so after a failure just start it again. It leaves out the last three days, because some stations send their
   data late.
2. Open the job *sign-in*. After about a minute it shows a link. Open it within 15 minutes, sign in and
   confirm.

No password and no key is stored. The run gets a pass that ends after a day, hands it to its jobs locked, and gives back
the right to renew it. The link is public like everything a workflow shows, but it is no danger: somebody else who opens
it can only lend the run an account of their own.

Afterwards `python hum-data/pack.py index` brings `index.csv` up to date.

## Credit

The records are worked out from ground motion provided by the NSF National Geophysical Facility, operated by
[EarthScope](https://www.earthscope.org/), and by the Northern and the Southern California Earthquake Data Center. None
of that ground motion is in the files, only the pitch of the hum in it. If you publish something made with them, credit
the [seismic networks](https://www.fdsn.org/networks/) that the JSON files name.
