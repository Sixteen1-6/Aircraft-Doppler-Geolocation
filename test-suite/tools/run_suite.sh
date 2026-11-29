#!/bin/bash
# Run the walkthrough pipeline on every test-suite clip, one after another, given only the audio and the UTC date.
#
#   WALK_DATA=/folder/with/10GB test-suite/tools/run_suite.sh TAG [CLIP ...]
#
# TAG names the pipeline version (runs are called TS01_TAG ...); clips default to all ten. No answer key is
# passed to the pipeline. Logs go to $WALK_DATA/TSxx_TAG.*.log; a finished clip is skipped on a second run.
# Afterwards: python test-suite/tools/collect_results.py TAG   (writes test-suite/runs/suite_TAG/)
set -u
TAG=${1:?usage: run_suite.sh TAG [CLIP ...]}; shift
: "${WALK_DATA:?set WALK_DATA to a folder with ~10 GB free}"
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
CLIPS=("$@"); [ ${#CLIPS[@]} -eq 0 ] && CLIPS=(TS01 TS02 TS03 TS04 TS05 TS06 TS07 TS08 TS09 TS10)
DATE=$(python -c "import json; print(json.load(open('$ROOT/test-suite/clips.json'))['date_utc'])")
for c in "${CLIPS[@]}"; do
    n=${c}_$TAG
    [ -f "$WALK_DATA/us/$n/traffic.json" ] && { echo "$n: already done"; continue; }
    echo "######## $n $(date -u +%FT%TZ)"
    REPORTS=${REPORTS:-0} "$ROOT/walkthrough/oyster_bay/us/run.sh" "$n" "$ROOT/test-suite/clips/$c.flac" "$DATE" \
        2>&1 | tee "$WALK_DATA/$n.run.log"
    echo "######## $n finished $(date -u +%FT%TZ)"
done
