# Test suite: real recordings, answers kept out of the tree

Seventy-one real outdoor recordings (`clips/TS01.flac` ... `clips/TS71.flac`, Git LFS), for testing any aircraft-Doppler
locator. This page is the suite's public side: what a blind run may see and do.

| Clips | What they are for | Dates (UTC) | Answers |
| --- | --- | --- | --- |
| TS01 to TS10 | development | 2024-04-06 | in git history |
| TS11 to TS20 | blind tests, graded once for version 3.3 | 2024-04-06 | never in git |
| TS21 to TS44 | development: find and fix faults on these | 2024-04-07, 2024-04-10 | with the curator and the developers, not in git |
| TS45 to TS71 | sealed: one run for each finished version | 2024-04-08, 2024-04-09 | with the curator only |

| Path | What it is | Who may read it |
| --- | --- | --- |
| [`clips/`](clips/) | the FLAC files | everyone |
| [`clips.json`](clips.json) | per clip: file, set (new clips), UTC date, duration, sample rate, channels, format, SHA-256 | everyone |
| [`tools/blind_check.sh`](tools/blind_check.sh) | guard that every blind run calls first | everyone |
| [`tools/run_blind.py`](tools/run_blind.py) | runs a batch of clips blind, sized to the machine (below) | everyone |
| [`tools/make_clips.py`](tools/make_clips.py) | makes new clips from real recordings (below) | everyone; what it writes about a clip, only the curator |
| [`tools/grade.py`](tools/grade.py) | grader; needs the answer key, which is not in the tree | the grader, after the verdict |
| [`sealed/MANIFEST.tsv`](sealed/MANIFEST.tsv) | hash-only fingerprints of historical and externally held answer files | everyone; `blind_check.sh` uses it |
| `runs/<clip>_<pipeline-version>/` | blind run records: `RUN.md`, `result.json`, logs | everyone, once committed |
| [`V4_RULES.md`](V4_RULES.md) | the rules version 4 is tested by, and which clips it was built on | everyone |

