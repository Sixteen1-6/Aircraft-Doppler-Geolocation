#!/bin/bash
# PR-5a mode C on the synthetic day (pr/dev_v311-heights_run_steps.py: steps 2 and 5, a step 4 stand-in):
# mode A first, then mode C beside it with an inputs.json; checks that A's files are untouched.
#   dev_v32-a_run_c.sh US_DIR OUT_DIR
set -u
S=/tmp/claude-1000/-home-oaydas-Aircraft-Geolocation-Aircraft-Doppler-Geolocation/9931eeb5-c62c-43fc-a963-0e34022807db/scratchpad
PY=$S/venv/bin/python; US=$1; OUT=$2; GOLD=$US/dev/golden.py
rm -rf $OUT; mkdir -p $OUT
unset WALK_DATA FLYOVER_DATA RECORDING SPEC ANSWER_KEY REC_ROOT START_UTC INPUTS INPUTS_MODE
(cd $OUT && $PY $S/pr/dev_v311-heights_run_steps.py $US $OUT/run) > $OUT/a.out 2>&1 || echo "A failed"
mv $OUT/run/step2.log $OUT/run/walk/synth.pairs.log; mv $OUT/run/step5.log $OUT/run/walk/synth.holdout.log
$PY $GOLD record --name synth --walk $OUT/run/walk --rec $OUT/run/rec/synth --out $OUT/a1.golden.json >/dev/null
(cd $OUT/run/walk/us/synth && find . -path ./C-\* -prune -o -type f -print0 | sort -z | xargs -0 sha256sum) > $OUT/a1.sha
# the harness's synthetic start (2024-04-06T15:00:00 UTC, scratchpad only), tau 60 s, two alternatives
cat > $OUT/inputs.json <<JSON
{"start_utc": "2024-04-06T15:00:00Z", "tol_s": 60, "source": "synthetic",
 "alternatives": [{"offset_s": 3600, "why": "DST"}, {"offset_s": -2400, "why": "stamp is the end"}]}
JSON
(cd $US && WALK_DATA=$OUT/run/walk $PY modes.py plan $OUT/inputs.json --date 2024-04-06) > $OUT/plan.txt 2>&1
TAG=$(awk '/^RUN C/{print $3}' $OUT/plan.txt)
(cd $OUT && INPUTS=$OUT/inputs.json $PY $S/pr/dev_v311-heights_run_steps.py $US $OUT/run) > $OUT/c.out 2>&1 || echo "C failed"
mv $OUT/run/step2.log $OUT/run/walk/synth.$TAG.pairs.log; mv $OUT/run/step5.log $OUT/run/walk/synth.$TAG.holdout.log
$PY $GOLD record --name synth --walk $OUT/run/walk --rec $OUT/run/rec/synth --out $OUT/a2.golden.json >/dev/null
$PY $GOLD record --name synth --walk $OUT/run/walk --rec $OUT/run/rec/synth --mode $TAG --out $OUT/c.golden.json >/dev/null
(cd $OUT/run/walk/us/synth && find . -path ./C-\* -prune -o -type f -print0 | sort -z | xargs -0 sha256sum) > $OUT/a2.sha
echo "tag $TAG"
echo "A files byte-identical after C: $(cmp -s $OUT/a1.sha $OUT/a2.sha && echo yes || echo NO)"
$PY $GOLD compare $OUT/a1.golden.json $OUT/a2.golden.json | tail -1
$PY - $OUT $TAG <<'PYEOF'
import json, sys
import numpy as np
out, tag = sys.argv[1], sys.argv[2]
w = f"{out}/run/walk/us/synth"
A, Cc = np.load(f"{w}/pairs.npz"), np.load(f"{w}/{tag}/pairs.npz")
pa = {(int(a), int(b)) for a, b in zip(A["row_a"], A["row_b"])}
pc = {(int(a), int(b)) for a, b in zip(Cc["row_a"], Cc["row_b"])}
print(f"pairs: A {len(pa)}, C {len(pc)}, C subset of A: {pc <= pa}, true pair (0, 1) in A {(0, 1) in pa}, in C {(0, 1) in pc}")
# each kept C pair: implied start (plane A heard at E1's moment) inside a window (+ t_tol + slack + strip)
e1 = json.load(open(f"{out}/run/rec/synth/E1.json"))["constraints"]
inp = json.load(open(f"{w}/{tag}/inputs.json"))
starts = [inp["start_utc"] + o for o in [0] + [a["offset_s"] for a in inp["alternatives"]]]
def implied(Z):
    return Z["t_a"] + Z["d_a"] / 343.0 - e1["t_rec"]
off = lambda s: min(abs(s - x) for x in starts)
ia = implied(A)
print("A pairs by distance to the nearest window start (s):", np.round(sorted(off(s) for s in ia), 0).tolist()[:12])
print("C pairs by distance (s):", np.round(sorted(off(s) for s in implied(Cc)), 0).tolist())
outside = [(int(x), int(y)) for x, y, s in zip(A["row_a"], A["row_b"], ia) if off(s) > 60 + 5 + 4 + 30]
print(f"A pairs outside every window (by > tau + t_tol + slack + 30 s): {len(outside)}, any in C: {bool(set(outside) & pc)}")
H = json.load(open(f"{w}/{tag}/holdout.json"))
HA = json.load(open(f"{w}/holdout.json"))
print("C run:", H["run"]["mode"], H["run"]["pipeline_version"], [x["label"] for x in H["run"]["windows"]])
print("C finalists:", len(H["candidates"]), [round(c["rec_start_utc"] - inp["start_utc"]) for c in H["candidates"]],
      [c["clock_window"] for c in H["candidates"]])
print("A finalists:", len(HA["candidates"]), "run" in HA, "verdicts:", HA["verdict"], "|", H["verdict"])
print("C verdict_checked:", H.get("verdict_checked"), "| v3.1.1 rule:", H.get("verdict_v311_rule"),
      "| inputs_hash in C holdout.json:", "inputs_hash" in H["run"], "| searched:", [x["searched"] for x in H["run"]["windows"]])
print("C pairs win:", Cc["win"].tolist(), "| 'win' in A pairs:", "win" in A.files)
PYEOF
grep -h "mode C\|PR-5c\|^VERDICT\|^  finalist\|INPUTS" $OUT/run/walk/synth.$TAG.*.log
