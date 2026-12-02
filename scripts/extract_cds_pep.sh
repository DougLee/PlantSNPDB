#!/bin/bash
# extract_cds_pep.sh — 从新物种的基因组 + gff 提取 CDS + 翻译 PEP(用 gffread)。
#
# 通用:全目录递归找 genome(.fa/.fna.gz 或 .tar)+ gff(.gff/.gtf.gz 或 .tar),
# 适配不同布局(gff 在根目录/子目录;打包 .tar)。输出到 {DST}/{sp}/{sp}.{fa,gff,cds.fa,pep.fa}。
# 工具: gffread（通过 PATH 查找）。幂等:已提取(非空)则跳过。
# 用法: bash extract_cds_pep.sh [物种名]   # 不传=全部16物种; 传物种名=只处理该物种(测试/复用)
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
command -v gffread >/dev/null 2>&1 || { echo "ERROR: 请先安装 gffread 并加入 PATH"; exit 1; }

SRC_BASE="${SRC_BASE:-$PROJECT_DIR/.local/raw}"
DST_BASE="${DATA_DIR:-$PROJECT_DIR/data}"

if [ $# -gt 0 ]; then
  SPECIES=("$@")          # 传位置参数 = 处理指定物种(1个或多个)
else
  SPECIES=(
    Arabidopsis_arenosa   Beta_vulgaris        Brassica_juncea      Castanea_henryi
    Chenopodium_quinoa    Coffea_arabica       Eriobotrya_japonica  Glycyrrhiza_uralensis
    Linum_usitatissimum   Momordica_charantia  Persea_americana     Panicum_virgatum
    Phyllostachys_edulis  Spirodela_polyrhiza  Thlaspi_arvense      Ziziphus_jujuba
  )
fi

# 取 genome fa(解压/解包到 $2/genome.fa)。成功返回 0。
get_genome() {
  local src="$1" tmp="$2"
  local gz=$(find "$src" -type f \( -iname "*.fa.gz" -o -iname "*.fna.gz" -o -iname "*.fasta.gz" \) \
             ! -iname "*cds*" ! -iname "*pep*" ! -iname "*protein*" 2>/dev/null | head -1)
  if [ -n "$gz" ]; then zcat "$gz" > "$tmp/genome.fa"; return 0; fi
  # 非 gz fa 兜底
  local fa=$(find "$src" -type f \( -iname "*.fa" -o -iname "*.fna" -o -iname "*.fasta" \) \
             ! -iname "*cds*" ! -iname "*pep*" ! -iname "*protein*" ! -iname "*.gz" 2>/dev/null | head -1)
  if [ -n "$fa" ]; then cp "$fa" "$tmp/genome.fa"; return 0; fi
  # .tar 兜底(排除 gff tar)
  local tar=$(find "$src" -type f -iname "*.tar" 2>/dev/null | grep -ivE "gff|annot" | head -1)
  if [ -n "$tar" ]; then
    tar -xf "$tar" -C "$tmp" 2>/dev/null
    local fa=$(find "$tmp" -type f \( -iname "*.fa" -o -iname "*.fna" -o -iname "*.fasta" \) \
               ! -iname "*cds*" ! -iname "*pep*" ! -iname "*protein*" 2>/dev/null | head -1)
    [ -n "$fa" ] && cp "$fa" "$tmp/genome.fa" && return 0
  fi
  return 1
}

# 取 gff(解压/解包到 $2/anno.gff3)。成功返回 0。
get_gff() {
  local src="$1" tmp="$2"
  # 优先 gz
  local gz=$(find "$src" -type f \( -iname "*.gff3.gz" -o -iname "*.gff.gz" -o -iname "*.gtf.gz" \) 2>/dev/null | head -1)
  if [ -n "$gz" ]; then zcat "$gz" > "$tmp/anno.gff3"; return 0; fi
  # 非 gz 直接 cp(避免 zcat 报 not in gzip format)
  local g=$(find "$src" -type f \( -iname "*.gff3" -o -iname "*.gff" -o -iname "*.gtf" \) ! -iname "*.gz" 2>/dev/null | head -1)
  if [ -n "$g" ]; then cp "$g" "$tmp/anno.gff3"; return 0; fi
  local tar=$(find "$src" -type f \( -iname "*gff*.tar" -o -iname "*annot*.tar" \) 2>/dev/null | head -1)
  if [ -n "$tar" ]; then
    mkdir -p "$tmp/gffx"; tar -xf "$tar" -C "$tmp/gffx" 2>/dev/null
    local g=$(find "$tmp/gffx" -type f \( -iname "*.gff*" -o -iname "*.gtf*" \) 2>/dev/null | head -1)
    [ -n "$g" ] && cp "$g" "$tmp/anno.gff3" && return 0
  fi
  return 1
}

ok=0; miss=0; fail=0
for sp in "${SPECIES[@]}"; do
  src="$SRC_BASE/$sp"
  dst="$DST_BASE/$sp"

  if [ -s "$dst/${sp}_pep.fa" ] && [ -s "$dst/${sp}_cds.fa" ]; then
    echo "[SKIP] $sp 已提取"; ok=$((ok+1)); continue
  fi

  mkdir -p "$dst"
  tmp=$(mktemp -d)
  if ! get_genome "$src" "$tmp"; then echo "[MISS] $sp 无 genome"; miss=$((miss+1)); rm -rf "$tmp"; continue; fi
  if ! get_gff "$src" "$tmp";    then echo "[MISS] $sp 无 gff";    miss=$((miss+1)); rm -rf "$tmp"; continue; fi

  echo "[PROC] $sp (genome=$(grep -c '>' "$tmp/genome.fa") seqs)"

  # 归一化 genome header: 去 NCBI 前缀(lcl|/gi|/ref|)等,让 genome chr 和 gff chr 匹配
  sed -i 's/^>lcl|/>/; s/^>gi|[0-9]*|/>/; s/^>gi|/>/; s/^>ref|/>/; s/^>moso_draft_/>/' "$tmp/genome.fa"
  # 过滤 gff: 只保留 genome 里有的 chr(丢 unplaced scaffold) + 清 end<start 错误行(gffread fatal)
  grep '^>' "$tmp/genome.fa" | sed 's/^>//' | awk '{print $1}' | sort -u > "$tmp/genome_chr.txt"
  awk -F'\t' 'NR==FNR{c[$1]=1;next} /^#/{print;next} ($1 in c) && ($5+0>=$4+0){print}' \
    "$tmp/genome_chr.txt" "$tmp/anno.gff3" > "$tmp/anno.filt.gff3"
  _orig=$(grep -cv '^#' "$tmp/anno.gff3"); _filt=$(grep -cv '^#' "$tmp/anno.filt.gff3")
  echo "  gff 过滤: $_orig → $_filt 行(丢 $((_orig-_filt)) scaffold/错误行)"

  if gffread "$tmp/anno.filt.gff3" -g "$tmp/genome.fa" \
       -x "$tmp/cds.fa" -y "$tmp/pep.fa" 2>"$tmp/err"; then
    cds_n=$(grep -c '>' "$tmp/cds.fa" 2>/dev/null); cds_n=${cds_n:-0}
    pep_n=$(grep -c '>' "$tmp/pep.fa" 2>/dev/null); pep_n=${pep_n:-0}
    if [ "${cds_n:-0}" -eq 0 ]; then
      echo "[FAIL] $sp gffread 成功但 cds=0(gff/genome ID 不匹配或 gff 无 CDS)"; fail=$((fail+1))
    else
      cp "$tmp/genome.fa" "$dst/${sp}.fa"
      cp "$tmp/anno.gff3" "$dst/${sp}.gff"
      cp "$tmp/cds.fa"    "$dst/${sp}_cds.fa"
      cp "$tmp/pep.fa"    "$dst/${sp}_pep.fa"
      echo "  ✓ cds=$cds_n pep=$pep_n"; ok=$((ok+1))
    fi
  else
    echo "[FAIL] $sp gffread 失败:"; head -3 "$tmp/err"; fail=$((fail+1))
  fi
  rm -rf "$tmp"
done

echo ""
echo "=== 完成: 成功 $ok / 缺数据 $miss / 失败 $fail(共 ${#SPECIES[@]}) ==="
