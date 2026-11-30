#!/bin/bash
# One recording, end to end: pick the fly-overs, steps 1-5, then the trace report and the slide deck.
# v3: steps 2-4 run once per search (pairs of fly-overs); step 5 checks every search's finalists.
#
#   WALK_DATA=/folder/with/10GB ./run.sh NAME AUDIO DATE [ANSWER_KEY.json]   (unset: FLYOVER_DATA)
#   v3.1 option, when the start time is known: START_UTC=2024-01-01T12:00:00.0 [CLOCK_TOL=3] ./run.sh ...
#   PYTHON=/path/to/python picks the interpreter (default python3); REC_ROOT=/folder reads and writes
#   /folder/NAME/ instead of recordings/NAME/ (dev/regress.py runs on copies outside the tree)
#   FROZEN=1 (a blind run) refuses to start while any quiet-check setting is overridden from the environment
#   (QUIET_*, HEARD_*, EVENT_EXEMPT_S, STEP4_PRUNE, KC_PASS_TEST: the names common.frozen_overrides() returns)
#   v3.2 (PLAN_v3.2 §1): INPUTS=/path/inputs.json (what is known about the start: modes.py) adds the K/C runs it
#   selects, after mode A (run or reused first: the K/C verdict is read alongside A's). They reuse mode A's picker
#   output and write $WALK_DATA/us/NAME/<mode>-<hash>/ and $WALK_DATA/NAME.<mode>-<hash>.<step>.log, never A's
#   files (<hash>: salted by $WALK_DATA/.kc_salt, which must not be shared). A relative INPUTS is read from the
#   caller's folder. Each K/C run then rates its finalists (kt_evidence.py), reruns its whole procedure at every decoy
#   start (KC_DECOY=k: $WALK_DATA/us/NAME/<mode>-<hash>/D<kk>/) and gives its verdict with mode A alongside
#   (kt_verdict.py: "VERDICT (K|C): ...", <mode>-<hash>/result_k.json; v3.2 PR-5c).
#   Without INPUTS this script runs mode A exactly as before. Mode K (PR-5b) runs kt_seed.py and kt_score.py (PR-5d:
#   after kt_measure.py, K's own measurement of the picker's boxes, in $WALK_DATA/us/NAME/K-<hash>/measure/), and
#   also when the picker stops short of two fly-overs ("the search needs two" in its log; any other picker failure
#   ends run.sh, exit 1): mode A then ends at the picker, K writes its own base config (modes.py kbase) and runs step 1.
#   A K folder made from a stopped pick is refused once config.json exists, and the other way round (delete it).
#   K's finalists are in $WALK_DATA/us/NAME/K-<hash>/ranked_k.json. PR-5e: after each K/C run's verdict, its reports
#   (mode A's, then the K/C section: trace_report.py and slides.py --kc) in $WALK_DATA/us/NAME/<mode>-<hash>/report/
#   PR-5f: before each K/C run's first step, `modes.py passtest` refuses (exit 1) a folder whose evidence_k.json,
#   D<kk>/evidence_k.json or result_k.json was made under another KC_PASS_TEST than this run's (finished steps are
#   skipped, so it would keep the old evidence, verdict and reports); the message names the files to delete.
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
if [ "${FROZEN:-}" = 1 ]; then              # the same names as common.frozen_overrides()
    OVR=$(compgen -e | grep -E '^(QUIET_|HEARD_)|^EVENT_EXEMPT_S$|^STEP4_PRUNE$|^KC_PASS_TEST$' | sort | tr '\n' ' ')
    [ -z "$OVR" ] || { echo "run.sh: FROZEN=1, but the environment overrides frozen settings: ${OVR}unset them" >&2
                       exit 2; }
