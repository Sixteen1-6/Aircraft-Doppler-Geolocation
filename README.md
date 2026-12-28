# Aircraft Doppler geolocation

Work out where a recording was made from the planes heard in it.

**[See how it works on the website](https://sixteen1-6.github.io/Aircraft-Doppler-Geolocation/), or
[let it locate a recording of yours there](https://sixteen1-6.github.io/Aircraft-Doppler-Geolocation/locate/).**

A propeller plane's pitch falls as it passes. How and when it falls depends on where you stand, and public flight data
says where every plane was. This program takes a sound file and its date, finds the fly-overs, and searches every flight
over the lower 48 US states that day for the one place that fits.

The idea comes from colsto's video
[*I discovered a sound that leaks your exact location*](https://www.youtube.com/watch?v=UytYrhYLOKI), which came without
code. This is our own implementation.

## Run it

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and aria2 (`sudo apt install aria2`,
`brew install aria2` or `winget install aria2.aria2`). Then, from this folder:

```bash
./locate recording.flac 2024-04-06
```

That is all it needs: the sound file and its date in UTC. uv installs the Python packages and ffmpeg on the first run.
On Windows, use Ubuntu under WSL, or run `uv run --script locate ...` from Git Bash.

If you know more, say so. `--tol` is how many seconds the start may be off (15 if you leave it out), and a rough time is
fine. The state helps too, or an area (south, west, north, east). Two states next to each other: `--state NY,CT`.

```bash
./locate recording.flac 2024-04-06 --start 2024-04-06T15:42:50 --tol 15
./locate recording.flac 2024-04-06 --start 2024-04-06T15:00:00 --tol 1800
./locate recording.flac 2024-04-06 --state NY
./locate recording.flac 2024-04-06 --area 38 -80 42 -73
```

If the state is wrong, the program notices it only if the right place stands out in the whole country. Then it names that
place.

**Two other sounds in the recording can help.** The faint hum of the power grid can tell the start to within 15 seconds.
It is used unless you turn it off. For nearly every day since January 2025 that costs next to nothing, for any other [up
to 10 minutes and 1.2 GB](#how-long-it-takes). The birds point to a region, and are used only if you ask for them. They
need a file with 16,000 samples a second or more, and the first time a download of 394 MB. If one of them can't say
anything, the search goes on without it.

```bash
./locate recording.flac 2024-04-06 --no-hum
./locate recording.flac 2024-04-06 --birds
```

In a [blind test](#how-well-it-works) of 67 recordings it located 29 with the hum instead of 23, and 30 with both, none at a
wrong place. Of the 20 ordinary hours among them it was 3 every time. [How they work, and what they cost when they are
wrong](sound-cues/#the-hum-and-the-birds-in-locate).

**Several files that one phone or recorder made in one place** count as one recording with holes, so more planes help.
Give them all, and the UTC date on which the first one began:

```bash
./locate first.wav second.wav third.wav 2024-04-06
```

When each file began is read from its name or from the file itself, and the program lists it. If that is wrong, or
nothing says it, add `--began` and a time for each file. The clock of the device may be wrong, because only the time
between the files matters. Files that run past midnight UTC (7 or 8 pm in the East) need `--start` as well, even a rough
one, because with the date alone the flights end there. The hum and the birds work with one file only.

`./locate --help` lists the rest, such as putting it all in one input file.

## What you get back

The last line is the answer, always one of three:

```
RESULT: located: 40.87613, -73.52527, recording started 2026-09-08 20:17:30 UTC (5 fly-overs fit the flights that passed there; luck does this well in less than 1 recording in 1000)
RESULT: ambiguous: more than one place fits about as well (...)
RESULT: not located: no place fits better than luck does (best guess ...)
```

- **Located:** one place stands alone. Luck makes one this good in fewer than 1 of 50 recordings, no other place comes
  close, and at least two different planes fit there. It can still be wrong: see [how well it works](#how-well-it-works).
- **Ambiguous:** several places explain the sound about as well, or the best one could still be luck.
- **Not located:** nothing fits better than luck does. You still get the best guess, but it is only a guess.

The run also makes a page that shows why: the map with the planes around the place, how far luck gets, the recording as a
picture, and every fly-over with the curve its plane must have made drawn over it. Its path is printed at the end;
everything is kept in `~/flyover-data` (change it with `--data`).

## How long it takes

**Half a minute to two and a half minutes** on a computer with 4 cores, once that day's flights are on the disk, with 1.2 GB
of memory. For 40 minutes of sound with few planes it takes half a minute if the start is known, and 0.9 minutes if only the
date is. The recording from Oyster Bay (`audio/oyster_bay.webm`), an hour with many planes, takes 1.5 and 2.4 minutes. Three
hours of sound take 2.6.

On six questions, one at a time with nothing else running, version 3.3 took 8.2 minutes on average and version 4.0 took 1.6.
Since version 4.1 it gives the same answers in two thirds of the time: 74 seconds against 112, measured in turns in a
slower hour of the same computer. A state doesn't make it faster, because the whole country is searched all the same.

The first run for a new date also gets that day's flights and sorts them. Nearly every day since January 2025 comes as
one packed file of 100 to 170 MB from [`flight-data/`](flight-data/), and is ready within a minute. A new day is usually
added two or three days later. For any other day it is the whole archive, 2 to 4 GB. Besides the download, that takes 1
to 4 minutes and up to 4 GB of memory. A second process does it while the first one listens, so a packed day costs no
time if the recording is an hour long and the connection fast. From a fresh clone with nothing prepared, the recording
from Oyster Bay took 3 minutes over such a connection. The flights leave 3 GB on the disk, or 5 to 9 from an archive.
All but about 1 GB of it, the folder `adsb`, can be deleted afterwards. If you give a start and the recording may run
past midnight UTC, the next day is fetched as well, and every such run takes up to 3 GB of memory.

**The hum adds a quarter of a minute.** It is compared with how the pitch of the three power grids wandered on that day.
Nearly every day since January 2025 comes packed from [`hum-data/`](hum-data/), 2 MB.

**For any other day the hum makes the first run up to 10 minutes longer.** The pitch is then worked out here, from the
public records of some 40 seismometers. **That downloads about 1.2 GB for each new date,** beside the flights, and leaves
7 MB on the disk. Over a very fast connection it took 2 minutes. Over one with less than about 15 Mbit/s it isn't done
after 12, and then the search goes on with the grids that are, or without the hum. The same happens when the day's
allowance is used up: EarthScope, which holds nearly all of these records, has given each internet address
[1 GiB a day](https://docs.earthscope.org/user-limits/) since 15 December 2026. That is enough for about one such date a
day. The data centres see which day is asked for, never the sound. `--no-hum` avoids all of this.

## What it needs from a recording

- At least two different propeller planes passing within a few kilometres, better four or more. Jets roar without a
  steady tone and don't help. One plane flying circles, as beside a training airfield, is not enough.
- A place away from people and music. Of 43 recordings that others had made, 36 of them with phones in crowds, only two
  could be located, and one of these only with its start known to 15 seconds. They hear a quarter of the planes that a
  recorder in a quiet place hears ([more](docs/ACCURACY.md#phones-among-many-people)).
- Low frequencies: it listens between 36 and 850 Hz.
- The right UTC date, inside the lower 48 states, with planes that broadcast their position.
- Longer is much better, up to the three hours that were tried. Of 20 recordings begun at random by day, at places the
  program was built on, it located 3 from the first 40 minutes, 7 from the first hour, 11 from two hours and 12 from
  three, with the date alone and none wrong ([more](docs/ACCURACY.md#how-long-should-a-recording-be)). At a new place
  expect less: in the blind test below it located 3 of 20 ordinary hours.
- Several files from one device and place count together. From three files of 40 minutes together it located 10 of the
  same 20 places. Each file by itself located 3, and at 7 places at least one of the three was enough
  ([more](docs/ACCURACY.md#several-files-from-one-device)). Long files are better than many short ones.

## How well it works

Tested on real recordings only. Right means within 2 km of the microphone.

**The blind test.** When version 4.0 was finished, it was run once on 67 sealed recordings that it had never heard, with
nothing but the sound and its date. Claude wrote the program; a separate Claude session, without the answers, ran the test,
and another one counted. It named a place for 23 of the 67, and all 23 are right, within 750 m.

| Sealed recordings | Number | "Located", all right | "Ambiguous" or "not located" |
| --- | --- | --- | --- |
| made like the ones it was built on | 27 | 7 | 20 |
| from other recorders, places and years | 40 | 16 | 24 |
| of these 40, ordinary hours, drawn without looking at the flights | 20 | 3 | 17 |

Most of the others were picked because enough planes passed. So the last row is the nearest there is to a number for an
ordinary recording, and it is a rough one.

**What decides is how many small planes pass near by.** Of the 27 sealed recordings with four or more fly-overs that a plane
explains it located 21, of the 5 with three it located 2, and of the 35 with two or fewer none.

There is no sign that it learned its own recordings by heart: of those made and picked the same way it located 7 of 22 new
ones, and 2 of the 9 it was built on.

**The same 67, with more clues.** A day later version 4.3 was asked about them once more, by rules that were again written
down before. Each number counts recordings "located", all at the right place:

| Known besides the sound and its date | All 67 | The 20 ordinary hours | Made like the ones it was built on (27) | All others (40, with the 20 ordinary ones) |
| --- | --- | --- | --- | --- |
| nothing (`--no-hum`) | 23 | 3 | 7 | 16 |
| the hum | 29 | 3 | 12 | 17 |
| the birds | 24 | 3 | 8 | 16 |
| the hum and the birds | 30 | 3 | 13 | 17 |
| the state | 26 | 3 | 9 | 17 |
| the hum, the birds and the state | 32 | 3 | 14 | 18 |

For a recording of another kind the last column counts, and there the hum added 1 of 40 and the birds none. The rule asked
for at least 2 there to switch a clue on for everybody, so neither passed. **That the hum is on from the start all the same
is the choice of this project's owner,** made after the test. A hum that is read wrongly costs something, too: it turns a
right "located" into "ambiguous" ([more](docs/ACCURACY.md#the-same-67-with-the-state-the-hum-and-the-birds)).

**On 13 recordings that were set aside while it was built,** each asked in three ways:

| Known besides the date | "Located" | The right place first, whatever it said | Version 3.3: "located" | Right place first |
| --- | --- | --- | --- | --- |
| nothing | 3, all right | 3 | 0 | 0 |
| the start, to half an hour | 3, all right | 4 | 0 | 0 |
| the start, to 15 seconds | 3, all right | 8 | 1, right | 1 |

The three it located are the same ones each time, and the only ones with four or more fly-overs that a plane explains. One
of the 8 lies exactly on the limit of 2 km.

**On the 22 recordings it was built on** it said "located" to 39 of 66 questions, always at the right place. That is no
test: it was measured and corrected on them.

**Version 3.3** had a blind test on ten recordings, with the date alone. It located 1 of them, and named a wrong place for
another. Version 4 locates 6 of the same ten, none wrong. For version 4 that is no blind test, because its design started
from how version 3.3 had done on them.

"Located" can be wrong too. Luck makes a place this good in up to 1 of 50 recordings that can't be located. If 17 of 100
recordings can be, about 1 in 10 of the "located" answers is then wrong. None wrong in the blind test fits that, but
doesn't prove it. Winter is untested, and the West hardly. Phones in crowds
[hear too little](docs/ACCURACY.md#phones-among-many-people).

[`docs/ACCURACY.md`](docs/ACCURACY.md) has the whole story: how it was tested, what it takes for granted, the mistakes
found on the way, and where every number in the code comes from.

## How it works

![One plane passes three listeners. The closest hears the pitch drop steeply, the farthest hears a long slow slide, and
each hears it at another moment.](flyby/how.svg)

1. **Find the fly-overs:** lines in the spectrogram that fall as a passing plane's must, each followed second by second.
2. **Try everything:** every propeller plane of the day, at every spot of the country (one every 500 m), for every start
   time. Where do several planes fit several lines at once?
3. **Work out the exact place** at the best of those spots, from the planes' own curves.
4. **Add up the evidence:** a place gains by planes that explain the lines, and loses by planes that should have been
   heard there and weren't.
5. **Ask whether it could be luck:** all the wrong places of the same search show how far luck gets in this recording.

[`flyby/README.md`](flyby/README.md) explains each step in plain words.

## What is in this repository

| Folder | What it is |
| --- | --- |
| [`flyby/`](flyby/) | the search `./locate` runs: start here |
| [`docs/ACCURACY.md`](docs/ACCURACY.md) | how often it is right, how that was tested, and where its numbers come from |
| [`walkthrough/oyster_bay/us/`](walkthrough/oyster_bay/us/) | version 3.3, the search before it (`./locate --engine v3.3`) |
| [`walkthrough/oyster_bay/`](walkthrough/oyster_bay/) | the sound analysis explained step by step on the Oyster Bay recording |
| [`audio-flyover-geolocation/`](audio-flyover-geolocation/), [`flyover-locate/`](flyover-locate/) | the two packages version 3.3 is built on: sound, and flight data and maps |
| [`bird-locate/`](bird-locate/) | which part of the country a recording is from, by the birds in it: what `./locate --birds` asks |
| [`site/`](site/) | the project's website, with a [walkthrough](site/how/) of the whole project for newcomers |
| [`test-suite/`](test-suite/) | 71 real recordings for blind tests, with the tools to run and grade them | <!-- private -->
| [`evaluations/`](evaluations/) | how other open projects did on the same recording: start with the [summary](evaluations/SUMMARY.md) |
| [`viz/`](viz/) | flight tracks and results as layers for QGIS, Google Earth and the browser |
| [`visitors/`](visitors/) | what lets visitors of the website locate their own recordings, on GitHub's computers or on one of yours |
| [`docs/history/`](docs/history/) | old plans and notes |

[`REPO_MAP.md`](REPO_MAP.md) says where everything else lives and how the test answers are kept. <!-- private -->

## Working on the code

```bash
python scripts/bootstrap.py                                   # a .venv with every package, and which apps are missing
python -m pytest flyby/tests                                  # no downloads needed
python -m pytest walkthrough/oyster_bay/us/tests              # version 3.3
ruff check .
```

Audio files are stored with [Git LFS](https://git-lfs.com/): run `git lfs install` once before cloning if you want them. <!-- private -->

## Please use it well

This is for research, for teaching how sound gives away a place, and for checking your own recordings before you post
them. Don't use it to find or follow people without their consent.

## Licence and credits

The code is under the [MIT licence](LICENSE). [`CREDITS.md`](CREDITS.md) lists everyone whose work, recordings and data
it uses, and their terms. If you publish a result, credit [adsb.lol](https://www.adsb.lol/docs/open-data/historical/) for
the flight data (ODbL 1.0).
