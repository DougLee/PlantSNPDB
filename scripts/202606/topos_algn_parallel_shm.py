#!/usr/bin/env python3
"""
topos_algn_parallel.py — shared_memory 版
cds_fa / genome_fa 的序列数据放 SharedMemory(mmap), fork 后真·共享(只读不触发 COW),
绕过 Python refcount-COW 陷阱(cow 版每进程仍复制 ~4.7GB, 撑爆 251GB 内存)。
strand/chr/cds_exons 小, fork 全局(COW 复制小, 可接受)。

用法:
  python topos_algn_parallel_shm.py <aligned.tsv> <gffA> <gffB> <result.tsv> \
    <spe1_prefix> <spe2_prefix> <outdir> [--workers N]
"""

import argparse
import os
import _pickle as pickle
import numpy as np
import pandas as pd
from collections import defaultdict
from multiprocessing import Pool, shared_memory
from bisect import bisect_right, bisect_left


# ── 小数据 fork 全局(COW 复制小) ──
_spe1_strand_dict = None
_spe1_chr_dict = None
_spe1_cds_exons = None
_spe2_strand_dict = None
_spe2_chr_dict = None
_spe2_cds_exons = None
# offsets/keys 小, fork 全局
_cds1_offsets = None
_cds1_keys = None
_cds2_offsets = None
_cds2_keys = None
_g1_offsets = None
_g1_keys = None
_g2_offsets = None
_g2_keys = None
# 大数据 SeqStore(子进程 attach SharedMemory)
_spe1_cds = None
_spe2_cds = None
_spe1_genome = None
_spe2_genome = None


class SeqStore:
    """序列存 SharedMemory(mmap), fork/attach 后真共享。兼容 dict 的 in/[] 接口 + getbase。"""
    __slots__ = ('shm', 'offsets', 'keys')

    def __init__(self, shm, offsets, keys):
        self.shm = shm
        self.offsets = offsets
        self.keys = keys

    def __contains__(self, key):
        idx = bisect_left(self.keys, key)
        return idx < len(self.keys) and self.keys[idx] == key

    def __getitem__(self, key):
        """返回 key 对应整条 seq(str)。CDS 用(序列短,可接受 decode)。"""
        idx = bisect_left(self.keys, key)
        if idx >= len(self.keys) or self.keys[idx] != key:
            raise KeyError(key)
        s = int(self.offsets[idx])
        e = int(self.offsets[idx + 1])
        return self.shm.buf[s:e].tobytes().decode('ascii')

    def getbase(self, key, pos):
        """genome_fa[key][pos], 复刻原版 dict[key][pos] 语义(含 Python 负索引)。"""
        idx = bisect_left(self.keys, key)
        if idx >= len(self.keys) or self.keys[idx] != key:
            return '-'
        s = int(self.offsets[idx])
        seqlen = int(self.offsets[idx + 1]) - s
        # 复刻 Python 负索引: pos<0 时 pos+=seqlen (对应原版 seq[pos])
        if pos < 0:
            pos += seqlen
        if pos < 0 or pos >= seqlen:
            return '-'  # 越界(对应原版 IndexError → except '-')
        return chr(self.shm.buf[s + pos])


def build_seq_store(d):
    """主进程: dict[key]=str_seq → (SharedMemory, offsets, keys)。序列拼 ASCII bytes 放 shm。"""
    keys = sorted(d.keys())
    n = len(keys)
    offsets = np.zeros(n + 1, dtype=np.int64)
    parts = []
    total = 0
    for i, k in enumerate(keys):
        b = d[k].encode('ascii')
        parts.append(b)
        total += len(b)
        offsets[i + 1] = total
    concat = b''.join(parts)
    shm = shared_memory.SharedMemory(create=True, size=len(concat))
    shm.buf[:len(concat)] = concat
    return shm, offsets, keys


def init_worker_shm(cds1_nm, cds2_nm, g1_nm, g2_nm):
    """子进程: attach 4 个 SharedMemory(fork 不一定可靠继承 mmap, 用 name attach 最稳)。
    offsets/keys 已 fork 全局继承。"""
    global _spe1_cds, _spe2_cds, _spe1_genome, _spe2_genome
    _spe1_cds = SeqStore(shared_memory.SharedMemory(name=cds1_nm), _cds1_offsets, _cds1_keys)
    _spe2_cds = SeqStore(shared_memory.SharedMemory(name=cds2_nm), _cds2_offsets, _cds2_keys)
    _spe1_genome = SeqStore(shared_memory.SharedMemory(name=g1_nm), _g1_offsets, _g1_keys)
    _spe2_genome = SeqStore(shared_memory.SharedMemory(name=g2_nm), _g2_offsets, _g2_keys)


# ── GFF 解析 ──
def extract_gff_info(gff_file):
    strand_dict = {}
    chr_dict = {}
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
            if feat_type == 'mRNA':
                gene_id = attrs.split(';')[0].split('=')[1]
                strand_dict[gene_id] = parts[6]
                chr_dict[gene_id] = parts[0]
            elif feat_type == 'CDS':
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


