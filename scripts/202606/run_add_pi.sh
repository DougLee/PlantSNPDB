#!/bin/bash
# 批量为已完成的 result.tsv 添加 Pi 值
# 用法: nohup bash run_add_pi.sh > add_pi.log 2>&1 &

set -uo pipefail


SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
DATA_DIR="${DATA_DIR:-$PROJECT_DIR/data}"
WORK_DIR="${WORK_DIR:-$PROJECT_DIR/.local/pipeline-work}"
VCF_BASE="$DATA_DIR"
SCRIPT="${SCRIPT_DIR}/add_pi.py"

# 跳过没有单一 VCF 的物种（拆分或缺失）
SKIP_SPECIES="Brassica_rapa Cucurbita_pepo Secale_cereale"

should_skip() {
  local sp="$1"
  for s in $SKIP_SPECIES; do
    if [ "$sp" = "$s" ]; then return 0; fi
  done
  return 1
}

processed=0
skipped=0

for d in "${WORK_DIR}"/output/*/; do
  name=$(basename "$d")
  result="${d}result.tsv"
  output="${d}result_with_pi.tsv"

  # 跳过未完成的
  [ -f "$result" ] || continue

  # 跳过已处理过的
  [ -f "$output" ] && { echo "[SKIP] $name: already processed"; continue; }

  # 解析物种名（cotton_vs_Brassica_rapa → cotton, Brassica_rapa）
  sp_a=$(echo "$name" | sed 's/_vs_.*//')
  sp_b=$(echo "$name" | sed 's/.*_vs_//')

  # 跳过涉及无 VCF 物种的对
  if should_skip "$sp_a" || should_skip "$sp_b"; then
    echo "[SKIP] $name: species has split/missing VCF"
    skipped=$((skipped+1))
    continue
  fi

  echo "=== [$(date '+%Y-%m-%d %H:%M:%S')] Processing $name ==="
  python "$SCRIPT" "$result" "$VCF_BASE"
  rc=$?
  if [ $rc -eq 0 ]; then
    processed=$((processed+1))
  else
    echo "[FAIL] $name: exit code $rc"
  fi
done

echo ""
echo "=== Done: processed=$processed, skipped=$skipped ==="
