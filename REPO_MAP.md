# Repository map

`main` is the only long-lived branch. Everything else is short-lived and merges into it by pull request, or is
kept as a tag. This page lists the branches in use as of 2026-11-29, the folder structure, the branch rules, where
each kind of file lives, and how the test-suite answers are kept.

## Branches

Only branches that are live on GitHub or being worked on are listed. A branch leaves this table when its pull
request merges (the branch is deleted) or when it is archived as a tag. Ahead / behind are counted against `main`
at `5bdc8e7`.

| Branch | Works in | Ahead / behind | State | Last commit (date, author) |
| --- | --- | --- | --- | --- |
| `main` | everything | 0 / 0 | the main line; changes only by pull request | 2026-11-29, merge of TS11–TS20 |
| `dev/bird-audio-geolocation` | `bird-locate/` (new), one line in `ruff.toml`, this page, `README.md` | ahead only | this page's branch: the bird-sound location cue with its tests, test cases and results; pull request to open | 2026-11-29, Shubhanshu Pokharel |
| `dev/quiet-check-heard-aircraft` | `walkthrough/oyster_bay/us/` | 2 / 10 | open as PR #14: a "heard" mode for the quiet check and a proposal to use silence twice | 2026-11-29, lukeM2405 |
| `research/jet-aircraft-feasibility` | `jet-feasibility/` (new) | 3 / 15 | open as PR #9; its README and REPO_MAP edits predate this page and need a merge of `main` | 2026-11-28, Shubhanshu Pokharel |
| `research/seismic-enf-step0-mains-hum-dating` | `seismic-enf/` (new), `walkthrough/oyster_bay/` (step 0) | 8 / 34 | no pull request yet: grid frequency from public seismometers and mains-hum dating | 2026-11-28, Shubhanshu Pokharel |
| `experiment/harmonic` | `experiments/harmonic_sequence/` (new), `walkthrough/oyster_bay/us/`, `test-suite/runs/` | 10 / 26 | its authors decide. Not mergeable as it stands: it carries graded run records (answer material) and pipeline v3 code that v3.1 replaced; a pull request should take only its own changes, rebased onto `main` | 2026-11-29, Shubhanshu Pokharel and nesosdev |
| `timestampaudioclipeval` | `walkthrough/oyster_bay/us/` (pipeline v4), `test-suite/tools/`, `test-suite/runs/`, `test-suite/regression/` (new) | 14 / 0 | no pull request yet. The name does not follow the rules below: push it as `dev/<topic>` before its pull request | 2026-11-29, a Claude session |

Tags (permanent, never moved):

| Tag | Keeps |
| --- | --- |
| `blind/ts01-pipeline-v2` | the TS01 blind run on pipeline v2: verdict commit, then grading |
| `archive/claude/compassionate-dijkstra-4i1agn` | pipeline v3 and v3.1 development and the TS01 dev runs. The v3.1 code reached `main` through PR #8; the run records on the tag hold TS01 answers and stay off `main`. Do not merge the tag |
| `archive/claude/charming-hamilton-0v01ta` | a known-start option for pipeline v2, superseded by v3.1's given-clock option |
| `archive/walkthrough/first-draft-us-search-from-dopplertrack-fits` | an earlier walkthrough design, superseded by `walkthrough/oyster_bay/us/` |
| `archive/eval/four-tools-on-oyster-bay-and-camera-audio-survey` | earlier drafts of two evaluation reports |

Branches that merged or were deleted are not listed. The full table of every branch up to PR #11, with what became
of each, is in this page's history: `git show 06de84a:REPO_MAP.md`. GitHub's "Automatically delete head branches"
setting (General, Pull Requests) removes each branch when its pull request merges; `git fetch --prune` drops the
stale `origin/*` refs from a clone.

## Folder structure

`main` plus this branch. Folders that exist only on another branch are at the bottom, with that branch's name.

