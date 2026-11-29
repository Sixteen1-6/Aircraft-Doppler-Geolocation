# Test suite: ten real recordings, sealed answers

Ten real 40-minute outdoor recordings from 2024-04-06 (`clips/TS01.flac` ... `clips/TS10.flac`, Git LFS), for
testing any aircraft-Doppler locator. This page is the suite's public side: what a blind run may see and do.

| Path | What it is | Who may read it |
| --- | --- | --- |
| [`clips/`](clips/) | the ten FLAC files | everyone |
| [`clips.json`](clips.json) | per clip: file, UTC date, duration, sample rate, channels, format, SHA-256 | everyone |
| [`tools/blind_check.sh`](tools/blind_check.sh) | guard that every blind run calls first | everyone |
| [`tools/grade.py`](tools/grade.py) | grader; needs the answer key | the grader, after the verdict |
| [`tools/seal.py`](tools/seal.py) | builds the encrypted bundle from git objects | the grader |
| [`sealed/answers.tar.age`](sealed/) | answer key, answer figures, the suite's build notes and tools, and grading write-ups, encrypted with [age](https://age-encryption.org) | only holders of the age identity |
| [`sealed/MANIFEST.tsv`](sealed/MANIFEST.tsv) | git blob ids and paths of the sealed files (hashes only, no content) | everyone; `blind_check.sh` uses it |
| `runs/<clip>_<pipeline-version>/` | blind run records: `RUN.md`, `result.json`, logs | everyone, once committed |

`TS01` has been run and graded, so it is development data now. `TS02` to `TS10` have not been run.

## A blind run

1. Start from a fresh clone, not from a session that has seen any answer, grading or answer-bearing memory note.
2. Run the guard first and stop if it fails:
   ```bash
   test-suite/tools/blind_check.sh
   ```
   TS01-TS10's answers were committed in plaintext before they were sealed, so a clone of `main` reaches them in
   its history and the strict check fails. Running TS02-TS10 anyway means accepting that they are only
   procedurally sealed (see [REPO_MAP.md](../REPO_MAP.md), "History decision"); then use
   `test-suite/tools/blind_check.sh --allow-known-history` and say so in the run's `RUN.md`.
3. Give the pipeline only the audio, its UTC date (from `clips.json`) and its length.
4. Commit the verdict (`RUN.md`, `result.json`, logs) to `runs/<clip>_<pipeline-version>/` before anyone grades it.
5. The grader then grades on their own machine (below). The grading write-up goes into the sealed bundle, never
   into the tree as plaintext (`GRADED.md` is git-ignored and `blind_check.sh` fails on it).

## Grading (grader only)

```bash
AGE_IDENTITY=~/.config/age/flyover-answers.txt python test-suite/tools/grade.py results.json
```
`grade.py` decrypts the bundle in memory and never writes the key to disk. With a plaintext key kept outside the
repo, pass `--key PATH` or set `ANSWER_KEY_FILE`. The grader caches true sites in `~/.cache/flyover-test-suite/`;
never run a blind session on a machine that has that folder (`blind_check.sh` checks).

`results.json` is a list (or a dict keyed by clip id) of entries like
`{"clip": "TS02", "lat": 40.1, "lon": -83.0, "start_utc": "2024-04-06T15:45:12Z", "verdict": "located"}`.

## Sealing

The bundle is made with `python test-suite/tools/seal.py` from the git blobs listed in `sealed/MANIFEST.tsv`, for
the public keys in `sealed/recipients.txt`. See [`sealed/README.md`](sealed/README.md).

The suite's original README, with its notes on how the clips were chosen and any per-clip credits, is in the
bundle (`test-suite/README.md` inside it), because it could narrow down where the clips were recorded.
