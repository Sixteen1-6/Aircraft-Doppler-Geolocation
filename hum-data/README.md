# Power grid records

How the pitch of the hum wandered on each day (UTC) from 1 January 2025 to 22 December 2026, and on later ones as they
are added, on each of the three power grids of the lower 48 states. `./locate` compares the hum in a recording with
them, which can tell when the recording began.

**You don't have to do anything.** `./locate` looks for the day here first and downloads it, 2 MB. A day that isn't
stored still works: the program then makes the records itself. That loads about 1.2 GB from the archives of public
seismometers, and the largest of them, EarthScope, gives an internet address without an account
[1 GiB a day](https://docs.earthscope.org/user-limits/). That limit, new since 15 December 2026, is why these days are
packed.

## Where the files are

In this repository's [Releases](https://github.com/Sixteen1-6/Aircraft-Doppler-Geolocation/releases), one release per
year: `hum-2025`, `hum-2026` and so on. [`index.csv`](index.csv) lists the stored days with their size, their SHA-256
and their address, and for each grid how much of the day its record covers (1 is all of it) and how many stations agreed
on it most of the time.

- `2025-07-12.zip` holds what `./locate` needs: for each grid a table with one line per second (`.csv.gz`), and a JSON
  file that says how much of the day it covers and which stations it was made from. A grid without any station that
  carried its hum has an empty file that ends in `.none` instead.
- `2025-07-12.tracks.zip` holds what each of these stations heard, second by second. Nothing here reads it. It is kept
  so that the records can be made again, if the rule for comparing stations ever changes, without loading everything
  again.

```python
import csv, gzip, io, zipfile

day = zipfile.ZipFile("2025-07-12.zip")
table = gzip.open(day.open("US-EAST_20250712T0000_20250713T0000.csv.gz"), "rt")
rows = list(csv.DictReader(table))
rows[0]     # time_utc, f_hz, n_sources (stations that agree), spread_mhz, quality
```

## What is missing

On the 721 days up to 22 December 2026 the East and the West are covered for at least 99 % of the day. **Texas is thin
in 2025:**

| Texas | 2025 | 2026 |
| --- | --- | --- |
| Stations that agree, on most days | 2 | 5 or 6 |
| Of the day covered, on the middle day | 76 % | 99 % |
| Days with less than half | 48 | none |
| of these, days with nothing at all | 9 | none |

Until the middle of December 2025 only two stations there agree, `TX.MB23` and `TX.PB46`, and by day the noise often
drowns the hum: 8 in 10 seconds are covered at night, 6 in 10 by day. On all days with less than half, every channel in
Texas was listened to, some 200 of them, and no other station agreed. So this is what the archives have, and loading
again wouldn't bring more. For a recording from Texas in 2025 the hum will more often not tell the start.

## How they are made

[`seismic-enf/`](../seismic-enf/) works the pitch out, from the stations in
[`stations.json`](../sound-cues/soundcues/stations.json).

## Adding days

New days come by themselves if this repository has a key to an account at EarthScope, which asks for one [for downloads
that recur](https://docs.earthscope.org/user-limits/). Every morning the workflow
[`new-days.yml`](../.github/workflows/new-days.yml) looks for days of the last two weeks that aren't stored, and stores
the two oldest and the newest. It leaves out the last three days, because some stations send their data late. A day in
whose records something is missing isn't stored, except in Texas, where that is nothing new: there it only waits until
the ninth day. If a day is still missing after ten days, the run fails, once.

An account is [free](https://www.earthscope.org/user). To give the key, once, on a computer with
[uv](https://docs.astral.sh/uv/):

1. `uvx --from earthscope-cli es login`, and confirm in the browser.
2. `uvx --from earthscope-cli es user get-refresh-token` shows the key. It is as good as a password: don't send it to
   anybody and don't put it into a file here.
3. In the repository's *Settings*, under *Secrets and variables* and *Actions*, choose *New repository secret*. The name
   is `EARTHSCOPE_REFRESH_TOKEN`, the value is the key. Nobody can read it there again, only the workflow gets it.

`uvx --from earthscope-cli es user revoke-refresh-token` on the same computer makes it worthless. *hum-data*, below,
does that with its own key at the end, and that may end this one too. Then give a new one. Without a key the workflow
stores only the flights.

For many days at once, or without a key, there is [`hum-data.yml`](../.github/workflows/hum-data.yml). It needs somebody
who signs in to such an account, which raises the limit to 1 TiB a day:

1. Under Actions choose *hum-data*, then *Run workflow*, and give the first and the last day. It skips what is stored
   already, so after a failure just start it again. It leaves out the last three days, too.
2. Open the job *sign-in*. After about a minute it shows a link. Open it within 15 minutes, sign in and
   confirm.

No password and no key is stored. The run gets a pass that ends after a day, hands it to its jobs locked, and gives back
the right to renew it. The link is public like everything a workflow shows, but it is no danger: somebody else who opens
it can only lend the run an account of their own.

`index.csv` doesn't follow by itself: `python hum-data/pack.py index` brings it up to date.

## Credit

The records are worked out from ground motion provided by the NSF National Geophysical Facility, operated by
[EarthScope](https://www.earthscope.org/), and by the Northern and the Southern California Earthquake Data Center. None
of that ground motion is in the files, only the pitch of the hum in it. If you publish something made with them, credit
the [seismic networks](https://www.fdsn.org/networks/) that the JSON files name.
