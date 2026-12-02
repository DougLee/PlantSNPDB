#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
DATA_DIR="${DATA_DIR:-$PROJECT_DIR/data}"
PYTHON="${PYTHON:-python3}"
SCRIPT="${SCRIPT_DIR}/batch_mk_test.py"

OUTPUT_DIR="${OUTPUT_DIR:-$DATA_DIR/comparisons}"
shopt -s nullglob

for tsv in "$OUTPUT_DIR"/*/result_with_pi.tsv; do
    pair_dir=$(dirname "$tsv")
    pair_name=$(basename "$pair_dir")
    result="${pair_dir}/mk_results_batch.tsv"

    # skip already completed
    [ -s "$result" ] && { echo "[$(date)] Skip ${pair_name}: already done"; continue; }

    echo "[$(date)] Start ${pair_name}"
    temp_result=$(mktemp "$pair_dir/.mk_results.XXXXXX")
    if "${PYTHON}" "${SCRIPT}" "$tsv" > "$temp_result" 2> "${pair_dir}/mk_batch.log"; then
        mv "$temp_result" "$result"
    else
        status=$?
        rm -f "$temp_result"
        exit "$status"
    fi
    echo "[$(date)] Done ${pair_name}"

    # count results
    count=$(tail -n +2 "$result" | wc -l)
    echo "[$(date)] ${pair_name}: ${count} gene pairs"
done
