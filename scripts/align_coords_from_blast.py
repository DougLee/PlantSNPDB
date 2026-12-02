#!/usr/bin/env python3
"""
align_coords_from_blast.py(优化版:只读 query/target 相关基因 + chr,大 genome 秒级)

原版为批量设计(读全 genome + 拼全 CDS),单基因在线场景慢(cotton 2.2G ~1m33s)。
优化:parse_gff 只收集 blast 涉及基因;genome 用 pyfaidx 只取涉及 chr 到内存
(不读全 2.2G);extract_cds/calc_positions 只处理涉及基因。算法逻辑不变。
"""
import argparse
import sys
from collections import defaultdict
from bisect import bisect_right
from Bio.Seq import Seq
from Bio import Align
import pandas as pd
import pyfaidx

# ── 4D 密码子进化字典 ──
RNA_SYNONYMOUS = {
    'F': [1, 1, 2], 'L': [2, 1, 4], 'I': [1, 1, 3], 'M': [1, 1, 1],
    'V': [1, 1, 4], 'S': [2, 2, 4], 'P': [1, 1, 4], 'T': [1, 1, 4],
    'A': [1, 1, 4], 'Y': [1, 1, 2], 'UAA': [1, 2, 2], 'UAG': [1, 2, 2],
    'H': [1, 1, 2], 'Q': [1, 1, 2], 'N': [1, 1, 2], 'K': [1, 1, 2],
    'D': [1, 1, 2], 'E': [1, 1, 2], 'C': [1, 1, 2], 'UGA': [1, 2, 2],
    'W': [1, 1, 1], 'R': [2, 1, 4], 'G': [1, 1, 4]
}


def parse_gff(gff_file, needed=None):
    """解析 GFF 提取 strand/chr/CDS 外显子。

    双 key:mRNA id + gene id(即 mRNA 的 Parent),兼容 ortholog 返回的基因 id
    可能无转录本后缀(如 cotton pep 用 Ghir_A01_G00151,gff mRNA 是 .t1)。
    needed(set):mRNA id 或 gene id 在 needed 才收;None=收集全部(批量兼容)。
    返回 needed 涉及的 chr。
    """
    strand_dict, chr_dict = {}, {}
    cds_exons = defaultdict(list)
    needed_chroms = set()
    mrna_to_gene = {}  # mRNA id → gene id(Parent)
    gene_to_rep_mrna = {}  # gene id → 代表转录本(第一个 mRNA),避免多转录本 CDS 混拼
    with open(gff_file) as f:
        for line in f:
            if line.startswith('#') or not line.strip():
                continue
            parts = line.split('\t')
            if len(parts) < 9:
                continue
            feat_type, attrs = parts[2], parts[8]
            if feat_type == 'mRNA':
                mrna_id = attrs.split(';')[0].split('=')[1].strip()
                parent_gene = None
                for attr in attrs.split(';'):
                    if '=' in attr:
                        k, v = attr.split('=', 1)
                        if k.strip() == 'Parent':
                            parent_gene = v.strip()
                            break
                if parent_gene:
                    mrna_to_gene[mrna_id] = parent_gene
                    if parent_gene not in gene_to_rep_mrna:
                        gene_to_rep_mrna[parent_gene] = mrna_id  # 代表转录本=第一个 mRNA
                keys = {mrna_id} | ({parent_gene} if parent_gene else set())
                if needed is not None and not (keys & needed):
                    continue
                for k in keys:
                    strand_dict[k] = parts[6]
                    chr_dict[k] = parts[0]
                needed_chroms.add(parts[0])
            elif feat_type == 'CDS':
                parent = None
                for attr in attrs.split(';'):
                    if '=' in attr:
                        k, v = attr.split('=', 1)
                        if k.strip() == 'Parent':
                            parent = v.strip()
                            break
                if parent:
                    keys = {parent}
                    gene = mrna_to_gene.get(parent)
                    # 只有代表转录本(该基因第一个 mRNA)的 CDS 挂到基因 id 下,
                    # 避免 .t1/.t2 多转录本 CDS 混拼导致拼接/对齐异常
                    if gene and gene_to_rep_mrna.get(gene) == parent:
                        keys.add(gene)
                    if needed is None or (keys & needed):
                        for k in keys:
                            cds_exons[k].append((int(parts[3]), int(parts[4])))
                        needed_chroms.add(parts[0])
    return strand_dict, chr_dict, cds_exons, needed_chroms


