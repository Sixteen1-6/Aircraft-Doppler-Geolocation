#!/bin/bash
# PR-5d mode-A check: base (dev/v32-c) and branch (dev/v32-d) checked out in turn at ONE worktree path;
# synthetic steps 2+5 harnesses (heights variants, PR-2 e2e), the picker on afg simulate seed 7 (plain, clock),
# and run.sh with a stand-in interpreter; every record hashed with the base's golden.py.
set -u
S=/tmp/claude-1000/-home-oaydas-Aircraft-Geolocation-Aircraft-Doppler-Geolocation/9931eeb5-c62c-43fc-a963-0e34022807db/scratchpad
R=/home/oaydas/Aircraft-Geolocation/Aircraft-Doppler-Geolocation; W=$S/wt_v32d; PY=$S/venv/bin/python
mkdir -p $S/v32dg
GOLD=$S/v32dg/golden_base.py
git -C $R show dev/v32-c:walkthrough/oyster_bay/us/dev/golden.py > $GOLD
unset WALK_DATA FLYOVER_DATA RECORDING SPEC ANSWER_KEY REC_ROOT START_UTC INPUTS INPUTS_MODE KC_DECOY
for side in dev/v32-c dev/v32-d; do
  tag=${side//\//_}; OUT=$S/v32dg/$tag; rm -rf $OUT; mkdir -p $OUT
  git -C $R worktree remove --force $W 2>/dev/null; rm -rf $W
  git -C $R worktree add --detach $W $side >/dev/null 2>&1 || { echo "worktree failed"; exit 1; }
  US=$W/walkthrough/oyster_bay/us
  sed -i "s#^US = HERE.parent#US = Path('$US')#; s#^REPO = US.parents\[2\]#REPO = US.parents[2]#" $GOLD
  echo "== $side $(git -C $W rev-parse --short HEAD)"
  for v in none mixed sparse_mid; do
    b=$v; [ $v = none ] && b=""
    (cd $OUT && HEIGHTS_BARO=$b $PY $S/pr/dev_v311-heights_run_steps.py $US $OUT/h_$v) > $OUT/h_$v.out 2>&1 || echo "h_$v failed"
    cp $OUT/h_$v/step5.log $OUT/h_$v/walk/synth.holdout.log
    $PY $GOLD record --name synth --walk $OUT/h_$v/walk --rec $OUT/h_$v/rec/synth --out $OUT/h_$v.golden.json >/dev/null
  done
  (cd $OUT && $PY $S/pr/dev_diagnostics_e2e_run_steps.py $US $OUT/e2e) > $OUT/e2e.out 2>&1 || echo "e2e failed"
  cp $OUT/e2e/step5.log $OUT/e2e/walk/synth.holdout.log
  $PY $GOLD record --name synth --walk $OUT/e2e/walk --rec $OUT/e2e/rec/synth --out $OUT/e2e.golden.json >/dev/null
  sim=$S/r3/sim_s7
  for mode in plain clock; do
    name=_v32dg_s7_$mode
    rm -f $W/work/$name.*
    extra=""; [ $mode = clock ] && extra="--start-utc $($PY -c "import json;print(json.load(open('$sim/truth.json'))['rec_start_utc'].rstrip('Z'))") --clock-tol 3"
    (cd $US && REC_ROOT=$OUT/rec $PY -u pick_events.py $sim/recording.wav --name $name --date $($PY -c "import json;print(json.load(open('$sim/truth.json'))['rec_start_utc'][:10])") $extra) > $OUT/$name.pick.log 2>&1
    echo "exit $?" >> $OUT/$name.pick.log
    $PY $GOLD record --name $name --walk $OUT/nowalk --rec $OUT/rec/$name --out $OUT/$name.golden.json >/dev/null
  done
  # run.sh with a stand-in interpreter (records each call), no INPUTS
  F=$OUT/fakepy; printf '#!/bin/bash\necho "$RECORDING|${ANSWER_KEY:-}|${INPUTS:-}|$*" >> "$FAKE_LOG"\n[ "$1" = "-c" ] && echo "E1 + H1"\nexit 0\n' > $F; chmod +x $F
  mkdir -p $OUT/rs/recs/R/S2 $OUT/rs/walk; echo '{}' > $OUT/rs/recs/R/config.json; echo '{}' > $OUT/rs/recs/R/S2/config.json
  for case in fresh; do
    (cd $OUT/rs && WALK_DATA=$OUT/rs/walk PYTHON=$F FAKE_LOG=$OUT/rs/calls.log REC_ROOT=recs bash $US/run.sh R audio.flac 2024-01-01 > $OUT/rs/stdout.txt 2>&1; echo "exit $?" >> $OUT/rs/stdout.txt)
  done
  sed -i -E 's/[0-9]{2}:[0-9]{2}:[0-9]{2}/T/g' $OUT/rs/stdout.txt
  sed -i "s#$OUT#OUT#g" $OUT/rs/calls.log $OUT/rs/stdout.txt
done
git -C $R worktree remove --force $W
echo finished
