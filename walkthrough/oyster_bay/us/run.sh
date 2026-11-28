#!/bin/bash
# One recording, end to end: pick the fly-overs, date it from its mains hum (step 0), steps 1-5, then the trace
# report and the slide deck.
#
#   WALK_DATA=/folder/with/10GB ./run.sh NAME AUDIO DATE [ANSWER_KEY.json]
#
# NAME names the run (recordings/NAME/ is created by the picker), AUDIO is the audio file, DATE its UTC date
# (YYYY-MM-DD). The answer key is for grading only: leave it out for a blind run, and run again with it
# afterwards to add the grading (finished steps are skipped; only the reports are rebuilt).
#
# Logs:    $WALK_DATA/NAME.<step>.log
# Reports: $WALK_DATA/us/NAME/report/slides/index.html  (the deck: every flight in the US down to one spot)
#          $WALK_DATA/us/NAME/report/trace/index.html   (every step with its equations and code)
# Delete a step's output in $WALK_DATA/us/NAME/ to run that step again.
set -u
NAME=${1:?usage: run.sh NAME AUDIO DATE [ANSWER_KEY]}; AUDIO=${2:?audio file}; DATE=${3:?UTC date}; KEY=${4:-}
: "${WALK_DATA:?set WALK_DATA to a folder with ~10 GB free}"
U=$(cd "$(dirname "$0")" && pwd)
export WALK_DATA RECORDING=$U/recordings/$NAME
[ -n "$KEY" ] && export ANSWER_KEY=$(realpath "$KEY")
W=$WALK_DATA/us/$NAME
L=$WALK_DATA/$NAME
cd "$U" || exit 9

run() {
    local step=$1; shift
    echo "===== $step $(date -u +%H:%M:%S)"
    python -u "$@" > "$L.$step.log" 2>&1 || { tail -8 "$L.$step.log"; exit 1; }
}

[ -f "$RECORDING/config.json" ] || run pick pick_events.py "$AUDIO" --name "$NAME" --date "$DATE"
grep -sE "KEEP|search events" "$L.pick.log" | cut -c1-150
[ -f "$W/enf.json" ] || run enf step0_enf.py "$AUDIO"      # mains hum: grid and start time, if the recording has hum
grep -sE "^ENF" "$L.enf.log"
run extract step1_extract.py
[ -f "$W/pairs.npz" ] || run pairs step2_pairs.py
grep -sE "survive|strips" "$L.pairs.log"
[ -f "$W/pairs_quiet.npz" ] || run quiet step3_quiet.py
grep -sE "pairs pass" "$L.quiet.log"
[ -f "$W/ranked.json" ] || run score step4_score.py
grep -s -A3 "reproduce the traced" "$L.score.log" | cut -c1-160
[ -f "$W/holdout.json" ] || run holdout step5_holdout.py
grep -sE "^VERDICT|^  finalist" "$L.holdout.log"
run trace trace_report.py --logs "$L" ${ANSWER_KEY:+--key "$ANSWER_KEY"} --out "$W/report/trace"
run slides slides.py --logs "$L" ${ANSWER_KEY:+--key "$ANSWER_KEY"} --out "$W/report/slides"
echo "===== done $(date -u +%H:%M:%S)"
echo "slides: $W/report/slides/index.html  (one-file copy: $W/report/slides/$NAME-slides.html)"
echo "trace:  $W/report/trace/index.html"
