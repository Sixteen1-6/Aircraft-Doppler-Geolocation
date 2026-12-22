#!/bin/bash
# PR-5f: KC_PASS_TEST=heard (the default) against dev/v32-e, and mode A's run.sh calls.
#   1. one kt_world (three planes, one fixed salt), the given K run's evidence_k.json at BASE and at this checkout:
#      identical apart from the added "pass_test" key;
#   2. run.sh without INPUTS at BASE and here with a stand-in interpreter, plain and FROZEN=1: identical calls and
#      stdout (its "===== step hh:mm:ss" clock lines read with the time blanked: two runs a second apart differ there).
#   SCRATCH=/scratch REPO=/path/to/checkout BASE=c09722f dev_v32-f_same_path.sh
set -eu
S=${SCRATCH:?set SCRATCH to a scratch folder outside the repo}/5f_same
R=${REPO:?set REPO to the checkout}; BASE=${BASE:-c09722f}
rm -rf "$S" && mkdir -p "$S/base"
git -C "$R" archive "$BASE" -- walkthrough/oyster_bay/us ':!walkthrough/oyster_bay/us/recordings' \
    walkthrough/oyster_bay/us/recordings/oyster_bay audio-flyover-geolocation flyover-locate | tar -x -C "$S/base"
HEAD_US=$R/walkthrough/oyster_bay/us; BASE_US=$S/base/walkthrough/oyster_bay/us
(cd "$HEAD_US" && python3 - "$S/w" <<'PY'
import sys; sys.path[:0] = ["tests", "."]
import conftest  # noqa
import common  # noqa
import kt_world
kt_world.build(sys.argv[1], n_traffic=12, config=True, third=True)
PY
)
mkdir -p "$S/w/walk" && echo 00112233445566778899aabbccddeeff > "$S/w/walk/.kc_salt"
cp -a "$S/w" "$S/head_w" && cp -a "$S/w" "$S/base_w"
(cd "$HEAD_US" && env -u KC_PASS_TEST -u KC_DECOY -u INPUTS_MODE -u QUIET_WORKERS python3 tests/kt_e2e.py "$S/head_w" \
    seed,score,evidence > "$S/e2e_head.log" 2>&1)
(cd "$BASE_US" && env -u KC_PASS_TEST -u KC_DECOY -u INPUTS_MODE -u QUIET_WORKERS python3 tests/kt_e2e.py "$S/base_w" \
    seed,score,evidence > "$S/e2e_base.log" 2>&1)
python3 - "$S" <<'PY'
import glob, json, sys
s = sys.argv[1]
a = json.load(open(glob.glob(f"{s}/head_w/walk/us/syn/K-*/evidence_k.json")[0]))
b = json.load(open(glob.glob(f"{s}/base_w/walk/us/syn/K-*/evidence_k.json")[0]))
print("keys only here:", sorted(set(a) - set(b)), "only in base:", sorted(set(b) - set(a)), "pass_test:", a.get("pass_test"))
for k in ("seconds", "pass_test"):
    a.pop(k, None); b.pop(k, None)
print("evidence_k.json", "IDENTICAL" if json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True) else "DIFFERENT")
PY
cd "$S" && printf '#!/bin/bash\necho "$PWD | $*" >> "$FAKE_LOG"\nexit 0\n' > fakepy && chmod +x fakepy
for side in head base; do
  US=$HEAD_US; [ $side = base ] && US=$BASE_US
  mkdir -p "walk_$side"
  for fz in "" 1; do
    env -u INPUTS -u KC_PASS_TEST -u ANSWER_KEY -u REC_ROOT -u RECORDING WALK_DATA="$S/walk_$side" PYTHON="$S/fakepy" \
        FAKE_LOG="$S/$side$fz.log" FROZEN=$fz bash "$US/run.sh" R audio.flac 2024-04-06 > "$S/$side$fz.out" 2>&1 || true
    sed -i "s#$US#US#g; s#walk_$side#walk#g" "$S/$side$fz.log" "$S/$side$fz.out"
    sed -i -E 's/[0-9]{2}:[0-9]{2}:[0-9]{2}/hh:mm:ss/g' "$S/$side$fz.out"   # run.sh's step clock lines
  done
done
cmp head.log base.log && cmp head.out base.out && cmp head1.log base1.log && cmp head1.out base1.out &&
    echo "run.sh mode A calls and stdout IDENTICAL"
