#!/bin/bash
# PR-5c mode C on the synthetic day (pr/dev_v32-c_run_steps.py: steps 2 and 5, a step 4 stand-in, kt_evidence with
# the heard test stubbed out): mode A, then mode C (tau 60 s, +3600/-2400 alternatives) with its evidence, every
# decoy run and kt_verdict; checks that A's files are untouched.
#   dev_v32-c_run_c.sh US_DIR OUT_DIR
set -u
S=/tmp/claude-1000/-home-oaydas-Aircraft-Geolocation-Aircraft-Doppler-Geolocation/9931eeb5-c62c-43fc-a963-0e34022807db/scratchpad
PY=$S/venv/bin/python; US=$1; OUT=$2; GOLD=$US/dev/golden.py; H=$S/pr/dev_v32-c_run_steps.py
rm -rf $OUT; mkdir -p $OUT
unset WALK_DATA FLYOVER_DATA RECORDING SPEC ANSWER_KEY REC_ROOT START_UTC INPUTS INPUTS_MODE KC_DECOY KC_VERDICT
(cd $OUT && $PY $H $US $OUT/run) > $OUT/a.out 2>&1 || echo "A failed"
mv $OUT/run/step2.log $OUT/run/walk/synth.pairs.log; mv $OUT/run/step5.log $OUT/run/walk/synth.holdout.log
$PY $GOLD record --name synth --walk $OUT/run/walk --rec $OUT/run/rec/synth --out $OUT/a1.golden.json >/dev/null
(cd $OUT/run/walk/us/synth && find . -path ./C-\* -prune -o -type f -print0 | sort -z | xargs -0 sha256sum) > $OUT/a1.sha
cat > $OUT/inputs.json <<JSON
{"start_utc": "2024-04-06T15:00:00Z", "tol_s": 60, "source": "synthetic",
 "alternatives": [{"offset_s": 3600, "why": "DST"}, {"offset_s": -2400, "why": "stamp is the end"}]}
JSON
export INPUTS=$OUT/inputs.json
(cd $OUT && $PY $H $US $OUT/run) > $OUT/c.out 2>&1 || echo "C failed"
TAG=$(cd $US && WALK_DATA=$OUT/run/walk $PY modes.py plan $INPUTS --date 2024-04-06 2>/dev/null | awk '/^RUN C/{print $3}')
for f in step2 step5 evidence; do mv $OUT/run/$f.log $OUT/run/walk/synth.$TAG.$f.log; done
N=$(ls -d $OUT/run/walk/us/synth/$TAG 2>/dev/null >/dev/null; cd $US && RECORDING=$OUT/run/rec/synth WALK_DATA=$OUT/run/walk $PY kt_verdict.py --decoys | sed -n 's/^DECOYS //p')
echo "decoys: $N"
for k in $(seq 1 $N); do
    (cd $OUT && KC_DECOY=$k $PY $H $US $OUT/run) > $OUT/d$k.out 2>&1 || echo "decoy $k failed"
    for f in step2 step5 evidence; do mv $OUT/run/$f.log $OUT/run/walk/synth.$TAG.D$k.$f.log; done
done
(cd $OUT && KC_VERDICT=1 $PY $H $US $OUT/run) > $OUT/v.out 2>&1 || echo "verdict failed"
unset INPUTS
$PY $GOLD record --name synth --walk $OUT/run/walk --rec $OUT/run/rec/synth --out $OUT/a2.golden.json >/dev/null
(cd $OUT/run/walk/us/synth && find . -path ./C-\* -prune -o -type f -print0 | sort -z | xargs -0 sha256sum) > $OUT/a2.sha
echo "tag $TAG"
echo "A files byte-identical after C: $(cmp -s $OUT/a1.sha $OUT/a2.sha && echo yes || echo NO)"
$PY $GOLD compare $OUT/a1.golden.json $OUT/a2.golden.json | tail -1
grep -h "^VERDICT" $OUT/run/walk/synth.holdout.log $OUT/run/walk/synth.$TAG.step5.log
cat $OUT/run/walk/synth.$TAG.evidence.log
cat $OUT/run/verdict.log
grep -h "best p_luck" $OUT/run/walk/synth.$TAG.D*.evidence.log | sort | uniq -c
