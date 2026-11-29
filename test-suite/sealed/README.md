# Answer manifest

The test-suite answers are not in the tree and are not encrypted (decided 2026-11-29; see
[REPO_MAP.md](../../REPO_MAP.md), "How the answers are kept"). This folder holds only the list of them that
`../tools/blind_check.sh` uses.

`MANIFEST.tsv` includes historical answer-bearing files: git blob id, kind, path, first
commit, and the branches that held it at their tip when it was written. A path ending in `.<commit>` is an earlier
version of that file, first seen in that commit. It holds hashes only, no content.

Kinds: `suite-key` (answer key and answer figures), `suite-build` (the suite's original README and build tools,
which select and verify the sites), `derived-run` (TS01 grading and finalist lists), `dev-grading` (blind test 1's
grading).

TS11–TS20 rows use kind `external-curator`, opaque numbered labels, and `never-committed` / `none` for the
history fields. Their private files were hashed outside the repo without writing git objects. These rows let
the existing guard detect byte-identical copies; they do not expose source filenames or make the legacy-history
check pass in strict mode.

## Adding a file

For a new answer file (a new suite's key, a grading write-up), add a row with its blob id, computed outside the
repo so nothing is committed:
```bash
git hash-object --no-filters /outside/the/repo/answer_key.json
```