def load_needed_chr(genome_file, needed_chroms):
    """用 pyfaidx 只取 needed chr 的整条序列到 dict(不读全 genome 到内存)。

    pyfaidx 建索引(.fai,首次秒级),按 chr 名取整条;只取 needed chr(通常 1-2 条),
    不读全 2.2G。返回 {chrom: sequence_str}。
    """
    fa = pyfaidx.Fasta(genome_file, as_raw=True, sequence_always_upper=True)
    return {c: str(fa[c]) for c in needed_chroms if c in fa.keys()}


def extract_cds_from_genome(genome_chr_seq, strand_dict, chr_dict, cds_exons):
    """从 needed chr dict 拼接 CDS(只 needed 基因,cds_exons 已过滤)。逻辑同原版。"""
    cds_fa = {}
    for gene, exons in cds_exons.items():
        strand = strand_dict.get(gene)
        chrom = chr_dict.get(gene)
        if not strand or not chrom or chrom not in genome_chr_seq:
            continue
        sorted_exons = sorted(exons, key=lambda x: x[0])
        seq_fragments = []
        for start, end in sorted_exons:
            seq_fragments.append(genome_chr_seq[chrom][start - 1: end])
        full_cds = "".join(seq_fragments)
        if strand == '-':
            full_cds = str(Seq(full_cds).reverse_complement())
        cds_fa[gene] = full_cds
    return cds_fa


def align_proteins_in_memory(seq1, seq2):
    """BLAST 结果无对齐序列,用 Bio.Align 全局比对。"""
    aligner = Align.PairwiseAligner()
    aligner.mode = 'global'
    aligner.match_score = 2
    aligner.mismatch_score = -1
    aligner.open_gap_score = -2
    aligner.extend_gap_score = -1
    alignments = aligner.align(seq1, seq2)
    try:
        best = next(iter(alignments))  # 取第一个最优(不用 len,避免比对数爆炸溢出)
    except StopIteration:
        return seq1, seq2
    # best[0]/best[1] 是对齐后的全长序列(含 gap);format() 的人类可读输出按每行
    # ~60aa 分块且行首带 "target/query <pos>" 标签,split('\n')[0] 只取第一块,
    # 长序列对齐会被截断到前 ~60aa。直接取 best[i] 拿完整对齐序列。
    return str(best[0]), str(best[1])


def extract_cds_batch(name_list, pos_list, cds_dict):
    """提取密码子序列及其在 CDS 上的相对位置(逻辑同原版)。"""
    codon_list, pos_list_out = [], []
    DASH3 = ['-', '-', '-']
    for i in range(len(name_list)):
        if pos_list[i] == '-' or name_list[i] not in cds_dict:
            codon_list.extend(DASH3)
            pos_list_out.extend(DASH3)
            continue
        seq = cds_dict[name_list[i]]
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