`TS01` is development data. `TS02`–`TS06` also have known-start development runs on main (PR #12);
see their [redacted summary](runs/TS02-TS06_pipeline-v3.1-known-start_SUMMARY.md).
`TS11`–`TS20` were curated and screened for aircraft Doppler passes; this addition includes no locator verdicts.
The curator session has seen their answers and must not be reused for blind evaluation.

## Audio and Git LFS

TS01 to TS20 are 40 minutes each, 13 hours 20 minutes in all, as 16 kHz mono FLAC. TS11–TS20 take 456,560,411 bytes
(435.4 MiB). Their source recordings and sample intervals are distinct from TS01–TS10. Each is one contiguous interval,
without joins or inserted silence, and was checked for aircraft Doppler sweeps. Per-clip review evidence remains with
the curator.

TS21 to TS71 are 33 hours 22 minutes as 4 kHz mono FLAC, 602 MB. Some recorders wrote a new file every minute; those
clips join the files end to end, with nothing added.

The existing `*.flac` rule in `.gitattributes` stores audio through Git LFS. To fetch only TS11 to TS20:

```bash
git lfs install
git lfs pull --include="test-suite/clips/TS1*.flac,test-suite/clips/TS20.flac" --exclude="test-suite/clips/TS10.flac"
```

The sets are ranges, so their files can be fetched the same way, for example the development clips:

```bash
git lfs pull --include="$(printf 'test-suite/clips/TS%d.flac,' {21..44})"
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
4. Commit the verdict (`RUN.md`, `result.json`, logs) to `runs/<clip>_<pipeline-version>/` before anyone grades it.

### A batch on one machine: `run_blind.py`

Steps 2 and 3 for many clips at once, as fast as the machine allows:

```bash
python test-suite/tools/run_blind.py --allow-known-history              # TS11-TS20, sized automatically
python test-suite/tools/run_blind.py TS11 TS14-TS16 --dry-run           # the machine, the plan, the commands
python test-suite/tools/run_blind.py sealed --allow-known-history       # every clip of a set in clips.json
python test-suite/tools/run_blind.py --suite FOLDER --allow-known-history   # clips that are kept outside this repository
```

It refuses an environment that holds a start time, an answer key or a frozen setting, and a machine without uv,
aria2c or bash; runs the guard; checks every clip's SHA-256; then runs each clip once as
`./locate CLIP DATE --no-hum --name CLIP_v41` (the version in the name), so the hum of the power grid doesn't count, as
in the blind test from the date alone. `--engine v3.3` runs the version before instead, as `CLIP_v33`. Clips are taken one date after another. One clip runs alone until the day's flights are on disk (the clips
of a date share them); then the rest of that date run, several at once, each started only when the free memory holds one
more. If two clips in a row end before that, the batch stops rather than fail every clip. Logs, `summary.json` (exit
codes, wall times, peak memory of each clip's whole process tree, verdicts) and `results.json` (grade.py's format) go to
`<data>/blind_v41/`. To change how many clips run at once mid-run, write the number to `<data>/blind_v41/jobs`. Running
it again resumes: clips with an answer from the same commit are not run again. It never grades.

`--suite FOLDER` runs the clips of another folder in the same way. It holds a `clips.json` like the one here (`clip`,
`file`, `date_utc` and `sha256` of each clip) and the files that this names. Without a list of clips it runs all of them.
What it writes goes to `<data>/blind_v41_FOLDER/`, and it refuses a folder that holds an answer key (`*_key.json`).

Only speed differs between machines: how many clips run at once (`jobs`) and how many cores each uses (`threads`),
which changes no result. Both are worked out from the cores and memory this process may use (CPU affinity and cgroup
limits count; 4 GB per clip by default, 8 with v3.3) and can be set per person or machine, first to last: a flag
(`--jobs 4 --threads 6`), a `BLIND_*` environment variable (`BLIND_JOBS=4`), a config file (`--config`, `$BLIND_CONFIG`,
the git-ignored `test-suite/blind.local.toml`, or `~/.config/flyover/blind.toml`; see
[`tools/blind.example.toml`](tools/blind.example.toml)). `--share 0.5` plans with half the detected machine, `--cores`
and `--mem-gb` with fixed amounts; `--mem-per-clip-gb` takes the peak that `summary.json` measured on yours.
`python test-suite/tools/run_blind.py --help` lists every setting.
5. The grader then grades on their own machine (below). The grading write-up stays outside the repo
   (`GRADED.md` is git-ignored and `blind_check.sh` fails on it).

## Making new clips (curator only)

A pipeline tuned on the same few clips learns those clips. So new ones are drawn from real recordings, by rules fixed
before anyone runs the pipeline on them:

1. **Real recordings only,** with a known place, date and start time, no gaps, and a licence that allows sharing.
2. **`make_clips.py windows`** asks the day's flight data which planes passed each recorder, and draws one 40-minute
   window of each kind at random, not the easiest one. A `rich` window has two or more usable fly-overs. A `sparse`
   one has at most one, so the right answer is "not located": it catches a pipeline that always names a place.
3. **`make_clips.py cut`** writes the clip as 4 kHz mono without metadata. 4 kHz is the rate the pipeline works at, so
   nothing it uses is lost, and a clip takes about 12 MB instead of 40.
4. **`make_clips.py check`** compares the clip with the curves the day's real flights would make at that place. It
   measures the recorder's clock error and the chance that luck lines them up as well. A clip is used only when this
   confirms it, or confirms another window of the same recorder.
5. **`make_clips.py draw`** splits the clips at random into a `development` and a `sealed` set. No recorder is in both.
   `clips.json` names the set of each clip.

### How TS21 to TS71 were made

They come from 36 recorders of Eclipse Soundscapes, none of them the source of TS01 to TS10 (TS11 to TS20 could not be
compared, because their sources are not kept here). The lots came first, before any window was chosen or any sound was
heard: recorders less than 10 km apart went to the same set, and each set got its own dates. So the two sets share no
place, no day and no flight. The windows start at a random time in daylight (12 to 24 UTC). A clip is 40 minutes long,
or 25 to 35 where two windows of a recorder overlapped, so that no minute should be in two clips.

**One overlap slipped through: two sealed clips share 37 minutes,** because one recorder was taken for two. The grader
found it while grading the sealed run on 2026-12-24. Both clips stay, because the set was fixed before the run, but
the 27 sealed clips count as 26 different ones. Every pair of the 71 clips was then compared by sound: no other two
share a minute or more.

- **77 windows with two or more usable fly-overs were cut and checked, and 40 are in the suite.** 33 failed the check,
  most because fewer than two of their planes can be heard. Four were left out because people may be talking in them.
- **Left out means easier.** A clip is kept only when its fly-overs can be heard, so the `rich` clips are a little
  easier than a random recording near a flight path.
- **The other 11 are `sparse`,** from recorders whose clock a `rich` window had confirmed.
- **Clock search.** Most recorders set their clock from a time signal. When the search over 120 s found the planes but
  could not rule out luck, those recorders were tried again over 15 s, with the same limit on luck. Four clips passed
  that way.
- **Other sources gave none.** archive.org, radio aporee and xeno-canto were searched too. Their recordings had no
  planes near by, no exact place, no licence, or did not pass the check.

Development clips are for finding and fixing faults. Sealed clips are run once for each finished version, by a session
that has seen no answer, and graded by another one that never ran them. A score counts only on sealed clips.

## Grading (grader only)

```bash
python test-suite/tools/grade.py results.json --key /outside/the/repo/answer_key.json
```
(or set `ANSWER_KEY_FILE`). The grader keeps that copy of the key outside the repo, on their own machine.
For TS11–TS20, use the curator-provided grader-compatible key. How to recover the legacy TS01–TS10 key is in [REPO_MAP.md](../REPO_MAP.md), "Grading". The grader caches true sites in
`~/.cache/flyover-test-suite/`; never run a blind session on a machine that has that folder or the key
(`blind_check.sh` checks).

Under its table the grader counts the answers of each kind of clip: how many were located, and how many of those were
right (within 2 km) or wrong.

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
TS11 to TS20 were extracted as continuous 40-minute intervals, downsampled from 48 kHz to 16 kHz and encoded
as FLAC. TS21 to TS71 were cut from the same project's recordings and
downsampled to 4 kHz. Complete per-record attribution and source mappings are retained with the external curator records
because they identify the answers; include that attribution when redistributing outside the blind-test package.
