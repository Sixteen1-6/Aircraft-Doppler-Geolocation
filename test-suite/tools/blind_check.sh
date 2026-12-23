#!/usr/bin/env bash
# blind_check.sh: the first command of every blind run. It fails (exit 1) if this clone can reach any answer.
#
# Usage (from anywhere inside the clone):
#     test-suite/tools/blind_check.sh                         # strict: tree, files and history must be clean
#     test-suite/tools/blind_check.sh --allow-known-history   # history hits become warnings (see below)
#
# Checks:
#   1. paths in the working tree: test-suite/answers/, test-suite/tools/build/, any GRADED.md, any answer_key.json
#      or *_key.json under test-suite/, an answer archive (*.tar under test-suite/), the grader's site cache
#      (~/.cache/flyover-test-suite/), and the ANSWER_KEY_FILE and DEV_TRUTH variables (DEV_TRUTH: the dev
#      harness's truth file, walkthrough/oyster_bay/us/dev/regress.py), and any quiet-check override (QUIET_*,
#      HEARD_*, EVENT_EXEMPT_S, STEP4_PRUNE, KC_PASS_TEST: the names walkthrough/oyster_bay/us/common.py
#      frozen_overrides() returns), which a blind run never takes from the environment;
#   2. contents: every file in the working tree is hashed and compared with the answer blobs listed in
#      test-suite/sealed/MANIFEST.tsv, so a copy under another name is caught too;
#   3. history: any object reachable from any ref (branches, tags, remote-tracking refs, fetched PR refs) that is a
#      listed answer blob, and any commit on any ref that touches an answer path.
#
# The answers to TS01-TS10 were committed in plaintext and remain in history (they are not encrypted), so every clone of `main` still
# reaches them in history and fails check 3. --allow-known-history reports those hits without failing, for runs
# whose operator accepts that the suite is only procedurally sealed (REPO_MAP.md, "History decision"). Checks 1 and
# 2 always fail hard. A fully blind run starts from a fresh clone of a branch whose history never held plaintext
# answers, and passes with no flag.
set -u

allow_history=0
for arg in "$@"; do
  case "$arg" in
    --allow-known-history) allow_history=1 ;;
    -h|--help) sed -n '2,25p' "$0"; exit 0 ;;
    *) echo "blind_check: unknown argument $arg" >&2; exit 2 ;;
  esac
done

root=$(git rev-parse --show-toplevel 2>/dev/null) || { echo "blind_check: not inside a git clone" >&2; exit 2; }
cd "$root" || exit 2
manifest=test-suite/sealed/MANIFEST.tsv
fails=0
warns=0
fail() { echo "FAIL  $*"; fails=$((fails + 1)); }
warn() { echo "WARN  $*"; warns=$((warns + 1)); }

# 1. paths ----------------------------------------------------------------------------------------------------
for p in test-suite/answers test-suite/tools/build; do
  [ -e "$p" ] && fail "plaintext answer path in the working tree: $p"
done
while IFS= read -r -d '' f; do fail "grading write-up in the working tree: ${f#./}"; done \
  < <(find . -path ./.git -prune -o -name GRADED.md -print0)
while IFS= read -r -d '' f; do fail "test-clip answer key in the working tree: ${f#./}"; done \
  < <(find test-suite \( -name answer_key.json -o -name '*_key.json' \) -print0 2>/dev/null)
while IFS= read -r -d '' f; do fail "answer archive in the working tree: ${f#./}"; done \
  < <(find test-suite -name '*.tar' -print0 2>/dev/null)
[ -e "$HOME/.cache/flyover-test-suite" ] && fail "grader's cache of true sites exists: ~/.cache/flyover-test-suite"
[ -n "${ANSWER_KEY_FILE:-}" ] && fail "ANSWER_KEY_FILE is set in this environment"
[ -n "${DEV_TRUTH:-}" ] && fail "DEV_TRUTH is set in this environment"
ovr=$(compgen -e | grep -E '^(QUIET_|HEARD_)|^EVENT_EXEMPT_S$|^STEP4_PRUNE$|^KC_PASS_TEST$' | sort | tr '\n' ' ')
[ -n "$ovr" ] && fail "quiet-check settings are overridden from the environment (a blind run is frozen): ${ovr}"

# 2. contents -------------------------------------------------------------------------------------------------
sealed_blobs=$(mktemp)
trap 'rm -f "$sealed_blobs"' EXIT
if [ -f "$manifest" ]; then
  grep -v '^#' "$manifest" | cut -f1 | grep -E '^[0-9a-f]{40}$' | sort -u > "$sealed_blobs"
  n_sealed=$(wc -l < "$sealed_blobs")
  hits=$(find . -path ./.git -prune -o -type f -print0 \
         | xargs -0 -r git hash-object --no-filters -- 2>/dev/null | sort | comm -12 - "$sealed_blobs" | wc -l)
  [ "$hits" -gt 0 ] && fail "$hits answer file(s) have a byte-identical copy in the working tree"
else
  fail "$manifest is missing, so the contents and history checks cannot run"
  n_sealed=0
fi

# 3. history --------------------------------------------------------------------------------------------------
hist() { if [ "$allow_history" -eq 1 ]; then warn "$* (allowed: --allow-known-history)"; else fail "$*"; fi; }
if [ "$n_sealed" -gt 0 ]; then
  reach=$(git rev-list --objects --all 2>/dev/null | cut -d' ' -f1 | sort -u | comm -12 - "$sealed_blobs" | wc -l)
  [ "$reach" -gt 0 ] && hist "$reach of $n_sealed listed answer blobs are reachable from this clone's refs"
fi
touching=$(git log --all --format=%h -- test-suite/answers test-suite/tools/build \
           ':(glob)**/GRADED.md' ':(glob)test-suite/**/answer_key.json' 2>/dev/null | wc -l)
[ "$touching" -gt 0 ] && hist "$touching commit(s) on this clone's refs touch answer paths"
pr_refs=$(git for-each-ref refs/pull refs/remotes/origin/pr 2>/dev/null | wc -l)
[ "$pr_refs" -gt 0 ] && warn "$pr_refs pull-request ref(s) are fetched; drop them (git update-ref -d) for a blind run"
[ "$(git rev-parse --is-shallow-repository)" = true ] \
  && warn "shallow clone: history beyond the shallow boundary was not checked (it can still be fetched)"

echo "blind_check: $fails failure(s), $warns warning(s)"
[ "$fails" -eq 0 ] || { echo "blind_check: NOT BLIND. Do not start the run."; exit 1; }
echo "blind_check: ok"
