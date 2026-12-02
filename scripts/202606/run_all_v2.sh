#!/bin/bash
# 批量运行优化版流程 — MMseqs2 + topos 多进程
# 使用方式：
#   1. 先安装：bash setup_mmseqs2.sh
#   2. 测试：  bash run_all_v2.sh --test
#   3. 批量：  nohup bash run_all_v2.sh > run_all.log 2>&1 &
#   4. 监控：  ls output/ | wc -l

set -eo pipefail


SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
DATA_DIR="${DATA_DIR:-$PROJECT_DIR/data}"
WORK_DIR="${WORK_DIR:-$PROJECT_DIR/.local/pipeline-work}"
LOG_DIR="${WORK_DIR}/logs"
FAIL_LOG="${WORK_DIR}/failed.txt"
MMSEQS_DB_DIR="${MMSEQS_DB_DIR:-$WORK_DIR/mmseqs2_db}"
OUTPUT_DIR="${OUTPUT_DIR:-$DATA_DIR/comparisons}"

mkdir -p "$LOG_DIR" "$MMSEQS_DB_DIR" "$OUTPUT_DIR"

# ── 预处理：过滤蛋白序列 ──
CLEAN_DIR="${WORK_DIR}/cleaned_pep"
mkdir -p "$CLEAN_DIR"

clean_pep() {
  local sp="$1"
  local src=$(get_protein "$sp")
  local dst="${CLEAN_DIR}/${sp}_pep.fa"
  if [ ! -f "$dst" ]; then
    awk 'BEGIN{header=""; seq=""} /^>/{if(header!="" && seq!~ /[.\-]/){print header; print seq} header=$0; seq=""; next} {seq=seq $0} END{if(header!="" && seq!~ /[.\-]/){print header; print seq}}' "$src" > "$dst"
  fi
  echo "$dst"
}

# ── 50 个正常物种（排除 Brassica_rapa 拆分VCF、Cucurbita_pepo 无VCF、Secale_cereale 无VCF）──
SPECIES=(
  cotton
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
  Ginkgo_biloba
  Allium_fistulosum
  # ── 新增 9 物种(2026-07-22 处理完成,阶段0+1就绪) ──
  Beta_vulgaris
  Chenopodium_quinoa
  Coffea_arabica
  Eriobotrya_japonica
  Glycyrrhiza_uralensis
  Linum_usitatissimum
  Panicum_virgatum
  Phyllostachys_edulis
  Spirodela_polyrhiza
  # ── 新增物种(2026-08-04, Stage0+1就绪) ──
  Arabidopsis_thaliana
  Citrullus_lanatus
  Fraxinus_excelsior
  Hordeum_vulgare
  Ipomoea_batatas
  Lactuca_sativa
  Malus_domestica
  Quercus_acutissima
  Zea_mays
  Buddleja_alternifolia
  Cannabis_sativa
  Capsella_grandiflora
  Carica_papaya
  Cicer_arietinum
  Daucus_carota
  Juglans_regia
  Miscanthus_floridulus
  Nelumbo_nucifera
  Oryza_sativa
  Phaseolus_vulgaris
  Pistacia_vera
  Pyrus_pyrifolia
  Rosa
  Salix_brachista
  Setaria_viridis
  Sorghum_bicolor
  Spinacia_oleracea
  Tetracentron_sinense
  Solanum_lycopersicum
  # ── 新增物种(2026-08-07, 命名标准化后纳入) ──
  Aegilops_tauschii
  Arabidopsis_arenosa
  Betula_pendula
  Brassica_rapa
  Digitaria_exilis
  Liriodendron_chinense
  Solanum_aethiopicum
  Triticum_aestivum
)

# ── 参数: 位置参数(物种名,可多个)覆盖 SPECIES; --build-only 只建库不比对 ──
BUILD_ONLY=0
_custom=()
for _arg in "$@"; do
  if [ "$_arg" = "--build-only" ]; then
    BUILD_ONLY=1
  elif [ "$_arg" != "--test" ] && [ -n "$_arg" ]; then
    _custom+=("$_arg")
  fi
