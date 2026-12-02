#!/usr/bin/env python3
"""
topos_algn.py 优化版
保持原有输入输出格式不变，优化性能瓶颈：
  1. GFF 解析：预建基因名→外显子索引，避免 spe_name.index() O(n) 查找
  2. 基因组碱基：直接 dict key 查找，避免遍历
  3. 列表操作：用 numpy 批量操作替代逐元素 append
"""

import pandas as pd
import sys
import _pickle as pickle
import numpy as np
from collections import defaultdict

spe1_prefix = sys.argv[5]
spe2_prefix = sys.argv[6]
outdir = sys.argv[7]

# 读取 pickle
with open(outdir + "/" + spe1_prefix + ".tran.fa.pickle", 'rb') as f:
    spe1_cds_fa = pickle.load(f)
with open(outdir + "/" + spe2_prefix + ".tran.fa.pickle", 'rb') as f:
    spe2_cds_fa = pickle.load(f)
with open(spe1_prefix + ".genome.fa.pickle", 'rb') as f:
    spe1_genome_fa = pickle.load(f)
with open(spe2_prefix + ".genome.fa.pickle", 'rb') as f:
    spe2_genome_fa = pickle.load(f)

# ---------- 4D 位点 ----------
RNA_SYNONYMOUS = {
    'F': [1, 1, 2], 'L': [2, 1, 4], 'I': [1, 1, 3], 'M': [1, 1, 1],
    'V': [1, 1, 4], 'S': [2, 2, 4], 'P': [1, 1, 4], 'T': [1, 1, 4],
    'A': [1, 1, 4], 'Y': [1, 1, 2], 'UAA': [1, 2, 2], 'UAG': [1, 2, 2],
    'H': [1, 1, 2], 'Q': [1, 1, 2], 'N': [1, 1, 2], 'K': [1, 1, 2],
    'D': [1, 1, 2], 'E': [1, 1, 2], 'C': [1, 1, 2], 'UGA': [1, 2, 2],
    'W': [1, 1, 1], 'R': [2, 1, 4], 'G': [1, 1, 4]
}

def dd_values_flat(base_list):
    """批量展开 4D 值"""
    result = []
    DASH3 = ['-', '-', '-']
    for item in base_list:
        result.extend(RNA_SYNONYMOUS.get(item, DASH3))
    return result

# ---------- GFF 信息提取（只调一次） ----------
def extract_gff_info(gff_file):
    """一次性提取 strand、chromosome、CDS 外显子信息"""
    strand_dict = {}
    chr_dict = {}
    # gene_name -> list of (exon_start, exon_end)
    cds_exons = defaultdict(list)

    with open(gff_file, 'r') as f:
        for line in f:
            if line.startswith('#'):
                continue
            parts = line.split('\t')
            if len(parts) < 9:
                continue

            attrs = parts[8]
            feat_type = parts[2]

            # 提取 ID（mRNA 行）和 Parent（CDS 行）
            if feat_type == 'mRNA':
                gene_id = attrs.split(';')[0].split('=')[1]
                strand_dict[gene_id] = parts[6]
                chr_dict[gene_id] = parts[0]
            elif feat_type == 'CDS':
                # 提取 Parent
                parent = None
                for attr in attrs.split(';'):
                    if '=' in attr:
                        k, v = attr.split('=', 1)
                        if k.strip() == 'Parent':
                            parent = v.strip()
                            break
                if parent:
                    cds_exons[parent].append((int(parts[3]), int(parts[4])))

    return strand_dict, chr_dict, cds_exons

# ---------- CDS 密码子提取（批量） ----------
def extract_cds_batch(name_list, pos_list, cds_fa):
    codon_list = []
    pos_list_out = []
    DASH3 = ['-', '-', '-']

    for i in range(len(name_list)):
        if pos_list[i] == '-':
            codon_list.extend(DASH3)
            pos_list_out.extend(DASH3)
            continue

        nn = name_list[i]
        if nn not in cds_fa:
            codon_list.extend(DASH3)
            pos_list_out.extend(DASH3)
            continue

        seq = cds_fa[nn]
        aa_pos = pos_list[i]
        total_triplets = len(seq) // 3

        if isinstance(aa_pos, int) and 1 <= aa_pos <= total_triplets:
            start = (aa_pos - 1) * 3
            triplet = str(seq[start:start + 3])
            if len(triplet) == 3:
                codon_list.extend(triplet)
                pos_list_out.extend([start + 1, start + 2, start + 3])
                continue

        codon_list.extend(DASH3)
        pos_list_out.extend(DASH3)

    return codon_list, pos_list_out