# ── 4D 位点 ──
RNA_SYNONYMOUS = {
    'F': [1, 1, 2], 'L': [2, 1, 4], 'I': [1, 1, 3], 'M': [1, 1, 1],
    'V': [1, 1, 4], 'S': [2, 2, 4], 'P': [1, 1, 4], 'T': [1, 1, 4],
    'A': [1, 1, 4], 'Y': [1, 1, 2], 'UAA': [1, 2, 2], 'UAG': [1, 2, 2],
    'H': [1, 1, 2], 'Q': [1, 1, 2], 'N': [1, 1, 2], 'K': [1, 1, 2],
    'D': [1, 1, 2], 'E': [1, 1, 2], 'C': [1, 1, 2], 'UGA': [1, 2, 2],
    'W': [1, 1, 1], 'R': [2, 1, 4], 'G': [1, 1, 4]
}

def dd_values_flat(base_list):
    result = []
    DASH3 = ['-', '-', '-']
    for item in base_list:
        result.extend(RNA_SYNONYMOUS.get(item, DASH3))
    return result


# ── CDS 密码子提取 ──
def extract_cds_batch(name_list, pos_list, cds_fa):
    """cds_fa 是 SeqStore, 兼容 __contains__/__getitem__。逻辑与原版一致。"""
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


# ── 坐标对齐 ──
def calc_genomic_positions(spe_name, spe_pos, spe_strand, spe_chr, genome_fa, cds_exons):
    """genome_fa 是 SeqStore。用 getbase 取碱基(不 decode 整染色体)。"""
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
    chr_pos = ['-'] * n
    chr_base = ['-'] * n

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
            j = bisect_right(cumlen, pos_val - 1)
            if j < len(lengths):
                offset = pos_val - (cumlen[j] - lengths[j]) - 1
                cp = starts[j] + offset
            else:
                cp = ends[-1] + (pos_val - cumlen[-1])
        else:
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
        chrom = spe_chr[i]
        if cp != '-' and cp is not None:
            try:
                chr_base[i] = genome_fa.getbase(chrom, cp - 1)
            except (IndexError, KeyError):
                pass
    return chr_pos, chr_base


# ── 处理一批基因对 ──
def process_chunk(args):
    chunk_id, pairs_chunk, spe1_prefix, spe2_prefix, outdir = args

    spe1_name = []
    spe1_pos = []
    spe1_base = []
    spe2_name = []
    spe2_pos = []
    spe2_base = []
    chr_of_spe1 = []
    chr_of_spe2 = []

    for cols in pairs_chunk:
        spe1_seq = cols[1]
        spe2_seq = cols[3]
        n = len(spe1_seq)
        spe1_gene = cols[0]
        spe2_gene = cols[2]

        spe1_name.extend([spe1_gene] * n)
        spe2_name.extend([spe2_gene] * n)
        spe1_base.extend(spe1_seq)
        spe2_base.extend(spe2_seq)

        chr1 = _spe1_chr_dict.get(spe1_gene, "NA")
        chr2 = _spe2_chr_dict.get(spe2_gene, "NA")
        chr_of_spe1.extend([chr1] * n)
        chr_of_spe2.extend([chr2] * n)

        p1, p2 = [], []
        c1, c2 = 1, 1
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

    # CDS 密码子
    seq_spe1_cds, pos_onspe1_cds = extract_cds_batch(spe1_name, spe1_pos, _spe1_cds)
    seq_spe2_cds, pos_onspe2_cds = extract_cds_batch(spe2_name, spe2_pos, _spe2_cds)

    # 4D
    spe1_d = dd_values_flat(spe1_base)
    spe2_d = dd_values_flat(spe2_base)

    # 3x 展开
    for lst in [spe2_name, spe1_name, spe1_pos, spe1_base, spe2_pos, spe2_base, chr_of_spe1, chr_of_spe2]:
        original = lst[:]
        lst.clear()
        for item in original:
            lst.append(item)
            lst.append(item)
            lst.append(item)

    # strand
    spe1_strand = [_spe1_strand_dict.get(n, "NA") for n in spe1_name]
    spe2_strand = [_spe2_strand_dict.get(n, "NA") for n in spe2_name]

    # 坐标
    spe1_chr_pos, spe1_chr_base = calc_genomic_positions(
        spe1_name, pos_onspe1_cds, spe1_strand, chr_of_spe1, _spe1_genome, _spe1_cds_exons)
    spe2_chr_pos, spe2_chr_base = calc_genomic_positions(
        spe2_name, pos_onspe2_cds, spe2_strand, chr_of_spe2, _spe2_genome, _spe2_cds_exons)

    # 写入临时文件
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
        f"{spe2_prefix}_4d": spe2_d,
    }

    tmp_file = f"{outdir}/topos_tmp_{chunk_id}.tsv"
    df = pd.DataFrame(result)
    df.to_csv(tmp_file, index=False, sep="\t", header=(chunk_id == 0))
    del df, result
    return (chunk_id, tmp_file, len(spe1_name))