def calc_genomic_positions(spe_name, spe_pos, spe_strand, spe_chr, genome_dict, cds_exons):
    """计算绝对基因组坐标(逻辑同原版;genome_dict=needed chr dict,cds_exons=needed 基因)。"""
    gene_exon_cache = {}
    for gene, exons in cds_exons.items():
        sorted_exons = sorted(exons, key=lambda x: x[0])
        lengths = [e - s + 1 for s, e in sorted_exons]
        starts = [s for s, e in sorted_exons]
        ends = [e for s, e in sorted_exons]
        cumlen = []
        acc = 0
        for l in lengths:
            acc += l
            cumlen.append(acc)
        gene_exon_cache[gene] = (lengths, starts, ends, cumlen)

    n = len(spe_name)
    chr_pos, chr_base = ['-'] * n, ['-'] * n
    for i in range(n):
        pos_val = spe_pos[i]
        if pos_val == '-':
            continue
        gene = spe_name[i]
        strand = spe_strand[i]
        cache = gene_exon_cache.get(gene)
        if strand is None or cache is None:
            continue
        lengths, starts, ends, cumlen = cache
        pos_val = int(pos_val)
        if strand == '+':
            j = bisect_right(cumlen, pos_val - 1)
            if j < len(lengths):
                cp = starts[j] + (pos_val - (cumlen[j] - lengths[j]) - 1)
            else:
                cp = ends[-1] + (pos_val - cumlen[-1])
        else:
            rev_cumlen = list(reversed(cumlen))
            rev_ends = list(reversed(ends))
            rev_lengths = list(reversed(lengths))
            j = bisect_right(rev_cumlen, pos_val - 1)
            if j < len(rev_lengths):
                cp = rev_ends[j] - (pos_val - (rev_cumlen[j] - rev_lengths[j]) - 1)
            else:
                cp = rev_ends[-1] - (pos_val - rev_cumlen[-1])
        chr_pos[i] = cp
        chrom = spe_chr[i]
        if chrom in genome_dict and cp != '-':
            try:
                chr_base[i] = genome_dict[chrom][cp - 1]
            except (IndexError, KeyError):
                pass
    return chr_pos, chr_base


