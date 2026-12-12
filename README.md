# Aircraft Doppler Geolocation

Work out where a recording was made from the Doppler shift of aircraft flying over it, matched
against public ADS-B flight tracks. Based on colsto's video
[*I discovered a sound that leaks your exact location*](https://www.youtube.com/watch?v=UytYrhYLOKI) (no code released).

## Locate a recording: one command

You need two things installed: [uv](https://docs.astral.sh/uv/getting-started/installation/) and aria2
(`sudo apt install aria2`, `brew install aria2` or `winget install aria2.aria2`). Then:

```bash
./locate recording.flac 2024-04-06
```

That is the whole input: the audio file and its UTC date. uv installs every Python package and ffmpeg itself on
the first run (no virtual environment to make), and every download goes through aria2: the day's ADS-B archive
(about 2 GB, several connections, resumed if it stops), terrain and map tiles. Results, logs and downloads go to
`~/flyover-data` (or `--data DIR`, `$WALK_DATA`, `$FLYOVER_DATA`).

When the start time is known, add it (`--tol` is how far it may be off, default 15 s):

```bash
./locate recording.flac 2024-04-06 --start 2024-04-06T15:42:50 --tol 15
```

or put it all in one file and run `./locate run.json`:

```json
{"audio": "recording.flac", "date": "2024-04-06", "start_utc": "2024-04-06T15:42:50Z", "tol_s": 15}
```

`audio` and `date` are required; `start_utc`, `tol_s`, `alternatives`, `region`, `source` and `name` are optional
(see [`modes.py`](walkthrough/oyster_bay/us/modes.py)). On Windows run `uv run --script locate ...` from Git Bash.
`./locate` runs [`walkthrough/oyster_bay/us/run.sh`](walkthrough/oyster_bay/us/run.sh): mode A always, plus mode
K (start within 15 s) or C (within an hour) when a start is given.

`main` is the main line: every other branch is short-lived and merges into it by pull request. See
[Where things are](#where-things-are).

This repo holds three pipelines (afg, flyover-locate and the US-wide walkthrough search), an evaluation of
them and eight outside projects on colsto's reference clip (Oyster Bay, NY), map tools to watch a search in
QGIS and Google Earth Pro, and scripts that fetch everything else.

| Folder | What it is |
| --- | --- |
| [`audio-flyover-geolocation/`](audio-flyover-geolocation/) | Agent skill (English and Simplified Chinese) with a tested Python pipeline: detection, Doppler fitting, ADS-B search and scoring. MIT licensed; see its README. |
| [`flyover-locate/`](flyover-locate/) | `flyloc`, a standalone command-line aircraft-Doppler geolocator (`python -m flyloc`). |
| [`walkthrough/oyster_bay/`](walkthrough/oyster_bay/) | `afg` run step by step on the real Oyster Bay recording, checked against the true aircraft's ADS-B tracks (`truth_check.py`). [`us/`](walkthrough/oyster_bay/us/) is the US-wide search (pipeline v3.1) with its automatic fly-over picker and blind test 1 (its grading is kept out of the tree with the test-suite answers). |
| [`evaluations/`](evaluations/) | Results on the Oyster Bay clip. Start with [SUMMARY.md](evaluations/SUMMARY.md) and [RESEARCH.md](evaluations/RESEARCH.md). |
| [`viz/`](viz/) | Exports flight tracks and results as map layers for QGIS and Google Earth Pro, optionally live. |
| [`scripts/`](scripts/) | Setup, data download, opening the maps, cloning the outside projects. |
| [`audio/clips.json`](audio/clips.json) | Test clips: source, checksum, date and answer key (grading only). |
| [`third_party.json`](third_party.json) | Outside projects evaluated, pinned to the commits tested. |
| [`regression/`](regression/) | Notes on finding more real recordings with known locations. |
| [`test-suite/`](test-suite/) | Twenty real 40-minute recordings, TS01–TS20, from 2024-04-06 (Eclipse Soundscapes), with answers kept outside the working tree, a grader and the blind-run guard, for testing any locator. |

## Where things are

[REPO_MAP.md](REPO_MAP.md) lists every branch and what became of it, the branch and naming rules, where each kind
of file lives, and how the test-suite answers are kept.

| Kind | Lives in |
| --- | --- |
| Pipeline (US-wide walkthrough, current line) | [`walkthrough/oyster_bay/us/`](walkthrough/oyster_bay/us/) |
| Other pipelines | [`audio-flyover-geolocation/`](audio-flyover-geolocation/), [`flyover-locate/`](flyover-locate/) |
| Dev recordings and their runs (Oyster Bay, blind test 1) | `walkthrough/oyster_bay/us/recordings/<name>/` |
| Test-suite clips, tools, blind run records | [`test-suite/`](test-suite/) (`clips/`, `tools/`, `runs/`) |
| Test-suite answers and gradings | grader only: TS01–TS10 have historical copies; TS11–TS20 answers stay outside git entirely (hash-only fingerprints in `test-suite/sealed/MANIFEST.tsv`) |
| Evaluations of outside tools | [`evaluations/`](evaluations/) |
| Research | `research/*` branches until merged (seismic-enf: mains-hum dating) |

Blind runs start with `test-suite/tools/blind_check.sh` ([protocol](walkthrough/oyster_bay/us/BLIND.md)); `test-suite/tools/run_blind.py` runs a batch of clips that way, sized to the machine ([test-suite/README.md](test-suite/README.md#a-batch-on-one-machine-run_blindpy)).

## Requirements

| Need | Version | Why | Install |
| --- | --- | --- | --- |
| Python | 3.11+ (tested 3.13) | everything | [python.org](https://www.python.org/downloads/) |
| uv | any recent | runs `./locate`: installs its Python packages and ffmpeg by itself, no virtual environment | [docs.astral.sh/uv](https://docs.astral.sh/uv/getting-started/installation/) |
| aria2 | 1.35+ | every download (ADS-B days, terrain and map tiles, clips, type tables) goes through `aria2c` | Linux `apt install aria2`, macOS `brew install aria2`, Windows `winget install aria2.aria2` |
| Python packages | see [requirements.txt](requirements.txt) | numpy, scipy, matplotlib, numba, yt-dlp (the tools other than `./locate`) | `python scripts/bootstrap.py` |
| ffmpeg | any recent | decode video / compressed audio (`./locate` brings its own through uv) | Windows `winget install Gyan.FFmpeg`, macOS `brew install ffmpeg`, Linux `apt install ffmpeg` |
| Git | any | clone this repo and the outside projects | |
| Git LFS | 3.x | audio and binary data in this repo (`*.webm *.wav *.npz *.gpkg ...`, see `.gitattributes`) | `git lfs install` once; Git for Windows includes it, macOS `brew install git-lfs` |
| Disk | ~15 GB free | one ADS-B day is ~4 GB, plus extracts | |
| RAM | 8 GB minimum, 16 GB+ recommended | US-wide searches; some tools need 6-7 GB free | |
| QGIS | 3.34+ (LTR 3.44 tested) | map of all tracks and candidates | `winget install OSGeo.QGIS_LTR` / `brew install --cask qgis` / [qgis.org](https://qgis.org/download/) |
| Google Earth Pro | 7.3 | 3D, time-animated view of the matched flights | `winget install Google.EarthPro` / `brew install --cask google-earth-pro` |
| Audacity | 3.x | interactive spectrogram | `winget install Audacity.Audacity` / `brew install --cask audacity` |
| VS Code "Audio Preview" | optional | waveform + spectrogram inside the editor | `code --install-extension sukumo28.wav-preview` |
| Rust (cargo), Node 22+ | optional | only for some outside projects (dopplerprint, echolocate) | [rustup.rs](https://rustup.rs) |
| NVIDIA GPU / CUDA | optional | only dopplerprint's fast path | |

For `./locate`, uv and aria2 are all you need (see the top of this page). For the other tools,
`python scripts/bootstrap.py` creates `.venv`, installs the Python packages and lists which apps are
missing, aria2 included; add `--install-apps` to install them (winget on Windows, Homebrew on macOS).

## Quick start

All commands run from the repo root. Data goes to `FLYOVER_DATA` (default `~/flyover-data`), never into the repo.

```bash
git lfs install                             # once per machine, so audio/data files download
git clone https://github.com/Sixteen1-6/Aircraft-Doppler-Geolocation
cd Aircraft-Doppler-Geolocation
python scripts/bootstrap.py                 # add --install-apps to install aria2, ffmpeg, QGIS, Google Earth Pro, Audacity
```
Activate the environment: Windows `.venv\Scripts\Activate.ps1`, macOS/Linux `source .venv/bin/activate`.
```bash
python scripts/fetch_data.py all oyster_bay  # clip (+ WAV), aircraft types, ADS-B day (~4 GB), US extract (~7 min)
```

Then run a pipeline on the clip. For example flyover-locate (see each folder's README for the rest):
```bash
cd flyover-locate
python -m flyloc measure ~/flyover-data/audio/oyster_bay_48k_mono.wav --start 2090 --end 2235 --band 80,190
```
The evaluation reports in [`evaluations/`](evaluations/) list the exact commands, settings and timings used for
every tool.

## See what is going on: map, globe, spectrogram

**1. Export layers** from the flight data and any results you have:
```bash
python viz/export_layers.py --out ~/flyover-data/viz/oyster_bay \
    --traces ~/flyover-data/adsb_us/2026-09-08/traces \
    --result flyloc=path/to/flyloc_run.json --result afg=path/to/result.json \
    --clip oyster_bay --kml
```
- `--traces` without `--bbox` draws every non-jet flight over the US. Add `--bbox LAT0,LON0,LAT1,LON1` for one region,
  or `--classes all` to include jets.
- `--result NAME=PATH` can be repeated. The result format is auto-detected: audio-flyover-geolocation `result.json`,
  flyloc `locate` JSON, dopplertrack CSV, walkthrough `ranked.json`, or any CSV/JSON with `lat`, `lon`.
- `--clip oyster_bay` adds the answer key as a layer that starts **hidden**. It is for grading only.
- `--watch 5` keeps running and rewrites the result layers whenever a result file changes. QGIS reloads them and
  Google Earth re-reads them, so you can watch a search converge.

Add `--classes all` to include jets, `--events events.json` (fly-over speed ranges measured from the audio) to
enable the speed step of the narrowing, and `--web` for the browser viewer.

**2. Open them:**
```bash
python scripts/open_map.py ~/flyover-data/viz/oyster_bay --web     # browser viewer (no install needed)
python scripts/open_map.py ~/flyover-data/viz/oyster_bay           # QGIS
python scripts/open_map.py ~/flyover-data/viz/oyster_bay --earth   # Google Earth Pro
python scripts/open_map.py ~/flyover-data/viz/oyster_bay --both
```

**Browser viewer** ([viz/web/index.html](viz/web/index.html), deck.gl on Esri imagery):
- every aircraft that day, animated on a time slider, by class (props, helicopters, unknown, jets)
- the aircraft the answers used, all candidates, each tool's best answer
- the answer key, behind a checkbox
- a **Narrowing down** panel: how each tool cut the day's aircraft down to its answer, from
  [evaluations/funnels_oyster_bay.json](evaluations/funnels_oyster_bay.json)
- results reload every 5 s
- tilt the view (right-drag) to see altitude

**QGIS narrowing layers.** The **Narrowing down** group holds the same track file five times, each with a
stricter filter and its line count in the legend:
1. all aircraft
2. not jets
3. speed fits a measured fly-over
4. in some tool's candidate list
5. used by a best answer

Tick them one by one to watch the field shrink. Right-click a layer, then *Filter…*, to change a step or add your
own. The fields you can filter on are `class`, `type`, `gs_med_mps`, `max_alt_m`, `t_start`, `t_end`, `ev_fit`,
`cand_tools` and `best_tools`.

**QGIS** ([viz/qgis_load.py](viz/qgis_load.py)) shows:
- Esri World Imagery, with an OpenStreetMap layer you can switch on
- flight tracks coloured by class: prop magenta, helicopter orange, unknown green, jet grey
- the aircraft each answer used
- every candidate, coloured by tool
- each tool's best answer, labelled with its error once the answer key is shown

The candidate layers auto-refresh. This is the same kind of view colsto shows in his video.

**Google Earth Pro** shows:
- the matched aircraft as 3D, time-stamped tracks; drag the time slider to watch them pass
- sight lines from each answer to the aircraft at closest approach
- the other flights near the answers
- the answer key, in a folder that starts unchecked

Open `google_earth_live.kml`: it re-reads the data every few seconds.

**Spectrograms:**
- **Audacity.** Open the WAV and set the track to *Spectrogram* (or *Multi-view*). In *Spectrogram Settings* choose
  linear scale, 0-600 Hz and window size 16384-32768.
- **From the command line**, with audio-flyover-geolocation:
  `afg_cli.py spectrogram WAV --out rec`, then `afg_cli.py plot rec.spec.npz --t0 .. --t1 .. --fmin .. --fmax .. --out x.png`.
- **VS Code**, with the Audio Preview extension, gives a quick look inside the editor.

## Outside projects

[`third_party.json`](third_party.json) lists the eight projects that were evaluated, with the exact commit and the
report for each. Clone them into `$FLYOVER_DATA/repos/`:
```bash
python scripts/clone_third_party.py              # or name some: dopplertrack echolocate
```
Read each project, and its licence, before running it.

## Data sources and terms

- **ADS-B history:** [adsb.lol](https://www.adsb.lol/docs/open-data/historical/), ODbL 1.0. Credit adsb.lol when you
  publish results.
- **Aircraft types:** [tar1090-db](https://github.com/wiedehopf/tar1090-db).
- **Basemaps:** Esri World Imagery (Esri terms, attribution required) and OpenStreetMap (ODbL).
  Google Earth Pro is under Google's terms.
- **Test clip:** colsto's recording. **It belongs to its author** and is listed in `audio/clips.json`, where its
  public source is given. `scripts/fetch_data.py` downloads it and checks its SHA-256. Do not redistribute it.
  If this repository is made public, remove `audio/oyster_bay.webm` from it (and from its history) first.

## Responsible use

This is for research, teaching how sound leaks location, verifying public footage, and checking your own media
before you post it. Do not use it to locate or follow people without their consent. A result is a hypothesis with
an error bar, not proof.
