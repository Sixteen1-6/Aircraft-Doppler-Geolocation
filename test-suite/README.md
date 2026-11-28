# Test suite: 10 real recordings, date known, place and time unknown

Ten 40-minute outdoor recordings from different places in the US, all made on **Saturday 6 April 2024 (UTC)**.
Each one contains at least two propeller aircraft that passed within 3 km and are both in the ADS-B archive
and clearly audible. Use them to test any locator in this repository, now or later.

| Folder | What it is | Who may read it |
|---|---|---|
| `clips/TS01.flac` … `TS10.flac` | The audio: 40 min each, 16 kHz mono, 16-bit FLAC | The pipeline under test |
| `clips.json` | File list, date, length, sample rate, SHA-256 | The pipeline under test |
| `answers/answer_key.json` | Where and when each clip was really made, and every aircraft pass | **Grading only** |
| `answers/figures/TSxx.png` | Spectrogram of each clip with the ADS-B passes marked | **Grading only** |
| `tools/grade.py` | Scores a pipeline's answers against the key | Anyone |
| `tools/build/` | The scripts that chose, cut and checked the clips | Anyone |

## The rules

A pipeline under test gets **only the audio file and the UTC date (2024-04-06)**. Nothing in `answers/`, no
location hint, no start time. To grade, write the answers as JSON:

```json
[{"clip": "TS01", "lat": 40.1, "lon": -83.0, "start_utc": "2024-04-06T15:43:00Z", "verdict": "located"}]
```

Then run it from the repository root:

```bash
python test-suite/tools/grade.py my_results.json
```

It prints the distance from the true spot and the error in the recording's start time for each clip.
`start_utc` and `verdict` are optional.

**Where the true locations are kept.** Most recorders sat at volunteers' homes, so this repository does not
copy their coordinates. The answer key points to each clip's public Zenodo record. `grade.py` reads the
coordinates from there the first time it runs and caches them in `~/.cache/flyover-test-suite/`.

## What every clip satisfies

- **In the US, 2023 or later.** The free adsb.lol flight archive covers it.
- **Continuous recording.** No 55 s on / 5 s off schedule. Clips from sites that wrote 60 s files are joined
  back to back on their file-name timestamps (each join drops at most one sample).
- **Raw audio.** AudioMoth at 48 kHz, no filter, downsampled here to 16 kHz. Everything below 8 kHz is
  unchanged; all our tools use less than 1 kHz.
- **Daytime,** between 13:00 and 24:00 UTC.
- **At least 2 propeller passes within 3 km**, at least 5 minutes apart, both at least 3 minutes inside the clip.
  Their ADS-B tracks have no hole longer than 30 s within a minute of closest approach.
- **Checked in the audio.** Each clip's falling Doppler tones line up with the passes predicted from ADS-B (see
  the figures). 37 passes are marked `heard_in_audio` across the 10 clips.

## Read this before grading clocks: the recorders' clocks were wrong

The recorders' clocks were off by between 0 and 103 seconds. With the file-name times, every fly-over arrives
late by a fixed amount, different for each recorder. So the answer key gives two start times:

- `file_clock_start_utc`: what the recorder's clock said.
- `true_start_utc`: the real time of the first sample.

The true start was found by sliding each clip until its fly-overs lined up with the ADS-B predictions. That
was first done with falling-tone energy, then refined with each pass's exact Doppler curve. Grade start times
against `true_start_utc`. Its uncertainty is in `clock_error_uncertainty_s`: about 1 s for most clips, 2.5 s
for TS05. TS03 (Dallas) needed no correction at all, which confirms the cutting itself is accurate.

## The clips