def main():
    parser = argparse.ArgumentParser(description="根据 result.blast 做位置对齐(优化:只读涉及基因/chr)")
    parser.add_argument("-i", "--blast_input", required=True, help="第一步的 result.blast(带表头)")
    parser.add_argument("--gffA", required=True)
    parser.add_argument("--gffB", required=True)
    parser.add_argument("--genomeA", required=True)
    parser.add_argument("--genomeB", required=True)
    parser.add_argument("--speciesA_name", default="speciesA")
    parser.add_argument("--speciesB_name", default="speciesB")
    parser.add_argument("-o", "--outfile", default="./alignment_final_result.tsv")
    args = parser.parse_args()

    # ── 1. 读 blast,确定涉及的基因 ──
    print("[*] 解析 BLAST 报告...")
    try:
        df_blast = pd.read_csv(args.blast_input, sep="\t")
    except Exception as e:
        sys.exit(f"错误: 无法读取输入文件: {e}")
    if df_blast.empty:
        print("[-] 报告为空。")
        return
    needed_A = set(df_blast['query'].astype(str))
    needed_B = set(df_blast['target'].astype(str))

    # ── 2. parse_gff(只收 needed 基因)+ 定位 needed chr ──
    print("[*] 解析 GFF(只收涉及基因)...")
    spe1_strand, spe1_chr, spe1_cds_exons, chroms1 = parse_gff(args.gffA, needed_A)
    spe2_strand, spe2_chr, spe2_cds_exons, chroms2 = parse_gff(args.gffB, needed_B)

    # ── 3. 只取 needed chr(不读全 genome)──
    print(f"[*] 加载涉及染色体 A={chroms1} B={chroms2} ...")
    spe1_genome = load_needed_chr(args.genomeA, chroms1)
    spe2_genome = load_needed_chr(args.genomeB, chroms2)

    # ── 4. 只拼 needed 基因的 CDS ──
    spe1_cds_fa = extract_cds_from_genome(spe1_genome, spe1_strand, spe1_chr, spe1_cds_exons)
    spe2_cds_fa = extract_cds_from_genome(spe2_genome, spe2_strand, spe2_chr, spe2_cds_exons)

    # ── 5. 对齐 + 坐标(逻辑同原版)──
    print("[*] 对齐并计算坐标...")
    spe1_name, spe1_pos, spe1_base = [], [], []
    spe2_name, spe2_pos, spe2_base = [], [], []
    chr_of_spe1, chr_of_spe2 = [], []

    for _, row in df_blast.iterrows():
        g1, g2 = str(row['query']), str(row['target'])
        if g1 not in spe1_cds_fa or g2 not in spe2_cds_fa:
            print(f"[-] 跳过: {g1} 或 {g2} 在 GFF/Genome 中未找到完整转录本")
            continue
        pep1 = str(Seq(spe1_cds_fa[g1]).translate(to_stop=True))
        pep2 = str(Seq(spe2_cds_fa[g2]).translate(to_stop=True))
        spe1_seq, spe2_seq = align_proteins_in_memory(pep1, pep2)
        n = len(spe1_seq)
        spe1_name.extend([g1] * n)
        spe2_name.extend([g2] * n)
        spe1_base.extend(spe1_seq)
        spe2_base.extend(spe2_seq)
        chr_of_spe1.extend([spe1_chr.get(g1, "NA")] * n)
        chr_of_spe2.extend([spe2_chr.get(g2, "NA")] * n)
        p1, p2, c1, c2 = [], [], 1, 1
        for a, b in zip(spe1_seq, spe2_seq):
            p1.append(c1 if a != '-' else '-')
            if a != '-': c1 += 1
            p2.append(c2 if b != '-' else '-')
            if b != '-': c2 += 1
        spe1_pos.extend(p1)
        spe2_pos.extend(p2)

    if not spe1_name:
        print("[-] 没有成功的对齐结果。")
        return

    seq_spe1_cds, pos_onspe1_cds = extract_cds_batch(spe1_name, spe1_pos, spe1_cds_fa)
    seq_spe2_cds, pos_onspe2_cds = extract_cds_batch(spe2_name, spe2_pos, spe2_cds_fa)
    spe1_4d = [val for item in spe1_base for val in RNA_SYNONYMOUS.get(item, ['-', '-', '-'])]
    spe2_4d = [val for item in spe2_base for val in RNA_SYNONYMOUS.get(item, ['-', '-', '-'])]

    for lst in [spe2_name, spe1_name, spe1_pos, spe1_base, spe2_pos, spe2_base, chr_of_spe1, chr_of_spe2]:
        original = lst[:]
        lst.clear()
        for item in original:
            lst.extend([item, item, item])

    spe1_strand = [spe1_strand.get(n, "NA") for n in spe1_name]
    spe2_strand = [spe2_strand.get(n, "NA") for n in spe2_name]

    spe1_chr_pos, spe1_chr_base = calc_genomic_positions(
        spe1_name, pos_onspe1_cds, spe1_strand, chr_of_spe1, spe1_genome, spe1_cds_exons)
    spe2_chr_pos, spe2_chr_base = calc_genomic_positions(
        spe2_name, pos_onspe2_cds, spe2_strand, chr_of_spe2, spe2_genome, spe2_cds_exons)

    # ── 6. 输出 ──
    s1, s2 = args.speciesA_name, args.speciesB_name
    final_data = {
        f"{s1}_gene": spe1_name, f"{s1}_chr": chr_of_spe1, f"{s1}_aa_pos": spe1_pos, f"{s1}_aa_base": spe1_base,
        f"{s1}_pos_oncds": pos_onspe1_cds, f"{s1}_cds_base": seq_spe1_cds, f"{s1}_strand": spe1_strand,
        f"{s1}_chr_pos": spe1_chr_pos, f"{s1}_chr_base": spe1_chr_base, f"{s1}_4d": spe1_4d,
        f"{s2}_name": spe2_name, f"{s2}_chr": chr_of_spe2, f"{s2}_pos": spe2_pos, f"{s2}_base": spe2_base,
        f"{s2}_pos_oncds": pos_onspe2_cds, f"{s2}_cds_base": seq_spe2_cds, f"{s2}_strand": spe2_strand,
        f"{s2}_chr_pos": spe2_chr_pos, f"{s2}_chr_base": spe2_chr_base, f"{s2}_4d": spe2_4d,
    }
    pd.DataFrame(final_data).to_csv(args.outfile, index=False, sep="\t")
    print(f"[+] 对齐成功!结果: {args.outfile}")


if __name__ == "__main__":
    main()