fi
KC=${INPUTS:-}; unset INPUTS INPUTS_MODE KC_DECOY   # v3.2: mode A never reads inputs.json, only the K/C runs do
WALK_DATA=${WALK_DATA:-${FLYOVER_DATA:-}}   # v3.2 PR-3: unset, $FLYOVER_DATA (as common.py)
: "${WALK_DATA:?set WALK_DATA (or FLYOVER_DATA) to a folder with ~10 GB free}"
U=$(cd "$(dirname "$0")" && pwd)
REPO_DIR=$(cd "$U/../../.." && pwd)        # v3.2 mode K: the picker's work/ folder (spectrogram, boxes) is here
# REC_ROOT (optional): the folder that holds recordings/NAME/, e.g. outside the tree for dev/regress.py's copies
RECS=${REC_ROOT:-$U/recordings}
case $RECS in /*|[A-Za-z]:[/\\]*) ;; *) RECS=$PWD/$RECS ;; esac   # absolute, or a Windows drive path
[ -n "${REC_ROOT:-}" ] && export REC_ROOT=$RECS
export WALK_DATA RECORDING=$RECS/$NAME
[ -n "$KEY" ] && export ANSWER_KEY=$(realpath "$KEY")
if [ -n "$KC" ]; then                       # v3.2: a relative INPUTS is the caller's, resolved before the cd below
    KC_DIR=$(cd "$(dirname "$KC")" && pwd) || exit 2   # no realpath (macOS before 13 has none); a missing
    KC=$KC_DIR/$(basename "$KC")                       # folder stops here, exit 2
fi
W=$WALK_DATA/us/$NAME
L=$WALK_DATA/$NAME
cd "$U" || exit 9
if [ -n "$KC" ]; then                       # v3.2: refuse bad inputs before mode A spends its time
    KC_RUNS=$("${PYTHON:-python3}" modes.py plan "$KC" --date "$DATE") || exit 2
fi

run() {
    local step=$1; shift
    echo "===== $step $(date -u +%H:%M:%S)"
    "${PYTHON:-python3}" -u "$@" > "$L.$step.log" 2>&1 || { tail -8 "$L.$step.log"; exit 1; }
}

A_STOP=""                                   # v3.2 mode K (PR-5b): set when the picker stops short of two fly-overs:
if [ ! -f "$RECORDING/config.json" ] && grep -q '^RUN K ' <<< "${KC_RUNS:-}"; then   # mode A ends there, K goes on
    echo "===== pick $(date -u +%H:%M:%S)"
    "${PYTHON:-python3}" -u pick_events.py "$AUDIO" --name "$NAME" --date "$DATE" \
        ${START_UTC:+--start-utc "$START_UTC"} ${CLOCK_TOL:+--clock-tol "$CLOCK_TOL"} > "$L.pick.log" 2>&1 || {
        grep -q "the search needs two" "$L.pick.log" || { tail -8 "$L.pick.log"; exit 1; }   # any other failure: as run()
        tail -3 "$L.pick.log"; A_STOP=1; echo "===== mode A stopped at the picker; mode K runs without it"; }
fi
if [ -z "$A_STOP" ]; then                   # v3.2: mode A's steps, exactly as before (not indented, so unchanged)
[ -f "$RECORDING/config.json" ] || run pick pick_events.py "$AUDIO" --name "$NAME" --date "$DATE" \
    ${START_UTC:+--start-utc "$START_UTC"} ${CLOCK_TOL:+--clock-tol "$CLOCK_TOL"}
grep -E "KEEP|search events" "$L.pick.log" | cut -c1-150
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
    echo "----- search $k: $("${PYTHON:-python3}" -c "import json,sys; print(' + '.join(json.load(open(sys.argv[1]))['events']))" "$SUB/config.json")"
    [ -f "$W/$k/pairs.npz" ] || run "$k.pairs" step2_pairs.py
    grep -E "survive" "$L.$k.pairs.log"
    [ -f "$W/$k/pairs_quiet.npz" ] || run "$k.quiet" step3_quiet.py
    grep -E "pairs pass" "$L.$k.quiet.log"
    [ -f "$W/$k/ranked.json" ] || run "$k.score" step4_score.py
    grep -A1 "reproduce the traced" "$L.$k.score.log" | cut -c1-160
    export RECORDING=$MAIN_REC
done
[ -f "$W/holdout.json" ] || run holdout step5_holdout.py
grep -E "^VERDICT|^  finalist" "$L.holdout.log"
run trace trace_report.py --logs "$L" ${ANSWER_KEY:+--key "$ANSWER_KEY"} --out "$W/report/trace"
run slides slides.py --logs "$L" ${ANSWER_KEY:+--key "$ANSWER_KEY"} --out "$W/report/slides"
echo "===== done $(date -u +%H:%M:%S)"
echo "slides: $W/report/slides/index.html"
echo "trace:  $W/report/trace/index.html"
fi                                          # v3.2: end of mode A's steps
[ -n "$KC" ] || exit 0

# ---- v3.2 PR-5c: every decoy run of one K/C run (INPUTS and INPUTS_MODE exported): the same steps, KC_DECOY=k, in
# $W/$TAG/D<kk>/ (modes.decoys: random starts within +-2 h and the whole-hour alternatives); finished steps are skipped.
# Delete result_k.json to give the verdict again (e.g. after mode A was run again). After a KC_PASS_TEST change the
# folder is refused before its first step (PR-5f, modes.py passtest): delete the evidence files it names, result_k.json
# and report/
kc_decoys() {
    local mode=$1 tag=$2 n k D
    n=$("${PYTHON:-python3}" kt_verdict.py --decoys | sed -n 's/^DECOYS //p') || exit 1
    echo "----- $tag: ${n:-0} decoy run(s)"
    for k in $(seq 1 "${n:-0}"); do
        D=$(printf "D%02d" "$k"); export KC_DECOY=$k
        if [ "$mode" = K ]; then
            [ -f "$W/$tag/$D/seeds_k.json" ] || run "$tag.$D.seed" kt_seed.py
            [ -f "$W/$tag/$D/ranked_k.json" ] || run "$tag.$D.kscore" kt_score.py
        else
            [ -f "$W/$tag/$D/pairs.npz" ] || run "$tag.$D.pairs" step2_pairs.py
            [ -f "$W/$tag/$D/pairs_quiet.npz" ] || run "$tag.$D.quiet" step3_quiet.py
            [ -f "$W/$tag/$D/ranked.json" ] || run "$tag.$D.score" step4_score.py
            for SUB in "$RECORDING"/S*/; do
                [ -f "$SUB/config.json" ] || continue
                local s; s=$(basename "$SUB"); MAIN_REC=$RECORDING; export RECORDING=${SUB%/}
                [ -f "$W/$tag/$D/$s/pairs.npz" ] || run "$tag.$D.$s.pairs" step2_pairs.py
                [ -f "$W/$tag/$D/$s/pairs_quiet.npz" ] || run "$tag.$D.$s.quiet" step3_quiet.py
                [ -f "$W/$tag/$D/$s/ranked.json" ] || run "$tag.$D.$s.score" step4_score.py
                export RECORDING=$MAIN_REC
            done
            [ -f "$W/$tag/$D/holdout.json" ] || run "$tag.$D.holdout" step5_holdout.py
        fi
        [ -f "$W/$tag/$D/evidence_k.json" ] || run "$tag.$D.evidence" kt_evidence.py
    done
    unset KC_DECOY
}

