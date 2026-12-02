#!/bin/bash
# Sync mk_results_batch.tsv files from remote server to local data/comparisons/
# Usage:
#   PLANTSNP_REMOTE_USER=deploy \
#   PLANTSNP_REMOTE_HOST=host.example.org \
#   PLANTSNP_REMOTE_PORT=22 \
#   PLANTSNP_REMOTE_BASE=/srv/plantsnpdb/comparisons \
#   bash scripts/sync_comparisons.sh
#
# 连接信息属敏感数据,通过环境变量传入,不入 git。

set -e

REMOTE_USER="${PLANTSNP_REMOTE_USER:?请 export PLANTSNP_REMOTE_USER}"
REMOTE_HOST="${PLANTSNP_REMOTE_HOST:?请 export PLANTSNP_REMOTE_HOST}"
REMOTE_PORT="${PLANTSNP_REMOTE_PORT:?请 export PLANTSNP_REMOTE_PORT}"
REMOTE_BASE="${PLANTSNP_REMOTE_BASE:?请 export PLANTSNP_REMOTE_BASE(远端 output 目录)}"
LOCAL_BASE="$(dirname "$0")/../data/comparisons"

REMOTE="${REMOTE_USER}@${REMOTE_HOST}"

mkdir -p "$LOCAL_BASE"

echo "Scanning remote pairs..."
PAIRS=$(ssh -p $REMOTE_PORT $REMOTE "ls $REMOTE_BASE" | grep '_vs_')

SYNCED=0
SKIPPED=0

for pair in $PAIRS; do
  LOCAL_DIR="$LOCAL_BASE/$pair"
  LOCAL_FILE="$LOCAL_DIR/mk_results_batch.tsv"
  REMOTE_FILE="$REMOTE_BASE/$pair/mk_results_batch.tsv"

  # Skip if already synced
  if [ -f "$LOCAL_FILE" ]; then
    SKIPPED=$((SKIPPED + 1))
    continue
  fi

  # Check if remote file exists
  EXISTS=$(ssh -p $REMOTE_PORT $REMOTE "test -f $REMOTE_FILE && echo 1 || echo 0")
  if [ "$EXISTS" = "0" ]; then
    continue
  fi

  mkdir -p "$LOCAL_DIR"
  echo "  Syncing $pair..."
  scp -P $REMOTE_PORT "$REMOTE:$REMOTE_FILE" "$LOCAL_FILE"
  SYNCED=$((SYNCED + 1))
done

echo ""
echo "Done: $SYNCED synced, $SKIPPED skipped (already exist)"