| Clip | Grid | Difficulty | Why |
|---|---|---|---|
| TS01 | Eastern | standard | 4 heard passes, tracks cross at 76° |
| TS02 | Eastern | standard | 3 heard passes |
| TS03 | Texas (ERCOT) | standard | 3 heard passes; clear mains hum at 120 Hz |
| TS04 | Texas (ERCOT) | standard | 4 heard passes |
| TS05 | Eastern | standard | 3 heard passes; clock known only to ±2.5 s |
| TS06 | Eastern | hard | the two closest passes fly nearly parallel (10°): expect a strip |
| TS07 | Texas (ERCOT) | hard | 3 jets within 2 km; clear mains hum at 120 Hz |
| TS08 | Eastern | standard | 3 heard passes, tracks cross at 83° |
| TS09 | Eastern | hard | nearly parallel (9°), only 2 heard passes within 3 km, hilly terrain |
| TS10 | Eastern | hard | nearly parallel (2°) |

Clip numbers were shuffled so they don't reveal the region. "Grid" and "Difficulty" come from the answer key;
a blind run should not look at this table.

## Limits

- **One day only.** All ten clips are from 2024-04-06, so they share that day's weather and traffic.
  That keeps them cheap to run: one 1.8 GB ADS-B download covers the whole suite.
- **No Western-grid clips.** The recorders followed the eclipse path, from Texas to the Northeast. Four clips
  are in Ohio.
- **Mains hum.** Only TS03 and TS07 carry clear grid hum, so the hum-dating method can be tested on these two only.
- **"Heard" is automatic.** A pass counts as heard if a falling tone stands out within ±10 s of its predicted
  time. Some quieter passes may be real but unmarked. Look at the figures.
- **People may be audible.** These are backyard recordings; speech was not screened out.
- **Passes beyond 6 km and jets** are not listed in `passes`.

## Sources and licences

Audio: [Eclipse Soundscapes](https://eclipsesoundscapes.org) (NASA Citizen Science), recorded by volunteer
Data Collectors with AudioMoth devices, published on Zenodo under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Each clip was cut to 40 minutes, downsampled from
48 kHz to 16 kHz and converted to FLAC. These are the source records; the answer key says which clip came from
which:

10.5281/zenodo.21501075, 10.5281/zenodo.21727245, 10.5281/zenodo.21728155, 10.5281/zenodo.21781093,
10.5281/zenodo.21785544, 10.5281/zenodo.21808323, 10.5281/zenodo.21859100, 10.5281/zenodo.22030700,
10.5281/zenodo.23306106, 10.5281/zenodo.23306209

Aircraft passes in the answer key: derived from the [adsb.lol](https://www.adsb.lol/docs/open-data/historical/)
archive `v2024.04.06-planes-readsb-prod-0` (ODbL 1.0). Aircraft types: [tar1090-db](https://github.com/wiedehopf/tar1090-db).
Ground heights: AWS Terrain Tiles. State borders for site selection: PublicaMundi `us-states.json`.

## How the suite was built (`tools/build/`)

The scripts ran in this order, from a scratch folder; they are kept as a record, not as a polished tool.

1. `sites.py`: read all 409 Eclipse Soundscapes records on Zenodo. Sort each site's schedule into continuous
   or gapped (131 of 338 US sites used the gapped schedule and were dropped). Keep sites with at least 4 h of
   daytime audio on 2024-04-06: 158 sites.
2. `elev.py`, `state.py`: ground height and US state for each site (one site near Toronto was dropped).
3. `near_sites.py`: stream the day's ADS-B archive once and keep every point within 10 km of a site
   (8,210 aircraft, 18 s).
4. `passes.py`: closest approach of every aircraft to every site; best 40-minute window per site
   (47 sites qualified).
5. `plan_dl.py`, `remote_zip.py`, `fetch_clip.py`: download only the needed minutes from Zenodo, using HTTP
   range requests into the zip files.
6. `verify2.py`, `refine.py`: check the predicted fly-overs in the audio and measure each recorder's clock
   error. 16 candidate clips were checked. Rejected:
   - one with machinery noise and no clear fly-overs;
   - three whose clock fit was not clear-cut;
   - one in Illinois with only 2 heard passes and a weaker fit;
   - one more in Ohio, 25 km from another chosen site at an overlapping time (Ohio already had four).
7. `hum.py`: mains-hum label with `seismic-enf`'s tracker.
8. `assemble.py`: shuffle, encode, and write `clips.json` and the answer key.
