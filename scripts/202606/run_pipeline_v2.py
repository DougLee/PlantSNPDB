#!/usr/bin/env python3
"""
优化版同源基因比对与坐标对齐流程
用 MMseqs2 替代 BLASTp + MUSCLE，用并行 topos 替代单线程 topos
"""

import argparse
import subprocess
import sys
import os
import _pickle as pickle
from pathlib import Path
from Bio import SeqIO


def check_tool(cmd):
    if subprocess.run(f"which {cmd}", shell=True, capture_output=True).returncode != 0:
        sys.exit(f"错误：未找到 {cmd}")


def make_pickle(fasta_file, pickle_file):
    print(f"生成 pickle: {pickle_file}")
    seq_dict = {rec.id: str(rec.seq) for rec in SeqIO.parse(fasta_file, "fasta")}
    with open(pickle_file, "wb") as f:
        pickle.dump(seq_dict, f)


def ensure_pickle(fasta_path, pickle_path):
    if not Path(pickle_path).exists() or Path(fasta_path).stat().st_mtime > Path(pickle_path).stat().st_mtime:
        make_pickle(fasta_path, pickle_path)
    else:
        print(f"pickle已存在且为最新: {pickle_path}")


def clean_gff(outdir, gff_path):
    clean_dir = Path(outdir) / "cleaned_gff"
    clean_dir.mkdir(parents=True, exist_ok=True)
    dst = clean_dir / Path(gff_path).name
    if not dst.exists():
        with open(gff_path) as fin, open(dst, "w") as fout:
            for line in fin:
                stripped = line.strip()
                if stripped == "" or stripped.startswith("#"):
                    if stripped.startswith("#"):
                        fout.write(line)
                    continue
                cols = line.split("\t")
                if len(cols) >= 9:
                    fout.write(line)
        print(f"GFF 清洗完成: {dst}")
    return str(dst)


def run_mmseqs2(mmseqs_db_dir, speciesA, speciesB, outdir, threads, evalue, max_seqs):
    """用 MMseqs2 替代 BLASTp + MUSCLE，一次产出 gene.relation.txt 和 aligned.tsv"""
    query_db = str(Path(mmseqs_db_dir) / f"{speciesA}_db")
    target_db = str(Path(mmseqs_db_dir) / f"{speciesB}_db")
    result_db = str(Path(outdir) / "mmseqs2_result")
    tmp_dir = str(Path(outdir) / "mmseqs2_tmp")

    # search
    print(f"运行 MMseqs2 search ({threads} 线程)...")
    subprocess.run([
        "mmseqs", "search", query_db, target_db, result_db, tmp_dir,
        "-a",
        "-s", "5.7",
        "-e", str(evalue),
        "--max-seqs", str(max_seqs),
        "--max-accept", str(max_seqs),
        "-c", "0.8",
        "--threads", str(threads),
        "--split-memory-limit", "80G",
    ], check=True)

    # gene.relation.txt
    gene_relation = str(Path(outdir) / "gene.relation.txt")
    print("提取基因对...")
    subprocess.run([
        "mmseqs", "convertalis", query_db, target_db, result_db, gene_relation,
        "--format-output", "query,target",
    ], check=True)

    # 统计
    with open(gene_relation) as f:
        pair_count = sum(1 for _ in f)
    print(f"找到 {pair_count} 个同源基因对")

    # seq.table_aligned.tsv
    aligned_tsv = str(Path(outdir) / "seq.table_aligned.tsv")
    print("提取比对序列...")
    subprocess.run([
        "mmseqs", "convertalis", query_db, target_db, result_db, aligned_tsv,
        "--format-output", "query,qaln,target,taln",
    ], check=True)

    # 清理临时文件
    import shutil
    shutil.rmtree(tmp_dir, ignore_errors=True)
    for ext in [".dbtype", ".index", "_h", "_l", ".0", ".1"]:
        p = Path(result_db + ext)
        if p.exists():
            p.unlink()

    return gene_relation, aligned_tsv, pair_count


