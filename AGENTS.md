# Repository context and map maintenance

Read `REPO_MAP.md` when starting work in this repository. It is the guide to
project layout, branch organization, pipeline locations, and test-data handling.
If the current branch predates that file, read it from the fetched main branch
with `git show origin/main:REPO_MAP.md`; do not switch or merge branches just to
read it. Treat dated branch tables and status notes as snapshots and verify
current facts before updating them.

## User instruction: keep the map current with every push

Before each authorized push, review and update `REPO_MAP.md` to reflect the
changes being shipped. Cover affected file paths, module responsibilities,
entry points, branch status, and test/result locations as applicable. Include
the map update in the same branch and proposed changes as the code so it reaches
`main` through the normal pull request. Preserve other contributors' map edits;
reconcile with the latest main-branch version instead of replacing it blindly.
Do not describe local experiments as merged or pushed before that has happened.

This maintenance instruction does not authorize a commit, push, merge, branch
deletion, history rewrite, or implementation of the map's cleanup proposals.
Honor the user's current authorization for those actions.

## Current local work

The harmonic/sequence diagnostic work is on `experiment/harmonic`, based on v3
commit `ce756d87edb2af96eb925959397395f5fc548324`. It was developed locally as
`experiment/harmonic-sequence-diagnostics`. On 2026-11-28 the user authorized
committing and pushing the experiment branch, explicitly without merging with
`main`. This replaces the earlier no-commit/no-push restriction for publication
of this work; it does not authorize a merge or future unrelated pushes.
Implementation notes are in `experiments/harmonic_sequence/README.md`; large
runtime artifacts and the separately supplied Claude handoff are ignored under
`work/`.

TS01 is development data. Follow the map's distinction between development
diagnostics and blind evaluations, and keep answer-bearing artifacts out of
public map updates. Do not treat proposed sealing as completed encryption.

Map last read from `origin/main` at `5bdc8e7a` on 2026-11-29, after PR #12
(TS02–TS06 known-start dev runs) and the TS11–TS20 audio. Main contains pipeline
v3.1 via code-only merge #8; this experiment remains based on v3. Its v3.1 reranker (`rerank_v31.py`) runs against
a detached, read-only checkout of `main` kept under ignored `work/`, not against
this branch's own walkthrough code. On 2026-11-29 the user authorized commits to
this branch, not to `main`, authored as the user (no Claude author).
