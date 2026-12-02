#!/bin/bash
# 优化版 toseq_table.sh
# 改动：muscle 加 -threads 1，避免多实例抢占所有核心

if [ $# -lt 3 ]; then
    echo "用法: $0 <pairs_file> <spe1_sequences> <spe2_sequences> [output_prefix]"
    exit 1
fi

pairs_file="$1"
spe1_seq="$2"
spe2_seq="$3"
output_prefix="${4:-pair}"

output_tsv="${output_prefix}_aligned.tsv"
> "$output_tsv"

tmp_dir=$(mktemp -d)

count=0
while IFS=$'\t' read -r id1 id2; do
    [[ -z "$id1" || "$id1" =~ ^# ]] && continue

    id1=$(echo "$id1" | xargs)
    id2=$(echo "$id2" | xargs)

    tmp1="$tmp_dir/seq1.fasta"
    tmp2="$tmp_dir/seq2.fasta"

    seqkit grep -p "$id1" "$spe1_seq" > "$tmp1" 2>/dev/null
    seqkit grep -p "$id2" "$spe2_seq" > "$tmp2" 2>/dev/null

    if [ ! -s "$tmp1" ]; then continue; fi
    if [ ! -s "$tmp2" ]; then continue; fi

    input_fasta="$tmp_dir/input.fasta"
    cat "$tmp1" "$tmp2" > "$input_fasta"

    aligned_fasta="$tmp_dir/aligned.fasta"
    muscle -align "$input_fasta" -output "$aligned_fasta" -threads 1 > /dev/null 2>&1

    if [ ! -s "$aligned_fasta" ]; then continue; fi

    result_line=$(awk '
    /^>/ {
        if(seq) print id, seq
        id=substr($0,2)
        sub(/ .*/, "", id)
        seq=""
        next
    }
    {
        seq=seq $0
    }
    END {
        if(seq) print id, seq
    }' "$aligned_fasta" | paste - - | awk -v OFS='\t' '{print $1, $2, $3, $4}')

    echo "$result_line" >> "$output_tsv"
    ((count++))
done < "$pairs_file"

rm -rf "$tmp_dir"
echo "完成！共处理 $count 个基因对，结果已保存至 $output_tsv"