def run_topos_parallel(topos_script, aligned_tsv, gffA, gffB, result_tsv,
                       speciesA, speciesB, outdir, workers):
    """运行并行版 topos"""
    print(f"运行坐标对齐 ({workers} workers)...")
    cmd = [
        "python", topos_script,
        aligned_tsv, gffA, gffB,
        str(result_tsv),
        speciesA, speciesB,
        str(outdir),
        "--workers", str(workers),
    ]
    subprocess.run(cmd, check=True)


def main():
    parser = argparse.ArgumentParser(description="优化版同源基因比对流程 (MMseqs2 + 并行topos)")
    parser.add_argument("--speciesA_name", required=True)
    parser.add_argument("--speciesB_name", required=True)
    parser.add_argument("--gffA", required=True)
    parser.add_argument("--gffB", required=True)
    parser.add_argument("--genomeA", required=True)
    parser.add_argument("--genomeB", required=True)
    parser.add_argument("--proteinA")
    parser.add_argument("--proteinB")
    parser.add_argument("--cdsA")
    parser.add_argument("--cdsB")
    parser.add_argument("--mmseqs_db_dir", required=True)
    parser.add_argument("--mmseqs_threads", type=int, default=16)
    parser.add_argument("--mmseqs_evalue", type=float, default=1e-5)
    parser.add_argument("--mmseqs_max_seqs", type=int, default=5)
    parser.add_argument("--topos_workers", type=int, default=12)
    parser.add_argument("--outdir", default=".")
    parser.add_argument("--dry_run", action="store_true")
    args = parser.parse_args()

    outdir = Path(args.outdir).resolve()
    outdir.mkdir(parents=True, exist_ok=True)

    check_tool("mmseqs")

    # 1. GFF 清洗
    gffA_clean = clean_gff(outdir, args.gffA)
    gffB_clean = clean_gff(outdir, args.gffB)

    # 2. Pickle 缓存
    cdsA = args.cdsA or str(outdir / f"{args.speciesA_name}.tran.fa")
    cdsB = args.cdsB or str(outdir / f"{args.speciesB_name}.tran.fa")
    pickle_cdsA = f"{cdsA}.pickle"
    pickle_cdsB = f"{cdsB}.pickle"
    pickle_genomeA = f"{args.genomeA}.pickle"
    pickle_genomeB = f"{args.genomeB}.pickle"

    if not args.dry_run:
        ensure_pickle(cdsA, pickle_cdsA)
        ensure_pickle(cdsB, pickle_cdsB)
        ensure_pickle(args.genomeA, pickle_genomeA)
        ensure_pickle(args.genomeB, pickle_genomeB)

        # 软链接到 outdir (供 topos 查找)
        for src, name in [
            (pickle_cdsA, f"{args.speciesA_name}.tran.fa.pickle"),
            (pickle_cdsB, f"{args.speciesB_name}.tran.fa.pickle"),
            (pickle_genomeA, f"{args.speciesA_name}.genome.fa.pickle"),
            (pickle_genomeB, f"{args.speciesB_name}.genome.fa.pickle"),
        ]:
            dst = outdir / name
            if not dst.exists() and os.path.exists(src):
                os.symlink(os.path.abspath(src), str(dst))

    # 3. MMseqs2 (替代 BLAST + MUSCLE)
    if not args.dry_run:
        gene_relation, aligned_tsv, pair_count = run_mmseqs2(
            args.mmseqs_db_dir, args.speciesA_name, args.speciesB_name,
            outdir, args.mmseqs_threads, args.mmseqs_evalue, args.mmseqs_max_seqs)
        if pair_count == 0:
            print("警告：未找到同源基因对，跳过 topos")
            return
    else:
        print(f"[DRY RUN] 将运行 MMseqs2 ({args.mmseqs_threads} 线程)")
        print(f"[DRY RUN] 将运行 topos ({args.topos_workers} workers)")

    # 4. topos (并行版)
    topos_script = str(Path(__file__).parent / "topos_algn_parallel.py")
    result_tsv = outdir / "result.tsv"

    if not args.dry_run:
        run_topos_parallel(topos_script, aligned_tsv, gffA_clean, gffB_clean,
                           result_tsv, args.speciesA_name, args.speciesB_name,
                           outdir, args.topos_workers)
        print(f"流程完成！最终结果: {result_tsv}")


if __name__ == "__main__":
    main()