def main():
    parser = argparse.ArgumentParser(description="shared_memory 版 topos 坐标对齐")
    parser.add_argument("aligned_tsv")
    parser.add_argument("gffA")
    parser.add_argument("gffB")
    parser.add_argument("result_tsv")
    parser.add_argument("spe1_prefix")
    parser.add_argument("spe2_prefix")
    parser.add_argument("outdir")
    parser.add_argument("--workers", type=int, default=12)
    args = parser.parse_args()

    outdir = os.path.abspath(args.outdir)

    # 加载 pickle(dict) → build_seq_store → SharedMemory
    print("加载 pickle → SharedMemory...")
    with open(os.path.join(outdir, f"{args.spe1_prefix}.tran.fa.pickle"), 'rb') as f:
        d = pickle.load(f)
    shm_cds1, _cds1_offsets_g, _cds1_keys_g = build_seq_store(d)
    del d
    with open(os.path.join(outdir, f"{args.spe2_prefix}.tran.fa.pickle"), 'rb') as f:
        d = pickle.load(f)
    shm_cds2, _cds2_offsets_g, _cds2_keys_g = build_seq_store(d)
    del d
    with open(os.path.join(outdir, f"{args.spe1_prefix}.genome.fa.pickle"), 'rb') as f:
        d = pickle.load(f)
    shm_g1, _g1_offsets_g, _g1_keys_g = build_seq_store(d)
    del d
    with open(os.path.join(outdir, f"{args.spe2_prefix}.genome.fa.pickle"), 'rb') as f:
        d = pickle.load(f)
    shm_g2, _g2_offsets_g, _g2_keys_g = build_seq_store(d)
    del d

    # 解析 GFF(小 dict)
    print("解析 GFF ...")
    global _spe1_strand_dict, _spe1_chr_dict, _spe1_cds_exons
    global _spe2_strand_dict, _spe2_chr_dict, _spe2_cds_exons
    global _cds1_offsets, _cds1_keys, _cds2_offsets, _cds2_keys
    global _g1_offsets, _g1_keys, _g2_offsets, _g2_keys
    _spe1_strand_dict, _spe1_chr_dict, _spe1_cds_exons = extract_gff_info(args.gffA)
    _spe2_strand_dict, _spe2_chr_dict, _spe2_cds_exons = extract_gff_info(args.gffB)
    # offsets/keys fork 全局(fork 后 COW 复制小)
    _cds1_offsets, _cds1_keys = _cds1_offsets_g, _cds1_keys_g
    _cds2_offsets, _cds2_keys = _cds2_offsets_g, _cds2_keys_g
    _g1_offsets, _g1_keys = _g1_offsets_g, _g1_keys_g
    _g2_offsets, _g2_keys = _g2_offsets_g, _g2_keys_g

    # 读取比对结果
    print("读取比对结果 ...")
    pairs = []
    with open(args.aligned_tsv, "r") as f:
        for line in f:
            cols = line.strip().split('\t')
            if len(cols) >= 4:
                pairs.append(cols)

    total_sites = sum(len(cols[1]) for cols in pairs)
    print(f"共 {len(pairs)} 个基因对, {total_sites} 个位点")

    # 分块
    num_workers = min(args.workers, len(pairs))
    chunk_size = max(1, len(pairs) // num_workers)
    chunks = []
    for i in range(0, len(pairs), chunk_size):
        chunk = pairs[i:i + chunk_size]
        chunk_id = i // chunk_size
        chunks.append((chunk_id, chunk, args.spe1_prefix, args.spe2_prefix, outdir))

    # 并行处理: init_worker attach SharedMemory(name 传 initargs), 数据真共享(mmap)
    print(f"并行处理 ({num_workers} workers, shared_memory)...")
    try:
        with Pool(num_workers, initializer=init_worker_shm,
                  initargs=(shm_cds1.name, shm_cds2.name, shm_g1.name, shm_g2.name)) as pool:
            results = pool.map(process_chunk, chunks)
    finally:
        # 清理 SharedMemory
        for shm in (shm_cds1, shm_cds2, shm_g1, shm_g2):
            try:
                shm.close()
                shm.unlink()
            except Exception:
                pass

    # 合并结果
    print("合并结果...")
    results.sort(key=lambda x: x[0])
    with open(args.result_tsv, 'w') as out:
        for i, (chunk_id, tmp_file, site_count) in enumerate(results):
            with open(tmp_file) as fin:
                if i > 0:
                    fin.readline()  # 跳过后续文件的 header
                out.write(fin.read())
            os.unlink(tmp_file)

    total = sum(r[2] for r in results)
    print(f"完成！共 {total} 个位点，结果已保存至 {args.result_tsv}")


if __name__ == "__main__":
    main()
