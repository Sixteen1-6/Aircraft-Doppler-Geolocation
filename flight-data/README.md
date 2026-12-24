# Flight data

Every flight over the lower 48 states that a recording could have caught, one small file per day (UTC), for 2025 and
2026. With it a run gets its day in seconds. Without it, it downloads and reads that day's whole archive, 2 to 4 GB.

**You don't have to do anything.** `./locate` looks for the day here first and downloads it (about 100 to 170 MB) into
`flight-data/days/`. A day that isn't stored still works: the program then gets the whole archive, as it always did.

To have days before you need them, for a talk or a trip without a network:

```bash
flight-data/get.py 2025-07-12                # one day
flight-data/get.py 2025-07-01 2025-07-31     # a month
```

## Where the files are

In this repository's [Releases](https://github.com/Sixteen1-6/Aircraft-Doppler-Geolocation/releases), one release per
year: `flights-2025` and `flights-2026`. They can't be in the folder itself, because GitHub takes no file over 100 MB
and recommends keeping a whole repository under 5 GB. [`index.csv`](index.csv) lists every stored day with its size, its
SHA-256 and its address. `days/` is where they land on your computer; git ignores it, and you can delete it at any time.

6 May 2026 is missing, because adsb.lol has no archive of that day.

## What is in a file

Every point the archive has, exactly as it has it, except the points of planes that are known to be jets. Jets roar
without a steady note, so no search uses them; their registration and type are still listed. Nothing is rounded and
nothing is worked out from the points. That's why the files stay good when the search changes.

A file is a plain zip. Python reads it without any extra package but NumPy:

```python
import sys; sys.path.insert(0, "flyover-locate")
from flyloc import packed

aircraft, points = packed.read("flight-data/days/2025-07-12.zip")
k = 1000                                                  # one aircraft
first, n = aircraft["start"][k], aircraft["length"][k]    # n is 0 for a jet
aircraft["reg"][k], aircraft["type"][k], points[first:first + n]
# columns: time (s since 1970, UTC), latitude, longitude, pressure altitude and GPS height (ft), ground speed (kt),
# track (degrees), climb (ft/min), the archive's flags
```

[`packed.py`](../flyover-locate/flyloc/packed.py) describes the format byte by byte.

## Adding days

The workflow [`flight-data.yml`](../.github/workflows/flight-data.yml) packs days on GitHub's machines and stores them.
Under Actions choose *flight-data*, then *Run workflow*, and give the first and the last day. It skips what is stored
already, so after a failure just start it again; tick *again* to replace stored days instead. adsb.lol publishes a day one or two days later. Afterwards
`python flight-data/build.py index` brings `index.csv` up to date.

If the files ever have to move, change `HOME` in [`packed.py`](../flyover-locate/flyloc/packed.py): it is the only place
in the code that says where they are.

## Licence

The flights come from [adsb.lol](https://www.adsb.lol/docs/open-data/historical/) and its volunteer receivers, under the
[Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/). These files are a changed copy (cut
to the lower 48 states, without points on the ground and without the points of known jets) and are under the same
licence. If you publish something made with them, credit adsb.lol. If you share a changed copy of the data, keep the
licence.