done
[ ${#_custom[@]} -gt 0 ] && SPECIES=("${_custom[@]}")

# ── 路径函数 ──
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

# ── Phase 0: 预建 MMseqs2 数据库 ──
build_mmseqs2_dbs() {
  echo "=== Phase 0: 预建 MMseqs2 数据库 (${#SPECIES[@]} 个物种) ==="
  for sp in "${SPECIES[@]}"; do
    pep_file=$(clean_pep "$sp")
    db_path="${MMSEQS_DB_DIR}/${sp}_db"
    # 校验库完整性: 不仅看 dbtype,还要 lookup 行数 ≈ 源 pep 序列数(≥95%)
    # 否则残缺库(如只建了 4% 的 cotton)会被当"已建好"跳过 → 全部比对搜不到同源
    src_n=$(grep -c '^>' "$pep_file" 2>/dev/null || echo 0)
    db_ok=0; db_n=0
    if [ -f "${db_path}.dbtype" ] && [ -f "${db_path}.lookup" ]; then
      db_n=$(wc -l < "${db_path}.lookup" 2>/dev/null || echo 0)
      if [ "${src_n:-0}" -gt 0 ] && [ "${db_n:-0}" -ge $((src_n * 95 / 100)) ]; then
        db_ok=1
      fi
    fi
    if [ "$db_ok" -eq 1 ]; then
      echo "[DB] ${sp} OK (src=${src_n} db=${db_n})"
    else
      echo "[DB] (re)creating ${sp} (src=${src_n} db=${db_n:-0} 不全,重建) ..."
      rm -f "${db_path}"*
      mmseqs createdb "$pep_file" "$db_path" --dbtype 1
    fi
  done
  echo "=== Phase 0 完成 ==="
}

# ── 运行一对比较 ──
run_pair() {
  local A="$1"
  local B="$2"
  local OUTDIR="${OUTPUT_DIR}/${A}_vs_${B}"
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

  if python "${SCRIPT_DIR}/run_pipeline_v2.py" \
    --speciesA_name "$A" \
    --speciesB_name "$B" \
    --gffA "$gffA" \
    --gffB "$gffB" \
    --genomeA "$genomeA" \
    --genomeB "$genomeB" \
    --proteinA "$proteinA" \
    --proteinB "$proteinB" \
    --cdsA "$cdsA" \
    --cdsB "$cdsB" \
    --mmseqs_db_dir "$MMSEQS_DB_DIR" \
    --mmseqs_threads "${MMSEQS_THREADS:-16}" \
    --topos_workers "${TOPOS_WORKERS:-12}" \
    --outdir "$OUTDIR" \
    > "$LOG" 2>&1; then
    # python 成功后必须验证 result.tsv 真的生成且非空,否则空跑(如 pep 提取不全/同源为空)会被误判完成
    if [ -s "${OUTDIR}/result.tsv" ]; then
      echo "[OK]   ${A} vs ${B}: done"
    else
      echo "[FAIL] ${A} vs ${B}: 空跑(python OK 但无 result.tsv)" | tee -a "$FAIL_LOG"
    fi
  else
    echo "[FAIL] ${A} vs ${B}: python 失败(见 log)" | tee -a "$FAIL_LOG"
  fi
}

# ── 主逻辑 ──
if [ "${1:-}" = "--test" ]; then
  echo "=== 测试模式：Fragaria_spp vs Arabis_alpina ==="
  build_mmseqs2_dbs
  A="Fragaria_spp"
  B="Arabis_alpina"
  echo "=== 开始执行 ==="
  MMSEQS_THREADS=16 TOPOS_WORKERS=4 run_pair "$A" "$B"
  echo "=== 测试完成 ==="
  exit 0
fi

echo "=== 批量运行：${#SPECIES[@]} 个物种，共 $(( ${#SPECIES[@]} * (${#SPECIES[@]} - 1) / 2 )) 对 ==="
echo "=== 并行度: ${PARALLEL:-6} 对同时跑 ==="
echo "=== MMseqs2线程: ${MMSEQS_THREADS:-16}, topos workers: ${TOPOS_WORKERS:-12} ==="
echo "=== 开始时间: $(date) ==="
> "$FAIL_LOG"

# --build-only 模式: 强制删旧库重建(测试时旧库可能基于不完整 pep)
if [ "$BUILD_ONLY" = "1" ]; then
  for sp in "${SPECIES[@]}"; do
    rm -f "${MMSEQS_DB_DIR}/${sp}_db"*
  done
fi

# Phase 0: 预建数据库
build_mmseqs2_dbs

# --build-only: 只建库,跳过比对
if [ "$BUILD_ONLY" = "1" ]; then
  echo "=== --build-only 完成: 已为 ${SPECIES[*]} 建 MMseqs2 库,跳过比对 ==="
  echo "=== 结束时间: $(date) ==="
  exit 0
fi

# Phase 1: 批量运行
PARALLEL="${PARALLEL:-6}"
SEMAPHORE="${WORK_DIR}/.semaphore"
mkdir -p "$SEMAPHORE"
rm -f "${SEMAPHORE}"/slot.* 2>/dev/null  # 清理上次 batch 残留 slot, 否则 acquire_slot 误判满会卡死(本次卡住的根源)

acquire_slot() {
  while true; do
    active=$(find "$SEMAPHORE" -maxdepth 1 -name 'slot.*' 2>/dev/null | wc -l)
    if [ "$active" -lt "$PARALLEL" ]; then
      SLOT_FILE=$(mktemp "${SEMAPHORE}/slot.XXXXXX")
      return
    fi
    sleep 5
  done
}

N=${#SPECIES[@]}
COUNT=0
# NEW_SPECIES(空格分隔): 若设置,只跑涉及这些物种的对(旧-旧主库已有,跳过省时)
NEW_SET=" ${NEW_SPECIES:-} "
# SKIP_SPECIES(空格分隔): 跳过涉及这些物种的对(数据待修,默认 Glycyrrhiza_uralensis)
SKIP_SET=" ${SKIP_SPECIES:-Glycyrrhiza_uralensis} "

# 过滤函数: 该对是否应跑(跳过待修物种 + 仅新相关)
should_run() {
  local a="$1" b="$2"
  case "$SKIP_SET" in *" $a "*|*" $b "*) return 1;; esac
  if [ -n "${NEW_SPECIES:-}" ]; then
    case "$NEW_SET" in *" $a "*|*" $b "*) return 0;; *) return 1;; esac
  fi
  return 0
}

