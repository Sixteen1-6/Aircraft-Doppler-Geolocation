# Keeping the grid-frequency data

Cloud sessions run in a container that is deleted when the session ends. Anything only in the download cache
(`~/.cache/seismic-enf`, `$WALK_DATA`) is lost then. What survives is what is committed and pushed.

## What is kept, where

| Data | Where it lives | Size | If it is lost |
|---|---|---|---|
| Rebuilt records (`*.csv.gz`, 1 value per second) and their summaries (`*.json`) | committed: `seismic-enf/results/`, and `walkthrough/oyster_bay/us/recordings/<name>/enf/` for each pipeline run | ~0.1 MB per 2 h, ~1 MB per day and grid | rebuild from the saved tracks (next row), offline |
| Per-station hum tracks (`*.tracks.npz`): every downloaded station's 1 s track, stored in 0.1 mHz steps | committed next to each record | ~0.4 MB per 2 h, ~2-3 MB per day and grid | re-download from the seismic archives |
| Step 0 match curves (`curves.npz`) and verdict (`enf.json`) | committed in the recording's `enf/` folder | ~1 MB | rerun step 0 (minutes, if the tracks are kept) |
| Raw seismic waveforms | not kept by us; held permanently by EarthScope, SCEDC, NCEDC and each network | terabytes | always re-downloadable, but see the account note below |
| Zenodo US grid logs (grading only) | Zenodo, DOI 10.5281/zenodo.17366693, permanent | 510 MB | re-download (checksum below) |
| Texas grid logs (grading only) | OSF project by5hu, `FrequencyData/US_TX01`, `US_TX02` | 14 MB | re-download from osf.io/by5hu |

`python -m seismic_enf recheck RECORD.tracks.npz RECORD.csv.gz` rebuilds a record from its tracks with no
network at all. On the three records in `results/`, 92-99.9 % of seconds came back within 0.2 mHz, and the
median difference was 0.03 mHz. The rest differ by a few mHz where two stations nearly tie in the median.

## The 15 December 2026 account change

EarthScope announced that archive downloads will need a free account from 15 December 2026 [VERIFY]. The data
is not being deleted; access is being gated. What to do:

1. **Make a free EarthScope account** (one per team member who runs rebuilds). If downloads start failing with
   HTTP 401/403, set `SEISMIC_ENF_TOKEN` to your token. The tool sends it as a bearer token, which is
   unverified until EarthScope publishes the scheme.
2. **Before then, build and commit the dates you already know you need**: every test recording's date, for
   both grids. A whole day per grid takes about 40 minutes and 0.5 GB of download, and leaves about
   3-4 MB to commit.

## Re-fetching the grading logs

```bash
curl -L -o grid.zip "https://zenodo.org/api/records/17366693/files/Grid%20Frequency%20Data.zip/content"
```

```bash
sha256sum grid.zip
```

Expected: `eb1fbc5d7364137eda389a7ed35cab4122674e4a4ebd0f054636d4f9a12bf88e` (510,170,674 bytes, fetched
2026-11-28). Licence CC BY 4.0: credit De Din, Carta and Hartmann.