```
.
├── README.md                     what the repo is, requirements, quick start
├── REPO_MAP.md                   this page
├── requirements.txt  ruff.toml  third_party.json  .gitattributes  .gitignore
├── audio/                        Oyster Bay clip (Git LFS) and clips.json: source, checksum, public answer
├── audio-flyover-geolocation/    pipeline 1: agent skill with the afg package
│   ├── skills/en/  skills/zh-CN/ the skill, its references and scripts/afg/
│   ├── tests/                    its unit tests
│   └── docs/  examples/  tools/
├── flyover-locate/               pipeline 2: flyloc, a command-line aircraft-Doppler locator
│   └── flyloc/
├── walkthrough/oyster_bay/       pipeline 3 (current line): the US-wide search
│   ├── truth_check.py  adsb/     Oyster Bay truth check against the real aircraft's tracks
│   └── us/                       steps 1-5, fly-over picker, BLIND.md (protocol), slides
│       └── recordings/<name>/    dev recordings and their runs
├── bird-locate/                  bird-sound location cue: birdloc
│   ├── birdloc/                  the package: identify, range model, GBIF source, score, grade, cases, cli
│   │   └── data/                 CONUS outline (US Census, public domain) and how it was made
│   ├── cases/                    14 real test recordings: cases.json (sources, checksums, licences) and
│   │                             truth.json (true places, read by the grader only)
│   ├── tests/                    unit tests; data/ holds small frozen real tables with provenance
│   └── results/<version>/        RUN.md, summary, per-case verdicts, gradings, a few figures
├── test-suite/                   20 real recordings (TS01-TS20) for blind tests of any locator
│   ├── clips/  clips.json        the audio (Git LFS) and its public manifest
│   ├── tools/                    blind_check.sh (first command of a blind run), grade.py
│   ├── runs/                     blind run records and redacted summaries
│   └── sealed/                   MANIFEST.tsv: fingerprints of the answer files, which are not in the tree
├── evaluations/                  reports on outside tools, SUMMARY.md, RESEARCH.md
├── regression/                   notes on finding more recordings with known places
├── scripts/                      setup, data download, opening maps, cloning outside projects
└── viz/                          map layers for QGIS and Google Earth Pro, web viewer

On other branches only:
    jet-feasibility/                  research/jet-aircraft-feasibility (PR #9)
    seismic-enf/                      research/seismic-enf-step0-mains-hum-dating
    experiments/harmonic_sequence/    experiment/harmonic
    test-suite/regression/            timestampaudioclipeval
```

Outside the repo, under `$FLYOVER_DATA` (default `~/flyover-data`): `adsb/`, `adsb_us/`, `audio/` (with
`audio/birdloc/` for the bird test recordings), `birdloc/models/` and `birdloc/cache/`, `repos/`, `viz/`, and
`work/<tool>/` for each tool's run outputs.

## Branch layout from now on

| Kind | Name | Lifetime |
| --- | --- | --- |
| Main line | `main` | permanent; protected; changes only by PR |
| Pipeline or tool work | `dev/<topic>` (for example `dev/pipeline-v3.1`) | until its PR merges, then deleted |
| Evaluations of outside tools | `eval/<topic>` | until its PR merges |
| Research | `research/<topic>` | until its PR merges (or it is archived) |
| Repo chores | `chore/<topic>` | until its PR merges |
| Blind run records | tag `blind/<clip>-<pipeline-version>` (for example `blind/ts01-pipeline-v2`) | permanent; never moved |
| Abandoned or superseded work | tag `archive/<old-branch-name>` | permanent |

Rules:
- Names are lowercase words joined by `-`, with one `/` after the kind. No session names (`claude/…`) on GitHub:
  rename a session branch to its kind before its PR, or push it under the right name.
- Merge with a PR; delete the branch when the PR merges. Never rewrite `main` or a `blind/*` tag.
- A blind run's verdict is committed before grading; its tag points at the verdict commit or at the grading commit
  that follows it. For the aircraft test suite (TS01-TS20) the grading write-up itself stays outside the repo. The
  bird cue's cases are the exception: their true places are public at their sources, so `bird-locate/cases/truth.json`
  and the gradings under `bird-locate/results/<version>/grading/` are committed, each grading in the commit after its
  verdicts. Those 14 cases are therefore spent as a blind set; a new version needs new cases.
- A pipeline version is frozen at the commit a blind run names. Any later fix is a new version and needs a new
  blind clip.

## Where things live

