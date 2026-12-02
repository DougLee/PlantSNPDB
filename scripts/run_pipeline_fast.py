#!/usr/bin/env python3
"""
一键式同源基因比对与坐标对齐流程（加速版）
基于 run_pipeline.py 修改：
  - BLASTp 支持多线程 (-num_threads)
  - toseq_table.sh 支持并行拆分
"""

import argparse
import subprocess
import sys
import os
import _pickle as pickle
from pathlib import Path
from math import ceil
from Bio import SeqIO
import pandas as pd

# ------------------ 辅助函数 ------------------
def check_tool(cmd):
    if subprocess.run(f"which {cmd}", shell=True, capture_output=True).returncode != 0:
        sys.exit(f"错误：未找到 {cmd}，请先安装并加入PATH")

def check_script(script_path):
    p = Path(script_path)
    if not p.exists():
        sys.exit(f"错误：脚本 {script_path} 不存在")
    if not os.access(script_path, os.X_OK):
        sys.exit(f"错误：脚本 {script_path} 不可执行，请运行 chmod +x")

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

def run_blastp(query, subject, out_file, evalue=1e-5, max_target_seqs=5, num_threads=16):
    print(f"运行 BLASTp ({num_threads} 线程)...")
    blast_tmp = Path(out_file).parent / "blast_out.tmp"
    if not Path(f"{subject}.db.phr").exists():
        subprocess.run(f"makeblastdb -in {subject} -dbtype prot -out {subject}.db", shell=True, check=True)
    cmd = (f"blastp -query {query} -db {subject}.db -outfmt 6 -evalue {evalue} "
           f"-max_target_seqs {max_target_seqs} -num_threads {num_threads} -out {blast_tmp}")
    subprocess.run(cmd, shell=True, check=True)
    with open(blast_tmp) as fin, open(out_file, "w") as fout:
        for line in fin:
            cols = line.strip().split("\t")
            qid, sid = cols[0], cols[1]
            fout.write(f"{qid}\t{sid}\n")
    blast_tmp.unlink(missing_ok=True)
    os.remove(f"{subject}.db.phr")
    os.remove(f"{subject}.db.pin")
    os.remove(f"{subject}.db.psq")
    print(f"BLAST结果已保存至 {out_file}")

def run_gffread(gff, genome, output_fasta, seq_type="cds"):
    print(f"使用 gffread 提取 {seq_type} 序列: {output_fasta}")
    if seq_type == "cds":
        cmd = f"gffread -w {output_fasta} -g {genome} {gff}"
    elif seq_type == "protein":
        cmd = f"gffread -y {output_fasta} -g {genome} {gff}"
    else:
        sys.exit(f"不支持的序列类型: {seq_type}")
    subprocess.run(cmd, shell=True, check=True)
    if not Path(output_fasta).exists():
        sys.exit(f"gffread 未能生成 {output_fasta}")
    print(f"已生成: {output_fasta}")

def run_toseq_parallel(toseq_script, gene_relation, proteinA, proteinB, output_prefix, num_procs=8):
    """并行化 toseq_table.sh：拆分 gene pairs，多进程同时跑 muscle，最后合并"""
    print(f"运行 toseq_table.sh ({num_procs} 并行)...")

    # 读取所有 gene pairs
    with open(gene_relation) as f:
        pairs = [line.strip() for line in f if line.strip() and not line.startswith('#')]
    total = len(pairs)
    print(f"共 {total} 个基因对，拆分为 {num_procs} 份")

    if total == 0:
        sys.exit("错误：无基因对可处理")

    # 拆分成 N 份
    chunk_size = ceil(total / num_procs)
    tmp_dir = Path(f"{output_prefix}_tmp")
    tmp_dir.mkdir(parents=True, exist_ok=True)

    chunk_files = []
    for i in range(num_procs):
        chunk = pairs[i * chunk_size : (i + 1) * chunk_size]
        if not chunk:
            break
        chunk_file = tmp_dir / f"chunk_{i:03d}.txt"
        with open(chunk_file, "w") as f:
            f.write("\n".join(chunk) + "\n")
        chunk_files.append((chunk_file, tmp_dir / f"result_{i:03d}"))

    # 并行执行
    procs = []
    for chunk_file, result_file in chunk_files:
        cmd = ["bash", toseq_script, str(chunk_file), proteinA, proteinB, str(result_file)]
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        procs.append((p, result_file))

    # 等待全部完成
    failed = []
    for p, result_file in procs:
        rc = p.wait()
        if rc != 0:
            stderr = p.stderr.read().decode()
            print(f"[WARN] 子进程失败: {stderr[:200]}")
            failed.append(result_file)

    if len(failed) == len(chunk_files):
        sys.exit("错误：所有子进程均失败")

    # 合并结果（toseq_table.sh 输出为 {prefix}_aligned.tsv）
    output_tsv = f"{output_prefix}_aligned.tsv"
    with open(output_tsv, "w") as out:
        for _, result_prefix in chunk_files:
            actual_result = Path(f"{result_prefix}_aligned.tsv")
            if actual_result.exists():
                with open(actual_result) as fin:
                    out.write(fin.read())

    # 清理临时文件
    for chunk_file, result_prefix in chunk_files:
        chunk_file.unlink(missing_ok=True)
        actual_result = Path(f"{result_prefix}_aligned.tsv")
        actual_result.unlink(missing_ok=True)
    try:
        tmp_dir.rmdir()
    except OSError:
        pass

    kept = total
    print(f"并行比对完成，共处理 {total} 个基因对，结果已保存至 {output_tsv}")
    return output_tsv

