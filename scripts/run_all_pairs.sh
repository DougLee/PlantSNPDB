#!/bin/bash
# 批量运行 run_pipeline.py — 53 个物种两两比较，共 C(53,2)=1378 对
# 使用方式：
#   1. 先试跑一对：bash run_all_pairs.sh --test
#   2. 批量运行：  nohup bash run_all_pairs.sh > run_all.log 2>&1 &
#   3. 监控进度：  ls "$WORK_DIR/logs/" | wc -l

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
DATA_DIR="${DATA_DIR:-$PROJECT_DIR/data}"
WORK_DIR="${WORK_DIR:-$PROJECT_DIR/.local/pair-work}"
LOG_DIR="${WORK_DIR}/logs"
FAIL_LOG="${WORK_DIR}/failed.txt"

mkdir -p "$LOG_DIR"

# ── 预处理：过滤掉蛋白序列中含有 . 或 - 的条目 ──
CLEAN_DIR="${WORK_DIR}/cleaned_pep"
mkdir -p "$CLEAN_DIR"

clean_pep() {
  local sp="$1"
  local src=$(get_protein "$sp")
  local dst="${CLEAN_DIR}/${sp}_pep.fa"
  if [ ! -f "$dst" ]; then
    echo "[CLEAN] Filtering protein for ${sp} ..." >&2
    awk 'BEGIN{header=""; seq=""} /^>/{if(header!="" && seq!~ /[.\-]/){print header; print seq} header=$0; seq=""; next} {seq=seq $0} END{if(header!="" && seq!~ /[.\-]/){print header; print seq}}' "$src" > "$dst"
    local total=$(grep -c "^>" "$src")
    local kept=$(grep -c "^>" "$dst")
    echo "[CLEAN] ${sp}: ${kept}/${total} sequences kept" >&2
  fi
  echo "$dst"
}

# ── 53 个物种（重要作物排前，基因组小→大） ──
# Tier 1: 用户指定主粮/经济作物
# Tier 2: 项目中其他重要作物
# Tier 3: 其余物种（按基因组大小升序）
SPECIES=(
  cotton
  Brassica_rapa
  Saccharum_spontaneum
  Arachis_hypogaea
  Solanum_tuberosum
  Citrus
  Vitis_vinifera
  Cucumis_melo
  Brassica_oleracea
  Raphanus_sativus
  Vigna_radiata
  Vigna_unguiculata
  Cajanus_cajan
  Ananas_comosus
  Mangifera_indica
  Theobroma_cacao
  Medicago_sativa
  Prunus_mume
  Prunus_armeniaca
  Fragaria_spp
  Prunus_salicina
  Acanthochlamys_bracteata
  Brachypodium_distachyon
  Arabis_alpina
  Ricinus_communis
  Sapindus_mukorossi
  Populus_davidiana
  Populus_tremula
  Medicago_truncatula
  Lablab_purpureus
  Lotus_japonicus
  Fagopyrum_tataricum
  Dimocarpus_longan
  Vigna_umbellata
  Panicum_hallii
  Phaseolus_lunatus
  Populus_euphratica
  Dioscorea_rotundata
  Eucalyptus_albens
  Amborella_trichopoda
  Vanilla_planifolia
  Macadamia_integrifolia
  Benincasa_hispida
  Trapa_spp_Lythraceae
  Melilotus_albus
  Erigeron_breviscapus
  Echinochloa_crusgalli
  Lacryma_jobi
  Pisum_sativum
  Secale_cereale
  Ginkgo_biloba
  Allium_fistulosum
  Cucurbita_pepo
)

# ── 根据物种名获取文件路径 ──
get_genome() {
  local sp="$1"
  if [ "$sp" = "cotton" ]; then
    echo "${DATA_DIR}/cotton/01_ZM113_T2T_V2.genome.fa"
  else
    echo "${DATA_DIR}/${sp}/${sp}.fa"
  fi
}

get_gff() {
  local sp="$1"
  if [ "$sp" = "cotton" ]; then
    echo "${DATA_DIR}/cotton/02_ZM113_T2T_V2.genome.gff"
  else
    echo "${DATA_DIR}/${sp}/${sp}.gff"
  fi
}

get_protein() {
  local sp="$1"
  if [ "$sp" = "cotton" ]; then
    echo "${DATA_DIR}/cotton/04_ZM113_T2T_V2.pep.fa"
  else
    echo "${DATA_DIR}/${sp}/${sp}_pep.fa"
  fi
}

