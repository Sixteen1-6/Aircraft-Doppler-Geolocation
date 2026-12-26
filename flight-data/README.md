# Flight data

Every flight over the lower 48 states that a recording could have caught, one small file per day (UTC), from January
2025 on. With it a run gets its day in seconds. Without it, it downloads and reads that day's whole archive, 2 to 4 GB.

**You don't have to do anything.** `./locate` looks for the day here first and downloads it (about 100 to 170 MB) into
`flight-data/days/`. A day that isn't stored still works: the program then gets the whole archive, as it always did.

To have days before you need them, for a talk or a trip without a network:

```bash
flight-data/get.py 2025-07-12                # one day
flight-data/get.py 2025-07-01 2025-07-31     # a month
```

## Where the files are

In this repository's [Releases](https://github.com/Sixteen1-6/Aircraft-Doppler-Geolocation/releases), one release per
year: `flights-2025`, `flights-2026` and so on. They can't be in the folder itself, because GitHub takes no file over
100 MB and recommends keeping a whole repository under 5 GB. [`index.csv`](index.csv) lists the stored days with their
size, their SHA-256 and their address. `days/` is where they land on your computer; git ignores it, and you can delete
it at any time.

## Holes in the data

On some days adsb.lol itself recorded nothing for hours. A recording from such a stretch can't be located, with these
files or with the whole archive. Every day up to 22 December 2026 was compared with the days around it, ten minutes at a
time (UTC). Later days are only looked through for holes, before they are stored:

| When | What is there |
| --- | --- |
| 2026-05-04 22:40 to 2026-05-07 18:10 | almost nothing; 6 May isn't stored at all, because it has no usable archive |
| 2026-08-01 15:40 to 2026-08-02 02:30 | almost nothing |
| 2026-08-12 20:30 to 2026-08-13 07:20 | almost nothing |
| 2026-08-09 12:20 to 18:00 | almost nothing |
| 2026-01-23 23:00 to 24:00, 2026-03-07 14:30 to 15:30, 2026-08-19 14:30 to 15:30 | nothing |
| 2026-07-11 17:50 to 18:20 | nothing |
| 20 minutes from 2025-12-02 11:00, 2026-05-15 08:10, 2026-10-18 11:20, 2026-11-21 00:20 | nothing |
| 2026-04-30 and 2026-06-11, all day | less than half and about a quarter of the usual flights |

1 and 2 April 2026 are thinner than usual in places too, even in the fullest archive there is. Holidays such as
Christmas and Thanksgiving have few flights, but no holes.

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

New days come by themselves. Every morning the workflow [`new-days.yml`](../.github/workflows/new-days.yml) looks for
days of the last two weeks that aren't stored, and stores the two oldest and the newest. adsb.lol publishes a day one or
two days later, and the workflow waits for two. A day on which the flights stop for twenty minutes or more isn't stored:
adsb.lol may have a fuller archive of it, and somebody should look. If a day is still missing after ten days, the run
fails, once.

GitHub stops such a daily workflow after 60 days without a change to the repository. Then it says so under Actions, and
one click starts it again.

For any other day there is [`flight-data.yml`](../.github/workflows/flight-data.yml). Under Actions choose
*flight-data*, then *Run workflow*, and give the first and the last day. It skips what is stored already, so after a
failure just start it again. To store a day again, in place of the file that is there, give it under *days* instead.

`index.csv` doesn't follow by itself: `python flight-data/build.py index` brings it up to date.

If the files ever have to move, change `HOME` in [`packed.py`](../flyover-locate/flyloc/packed.py): it is the only place
in the code that says where they are.

## Licence

The flights come from [adsb.lol](https://www.adsb.lol/docs/open-data/historical/) and its volunteer receivers, under the
[Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/). These files are a changed copy (cut
to the lower 48 states, without points on the ground and without the points of known jets) and are under the same
licence. If you publish something made with them, credit adsb.lol. If you share a changed copy of the data, keep the
licence.
