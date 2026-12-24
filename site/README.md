# The website

A static page: `index.html`, `style.css`, `app.js` and the files in `data/`. No build step and no libraries. Open it
through any web server, because it loads its data files:

```bash
python -m http.server --directory site
```

[`pages.yml`](../.github/workflows/pages.yml) puts it on GitHub Pages at two addresses that show the same:
<https://sixteen1-6.github.io/Aircraft-Doppler-Geolocation/> and <https://oaydas.github.io/doppler-geolocation/>.

**Merging a change doesn't put it online.** The website shows this folder as it was in the commit that
[`.github/website-commit`](../.github/website-commit) names. To publish, write the full number of a newer commit there and
merge that. The first address follows within minutes, the second within a few hours, or at once when its workflow "same
website" is started by hand.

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