# ---- v3.2 PR-5e: one K/C run's reports, after its verdict: mode A's report as above, followed by the K/C section
# (--kc), in $W/$TAG/report/{trace,slides}/. They read mode A's files, so they run without INPUTS, except when mode A
# stopped at the picker (no config.json: common.py then reads K's base config, and the reports are the K/C part alone)
kc_reports() {
    local tag=$1
    ( [ -n "$A_STOP" ] || unset INPUTS INPUTS_MODE
      run "$tag.trace" trace_report.py --logs "$L" ${ANSWER_KEY:+--key "$ANSWER_KEY"} --kc "$W/$tag" \
          --out "$W/$tag/report/trace"
      run "$tag.slides" slides.py --logs "$L" ${ANSWER_KEY:+--key "$ANSWER_KEY"} --kc "$W/$tag" \
          --out "$W/$tag/report/slides" ) || { echo "run.sh: the $tag reports failed (its verdict stands in" \
          "$W/$tag/result_k.json); the other K/C runs go on, and run.sh ends with exit 1" >&2; KC_REPORTS_FAILED=1
          return; }
    echo "slides: $W/$tag/report/slides/index.html"
    echo "trace:  $W/$tag/report/trace/index.html"
}
KC_REPORTS_FAILED=""

# ---- v3.2 (PLAN_v3.2 §1, PR-5a): the K/C runs inputs.json selects ("RUN <mode> <tag> <windows>" from modes.py)
while read -r _ MODE TAG NWIN; do
    [ -n "${MODE:-}" ] || continue
    if [ "$MODE" = K ]; then                # v3.2 PR-5b: seeds and scoring (kt_seed.py, kt_score.py), no steps 2-5
        echo "===== mode K ($TAG, $NWIN clock window(s)): $W/$TAG/"
        export INPUTS=$KC INPUTS_MODE=K
        if [ -f "$RECORDING/config.json" ] && [ -f "$W/$TAG/k_base.json" ] ||
           { [ ! -f "$RECORDING/config.json" ] && [ -f "$W/$TAG/seeds_k.json" ] && [ ! -f "$W/$TAG/k_base.json" ]; }; then
            echo "run.sh: $W/$TAG/ was made $([ -f "$W/$TAG/k_base.json" ] && echo "when the picker stopped" ||
                  echo "from a config.json") and the recording has changed since: delete that folder to run mode K" \
                 "again" >&2
            exit 1
        fi
        "${PYTHON:-python3}" modes.py passtest "$W/$TAG" || exit 1   # v3.2 PR-5f: evidence of another KC_PASS_TEST
        if [ ! -f "$RECORDING/config.json" ]; then     # the picker stopped: K's base config, and step 1 (A never ran it)
            [ -f "$W/$TAG/k_base.json" ] || "${PYTHON:-python3}" modes.py kbase "$KC" --name "$NAME" --date "$DATE" \
                --spec "$REPO_DIR/work/$NAME.spec.npz" --boxes "$REPO_DIR/work/$NAME.boxes.json" --repo "$REPO_DIR" ||
                exit 1
            run "$TAG.extract" step1_extract.py
        fi
        # v3.2 PR-5d: K's own measurement of the picker's boxes (plain re-trace, physical merge), shared by the decoys
        [ -f "$W/$TAG/measure/measure_k.json" ] || run "$TAG.measure" kt_measure.py
        grep -E "^kt_measure|^  join|^  merged" "$L.$TAG.measure.log" | cut -c1-200
        [ -f "$W/$TAG/seeds_k.json" ] || run "$TAG.seed" kt_seed.py
        grep -E "^mode K|^seed " "$L.$TAG.seed.log" | cut -c1-160
        [ -f "$W/$TAG/ranked_k.json" ] || run "$TAG.kscore" kt_score.py
        grep -E "^seed |finalists over" "$L.$TAG.kscore.log" | cut -c1-200
        [ -f "$W/$TAG/evidence_k.json" ] || run "$TAG.evidence" kt_evidence.py
        grep -E "^best p_luck|^offset scan" "$L.$TAG.evidence.log" | cut -c1-200
        if [ ! -f "$W/$TAG/result_k.json" ]; then   # v3.2 PR-5c: the whole K procedure at every decoy start, then
            kc_decoys K "$TAG"                  # the verdict with mode A alongside
            run "$TAG.verdict" kt_verdict.py
        fi
        grep -E "^VERDICT|^  " "$L.$TAG.verdict.log" | cut -c1-240
        kc_reports "$TAG"                   # v3.2 PR-5e
        unset INPUTS INPUTS_MODE
        echo "===== mode K done $(date -u +%H:%M:%S) (verdict in $W/$TAG/result_k.json)"
        continue
    fi
    if [ -n "$A_STOP" ]; then echo "===== mode $MODE ($TAG): skipped, it needs the picker's two fly-overs"; continue; fi
    echo "===== mode $MODE ($TAG, $NWIN clock window(s)): $W/$TAG/"
    export INPUTS=$KC INPUTS_MODE=$MODE
    "${PYTHON:-python3}" modes.py passtest "$W/$TAG" || exit 1       # v3.2 PR-5f: as in K
    [ -f "$W/$TAG/pairs.npz" ] || run "$TAG.pairs" step2_pairs.py
    grep -E "survive|strips" "$L.$TAG.pairs.log"
    [ -f "$W/$TAG/pairs_quiet.npz" ] || run "$TAG.quiet" step3_quiet.py
    grep -E "pairs pass" "$L.$TAG.quiet.log"
    [ -f "$W/$TAG/ranked.json" ] || run "$TAG.score" step4_score.py
    grep -A3 "reproduce the traced" "$L.$TAG.score.log" | cut -c1-160
    for SUB in "$RECORDING"/S*/; do
        [ -f "$SUB/config.json" ] || continue
        k=$(basename "$SUB"); MAIN_REC=$RECORDING; export RECORDING=${SUB%/}
        echo "----- $TAG search $k"
        [ -f "$W/$TAG/$k/pairs.npz" ] || run "$TAG.$k.pairs" step2_pairs.py
        [ -f "$W/$TAG/$k/pairs_quiet.npz" ] || run "$TAG.$k.quiet" step3_quiet.py
        [ -f "$W/$TAG/$k/ranked.json" ] || run "$TAG.$k.score" step4_score.py
        export RECORDING=$MAIN_REC
    done
    [ -f "$W/$TAG/holdout.json" ] || run "$TAG.holdout" step5_holdout.py
    grep -E "^VERDICT|^  finalist" "$L.$TAG.holdout.log" | sed "s/^/[mode $MODE, v3.1.1's rule, unchecked] /"
    [ -f "$W/$TAG/evidence_k.json" ] || run "$TAG.evidence" kt_evidence.py
    grep -E "^best p_luck|^offset scan" "$L.$TAG.evidence.log" | cut -c1-200
    if [ ! -f "$W/$TAG/result_k.json" ]; then   # v3.2 PR-5c: the whole C procedure at every decoy start, then the
        kc_decoys "$MODE" "$TAG"                # verdict with mode A alongside
        run "$TAG.verdict" kt_verdict.py
    fi
    grep -E "^VERDICT|^  " "$L.$TAG.verdict.log" | cut -c1-240
    kc_reports "$TAG"                       # v3.2 PR-5e
    unset INPUTS INPUTS_MODE
    echo "===== mode $MODE done $(date -u +%H:%M:%S) (verdict in $W/$TAG/result_k.json)"
done <<< "$KC_RUNS"
[ -z "$KC_REPORTS_FAILED" ] || exit 1      # v3.2 PR-5e: a K/C report failed (said above); every verdict is written