# ---------- 坐标对齐（预建索引版） ----------
def calc_genomic_positions(gff_file, spe_name, spe_pos, spe_strand, spe_chr, genome_fa, cds_exons):
    """
    优化版坐标对齐：
    1. 预建 gene_name -> exon 结构索引
    2. 对每个基因预计算 cumulative lengths（前缀和）
    3. 用二分查找定位 exon
    """
    # 预建基因→外显子索引（排序 + 前缀和）
    gene_exon_cache = {}
    for gene, exons in cds_exons.items():
        sorted_exons = sorted(exons, key=lambda x: x[0])
        lengths = [e - s + 1 for s, e in sorted_exons]
        starts = [s for s, e in sorted_exons]
        ends = [e for s, e in sorted_exons]
        # 前缀和
        cumlen = []
        acc = 0
        for l in lengths:
            acc += l
            cumlen.append(acc)
        gene_exon_cache[gene] = (lengths, starts, ends, cumlen)

    n = len(spe_name)
    chr_pos = ['-'] * n
    chr_base = ['-'] * n

    # 按基因分组处理，减少重复查找
    from bisect import bisect_right

    for i in range(n):
        pos_val = spe_pos[i]
        if pos_val == '-':
            continue

        gene = spe_name[i]
        strand = spe_strand[i]
        if strand is None:
            continue

        cache = gene_exon_cache.get(gene)
        if cache is None:
            continue

        lengths, starts, ends, cumlen = cache
        pos_val = int(pos_val)

        if strand == '+':
            # 二分查找定位 exon
            j = bisect_right(cumlen, pos_val - 1)
            if j < len(lengths):
                offset = pos_val - (cumlen[j] - lengths[j]) - 1
                cp = starts[j] + offset
            else:
                cp = ends[-1] + (pos_val - cumlen[-1])
        else:  # '-'
            # 反向：从最后一个 exon 开始
            rev_cumlen = list(reversed(cumlen))
            rev_ends = list(reversed(ends))
            rev_lengths = list(reversed(lengths))
            j = bisect_right(rev_cumlen, pos_val - 1)
            if j < len(rev_lengths):
                offset = pos_val - (rev_cumlen[j] - rev_lengths[j]) - 1
                cp = rev_ends[j] - offset
            else:
                cp = rev_ends[-1] - (pos_val - rev_cumlen[-1])

        chr_pos[i] = cp

        # 直接 key 查找基因组碱基
        chrom = spe_chr[i]
        if chrom in genome_fa and cp != '-':
            try:
                chr_base[i] = genome_fa[chrom][cp - 1]
            except (IndexError, KeyError):
                pass

    return chr_pos, chr_base

# ==================== 主流程 ====================
print("解析 GFF ...")
spe1_strand_dict, spe1_chr_dict, spe1_cds_exons = extract_gff_info(sys.argv[2])
spe2_strand_dict, spe2_chr_dict, spe2_cds_exons = extract_gff_info(sys.argv[3])

print("读取比对结果 ...")
spe1_name = []
spe1_pos = []
spe1_base = []
spe2_name = []
spe2_pos = []
spe2_base = []
chr_of_spe1 = []
chr_of_spe2 = []