# 先统计待跑对数(已完成的不算)
TODO=0
for ((i=0; i<N; i++)); do
  for ((j=i+1; j<N; j++)); do
    should_run "${SPECIES[$i]}" "${SPECIES[$j]}" || continue
    [ -f "${OUTPUT_DIR}/${SPECIES[$i]}_vs_${SPECIES[$j]}/result.tsv" ] && continue
    TODO=$((TODO+1))
  done
done
echo "=== 过滤后待跑: ${TODO} 对 (NEW=${NEW_SPECIES:-全物种}, SKIP=${SKIP_SPECIES:-Glycyrrhiza_uralensis}) ==="
if [ "${DRY_RUN:-0}" = "1" ]; then echo "=== DRY_RUN 模式, 不实际执行 ==="; exit 0; fi

for ((i=0; i<N; i++)); do
  for ((j=i+1; j<N; j++)); do
    should_run "${SPECIES[$i]}" "${SPECIES[$j]}" || continue
    acquire_slot
    MY_SLOT="$SLOT_FILE"
    (
      run_pair "${SPECIES[$i]}" "${SPECIES[$j]}" || true
      rm -f "$MY_SLOT"
    ) &
  done
done

wait

echo "=== 完成, 结束时间: $(date) ==="
echo "=== 失败列表: ${FAIL_LOG} ==="
