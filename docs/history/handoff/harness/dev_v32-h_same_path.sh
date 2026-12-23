#!/bin/bash
# dev/v32-h (v3.2.1) mode-A check: base (dev/v32-g) and branch (dev/v32-h) checked out in turn at ONE worktree path;
# the synthetic steps 2+5 harness (dev_v311-heights_run_steps.py, HEIGHTS_BARO none and mixed), the PR-2 e2e harness
# (dev_diagnostics_e2e_run_steps.py), every record hashed with the base's golden.py; then run.sh with a stand-in
# interpreter and no INPUTS (fresh, and with every step's output there), its call log and stdout (times stripped).
# The harness scripts are this branch's copies (the same on both sides). Compare with:
#   PYTHONPATH=<a checkout's us/> python $S/v32h/golden_base.py compare $S/v32h/v32-g/<x>.golden.json \
#       $S/v32h/v32-h/<x>.golden.json        (the worktree is removed at the end; golden.py imports settings)
#   diff $S/v32h/v32-g/rs_<case>/calls.log $S/v32h/v32-h/rs_<case>/calls.log   (and stdout.txt)
# The e2e harness reads real terrain tiles: it needs aria2c and the network.
#     SCRATCH=/scratch REPO=/repo BASE=origin/dev/v32-g BRANCH=dev/v32-h bash dev_v32-h_same_path.sh
set -u
S=${SCRATCH:?set SCRATCH to a scratch folder outside the repo}
R=${REPO:?set REPO to the repository root}; W=$S/wt_v32h; PY=${PY:-python3}
BASE=${BASE:-origin/dev/v32-g}; BRANCH=${BRANCH:-dev/v32-h}
H=$S/v32h/harness; mkdir -p $H
cp $R/walkthrough/oyster_bay/us/handoff/harness/dev_v311-heights_run_steps.py \
   $R/walkthrough/oyster_bay/us/handoff/harness/dev_diagnostics_e2e_run_steps.py $H/
GOLD=$S/v32h/golden_base.py
git -C $R show $BASE:walkthrough/oyster_bay/us/dev/golden.py > $GOLD
unset WALK_DATA FLYOVER_DATA RECORDING SPEC ANSWER_KEY REC_ROOT START_UTC CLOCK_TOL INPUTS INPUTS_MODE KC_DECOY WITH_A
for side in $BASE $BRANCH; do
  tag=$(basename $side); OUT=$S/v32h/$tag; rm -rf $OUT; mkdir -p $OUT
  git -C $R worktree remove --force $W 2>/dev/null; rm -rf $W
  git -C $R worktree add --detach $W $side >/dev/null 2>&1 || { echo "worktree failed"; exit 1; }
  US=$W/walkthrough/oyster_bay/us
  git -C $R show $BASE:walkthrough/oyster_bay/us/dev/golden.py > $GOLD
  sed -i "s#^US = HERE.parent#US = Path('$US')#" $GOLD
  echo "== $side $(git -C $W rev-parse --short HEAD)"
  for v in none mixed; do
    b=$v; [ $v = none ] && b=""
    (cd $OUT && HEIGHTS_BARO=$b $PY $H/dev_v311-heights_run_steps.py $US $OUT/h_$v) > $OUT/h_$v.out 2>&1 ||
      echo "h_$v failed"
    cp $OUT/h_$v/step5.log $OUT/h_$v/walk/synth.holdout.log
    $PY $GOLD record --name synth --walk $OUT/h_$v/walk --rec $OUT/h_$v/rec/synth --out $OUT/h_$v.golden.json \
      >/dev/null
  done
  (cd $OUT && $PY $H/dev_diagnostics_e2e_run_steps.py $US $OUT/e2e) > $OUT/e2e.out 2>&1 || echo "e2e failed"
  cp $OUT/e2e/step5.log $OUT/e2e/walk/synth.holdout.log
  $PY $GOLD record --name synth --walk $OUT/e2e/walk --rec $OUT/e2e/rec/synth --out $OUT/e2e.golden.json >/dev/null
  # run.sh with a stand-in interpreter (records each call), no INPUTS: fresh, and with every step's output there
  F=$OUT/fakepy
  printf '#!/bin/bash\necho "$RECORDING|${ANSWER_KEY:-}|${INPUTS:-}|${INPUTS_MODE:-}|$*" >> "$FAKE_LOG"\n[ "$1" = "-c" ] && echo "E1 + H1"\nexit 0\n' > $F
  chmod +x $F
  for case in fresh done withkey; do
    D=$OUT/rs_$case; mkdir -p $D/recs/R/S2 $D/walk/us/R/S2
    echo '{}' > $D/recs/R/config.json; echo '{"events": ["../E1.json", "../H1.json"]}' > $D/recs/R/S2/config.json
    key=""
    if [ $case = done ]; then
      for f in pairs.npz pairs_quiet.npz ranked.json holdout.json S2/pairs.npz S2/pairs_quiet.npz S2/ranked.json; do
        echo x > $D/walk/us/R/$f
      done
    fi
    [ $case = withkey ] && { echo '{}' > $D/key.json; key=$D/key.json; }
    (cd $D && WALK_DATA=$D/walk PYTHON=$F FAKE_LOG=$D/calls.log REC_ROOT=recs WITH_A=maybe \
       bash $US/run.sh R audio.flac 2024-01-01 $key > $D/stdout.txt 2>&1; echo "exit $?" >> $D/stdout.txt)
    sed -i -E 's/[0-9]{2}:[0-9]{2}:[0-9]{2}/T/g' $D/stdout.txt
    sed -i "s#$OUT#OUT#g; s#$W#WT#g" $D/calls.log $D/stdout.txt
  done
done
git -C $R worktree remove --force $W
echo finished
