# Repository map

Where everything is, how branches work, and how the test answers are kept. The long version of this page, with the
fate of every early branch and a list of every path that ever held an answer, is
[`docs/history/REPO_MAP_2026-11.md`](docs/history/REPO_MAP_2026-11.md).

## Where things live

| Kind | Path |
| --- | --- |
| The one command | [`locate`](locate) |
| The search it runs | [`flyby/`](flyby/) (start with its [README](flyby/README.md)) |
| How often it is right, and where its numbers come from | [`docs/ACCURACY.md`](docs/ACCURACY.md) |
| Version 3.3, the pipeline before it (`./locate --engine v3.3`) | [`walkthrough/oyster_bay/us/`](walkthrough/oyster_bay/us/) (start with its [README](walkthrough/oyster_bay/us/README.md)) |
| Rules for a blind test | [`walkthrough/oyster_bay/us/BLIND.md`](walkthrough/oyster_bay/us/BLIND.md) |
| Parked code that never runs (mode K) | [`walkthrough/oyster_bay/us/parked/`](walkthrough/oyster_bay/us/parked/), explained in [`PARKED_MODE_K.md`](walkthrough/oyster_bay/us/PARKED_MODE_K.md) |
| The two packages v3.3 is built on | [`audio-flyover-geolocation/`](audio-flyover-geolocation/) (`afg`: sound), [`flyover-locate/`](flyover-locate/) (`flyloc`: flight data and maps; `flyby/` reads the flight archive and downloads with it too) |
| Oyster Bay, step by step | [`walkthrough/oyster_bay/`](walkthrough/oyster_bay/) |
| Dating a recording by its mains hum, and other sound cues | [`sound-cues/`](sound-cues/), with [`seismic-enf/`](seismic-enf/), which rebuilds the power grid's pitch from public seismometers (`./locate` uses it unless `--no-hum` is given) |
| The website, and its walkthrough of the whole project | [`site/`](site/), [`site/how/`](site/how/) |
| Test clips, tools and run records | [`test-suite/`](test-suite/) |
| Reports on outside tools | [`evaluations/`](evaluations/) |
| Placing a recording by its birds (`./locate --birds`) | [`bird-locate/`](bird-locate/) |
| Map tools and setup scripts | [`viz/`](viz/), [`scripts/`](scripts/) |
| The website, and visitors' own recordings | [`site/`](site/); [`visitors/`](visitors/) searches what is sent from [`site/locate/`](site/locate/) |
| Old plans, reviews and hand-offs | [`docs/history/`](docs/history/) (kept as a record; nothing there describes how the pipeline works today) |
| Packed days of flight data since January 2025 | this repository's Releases; [`flight-data/`](flight-data/) lists them and downloads them |
| Packed records of the power grids since January 2025, for the hum | this repository's Releases; [`hum-data/`](hum-data/) lists them and makes them |
| Whole archives of flight data, decoded audio, map layers, results | `$FLYOVER_DATA` (default `~/flyover-data`), never this repository |

## Branches

`main` is the only long-lived branch. Everything else is short-lived and reaches `main` through a pull request.
Finished blind-run records and abandoned work are kept as tags (`blind/*`, `archive/*`) and are never moved.
A pipeline version is frozen at the commit a blind run names: a later fix is a new version and needs new blind clips.

## How the answers are kept

The test suite is only worth something if whoever runs it can't see the answers.

- **TS11 to TS20:** the answers have never been in git. Only fingerprints of the files are listed, in
  [`test-suite/sealed/MANIFEST.tsv`](test-suite/sealed/MANIFEST.tsv).
- **TS21 to TS71:** the answers have never been in git. The developers have those of TS21 to TS44. Only the curator has
  those of TS45 to TS71, the sealed set.
- **TS01 to TS10:** the answers were committed once (pull request 3), then removed from the tree. They can still be
  read in this repository's history, so these clips count as development data, not as blind tests.
- [`test-suite/tools/blind_check.sh`](test-suite/tools/blind_check.sh) is the first command of every blind run. It
  fails when an answer, a grading or a file with a listed fingerprint is in the tree or reachable in history.
- Gradings are written outside the repository. Only redacted summaries are committed: no aircraft registrations or
  addresses, no site coordinates, no absolute times.
- The Oyster Bay answer is public (it is in colsto's video), so it stays.

### Grading

The grader keeps the key outside the repository and passes it in:

```bash
python test-suite/tools/grade.py results.json --key ~/flyover-answers/answer_key.json
```

or sets `ANSWER_KEY_FILE`. The old TS01 to TS10 key can be taken from commit `31262c6` on the grader's own machine.
Never do that in a clone or session that will run a blind test.

### History decision

Rewriting this repository's history to remove the TS01 to TS10 answers was considered and rejected: it would break
every commit id the run records name, and it can't undo what earlier clones already hold. A public copy starts
from a fresh history instead, without the answers.