# ------------------ 主流程 ------------------
def main():
    parser = argparse.ArgumentParser(description="同源基因比对与坐标对齐一键流程（加速版）")
    parser.add_argument("--speciesA_name", required=True)
    parser.add_argument("--speciesB_name", required=True)
    parser.add_argument("--gffA", required=True)
    parser.add_argument("--gffB", required=True)
    parser.add_argument("--genomeA", help="物种A的基因组序列文件")
    parser.add_argument("--genomeB", help="物种B的基因组序列文件")
    parser.add_argument("--proteinA")
    parser.add_argument("--proteinB")
    parser.add_argument("--cdsA")
    parser.add_argument("--cdsB")
    parser.add_argument("--blast_evalue", type=float, default=1e-5)
    parser.add_argument("--blast_max_seqs", type=int, default=5)
    parser.add_argument("--blast_threads", type=int, default=16, help="BLASTp 线程数")
    parser.add_argument("--toseq_procs", type=int, default=8, help="muscle 比对并行数")
    parser.add_argument("--toseq_script", default="toseq_table.sh")
    parser.add_argument("--align_script", default="topos_algn.py")
    parser.add_argument("--outdir", default=".")
    parser.add_argument("--dry_run", action="store_true")
    args = parser.parse_args()

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    check_tool("blastp")
    check_tool("gffread")
    check_tool("muscle")
    check_script(args.toseq_script)
    check_script(args.align_script)

    # 1. 蛋白质和CDS（如未提供则自动提取）
    proteinA = args.proteinA
    cdsA = args.cdsA
    if not proteinA:
        proteinA = str(outdir / f"{args.speciesA_name}.aa.fa")
        if not args.dry_run:
            run_gffread(args.gffA, args.genomeA, proteinA, seq_type="protein")
    if not cdsA:
        cdsA = str(outdir / f"{args.speciesA_name}.tran.fa")
        if not args.dry_run:
            run_gffread(args.gffA, args.genomeA, cdsA, seq_type="cds")

    proteinB = args.proteinB
    cdsB = args.cdsB
    if not proteinB:
        proteinB = str(outdir / f"{args.speciesB_name}.aa.fa")
        if not args.dry_run:
            run_gffread(args.gffB, args.genomeB, proteinB, seq_type="protein")
    if not cdsB:
        cdsB = str(outdir / f"{args.speciesB_name}.tran.fa")
        if not args.dry_run:
            run_gffread(args.gffB, args.genomeB, cdsB, seq_type="cds")

    for f in [proteinA, cdsA, proteinB, cdsB]:
        if not Path(f).exists():
            sys.exit(f"错误：序列文件 {f} 不存在且无法自动生成")

    # 2. 预处理 GFF：去除空行，确保 topos_algn.py 不报错
    import tempfile, shutil
    clean_dir = Path(outdir) / "cleaned_gff"
    clean_dir.mkdir(parents=True, exist_ok=True)

    def clean_gff(gff_path):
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

    gffA_clean = clean_gff(args.gffA)
    gffB_clean = clean_gff(args.gffB)

    # 3. Pickle 缓存
    pickle_cdsA = f"{cdsA}.pickle"
    pickle_cdsB = f"{cdsB}.pickle"
    pickle_genomeA = f"{args.genomeA}.pickle"
    pickle_genomeB = f"{args.genomeB}.pickle"

    if not args.dry_run:
        ensure_pickle(cdsA, pickle_cdsA)
        ensure_pickle(cdsB, pickle_cdsB)
        ensure_pickle(args.genomeA, pickle_genomeA)
        ensure_pickle(args.genomeB, pickle_genomeB)
    else:
        print("[DRY RUN] 将生成pickle文件")

    # 3. BLASTp（多线程）
    gene_relation = outdir / "gene.relation.txt"
    if not args.dry_run:
        run_blastp(args.proteinA, args.proteinB, str(gene_relation),
                   evalue=args.blast_evalue, max_target_seqs=args.blast_max_seqs,
                   num_threads=args.blast_threads)
    else:
        print(f"[DRY RUN] 将运行 blastp ({args.blast_threads} 线程)")

    # 4. 并行 muscle 比对
    seq_table_prefix = outdir / "seq.table"
    aligned_tsv = outdir / "seq.table_aligned.tsv"
    if not args.dry_run:
        result = run_toseq_parallel(args.toseq_script, str(gene_relation),
                                    args.proteinA, args.proteinB,
                                    str(seq_table_prefix), num_procs=args.toseq_procs)
        if not Path(result).exists():
            sys.exit(f"错误：并行比对未生成 {result}")
    else:
        print(f"[DRY RUN] 将并行运行 toseq_table.sh ({args.toseq_procs} 进程)")

    # 6. 坐标对齐（优先使用优化版）
    topos_script = args.align_script
    # 检查多个位置
    for candidate in [
        Path(args.align_script).parent / "202605" / "topos_algn_fast.py",
        Path(args.align_script).parent / "topos_algn_fast.py",
        Path(__file__).parent / "topos_algn_fast.py",
    ]:
        if candidate.exists():
            topos_script = str(candidate)
            print(f"使用优化版 topos_algn: {topos_script}")
            break

    result_tsv = outdir / "result.tsv"
    align_cmd = [
        "python", topos_script,
        str(aligned_tsv),
        gffA_clean, gffB_clean,
        str(result_tsv),
        args.speciesA_name, args.speciesB_name,
        str(outdir)
    ]

    if not args.dry_run:
        print("运行坐标对齐 ...")
        subprocess.run(align_cmd, check=True)
        print(f"流程完成！最终结果: {result_tsv}")
    else:
        print(f"[DRY RUN] 将运行: {' '.join(align_cmd)}")

if __name__ == "__main__":
    main()
