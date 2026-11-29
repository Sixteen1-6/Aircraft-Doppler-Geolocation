# Sealed answers

| File | What it is |
| --- | --- |
| `answers.tar.age` | the encrypted bundle (made by `../tools/seal.py`; absent until the first seal) |
| `MANIFEST.tsv` | one row per sealed file: git blob id, kind, path inside the bundle, first commit, branches holding it at their tip |
| `recipients.txt` | age public keys that can open the bundle |

Kinds: `suite-key` (answer key and answer figures), `suite-build` (the suite's original README and build tools,
which select and verify the sites), `derived-run` (TS01 grading and finalist lists), `dev-grading` (blind test 1's
grading). A path ending in `.<commit>` is an earlier version of the file, first seen in that commit.

## First seal (once, by the grader)

1. Make an age identity on your own machine; it never goes into the repo or into a session:
   ```bash
   age-keygen -o ~/.config/age/flyover-answers.txt
   ```
   It prints `Public key: age1...`.
2. Put that `age1...` line in `recipients.txt` in place of the placeholder (add more lines for more graders).
3. From a full clone that still has the plaintext in its history (any clone of `main` today):
   ```bash
   python test-suite/tools/seal.py --check
   python test-suite/tools/seal.py
   age -d -i ~/.config/age/flyover-answers.txt test-suite/sealed/answers.tar.age | tar -t
   ```
4. Commit `recipients.txt` and `answers.tar.age`.

Seal before any history rewrite: `seal.py` reads the blobs from git history.

## Adding to the bundle

Store the new file as a git object without committing it, add a row to `MANIFEST.tsv`, and seal again:
```bash
git hash-object -w --no-filters path/outside/the/tree/GRADED.md   # prints the blob id; nothing is committed
```
The object stays in your local `.git` only (unreferenced objects are not pushed), so keep that clone until the
bundle is committed, and re-seal from it.
