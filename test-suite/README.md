# Test suite: ten real recordings, answers kept out of the tree

Ten real 40-minute outdoor recordings from 2024-04-06 (`clips/TS01.flac` ... `clips/TS10.flac`, Git LFS), for
testing any aircraft-Doppler locator. This page is the suite's public side: what a blind run may see and do.

| Path | What it is | Who may read it |
| --- | --- | --- |
| [`clips/`](clips/) | the ten FLAC files | everyone |
| [`clips.json`](clips.json) | per clip: file, UTC date, duration, sample rate, channels, format, SHA-256 | everyone |
| [`tools/blind_check.sh`](tools/blind_check.sh) | guard that every blind run calls first | everyone |
| [`tools/grade.py`](tools/grade.py) | grader; needs the answer key, which is not in the tree | the grader, after the verdict |
| [`sealed/MANIFEST.tsv`](sealed/MANIFEST.tsv) | git blob ids and paths of the answer files in history (hashes only, no content) | everyone; `blind_check.sh` uses it |
| `runs/<clip>_<pipeline-version>/` | blind run records: `RUN.md`, `result.json`, logs | everyone, once committed |

`TS01` has been run and graded, so it is development data now. `TS02` to `TS10` have not been run.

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
3. Give the pipeline only the audio, its UTC date (from `clips.json`) and its length.
4. Commit the verdict (`RUN.md`, `result.json`, logs) to `runs/<clip>_<pipeline-version>/` before anyone grades it.
5. The grader then grades on their own machine (below). The grading write-up stays outside the repo
   (`GRADED.md` is git-ignored and `blind_check.sh` fails on it).

## Grading (grader only)

```bash
python test-suite/tools/grade.py results.json --key /outside/the/repo/answer_key.json
```
(or set `ANSWER_KEY_FILE`). The grader keeps that copy of the key outside the repo, on their own machine; how to
make it is in [REPO_MAP.md](../REPO_MAP.md), "Grading". The grader caches true sites in
`~/.cache/flyover-test-suite/`; never run a blind session on a machine that has that folder or the key
(`blind_check.sh` checks).

`results.json` is a list (or a dict keyed by clip id) of entries like
`{"clip": "TS02", "lat": 40.1, "lon": -83.0, "start_utc": "2024-04-06T15:45:12Z", "verdict": "located"}`.

## About the answers

The answers are not encrypted (decided 2026-11-29; see REPO_MAP.md, "How the answers are kept"). They are kept out
of the working tree, and `blind_check.sh` keeps them from coming back. The suite's original README, with its notes
on how the clips were chosen and any per-clip credits, was removed with them, because it could narrow down where
the clips were recorded.