| Kind | Path |
| --- | --- |
| Current pipeline (US-wide walkthrough) | `walkthrough/oyster_bay/us/` (protocol: `BLIND.md`) |
| Other pipelines | `audio-flyover-geolocation/`, `flyover-locate/` |
| Bird-sound location cue | `bird-locate/` (package `birdloc/`, `tests/`; method and limits in its README) |
| Bird cue test cases | `bird-locate/cases/` (`cases.json`, the public manifest; `truth.json`, for the grader only) |
| Bird cue run records | `bird-locate/results/<version>/` (`RUN.md`, `summary.md`; verdicts are committed before gradings) |
| Oyster Bay step-by-step and truth check | `walkthrough/oyster_bay/` |
| Dev recordings and their runs | `walkthrough/oyster_bay/us/recordings/<name>/` (Oyster Bay, blind test 1) |
| Test-suite clips and metadata | `test-suite/clips/TS01.flac` … `TS20.flac` (Git LFS), `test-suite/clips.json` |
| Test-suite tools | `test-suite/tools/` (`blind_check.sh`, `grade.py`) |
| Test-suite blind run records | `test-suite/runs/<clip>_<pipeline-version>/` (`RUN.md`, `result.json`, logs) |
| Redacted summaries of graded dev runs | `test-suite/runs/<clips>_<pipeline-version>_SUMMARY.md` (no aircraft identifiers, coordinates or absolute times) |
| Test-suite answers, build tools, gradings | TS01–TS10: historical copies and external grader copy; TS11–TS20: external curator records only. Hash-only fingerprints in `test-suite/sealed/MANIFEST.tsv` |
| Evaluations of outside tools | `evaluations/` |
| Research | `research/*` branches until merged; `seismic-enf/` once merged |
| Map and setup tools | `viz/`, `scripts/` |
| Big data (ADS-B days, WAVs, map layers, bird models and test recordings) | `$FLYOVER_DATA` (default `~/flyover-data`), never the repo |

## TS11–TS20 audio addition

