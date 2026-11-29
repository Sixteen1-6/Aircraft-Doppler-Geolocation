# Answer manifest

The test-suite answers are not in the tree and are not encrypted (decided 2026-11-29; see
[REPO_MAP.md](../../REPO_MAP.md), "How the answers are kept"). This folder holds only the list of them that
`../tools/blind_check.sh` uses.

`MANIFEST.tsv` has one row per answer-bearing file found anywhere in git history: git blob id, kind, path, first
commit, and the branches that held it at their tip when it was written. A path ending in `.<commit>` is an earlier
version of that file, first seen in that commit. It holds hashes only, no content.

Kinds: `suite-key` (answer key and answer figures), `suite-build` (the suite's original README and build tools,
which select and verify the sites), `derived-run` (TS01 grading and finalist lists), `dev-grading` (blind test 1's
grading).

## Adding a file

For a new answer file (a new suite's key, a grading write-up), add a row with its blob id, computed outside the
repo so nothing is committed:
```bash
git hash-object --no-filters /outside/the/repo/answer_key.json
```
