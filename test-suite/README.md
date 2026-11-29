# Test suite: twenty real recordings, answers kept out of the tree

Twenty real 40-minute outdoor recordings from 2024-04-06 (`clips/TS01.flac` ... `clips/TS20.flac`, Git LFS), for
testing any aircraft-Doppler locator. This page is the suite's public side: what a blind run may see and do.

| Path | What it is | Who may read it |
| --- | --- | --- |
| [`clips/`](clips/) | the twenty FLAC files | everyone |
| [`clips.json`](clips.json) | per clip: file, UTC date, duration, sample rate, channels, format, SHA-256 | everyone |
| [`tools/blind_check.sh`](tools/blind_check.sh) | guard that every blind run calls first | everyone |
| [`tools/grade.py`](tools/grade.py) | grader; needs the answer key, which is not in the tree | the grader, after the verdict |
| [`sealed/MANIFEST.tsv`](sealed/MANIFEST.tsv) | hash-only fingerprints of historical and externally held answer files | everyone; `blind_check.sh` uses it |
| `runs/<clip>_<pipeline-version>/` | run records (`RUN.md`). `run_record.py` titles a development run "dev run, not blind" and calls no run blind. For v4 only `RUN.md` is committed: result files and logs hold coordinates and aircraft and stay outside git | everyone, once committed |
| [`tools/run_suite.sh`](tools/run_suite.sh) | runs the walkthrough pipeline on clips, audio and UTC date only. Without clip names: the development clips `TS01`-`TS06`. It does not call `blind_check.sh` | everyone |
| [`tools/run_record.py`](tools/run_record.py) | writes a clip's `RUN.md` from the run's own logs and outputs: development status, the commit that ran each step, counts, statistics, verdicts (see "What a committed record may hold") | everyone |
| [`tools/run_table.py`](tools/run_table.py) | one table row per clip from the same outputs. Safe to commit without `--graded`; with `--graded` it adds graded distances and clock errors and must stay outside git | everyone; with `--graded`, the grader |
| [`tools/regress.py`](tools/regress.py), [`regression/`](regression/) | regression check of the whole pipeline on these recordings, and its snapshots (row counts, hashes, column sums, verdicts and step 6's statistics; no coordinates, aircraft or times) | everyone |
| [`tools/collect_results.py`](tools/collect_results.py) | a run's answers in the grader's format, with coordinates and start times; it refuses to write inside the repo unless git ignores the path | the grader |
| [`tools/diagnose.py`](tools/diagnose.py) | follows a development clip's true site through a run; reads the key, refuses other clips | the grader, TS01-TS06 only |

`TS01` is development data. `TS02`–`TS06` also have known-start development runs on main (PR #12);
see their [redacted summary](runs/TS02-TS06_pipeline-v3.1-known-start_SUMMARY.md).
`TS01`–`TS06` are development data for pipeline v4: they were graded before v4 was written. Date-only v4 runs
of `TS01`–`TS04` are recorded so far (`runs/TS0x_pipeline-v4/RUN.md`); `TS05` and `TS06` are being run, and no
v4 run with a given start time is recorded. A summary of the v4 development runs is to be written to
`runs/TS01-TS06_pipeline-v4_SUMMARY.md` when they are finished; it is not in the tree yet.
`TS07`–`TS20` have not been run on v4. `TS07`–`TS10` have not been run or graded.
`TS11`–`TS20` were curated and screened for aircraft Doppler passes; this addition includes no locator verdicts.
The curator session has seen their answers and must not be reused for blind evaluation.

## Audio and Git LFS

All twenty clips are 40 minutes each: **13 hours 20 minutes total**. TS11–TS20 add 6 hours 40 minutes
and 456,560,411 bytes (435.4 MiB) of 16 kHz mono, 16-bit FLAC audio. Their source recordings and sample
intervals are distinct from TS01–TS10. Each new clip is one contiguous interval, without joins or inserted
silence, and was checked for aircraft Doppler sweeps. Per-clip review evidence remains with the curator.

The existing `*.flac` rule in `.gitattributes` stores audio through Git LFS. To fetch only the new clips:

```bash
git lfs install
git lfs pull --include="test-suite/clips/TS1*.flac,test-suite/clips/TS20.flac" --exclude="test-suite/clips/TS10.flac"
```

Use `clips.json` to verify SHA-256 hashes. Keep large source WAVs, download staging, answer keys, source-to-clip
mappings, precise locations/times and annotated figures outside the repository. The public manifest exposes
only clip ID, filename, UTC date, duration, sample rate, channels, format and hash.

## A blind run

1. Start from a fresh clone, not from a session that has seen any answer, grading or answer-bearing memory note.
2. Run the guard first and stop if it fails:
   ```bash
   test-suite/tools/blind_check.sh
   ```
   TS01-TS10's answers were committed in plaintext and are not encrypted, so a clone of `main` reaches them in
   its history and the strict check fails. Running TS02-TS10 anyway means accepting that they are only
   procedurally sealed (see [REPO_MAP.md](../REPO_MAP.md), "History decision"); then use
   `test-suite/tools/blind_check.sh --allow-known-history` and say so in the run's `RUN.md`.
   The same legacy-history warning occurs when running TS11–TS20: their answers were not added to git,
   but the current guard checks all suites together. This flag does not make an answer-exposed session blind.
3. Give the pipeline only the audio, its UTC date (from `clips.json`) and its length.
4. Commit the verdict (`RUN.md`) to `runs/<clip>_<pipeline-version>/` before anyone grades it, within the limits
   of "What a committed record may hold" below. For v4 the result file (the answer's coordinates and start time)
   and the logs are not committed. `run_suite.sh` does not run the guard of step 2: tell `run_record.py` what you
   ran with `--guard "..."`, or the record says that no guard run is recorded.
5. The grader then grades on their own machine (below). The grading write-up stays outside the repo
   (`GRADED.md` is git-ignored and `blind_check.sh` fails on it).

## What a committed record may hold

A committed file about a test clip (`RUN.md`, a summary, a table) may hold:

- what comes from the audio alone: the picker's fly-overs, in seconds into the clip, with their fitted speed
  and distance;
- aggregate statistics: counts, p-values, Z values, verdicts.

It may not hold site coordinates, aircraft registrations or ICAO addresses, absolute recording times, or
per-pass data derived from ADS-B at a candidate spot: an aircraft type together with a time or a distance. With
the public clip date, a few such passes are enough to find the spot and the start time again from public ADS-B.
So `run_record.py` gives the predicted passes of step 6 only as a count (found / tested) and as p-values sorted
by size. It copies no log text either: the logs hold coordinates, times and aircraft.

A record written by `run_record.py` also says what it is. For `TS01`–`TS06` the title says "dev run, not
blind". The record lists the commit that ran each step, as far as the run wrote it down (`run.sh` writes it from
now on; steps of earlier runs are marked "commit not recorded"). It states in words whether step 6's null passed
its self-check.

## Regression check (real recordings, every data point)

`tools/regress.py` fingerprints everything a finished run wrote: the picker's fits, every flight pair of step 2,
the survivors of step 3, the score of every spot and every ranked hypothesis of step 4, and every candidate,
predicted pass and verdict of steps 5 and 6. Each table is stored as its row count, a SHA-256 of all its values,
the sums of its score columns and their row-order sums (each value times its row number), in
[`regression/`](regression/). A snapshot also holds the verdict texts and step 6's p, Z and self-check numbers.
No coordinates, aircraft or times are in a snapshot.

The steps are written to give the same output for the same input, so the same code on the same machine should
give the same hashes. No clip has been run twice from scratch on one commit with the result recorded here, so
this is not yet a measured fact. The v4 snapshots of `TS01`–`TS04` come from runs whose steps were made by more
than one commit under the same tag, not from one commit run end to end (a `RUN.md` written by the current
`run_record.py` says, step by step, what is known of the commit).

To test a change, run a clip again under a new tag and compare it with the recorded run:

```bash
WALK_DATA=/folder/with/10GB test-suite/tools/run_suite.sh mychange TS01 TS03
WALK_DATA=/folder/with/10GB python test-suite/tools/regress.py check mychange TS01 TS03 --against v4
```

It walks the steps in the pipeline's order and names the first thing that differs. If a table's hash differs
while its row count, sums and row-order sums agree to 1e-6, it reports rounding (another machine or library
version), not a changed result. Two limits: columns of positions, times and aircraft, and text columns, have no
sums, so a table made only of them (the picker's detection boxes) is reported as changed whenever its hash
differs, and a change in such columns alone inside a table whose score sums all agree would pass as rounding
(the tool says how many columns it could not compare). Against a snapshot taken before the row-order sums
existed, row order is not checked. Step 6's newer fields (self-check numbers, passes that overlap an own stretch, own-plane passes not
tested, step 3's bound)
show as "missing in the snapshot" against an older snapshot, and `check` counts that as a difference. A clip
takes 15-50 minutes on four cores; TS03 is the quickest. After an intended change of results, record new
snapshots with `regress.py snapshot TAG`. Without clip names `run_suite.sh`, `run_record.py`, `run_table.py`,
`collect_results.py` and `regress.py` take `TS01`–`TS06`.

## Grading (grader only)

```bash
python test-suite/tools/grade.py results.json --key /outside/the/repo/answer_key.json
```
(or set `ANSWER_KEY_FILE`). The grader keeps that copy of the key outside the repo, on their own machine.
For TS11–TS20, use the curator-provided grader-compatible key. How to recover the legacy TS01–TS10 key is in [REPO_MAP.md](../REPO_MAP.md), "Grading". The grader caches true sites in
`~/.cache/flyover-test-suite/`; never run a blind session on a machine that has that folder or the key
(`blind_check.sh` checks).

`results.json` is a list (or a dict keyed by clip id) of entries like
`{"clip": "TS02", "lat": 40.1, "lon": -83.0, "start_utc": "2024-04-06T15:45:12Z", "verdict": "located"}`.

## About the answers

TS11–TS20's answer keys, annotated figures, source identities and build records stay outside git entirely.
Only opaque fingerprints of private artifacts are added to `sealed/MANIFEST.tsv`, allowing the existing guard
to detect byte-identical copies without publishing their content or source filenames. The coordinates are
publisher-provided and the corrected clocks are aircraft-derived estimates; independent accuracy is not certified.

The legacy TS01–TS10 answers are not encrypted (see REPO_MAP.md, "How the answers are kept"). They are kept out
of the working tree, but remain in git history. The suite's original README, with its notes
on how the clips were chosen and any per-clip credits, was removed with them, because it could narrow down where
the clips were recorded.

## Credits

Audio: Henry Winter, MaryKay Severino and Eclipse Soundscapes volunteer scientists,
[Eclipse Soundscapes](https://eclipsesoundscapes.org/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
The new clips were extracted as continuous 40-minute intervals, downsampled from 48 kHz to 16 kHz and encoded
as FLAC. Complete per-record attribution and source mappings are retained with the external curator records
because they identify the answers; include that attribution when redistributing outside the blind-test package.
