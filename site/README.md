# The website

Two static pages, without a build step or libraries: the front page (`index.html`, `style.css`, `app.js`, `data/`) and
[the walkthrough](#the-walkthrough) in `how/`. Open them through any web server, because they load data files:

```bash
python -m http.server --directory site
```

[`pages.yml`](../.github/workflows/pages.yml) puts it on GitHub Pages at two addresses that show the same:
<https://sixteen1-6.github.io/Aircraft-Doppler-Geolocation/> and <https://oaydas.github.io/doppler-geolocation/>.

**Merging a change doesn't put it online.** The website shows this folder as it was in the commit that
[`.github/website-commit`](../.github/website-commit) names. To publish, write the full number of a newer commit there and
merge that. The first address follows within minutes, the second within a few hours, or at once when its workflow "same
website" is started by hand.

## The front page

Its pictures come from one real run on the Oyster Bay recording, made by two scripts:

| Script | Makes | Needs |
| --- | --- | --- |
| [`tools/local.py`](tools/local.py) | `data/local.json` (two flight paths, the traced pitch, the coast), `data/hour.webp` (the spectrogram), `data/us.json` (state outlines) | the recording's spectrogram and two npm map packages named in the script |
| [`tools/day.py`](tools/day.py) | `data/tracks.webp` (every flight that day as one density picture), `data/day.json` (what each step left) | a finished run of steps 1 to 5 on `recordings/oyster_bay` |

[`locate/`](locate/) is the page where visitors send their own recordings. [`visitors/`](../visitors/README.md) explains it,
and how to open it; until then the front page doesn't link to it. Its map of the states, `locate/states.json`, is made by
[`tools/states.py`](tools/states.py). [`how/`](how/) holds the parts that it shares with the walkthrough page.

Data credits are at the bottom of the page and in [`CREDITS.md`](../CREDITS.md). When a new run changes a number, update
the text in `index.html` too: the counts in the first list are read from `day.json`, the results section is written by
hand.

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
| `how/js/stamps.js`, `how/js/scroll-hum.js` | the reader's flight log, and the hum that follows the scrolling |

The rules the page keeps to:

- Blue is what the microphone hears, white (ink in the text) is what the flight data says, pink is where you are.
- A number on the page comes from a real run, or its picture says that it is an example.
- The Oyster Bay recording isn't ours to share. The page shows pictures made from it, and every sound is made from
  numbers. No aircraft is named by more than its type, and nothing on the page belongs to a single test recording.
- Every picture works by touch, mouse and keyboard, says in words what it shows, and stands still for readers who ask
  their device for less motion.

Its data files are in `how/data/`:

| Script | Makes | Needs |
| --- | --- | --- |
| [`tools/how.py`](tools/how.py) | the pictures of the sound, the flights near the microphone, the whole day of flights, the places found and their scores | the recording's spectrogram and a finished run of steps 1 to 5 on `recordings/oyster_bay` |
| [`tools/hum.py`](tools/hum.py) | `hum.json`, `hum.webp`, `hum-parts.webp`: the three power grids' pitch that day, and the hum in the recording | [`sound-cues/`](../sound-cues/), [`seismic-enf/`](../seismic-enf/) and the recording |
| [`tools/coast.py`](tools/coast.py) | `coast.json`: the coast around New York | an npm map package named in the script |

When the program changes, these places have to follow: the "In the program" lines, the chapters `country`, `quiet`,
`score`, `luck` and `exact` with the numbers of the Oyster Bay run (4,299 places, then 3,044, 25 and 2), and the results
in `tests`. There, how often the program is right comes only from recordings it was never tuned on. Chapter `hum` says
what the hum clock and the birds did on 24 recordings, and that the program doesn't use them yet.
