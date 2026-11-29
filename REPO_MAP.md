# Repository map

`main` is the only long-lived branch. Everything else is short-lived and merges into it by pull request, or is
kept as a tag. This page lists every branch as of 2026-11-29 and what becomes of it, the branch rules, where each
kind of file lives, and how the test-suite answers are kept.

## Branches

Ahead / behind are counted against `main` (`f0eae27`, the tip of the old default branch
`base/projects-and-oyster-bay-recording`). "Merged" means the branch tip is an ancestor of `main`.

**Update, 2026-11-29 (after PR #8, merge `9a4cbfc`, and PR #10, merge `23abd23`):** pipeline v3.1's code (PR #8)
and its docs and slides (PR #10) are on `main`. The branches classed DELETE or ARCHIVE below are gone from GitHub
(the ARCHIVE ones as `archive/*` tags, TS01's blind record as the tag `blind/ts01-pipeline-v2`), including both
v3.1 branches. Left on GitHub: `main`, `research/seismic-enf-step0-mains-hum-dating`,
`research/jet-aircraft-feasibility` (open PR #9), `experiment/harmonic` and `claude/compassionate-dijkstra-4i1agn`;
what is still to do is in [Commands for the owner](#commands-for-the-owner).

| Branch | Last commit (date, author, subject) | Ahead / behind | Merged | What it holds | Class | Reason |
| --- | --- | --- | --- | --- | --- | --- |
| `main` | 2026-11-28, Omer Aydas, Merge #4 | 0 / 0 | yes | the main line | KEEP | only long-lived branch |
| `base/projects-and-oyster-bay-recording` | 2026-11-28, Omer Aydas, Merge #4 | 0 / 0 | yes | the old default branch, same commit as `main` | DELETE | `main` is the default since 2026-11-29 and PR #5 was retargeted and merged |
| `blind/ts01-pipeline-v2` | 2026-11-28, Shubhanshu Pokharel, TS01 grading: H1 failed on a mid-pass power change | 3 / 0 | no | blind run TS01 on pipeline v2: verdict commit, then grading | ARCHIVE as tag `blind/ts01-pipeline-v2` | frozen run record; tags are the home for blind records |
| `claude/compassionate-dijkstra-4i1agn` | 2026-11-28, Shubhanshu Pokharel, TS01 on pipeline v3.1: no clock … and true start given … | 10 / 11 (against `main` at `9a4cbfc`) | code yes, via PR #8 | the 3 TS01 commits above, then pipeline v3 and v3.1 and the TS01 dev runs | ARCHIVE as tag `archive/claude/compassionate-dijkstra-4i1agn` | its v3.1 code reached `main` through PR #8; the tag keeps its TS01 v3 and v3.1 run records, which exist nowhere else (see "compassionate-dijkstra after PR #8") |
| `experiment/harmonic` | 2026-11-28, nesosdev, Add harmonic diagnostics and shared-clock TS01 reranking | 6 / 14 (against `main` at `23abd23`) | no | one new commit (`7b47d5d`: `experiments/harmonic_sequence/` with harmonic diagnostics and a shared-clock TS01 re-ranking, small changes to `common.py`, steps 1 and 4, plus its own `AGENTS.md` and REPO_MAP) on top of the first 5 commits of compassionate-dijkstra (TS01 blind run and grading, pipeline v3) | KEEP (its author decides) | someone else's open experiment; not mergeable as it stands: it carries TS01 answer material (`GRADED.md`, `holdout.json` with near-site finalists) and v3 code that v3.1 replaced. A PR should take only `7b47d5d`'s own changes, rebased onto `main` |
| `research/jet-aircraft-feasibility` | 2026-11-28, Shubhanshu Pokharel, List jet-feasibility in README and REPO_MAP | 3 / 3 (against `main` at `23abd23`) | no; open as PR #9 | `jet-feasibility/` (a report on locating from jets, an Oyster Bay jet check, hourly pass odds) and README/REPO_MAP entries | KEEP until PR #9 is decided | open pull request; its REPO_MAP edit was made before PR #10 and needs a rebase or a merge of `main` |
| `claude/exciting-ramanujan-fsxi5j` | 2026-11-28, Shubhanshu Pokharel, Merge research/seismic-enf… | 8 / 8 | no | all of `research/seismic-enf-step0-mains-hum-dating` plus the Texas grid (`0786d3a`) | MERGE, via the research branch | superset of the research branch; fast-forward the research branch to it, then delete it |
| `research/seismic-enf-step0-mains-hum-dating` | 2026-11-28, Shubhanshu Pokharel, Slides: also write each deck as one self-contained HTML file | 6 / 8 | no | `seismic-enf/` (grid frequency from public seismometers), pipeline step 0 (mains-hum dating), Oyster Bay ENF data | MERGE (later PR) | not a main line: it was never merged and is 8 commits behind `main`; keep as `research/*` until its PR |
| `eval/second-batch-us-wide-tools` | 2026-11-28, Shubhanshu Pokharel, Add DOPPLERGEIST and flyover-scrub reports… | 1 / 0 | yes, since PR #5 | three new evaluation reports and a SUMMARY update | DELETE | merged into `main` through PR #5 |
| `claude/charming-hamilton-0v01ta` | 2026-11-28, Claude, TS01 known-start run frozen | 4 / 0 | no | a known-start option for pipeline v2 (`start_utc`) and a TS01 known-start dev run | ARCHIVE | superseded by v3.1's given-clock option on compassionate-dijkstra; a second implementation of the same idea |
| `walkthrough/first-draft-us-search-from-dopplertrack-fits` | 2026-11-28, Claude, Add the Oyster Bay walkthrough: US-wide flight-first search | 1 / 25 | no | an earlier design at `walkthrough/oyster_bay/` (step1-4, `terrain.py`) | ARCHIVE | superseded by `walkthrough/oyster_bay/us/`; none of its files are on `main` |
| `eval/four-tools-on-oyster-bay-and-camera-audio-survey` | 2026-11-28, Shubhanshu Pokharel, Add the four-project Oyster Bay evaluation… | 1 / 24 | no | 7 evaluation files: 5 identical to `main`, 2 earlier drafts of what PR #1 merged later | ARCHIVE | nothing current, but the drafts are not in `main`'s history |
| `add-test-suite` | 2026-11-28, Omer Aydas, Add a 10-clip test suite… | 1 / 24 | no | an earlier copy of PR #3 cut before Git LFS: README, key, build tools and grader byte-identical to PR #3, FLACs as plain blobs | DELETE | nothing unique; also one more ref holding the plaintext key and big non-LFS blobs |
| `data/test-suite-ten-real-recordings` | 2026-11-28, Omer Aydas, Add a 10-clip test suite… | 0 / 19 | yes | PR #3 head | DELETE | merged |
| `chore/git-lfs-for-audio-and-data` | 2026-11-28, Shubhanshu Pokharel, Track audio and binary data with Git LFS | 0 / 21 | yes | PR #2 head | DELETE | merged |
| `eval/oyster-bay-evaluations-maps-and-setup` | 2026-11-28, Shubhanshu Pokharel, Add Oyster Bay evaluations, deep research… | 0 / 23 | yes | PR #1 head | DELETE | merged |
| `merge/walkthrough-into-base` | 2026-11-28, Omer Aydas, Merge the US-wide walkthrough (pipeline v2)… | 0 / 1 | yes | PR #4 head | DELETE | merged |
| `walkthrough/real-audio-us-search-blind-test-and-slides` | 2026-11-28, Shubhanshu Pokharel, Slides: name a tied finalist correctly… | 0 / 8 | yes | pipeline v2 and blind test 1, merged through PR #4 | DELETE | merged |
| `add-doppler-flyover` | 2026-11-27, Omer Aydas, Add the Oyster Bay challenge recording | 0 / 24 | yes | the first commits | already gone | deleted on GitHub; old clones only hold a stale `origin/` ref (`git fetch --prune`) |
| `refs/claude-teleport/b2f7625fcc7eaf68` (not a branch) | 2026-11-28, Shubhanshu Pokharel, WIP: uncommitted changes, moved to the cloud | 1 / 24 | no | a session hand-off snapshot of the evaluation files that became `eval/four-tools-…` | DELETE | a leftover ref; nothing that is not in the branch above |
| `chore/repo-cleanup-and-sealing` | 2026-11-29 | | yes, since PR #6 | REPO_MAP, answers out of the tree, guard, grader update | DELETE | merged |
| `chore/record-no-encryption-decision` | 2026-11-29 | | yes, since PR #7 | this page's "no encryption" decision | DELETE | merged |
| `dev/pipeline-v3.1-to-main` | 2026-11-29, Shubhanshu Pokharel, Bring pipeline v3.1 to main: code only | 1 / 0 | yes, since PR #8 (`9a4cbfc`) | pipeline v3.1 code only | DELETE (done) | merged |
| `chore/v3.1-docs-and-slides` | 2026-11-29, Shubhanshu Pokharel, Deck tested on existing runs; luck slide reads v3 outputs too | 2 / 0 | yes, since PR #10 (`23abd23`) | v3.1 docs, REPO_MAP after PR #8, clock and other-search slides | DELETE (done) | merged |
| `chore/repo-map-after-pr10` | 2026-11-29 | | | this update of the branch table | DELETE once merged | |

### compassionate-dijkstra after PR #8

Its pipeline v3.1 code is on `main`: PR #8 (`9a4cbfc`) took the eight pipeline files from `f61c6f8`, with TS01's
start time and hold-out aircraft replaced by neutral values in examples and docstrings, plus a v3/v3.1 section in
`walkthrough/oyster_bay/us/BLIND.md`. Left out, and to stay off `main`: the TS01 run records
(`test-suite/runs/TS01_pipeline-v2/GRADED.md`, `holdout.json`, `ranked_top50.json`, `TS01_pipeline-v3*/`), the
TS01 picker outputs (`walkthrough/oyster_bay/us/recordings/TS01*/`, including `TS01_v31_clock/config.json`, which
holds TS01's true start), and that branch's `grade.py` change (`main` keeps its rewritten grader). Do not merge the
branch itself.

### Commands for the owner

What is left (run from any clone with push rights; sessions' git proxy refuses tag pushes and branch deletions):
```bash
# archive compassionate-dijkstra: keep its TS01 v3/v3.1 run records as a tag, then delete the branch
git fetch origin claude/compassionate-dijkstra-4i1agn
git tag -a archive/claude/compassionate-dijkstra-4i1agn origin/claude/compassionate-dijkstra-4i1agn \
    -m "Pipeline v3/v3.1 development and TS01 dev runs; v3.1 code merged into main by PR #8"
git push origin archive/claude/compassionate-dijkstra-4i1agn
git push origin --delete claude/compassionate-dijkstra-4i1agn
git push origin --delete chore/repo-map-after-pr10      # once this page's PR is merged, if GitHub has not already
git fetch --prune                                       # drop stale origin/* refs
```
Turning on "Automatically delete head branches" in the repository's GitHub settings (General, Pull Requests) deletes
each branch when its PR merges.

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
  that follows it. The grading write-up itself stays outside the repo.
- A pipeline version is frozen at the commit a blind run names. Any later fix is a new version and needs a new
  blind clip.

## Where things live

| Kind | Path |
| --- | --- |
| Current pipeline (US-wide walkthrough) | `walkthrough/oyster_bay/us/` (protocol: `BLIND.md`) |
| Other pipelines | `audio-flyover-geolocation/`, `flyover-locate/` |
| Oyster Bay step-by-step and truth check | `walkthrough/oyster_bay/` |
| Dev recordings and their runs | `walkthrough/oyster_bay/us/recordings/<name>/` (Oyster Bay, blind test 1) |
| Test-suite clips and metadata | `test-suite/clips/`, `test-suite/clips.json` |
| Test-suite tools | `test-suite/tools/` (`blind_check.sh`, `grade.py`) |
| Test-suite blind run records | `test-suite/runs/<clip>_<pipeline-version>/` (`RUN.md`, `result.json`, logs) |
| Redacted summaries of graded dev runs | `test-suite/runs/<clips>_<pipeline-version>_SUMMARY.md` (no aircraft identifiers, coordinates or absolute times) |
| Test-suite answers, build tools, gradings | not in the tree: git history (listed in `test-suite/sealed/MANIFEST.tsv`) and the grader's own copy |
| Evaluations of outside tools | `evaluations/` |
| Research | `research/*` branches until merged; `seismic-enf/` once merged |
| Map and setup tools | `viz/`, `scripts/` |
| Big data (ADS-B days, WAVs, map layers) | `$FLYOVER_DATA` (default `~/flyover-data`), never the repo |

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

- The answer files (key, figures, the suite's build tools and original README, gradings) are not in `main`'s tree.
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
this in a session or clone that will run a blind test, and never commit it back.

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
- TS01 is graded and is development data now. TS02-TS10 have not been run, but any session with repo access could
  have read their answers (and several sessions cut branches holding them). Treat any result on them as
  "procedurally blind": run them with `blind_check.sh --allow-known-history` and say so in each `RUN.md`.
- For real blind tests, build a fresh suite outside the repo (build tools, notes and key in a private place) and
  commit only clips and public metadata. Its answers never enter git, so `blind_check.sh` can pass strictly on a
  fresh clone for it. Add its files' blob ids (`git hash-object --no-filters FILE`, run outside the repo) to
  `MANIFEST.tsv` so the guard knows them, and give the guard a per-suite manifest if TS01-TS10's history hits get
  in the way.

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
