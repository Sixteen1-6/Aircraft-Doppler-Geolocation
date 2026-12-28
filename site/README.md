# The website

Static pages, without a build step or libraries: [the front page](#the-front-page) (`index.html`, `style.css`,
`app.js`, `data/`), [the walkthrough](#the-walkthrough) in `how/`, and [`locate/`](locate/), where visitors send their
own recordings. Open them through any web server, because they load data files:

```bash
python -m http.server --directory site
```

[`pages.yml`](../.github/workflows/pages.yml) puts it on GitHub Pages at two addresses that show the same:
<https://sixteen1-6.github.io/Aircraft-Doppler-Geolocation/> and <https://oaydas.github.io/doppler-geolocation/>.

**Merging a change doesn't put it online.** The website shows this folder as it was in the commit that
[`.github/website-commit`](../.github/website-commit) names. To publish, write the full number of a newer commit there and
merge that. The first address follows within minutes, the second within a few hours, or at once when its workflow "same
website" is started by hand.

## Where the pictures and numbers come from

The front page and the walkthrough's chapters on the search show one real run of the program: the hour from Oyster Bay,
with nothing but the sound and the date. The scripts watch the program's own steps and write down what the pages show,
so after a change to the program they make the data that belong to it:

```bash
./locate audio/oyster_bay.webm 2026-09-08 --data DATA    # gets the day's flights ready in the folder DATA
python site/tools/search.py DATA                         # how/data/: about an hour on 4 cores
python site/tools/day.py DATA places sound numbers       # data/, from what search.py kept in DATA/how: a minute
```

They need the program's packages, which are listed at the top of [`locate`](../locate).

## The front page

| File in `data/` | What it is | Made by |
| --- | --- | --- |
| `day.json` | how many aircraft and places each step of the search had, the answer, and the best places with their points | [`tools/day.py`](tools/day.py), part `numbers` |
| `places.webp` | every place where two planes or more agree on the start, as one density picture | `day.py`, part `places` |
| `tracks.webp` | every flight of that day, in the same way | `day.py`, part `tracks`: only for another day, because it needs the day's whole archive with the jets |
| `sound.webp` | the hour as the program sees it, from 36 to 850 Hz | `day.py`, part `sound` |
| `local.json`, `us.json` | the coast around Oyster Bay, and the outlines of the states. The other scripts take the origin and the size of the first map from here | [`tools/local.py`](tools/local.py), from two npm map packages that it names |

The five planes and the map with the microphone are the walkthrough's: `app.js` borrows the program's measure
(`how/js/lib/flyby.js`) with `lines.json`, `near.bin`, `notes.bin` and `land.bin`, and the plane that flies past "How it
works" (`how/js/fig/scene-sound.js`). The strip under "Where was yours made?" is put together from `sound.webp`,
`tracks.webp` and `local.json`.

The five steps under the map read their numbers from `day.json`. These are written by hand and have to follow the
program:

- in `index.html`: the results, the limits, how long a run takes, what it needs and what a new date downloads, "36 to 850
  Hz", the 2,000 Hz in the tip on what to cut, and the times in the description of the hour's picture;
- in `app.js`: the marks and bars under the results, and the points from which a plane "fits" (`FITS`).

The results come only from recordings that the program was never tuned on. "23 of 67" never stands without "3 of 20"
beside it, because most of the 67 were picked for their many planes. The same holds for "29 of 67" with the hum, which
`./locate` uses by itself, and "32 of 67" with the birds and the state as well, and they are never added up.
[`docs/ACCURACY.md`](../docs/ACCURACY.md) has the whole account.

Data credits are at the bottom of the page and in [`CREDITS.md`](../CREDITS.md).

## The walkthrough

`how/` explains the whole project on one long page, from a plane's falling note to how often the program is right, for
readers who know nothing about any of it. Each chapter has a picture to play with. Whoever wants more opens the lines
under it: the maths, and "In the program", which gives the exact rules and settings of that step.

| Path | What it is |
| --- | --- |
| `how/index.html` | every word of the page, one `<section>` for each chapter |
| `how/style.css`, `how/chapters.css` | the look of the whole page, and of single chapters |
| `how/js/main.js` | the header, the contents, and starting each picture shortly before it comes into view |
| `how/js/fig/NAME.js` | draws `<figure class="fig" data-fig="NAME">`; `scene-*.js` are the moving titles between the parts |
| `how/js/lib/` | what the pictures share: canvas and dragging, sliders and buttons, sound, maps, the physics |
| `how/js/lib/flyby.js` | the program's own measure in the browser: votes, shares, points and silent planes at any place the reader picks |
| `how/js/symbols.js` | what the symbols in the formulas mean |
| `how/js/stamps.js`, `how/js/scroll-hum.js` | the reader's flight log, and the hum that follows the scrolling |

The rules the page keeps to:

- Blue is what the microphone hears, white (ink in the text) is what the flight data says, pink is where you are.
- A number on the page comes from a real run, or its picture says that it is an example.
- The Oyster Bay recording isn't ours to share. The page shows pictures made from it, and every sound is made from
  numbers. No aircraft is named by more than its type, and nothing on the page belongs to a single test recording.
- It describes the program as it is, without version numbers.
- Every picture works by touch, mouse and keyboard, says in words what it shows, and stands still for readers who ask
  their device for less motion.

Its data files are in `how/data/`:

| Script | Makes | Needs |
| --- | --- | --- |
| [`tools/search.py`](tools/search.py) `sound` | what the program heard: `log.webp` and `log-raw.webp` (the hour with and without the cleaning), `stacks.webp` (each line with its harmonics on top of each other), `tones.webp`, `heard.json` (every find) | the recording |
| `search.py` `sky` | `lines.json` (the fifteen lines, what a share of each is worth, who passed at that moment), `near.bin` (the day's flights near the microphone) and `notes.bin` (what it is worth if a line sounds like a type of aircraft): all that `flyby.js` works with | the folder of `./locate --data` with the day in it |
| `search.py` `crowd` | `crowd.bin`: random planes of the day to throw at a line | the same |
| `search.py` `places` | what the search left: `places.json` (counts, the 1,000 places, who flew at the best ones, luck, the answer), `rain.bin` and `rain.webp` (all 433,251 places), `land.bin` (the points around the microphone) | the same |
| `search.py` `fewer` | `fewer.json`: the verdict when some of the five planes are left out | the same, and most of an hour |
| [`tools/names.py`](tools/names.py) | nothing by itself: the aircraft types and towns in words, for `search.py` | |
| [`tools/how.py`](tools/how.py) `pictures planes day us` | the first three planes up close and the day as a film: `crop1-clean.webp` to `crop3-clean.webp`, `hour-clean.webp` (which only `locate/` shows), `pictures.json`, `planes.json`, `day.json`, `flights.bin`, `us.json` | the recording's spectrogram, and the day's flights from step 1 of [`walkthrough/oyster_bay/us/`](../walkthrough/oyster_bay/us/) |
| [`tools/hum.py`](tools/hum.py) | `hum.json`, `hum.webp`, `hum-parts.webp`: the three power grids' pitch that day, and the hum in the recording | [`sound-cues/`](../sound-cues/), [`seismic-enf/`](../seismic-enf/) and the recording |
| [`tools/filter.py`](tools/filter.py) | nothing by itself: what a sound editor's filter leaves of the hour, for the tip in `use` and on the front page | the folder of `./locate --data`, [`sound-cues/`](../sound-cues/) and the recording |
| [`tools/coast.py`](tools/coast.py) | `coast.json`: the coast from New Jersey to Cape Cod | an npm map package named in the script |

`search.py` keeps what takes long in `DATA/how`. Delete that folder when the program's rules have changed, or it will
write down the old results. `locate/states.json`, the map of the states on the page for visitors, is made by
[`tools/states.py`](tools/states.py).

When the program changes, these have to follow:

- `how/js/lib/flyby.js`, which repeats the rules and settings of `flyby/match.py`, `notes.py`, `sweep.py` and `solve.py`
  by hand. To check it, compare the points it gives with those in `places.json`: for each plane of the answer they agree
  within 0.3.
- The "In the program" lines. Most of them describe one or two files of `flyby/`: in `picture` `listen.py`, in `trace`
  `templates.py` and `lines.py`, in `line` `flights.py`, in `cross` and `country` `sweep.py`, in `score` and `quiet`
  `match.py`, `notes.py` and `solve.py`, in `luck` `verdict.py`, in `exact` `solve.py`. Those in `use` describe
  `./locate` itself.
- The numbers of this run in the text of `country`, `score`, `quiet`, `luck` and `exact`, and in their panels "Our hour
  so far": 433,251 places, 1,000, 15.8 points ahead, luck once in 380,000 recordings, 47 m. The stories told of single
  places, planes and runs belong to them: `account.js`, `coincidence.js`, `hearing.js`, `left-acts.js`, `quiet-odds.js`,
  `top.js` and `tower.js` name some of them at the top.
- The results in `tests`, and those with more clues in `hum`, by the same rule as on the front page. They come from
  [`docs/ACCURACY.md`](../docs/ACCURACY.md), and three pictures hold them as well: `results.js`, `told.js` and, for how long
  a recording should be, `longer.js`.
- `hum`, which says what the hum clock and the birds can do, how `./locate` uses them (`--no-hum`, `--birds`), and who
  decided what is on from the start. Its numbers are
  those of [`sound-cues/README.md`](../sound-cues/README.md#the-hum-and-the-birds-in-locate).