This change is prepared on `codex/ts11-ts20-lfs`, based on main at `0a02681` (PR #12), for publication through
a pull request. It is independent of `experiment/harmonic`; none of that branch's code or answer material is
included.

| Path | Responsibility |
| --- | --- |
| `test-suite/clips/TS11.flac` … `TS20.flac` | Ten additional 40-minute clips, tracked by the existing Git LFS `*.flac` rule |
| `test-suite/clips.json` | Public manifest for TS01–TS20; dates, durations, audio format and SHA-256 only |
| `test-suite/README.md` | Twenty-clip layout, selective LFS download, evaluation boundaries and public credits |
| `test-suite/sealed/MANIFEST.tsv` | Existing historical fingerprints plus opaque fingerprints of external TS11–TS20 curator artifacts; no new answer contents |
| `test-suite/tools/grade.py` | Existing grading entry point; TS11–TS20 use a curator-provided compatible key outside the repo |
| `test-suite/tools/blind_check.sh` | Existing guard; legacy answer history still requires an explicit `--allow-known-history` acknowledgement |

TS11–TS20 add 6 hours 40 minutes; the twenty-clip collection totals 13 hours 20 minutes. New audio occupies
435.4 MiB. The source recordings and extracted intervals are distinct from TS01–TS10. Acquisition intermediates,
source identities, precise coordinates/timestamps, aircraft labels, annotated spectra, keys and build records
remain in the curator's external data directory. No answer-bearing source-to-clip mapping is published.

Validation for this addition checks final audio hashes and 40-minute FLAC headers, canonical LFS pointers in
the index, the allowlisted public manifest, and absence of the new private artifact hashes from reachable git
objects. Detailed audio-screening results remain outside git. This addition contains no new locator run or
grading results. TS01 and the TS02–TS06 known-start runs from PR #12 are development data; a session that curated
TS11–TS20 is answer-exposed and cannot evaluate them blindly.

## Answer-bearing paths

Found with `git ls-tree -r --name-only` on every branch and `git log --all --name-only`, without opening any of
them. Blob ids are in [`test-suite/sealed/MANIFEST.tsv`](test-suite/sealed/MANIFEST.tsv).

"Suite branches" below means: `main`, `base/projects-and-oyster-bay-recording`, `add-test-suite`,
`data/test-suite-ten-real-recordings`, `merge/walkthrough-into-base`, `blind/ts01-pipeline-v2`,
`claude/charming-hamilton-0v01ta`, `claude/compassionate-dijkstra-4i1agn`, `eval/second-batch-us-wide-tools`
(every branch cut from the default branch after PR #3), plus GitHub's `refs/pull/3/head`, `refs/pull/4/head`, `refs/pull/5/head` and `refs/pull/5/merge`.

| Path | Where | Kind | Now |
| --- | --- | --- | --- |
| `test-suite/answers/answer_key.json` | suite branches | test-suite key | removed from `main`'s tree; history only |
| `test-suite/answers/figures/TS01.png` … `TS10.png` | suite branches | test-suite key | removed; history only |
| `test-suite/tools/build/*.py` (13 files: site search, near sites, passes, verify, …) | suite branches | test-suite key (builds and verifies the sites) | sealed; removed |
| `test-suite/README.md` (original) | suite branches | treated as answer-bearing, unread | removed (history only); replaced by a new public README |
| `test-suite/runs/TS01_pipeline-v2/GRADED.md` (2 versions) | `blind/ts01-pipeline-v2`, `compassionate-dijkstra` | derived run result | on the `blind/ts01-pipeline-v2` tag and compassionate-dijkstra; never on `main` |
| `test-suite/runs/TS01_pipeline-v2/holdout.json`, `ranked_top50.json` | same | derived run result (finalists near the true site) | same; never on `main` |
| `walkthrough/oyster_bay/us/recordings/TS01_v31_clock/config.json` | `compassionate-dijkstra` | derived run input (true start time given) | stays on that branch; drop before merging |
| `walkthrough/oyster_bay/us/recordings/ts01_known_start/config.json` | `charming-hamilton` | derived run input (true start time given) | archived with the branch |
| `walkthrough/oyster_bay/us/recordings/blind1/GRADED.md` (2 versions) | `main` and most branches | dev recording key (blind test 1, graded) | removed from `main`'s tree; history only |
| `walkthrough/oyster_bay/us/recordings/oyster_bay*/answer_key.json`, `walkthrough/oyster_bay/truth_check.py`, `truth_curves.png`, `audio/clips.json` | `main` | dev recording key, Oyster Bay | **stay**: the Oyster Bay answer is public (given in colsto's video) and intentionally known |

Run records that hold only a blind verdict stay in the tree: `recordings/blind1*/` results and logs, and for the
test suite `RUN.md`, `result.json` and logs.

## How the answers are kept (decision: no encryption)

Decided on 2026-11-29: the test-suite answers are **not encrypted**. They are kept out of the working tree and
guarded by procedure, which is enough for this repo because TS01-TS10's answers were already readable in git
history (see "History decision"). An encrypted bundle (age) was considered and dropped.

- TS11–TS20 answer files have never been added by this change to git; only their opaque fingerprints are published.
- The legacy TS01–TS10 answer files (key, figures, the suite's build tools and original README, gradings) are not in `main`'s tree.
  They remain in git history; every one of them is listed by blob id in
  [`test-suite/sealed/MANIFEST.tsv`](test-suite/sealed/MANIFEST.tsv).
- `test-suite/tools/blind_check.sh` is the first command of every blind run (see `walkthrough/oyster_bay/us/BLIND.md`
  and `test-suite/README.md`). It fails on plaintext answer paths, any `GRADED.md`, any test-clip
  `answer_key.json`, an answer archive, the grader's site cache or `ANSWER_KEY_FILE`, any file byte-identical to
  a listed blob, and (unless `--allow-known-history`) any ref that reaches a listed blob or a commit touching an
  answer path.
- `.gitignore` keeps `test-suite/answers/`, `GRADED.md` and `*.tar` out of commits.
- Gradings are written outside the repo by the grader. They are not committed. Exception (2026-11-29): once clips
  are dev data, a redacted summary of their gradings may be committed as `test-suite/runs/<clips>_<version>_SUMMARY.md`,
  with no aircraft identifiers, site coordinates or absolute recording times (with the clip date, those locate the
  sites through public ADS-B).

**What this protects against:** answers landing back in the tree, and a blind run starting in a clone or session
that holds them in its files. **What it does not:** anyone with repo access can still read the TS01-TS10 answers in
history on purpose. Results on TS02-TS10 are therefore "procedurally blind".

### Grading

The grader keeps a copy of the key outside the repo and passes it to the grader script:
```bash
python test-suite/tools/grade.py results.json --key ~/flyover-answers/answer_key.json
```
(or set `ANSWER_KEY_FILE`). To make that copy, take `test-suite/answers/answer_key.json` from the commit that
added the suite (`31262c6`) with `git show`, into a folder outside the repo, on the grader's own machine. Never do
this in a session or clone that will run a blind test, and never commit it back. For TS11–TS20, obtain the
compatible key from the external curator records instead; there is no key to recover from git.

### If encryption is wanted later

For a new suite meant to be strictly blind, the next step up is to keep its answers out of git entirely (a
private location the pipeline sessions are never given), or to encrypt them with age to the grader's public key
and commit only the ciphertext.

## History decision

The plaintext TS01-TS10 key, figures and build tools were committed in PR #3 (`31262c6`, `11920a1`) and are in
the history of `main` and every branch cut since, and in GitHub's `refs/pull/3/head`, `refs/pull/4/head` and `refs/pull/5/*`,
which you cannot delete or rewrite yourself. Deleting the files from the tree does not remove them. This change
rewrites nothing.

**(a) Chosen: accept that TS01-TS10 are only procedurally sealed; keep the next suite out of git from the start.**
- TS01 and the TS02–TS06 known-start runs are development data. The original TS01–TS10 answers remain
  reachable in history, so any session with repo access could have read them. Treat any result on them as
  "procedurally blind": run them with `blind_check.sh --allow-known-history` and say so in each `RUN.md`.
- TS11–TS20 follow the external-curation policy: only clips, public metadata/docs and opaque private-file
  fingerprints enter git. The existing guard still sees TS01–TS10 history, so strict mode still fails even in a
  fresh clone. Per-suite guard scoping remains future work; do not claim this addition implements it.

**(b) Purge history.** Only worth it if the repo will be made public, and it cannot un-expose what earlier
sessions and clones already read.
1. Copy the answer files out of history to a private place first, and make a backup mirror: `git clone --mirror`.
2. In a fresh mirror clone: `git filter-repo --invert-paths --path test-suite/answers/ --path test-suite/tools/build/
   --path test-suite/README.md --path-glob '*GRADED.md' --path test-suite/runs/TS01_pipeline-v2/holdout.json
   --path test-suite/runs/TS01_pipeline-v2/ranked_top50.json` (then put the new public `test-suite/README.md` back).
3. Force-push every branch and tag: `git push --force --all && git push --force --tags` (GitHub refuses pushes to
   `refs/pull/*`).
4. Ask GitHub Support to remove the cached `refs/pull/*` refs and unreachable objects, and to clear cached views.
5. Everyone re-clones; open PRs are recreated.

What (b) breaks: every commit id after `31262c6` changes, so the commits named in `BLIND.md`, run records and
`RUN.md` files ("pipeline v2 (f0eae27)") no longer resolve; the `blind/*` tags must be rebuilt and no longer
prove what ran; every open branch must be rebased onto the new history; any existing clone or
fork still has the answers; it needs a support ticket and a freeze while it happens.

## Outside this repo (for the user to handle)

These were not opened or changed in this session.
- **Claude Code memory notes for this repo** that may name TS01's state, its true flight pair or site, or blind
  test 1's grading: from their index lines, `project_oyster_bay_walkthrough.md` (blind test results),
  `feedback_run_decks.md` (decks that go "down to the spot") and `project_seismic_enf.md` (recording dating). Ask a
  session to review them and take out any answer for TS01-TS10.
- **claude.ai doc** "TS01 blind test: what went wrong", and any artifact slide decks from TS01 runs or gradings.
- **Local `review/` folders** and any decrypted copies of the answers on your machines.
- **`~/.cache/flyover-test-suite/sites.json`** on any machine that ran `grade.py` (it caches the true sites).
- **Transcripts of the sessions** that built the suite, ran TS01 or graded it: they contain the answers; do not
  reuse those sessions (or forks of them) for blind runs.
