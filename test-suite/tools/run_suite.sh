#!/bin/bash
# Run the walkthrough pipeline on test-suite clips, one after another, given only the audio and the UTC date.
#
#   WALK_DATA=/folder/with/10GB test-suite/tools/run_suite.sh TAG [CLIP ...]
#
# TAG names the pipeline version (runs are called TS01_TAG ...). Without clip names it runs the six development
# clips TS01-TS06. Any other clip must be named: TS07-TS20 have not been run on v4, and running one uses it up as
# a first test. No answer key and no start time is passed to the pipeline: the variables that could carry one
# are removed from its environment, and a recording whose config already holds a given clock is refused.
# This script does not call blind_check.sh: for a blind run, run that guard yourself first (test-suite/README.md).
# Use a new TAG for every code version. Logs go to $WALK_DATA/TSxx_TAG.*.log, and run.sh writes the commit that
# ran each step to $WALK_DATA/TSxx_TAG.<step>.code; a finished clip is skipped on a second run.
# Afterwards: python test-suite/tools/collect_results.py TAG   (writes $WALK_DATA/results_TAG_step6.json for the
# grader: answer coordinates and start times, so keep it out of the repository)
set -u
TAG=${1:?usage: run_suite.sh TAG [CLIP ...]}; shift
: "${WALK_DATA:?set WALK_DATA to a folder with ~10 GB free}"
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
CLIPS=("$@"); [ ${#CLIPS[@]} -eq 0 ] && CLIPS=(TS01 TS02 TS03 TS04 TS05 TS06)
DATE=$(python -c "import json; print(json.load(open('$ROOT/test-suite/clips.json'))['date_utc'])")
for c in "${CLIPS[@]}"; do
    n=${c}_$TAG
    [ -f "$WALK_DATA/us/$n/traffic.json" ] && { echo "$n: already done"; continue; }
    cfg=$ROOT/walkthrough/oyster_bay/us/recordings/$n/config.json
    if [ -f "$cfg" ] && grep -q '"clock"' "$cfg"; then echo "$n: its config holds a given clock; refused"; continue; fi
    echo "######## $n $(date -u +%FT%TZ) code $(git -C "$ROOT" rev-parse --short HEAD)"
    env -u START_UTC -u CLOCK_TOL -u ANSWER_KEY -u ANSWER_KEY_FILE -u SPEC -u SCORE_STEADY REPORTS=${REPORTS:-0} \
        "$ROOT/walkthrough/oyster_bay/us/run.sh" "$n" "$ROOT/test-suite/clips/$c.flac" "$DATE" \
        2>&1 | tee "$WALK_DATA/$n.run.log"
    echo "######## $n finished $(date -u +%FT%TZ) (run.sh exit ${PIPESTATUS[0]})"
done