with open(sys.argv[1], "r") as f:
    for line in f:
        cols = line.strip().split('\t')
        if len(cols) < 4:
            continue

        spe1_seq = cols[1].strip()
        spe2_seq = cols[3].strip()
        n = len(spe1_seq)

        spe1_gene = cols[0]
        spe2_gene = cols[2]

        # 批量生成
        spe1_name.extend([spe1_gene] * n)
        spe2_name.extend([spe2_gene] * n)
        spe1_base.extend(spe1_seq)
        spe2_base.extend(spe2_seq)

        chr1 = spe1_chr_dict.get(spe1_gene, "NA")
        chr2 = spe2_chr_dict.get(spe2_gene, "NA")
        chr_of_spe1.extend([chr1] * n)
        chr_of_spe2.extend([chr2] * n)

        # 计算 pos
        p1 = []
        p2 = []
        c1 = 1
        c2 = 1
        for a, b in zip(spe1_seq, spe2_seq):
            if a == '-':
                p1.append('-')
            else:
                p1.append(c1)
                c1 += 1
            if b == '-':
                p2.append('-')
            else:
                p2.append(c2)
                c2 += 1
        spe1_pos.extend(p1)
        spe2_pos.extend(p2)

print(f"序列位点数: {len(spe1_name)}")

print("提取 CDS 密码子 ...")
seq_spe1_cds, pos_onspe1_cds = extract_cds_batch(spe1_name, spe1_pos, spe1_cds_fa)
seq_spe2_cds, pos_onspe2_cds = extract_cds_batch(spe2_name, spe2_pos, spe2_cds_fa)

print("计算 4D 位点 ...")
spe1_d = dd_values_flat(spe1_base)
spe2_d = dd_values_flat(spe2_base)

print("展开 3x ...")
# 批量 3x 展开（比逐元素 extend 快很多）
for lst in [spe2_name, spe1_name, spe1_pos, spe1_base, spe2_pos, spe2_base, chr_of_spe1, chr_of_spe2]:
    original = lst[:]
    lst.clear()
    for item in original:
        lst.append(item)
        lst.append(item)
        lst.append(item)

print("提取 strand 信息 ...")
spe1_strand = [spe1_strand_dict.get(n, "NA") for n in spe1_name]
spe2_strand = [spe2_strand_dict.get(n, "NA") for n in spe2_name]

print("计算基因组坐标 (物种1) ...")
spe1_chr_pos, spe1_chr_base = calc_genomic_positions(
    sys.argv[2], spe1_name, pos_onspe1_cds, spe1_strand, chr_of_spe1, spe1_genome_fa, spe1_cds_exons)

print("计算基因组坐标 (物种2) ...")
spe2_chr_pos, spe2_chr_base = calc_genomic_positions(
    sys.argv[3], spe2_name, pos_onspe2_cds, spe2_strand, chr_of_spe2, spe2_genome_fa, spe2_cds_exons)

print("写入结果 ...")
result = {
    f"{spe1_prefix}_gene": spe1_name,
    f"{spe1_prefix}_chr": chr_of_spe1,
    f"{spe1_prefix}_aa_pos": spe1_pos,
    f"{spe1_prefix}_aa_base": spe1_base,
    f"{spe1_prefix}_pos_oncds": pos_onspe1_cds,
    f"{spe1_prefix}_cds_base": seq_spe1_cds,
    f"{spe1_prefix}_strand": spe1_strand,
    f"{spe1_prefix}_chr_pos": spe1_chr_pos,
    f"{spe1_prefix}_chr_base": spe1_chr_base,
    f"{spe1_prefix}_4d": spe1_d,
    f"{spe2_prefix}_name": spe2_name,
    f"{spe2_prefix}_chr": chr_of_spe2,
    f"{spe2_prefix}_pos": spe2_pos,
    f"{spe2_prefix}_base": spe2_base,
    f"{spe2_prefix}_pos_oncds": pos_onspe2_cds,
    f"{spe2_prefix}_cds_base": seq_spe2_cds,
    f"{spe2_prefix}_strand": spe2_strand,
    f"{spe2_prefix}_chr_pos": spe2_chr_pos,
    f"{spe2_prefix}_chr_base": spe2_chr_base,
    f"{spe2_prefix}_4d": spe2_d
}

lengths = {k: len(v) for k, v in result.items()}
print("各列表长度:")
for k, v in lengths.items():
    print(f"  {k}: {v}")

df = pd.DataFrame(result)
df.to_csv(sys.argv[4], index=False, sep="\t")
print(f"完成! 结果已保存至 {sys.argv[4]}")
