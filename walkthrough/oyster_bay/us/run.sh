#!/bin/bash
# One recording, end to end: pick the fly-overs, steps 1-6, then the trace report and the slide deck.
# v3: steps 2-4 run once per search (pairs of fly-overs); step 5 checks every search's finalists.
# v4: step 6 (the traffic check) gives the verdict; step 5's hold-out check is kept as a cross-check.
#
#   WALK_DATA=/folder/with/10GB ./run.sh NAME AUDIO DATE [ANSWER_KEY.json]
#   v3.1 option, when the start time is known: START_UTC=2024-01-01T12:00:00.0 [CLOCK_TOL=3] ./run.sh ...
#
# NAME names the run (recordings/NAME/ is created by the picker), AUDIO is the audio file, DATE its UTC date
# (YYYY-MM-DD). The answer key is for grading only: leave it out for a blind run, and run again with it
# afterwards to add the grading (finished steps are skipped; only the reports are rebuilt).
#
# Logs:    $WALK_DATA/NAME.<step>.log
# Reports: $WALK_DATA/us/NAME/report/slides/index.html  (the deck: every flight in the US down to one spot)
#          $WALK_DATA/us/NAME/report/trace/index.html   (every step with its equations and code)
# REPORTS=0 stops after step 6 (batch runs; run again without it to build the reports).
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
    # the commit that runs this step, in a file that later invocations leave alone (run_record.py reads it);
    # "-dirty" when tracked files are modified, as step 6's own stamp does (--no-optional-locks: the check does
    # not write git's index, so it cannot get in the way of a commit made at the same time)
    local code; code=$(git -C "$U" rev-parse --short HEAD 2>/dev/null) || code=unknown
    [ -n "$(git --no-optional-locks -C "$U" status --porcelain --untracked-files=no 2>/dev/null)" ] && code=$code-dirty
    echo "$code" > "$L.$step.code"
    python -u "$@" > "$L.$step.log" 2>&1 || { tail -8 "$L.$step.log"; exit 1; }
}

# the picker makes the spectrograms (work/NAME*.spec.npz) and the config. A recording that already has a config
# (hand-traced, or picked earlier) keeps it: only missing spectrograms are made again.
REPO_ROOT=$(cd "$U/../../.." && pwd)
if [ ! -f "$RECORDING/config.json" ]; then
    run pick pick_events.py "$AUDIO" --name "$NAME" --date "$DATE" \
        ${START_UTC:+--start-utc "$START_UTC"} ${CLOCK_TOL:+--clock-tol "$CLOCK_TOL"}
else
    AFG_CLI=$REPO_ROOT/audio-flyover-geolocation/skills/en/audio-flyover-geolocation/scripts/afg_cli.py
    mkdir -p "$REPO_ROOT/work"
    [ -f "$REPO_ROOT/work/$NAME.spec.npz" ] || run spec "$AFG_CLI" spectrogram "$AUDIO" --out "$REPO_ROOT/work/$NAME"
    [ -f "$REPO_ROOT/work/$NAME.local.spec.npz" ] || \
        run spec_local "$AFG_CLI" spectrogram "$AUDIO" --out "$REPO_ROOT/work/$NAME.local" --local-hz 20
fi
grep -E "KEEP|search events" "$L.pick.log" 2>/dev/null | cut -c1-150
run extract step1_extract.py
[ -f "$W/pairs.npz" ] || run pairs step2_pairs.py
grep -E "survive|strips" "$L.pairs.log"
[ -f "$W/pairs_quiet.npz" ] || run quiet step3_quiet.py
grep -E "pairs pass" "$L.quiet.log"
[ -f "$W/ranked.json" ] || run score step4_score.py
grep -A3 "reproduce the traced" "$L.score.log" | cut -c1-160
# v3: the other searches (pairs of fly-overs; recordings/NAME/S<k>/config.json), each holding out the rest
for SUB in "$RECORDING"/S*/; do
    [ -f "$SUB/config.json" ] || continue
    k=$(basename "$SUB"); MAIN_REC=$RECORDING; export RECORDING=${SUB%/}
    echo "----- search $k: $(python -c "import json,sys; print(' + '.join(json.load(open(sys.argv[1]))['events']))" "$SUB/config.json")"
    # an extra search that fails (no pair left to score, say) is skipped; steps 5 and 6 go on without it
    (
        [ -f "$W/$k/pairs.npz" ] || run "$k.pairs" step2_pairs.py
        grep -E "survive" "$L.$k.pairs.log"
        [ -f "$W/$k/pairs_quiet.npz" ] || run "$k.quiet" step3_quiet.py
        grep -E "pairs pass" "$L.$k.quiet.log"
        [ -f "$W/$k/ranked.json" ] || run "$k.score" step4_score.py
        grep -A1 "reproduce the traced" "$L.$k.score.log" | cut -c1-160
    ) || echo "      search $k failed and is skipped (see $L.$k.*.log)"
    export RECORDING=$MAIN_REC
done
[ -f "$W/holdout.json" ] || run holdout step5_holdout.py
grep -E "^VERDICT|^  finalist" "$L.holdout.log" | sed 's/^/step 5 (hold-outs): /'
[ -f "$W/traffic.json" ] || run traffic step6_traffic.py
grep -E "^VERDICT|^  answer|^    step 4" "$L.traffic.log" | sed 's/^/step 6 (traffic):   /'
[ "${REPORTS:-1}" = 0 ] && { echo "===== done $(date -u +%H:%M:%S) (REPORTS=0: no reports)"; exit 0; }
run trace trace_report.py --logs "$L" ${ANSWER_KEY:+--key "$ANSWER_KEY"} --out "$W/report/trace"
run slides slides.py --logs "$L" ${ANSWER_KEY:+--key "$ANSWER_KEY"} --out "$W/report/slides"
echo "===== done $(date -u +%H:%M:%S)"
echo "slides: $W/report/slides/index.html"
echo "trace:  $W/report/trace/index.html"