# ── 运行一对比较 ──
run_pair() {
  local A="$1"
  local B="$2"
  local OUTDIR="${WORK_DIR}/output/${A}_vs_${B}"
  local LOG="${LOG_DIR}/${A}_vs_${B}.log"

  local genomeA genomeB gffA gffB proteinA proteinB cdsA cdsB
  genomeA=$(get_genome "$A")
  genomeB=$(get_genome "$B")
  gffA=$(get_gff "$A")
  gffB=$(get_gff "$B")
  proteinA=$(clean_pep "$A")
  proteinB=$(clean_pep "$B")
  cdsA="${DATA_DIR}/${A}/${A}_cds.fa"
  cdsB="${DATA_DIR}/${B}/${B}_cds.fa"
  if [ "$A" = "cotton" ]; then
    cdsA="${DATA_DIR}/cotton/03_ZM113_T2T_V2.CDS.fa"
  fi
  if [ "$B" = "cotton" ]; then
    cdsB="${DATA_DIR}/cotton/03_ZM113_T2T_V2.CDS.fa"
  fi

  # 检查 6 个输入文件
  for f in "$genomeA" "$gffA" "$proteinA" "$genomeB" "$gffB" "$proteinB"; do
    if [ ! -f "$f" ]; then
      echo "[SKIP] ${A} vs ${B}: missing ${f}" | tee -a "$FAIL_LOG"
      return 1
    fi
  done

  # 跳过已完成的任务
  if [ -f "${OUTDIR}/result.tsv" ]; then
    echo "[DONE] ${A} vs ${B}: already completed, skipping"
    return 0
  fi

  echo "[$(date '+%Y-%m-%d %H:%M:%S')] Running ${A} vs ${B} ..."

  python "${SCRIPT_DIR}/run_pipeline_fast.py" \
    --speciesA_name "$A" \
    --speciesB_name "$B" \
    --gffA "$gffA" \
    --gffB "$gffB" \
    --genomeA "$genomeA" \
    --genomeB "$genomeB" \
    --toseq_script "${SCRIPT_DIR}/toseq_table_fast.sh" \
    --align_script "${SCRIPT_DIR}/topos_algn_fast.py" \
    --proteinA "$proteinA" \
    --proteinB "$proteinB" \
    --cdsA "$cdsA" \
    --cdsB "$cdsB" \
    --blast_threads 14 \
    --toseq_procs 24 \
    --outdir "$OUTDIR" \
    > "$LOG" 2>&1

  if [ $? -ne 0 ]; then
    echo "[FAIL] ${A} vs ${B}: exit code $?" | tee -a "$FAIL_LOG"
  else
    echo "[OK]   ${A} vs ${B}: done"
  fi
}

# ── 主逻辑 ──
if [ "${1:-}" = "--test" ]; then
  echo "=== 测试模式：Fragaria_spp(213M,16K基因) vs Arabis_alpina(301M,23K基因) ==="
  echo ""
  A="Fragaria_spp"
  B="Arabis_alpina"
  echo "命令："
  echo "python ${SCRIPT_DIR}/run_pipeline_fast.py \\"
  echo "  --speciesA_name ${A} --speciesB_name ${B} \\"
  echo "  --gffA $(get_gff $A) --gffB $(get_gff $B) \\"
  echo "  --genomeA $(get_genome $A) --genomeB $(get_genome $B) \\"
  echo "  --toseq_script ${SCRIPT_DIR}/toseq_table_fast.sh \\"
  echo "  --align_script ${SCRIPT_DIR}/topos_algn_fast.py \\"
  echo "  --proteinA $(get_protein $A) --proteinB $(get_protein $B) \\"
  echo "  --outdir ${WORK_DIR}/output/${A}_vs_${B}"
  echo ""
  echo "=== 开始执行 ==="
  run_pair "$A" "$B"
  echo "=== 测试完成 ==="
  exit 0
fi

echo "=== 批量运行：${#SPECIES[@]} 个物种，共 $(( ${#SPECIES[@]} * (${#SPECIES[@]} - 1) / 2 )) 对 ==="
echo "=== 并行度: ${PARALLEL:-6} 对同时跑 ==="
echo "=== 开始时间: $(date) ==="
> "$FAIL_LOG"

PARALLEL="${PARALLEL:-12}"
SEMAPHORE="${WORK_DIR}/.semaphore"
mkdir -p "$SEMAPHORE"

# 获取一个并行槽位
acquire_slot() {
  while true; do
    active=$(ls "$SEMAPHORE"/slot.* 2>/dev/null | wc -l)
    if [ "$active" -lt "$PARALLEL" ]; then
      local slot=$(mktemp "${SEMAPHORE}/slot.XXXXXX")
      echo "$slot"
      return
    fi
    sleep 5
  done
}

release_slot() {
  rm -f "$1"
}

N=${#SPECIES[@]}
COUNT=0
PIDS=()

for ((i=0; i<N; i++)); do
  for ((j=i+1; j<N; j++)); do
    slot=$(acquire_slot)
    (
      run_pair "${SPECIES[$i]}" "${SPECIES[$j]}"
    ) &
    PIDS+=($!:slot)
    COUNT=$((COUNT + 1))
  done
done

# 等待所有任务完成
wait

echo "=== 完成: ${COUNT} 对比较, 结束时间: $(date) ==="
echo "=== 失败列表: ${FAIL_LOG} ==="
