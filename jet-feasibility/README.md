# Jet feasibility: can jets be used, not only propeller aircraft?

Research from 2026-11-28 on whether jet fly-overs can help locate a recording. Every tool in this repository sets
jets aside; this folder holds the literature review, two measurements on the project's own real data, and the
verdict. Start with [REPORT.md](REPORT.md).

**Verdict in short.** Low jets are usable, cruising jets are not, and nobody has yet located a recording blind
from jets alone. The limit is how close and how high in the sky the aircraft is, not its engine type.

| Folder or file | What it is |
| --- | --- |
| [`REPORT.md`](REPORT.md) | The full report: what jets emit, what is published, what other tools do, the Oyster Bay measurements, verdict by flight phase and method, recommended scope, hourly odds, next steps. |
| [`notes/`](notes/) | The seven source notes behind the report: five literature notes with citations, and two measurement notes. |
| [`oyster_bay_jet_check/`](oyster_bay_jet_check/) | Scripts that examine every jet pass in the real Oyster Bay recording against its ADS-B track (tone, ground-reflection fringes, loudness), and their results. |
| [`pass_odds/`](pass_odds/) | Scripts that measure how often a propeller aircraft, helicopter or jet passes near each US census tract in an hour, and their results. |
| [`scripts/`](scripts/) | Two small helpers used for the notes: `iso9613.py` (air absorption by frequency) and `trace_stats.py` (sampling statistics of an ADS-B day). |

## Reproduce the measurements

Inputs come from `$FLYOVER_DATA` (default `~/flyover-data`), as everywhere in this repository. Outputs go to
`$FLYOVER_DATA/work/`; only tables, logs and a few figures are copied into `results/` here.

```bash
python scripts/fetch_data.py all oyster_bay          # clip, aircraft types, ADS-B day, US extract

cd jet-feasibility/oyster_bay_jet_check              # about 45 min in total
python 01_scan_traces.py                             # aircraft near the recorder          -> nearby_traces.json
python 02_pass_table.py                              # closest approach of every aircraft  -> passes.csv, curves.npz
python 03_envelope.py                                # loudness and the clock test         -> envelope_bumps.csv, timing_alignment.json
python 04_pass_analysis.py                           # pass 1: tone and fringe search      -> results.jsonl, png/
python 05_summarize.py                               #                                     -> summary.csv
python 06_refine.py                                  # pass 2 (exploratory, see below)     -> refine.jsonl
python 07_final_table.py                             #                                     -> final_table.csv

cd ../pass_odds                                      # about 8 min, 1.2 GB of memory
python pass_odds.py                                  # needs flyloc's US cache of the day  -> near.npz
python summarize.py                                  #                                     -> summary.json
```

`pass_odds.py` downloads two public US Census files (tract population centres and the 2020 tract gazetteer) and
about 290 terrain tiles on first run.

## Read these limits first

- **One recording, one site, one day.** The jet check uses only the Oyster Bay recording, and the odds use only the
  adsb.lol day 2026-09-08.
- **Pass 2 is exploratory.** `06_refine.py` was designed after looking at pass 1's pictures. It found the fringes
  and two of the four strictly confirmed tones.
- **Partly re-run after tidying.** The scripts were reformatted and linted after the measurements were made. Steps
  02, 05 and 07 and `summarize.py` were run again and reproduce the results here byte for byte. The heavy steps
  (01, 03, 04, 06 and `pass_odds.py`) were not run again; their edits were checked by diff only.
- **Assumed values.** Sound speed 343 m/s (the day's temperature was not obtained); microphone height unknown (the
  fringes imply about 13 m).
- **The Oyster Bay answer is public** (it is given in colsto's video), so using it here follows the repository's
  rules. Nothing in this folder uses or reveals the test-suite answers; see [REPO_MAP.md](../REPO_MAP.md).

## Sources and terms

ADS-B history: [adsb.lol](https://www.adsb.lol/docs/open-data/historical/) (ODbL 1.0). Aircraft types:
[tar1090-db](https://github.com/wiedehopf/tar1090-db). Census tract files: US Census Bureau (public domain).
Terrain: AWS Terrain Tiles. The recording belongs to its author; see the repository README.
