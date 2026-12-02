"""序列比对 (Gitee IJX3XV)。

同步 API:前端从 ortholog 接口拿到最佳同源对 (query_gene/target_gene) 后,
直接传入本模块跑 align_coords_from_blast.py (Bio.Align 比对 + 坐标映射),
返回 20 列对齐结果。

不再内部跑 MMseqs2:query_gene/target_gene 由调用方(前端/路由)从 ortholog
结果中选出后直接传入,避免与 /api/ortholog 重复跑 MMseqs2。
gff/genome 取库内 ($DATA_DIR/{sp}/{sp}.gff + {sp}.fa, cotton 用
0X_ZM113 特殊命名, glob 兜底),不要求用户上传。
"""
import glob
import os
import shutil
import subprocess
import sys
import tempfile

from ..config import DATA_DIR

# align_coords_from_blast.py 路径 (仓库内 scripts/)
_REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
ALIGN_SCRIPT = os.path.join(_REPO, "scripts", "align_coords_from_blast.py")


def _run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    """跑子进程;强制参数数组 (禁 shell=True),统一捕获输出。"""
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, **kw)


def find_genome(species: str) -> str | None:
    """物种基因组 FASTA 路径。

    先按标准 {sp}.fa, 再 glob (*.genome*.fa / *.fa), cotton 0X_ZM113 命名也能命中。
    """
    sp_dir = os.path.join(DATA_DIR, species)
    std = os.path.join(sp_dir, f"{species}.fa")
    if os.path.exists(std):
        return std
    for pat in ("*genome*.fa", "*genome*.fasta", "*.fa"):
        matches = glob.glob(os.path.join(sp_dir, pat))
        if matches:
            return matches[0]
    return None


def find_gff(species: str) -> str | None:
    """物种 GFF3 路径 (标准 {sp}.gff 优先, glob 兜底)。"""
    sp_dir = os.path.join(DATA_DIR, species)
    for pat in (f"{species}.gff", f"{species}.gff3", "*.genome.gff", "*.gff", "*.gff3"):
        matches = glob.glob(os.path.join(sp_dir, pat))
        if matches:
            return matches[0]
    return None


def align_orthologs(
    query_species: str,
    target_species: str,
    query_gene: str,
    target_gene: str,
) -> list[dict]:
    """对 (query_species.query_gene, target_species.target_gene) 做密码子级比对。

    不再内部跑 MMseqs2:最佳同源对 (query_gene/target_gene) 由调用方从 ortholog
    结果中选出后直接传入。本函数只负责定位 gff/genome、写占位 result.blast、
    调 align_coords_from_blast.py、解析 20 列输出。

    步骤:
      1. 定位 gffA/gffB/genomeA/genomeB (原版脚本动态拼 CDS,不需单独 cds 文件)
      2. 写临时 result.blast (6 列带表头 + 1 行占位值)
         —— 占位值 (evalue=0, pident=100, alnlen=0, qcov=1):align_coords 不用
         这些算坐标,只用 query/target 基因 id 定位 gff/genome
      3. subprocess 调 align_coords_from_blast.py (参数数组, sys.executable)
      4. 解析 out.tsv (20 列) → list[dict]

    Args:
        query_species: 物种 A (query 侧)
        target_species: 物种 B (target 侧)
        query_gene: 物种 A 的基因 id (由前端从 ortholog 最佳对取出)
        target_gene: 物种 B 的基因 id (由前端从 ortholog 最佳对取出)

    Returns:
        results: list[dict],每行 20 列, key 形如 {species}_gene 等。
        不再返回 best_pair (由前端从 ortholog 拿)。

    Raises:
        ValueError: 无 gff/genome / 脚本缺失 / 输入不存在
        RuntimeError: 子进程失败 (脚本崩溃)
    """
    # 1) 定位库内文件 (query=A, target=B)。原版脚本动态拼 CDS,只要 gff+genome
    gff_a = find_gff(query_species)
    gff_b = find_gff(target_species)
    genome_a = find_genome(query_species)
    genome_b = find_genome(target_species)

    missing = []
    if not gff_a:
        missing.append(f"gffA({query_species})")
    if not gff_b:
        missing.append(f"gffB({target_species})")
    if not genome_a:
        missing.append(f"genomeA({query_species})")
    if not genome_b:
        missing.append(f"genomeB({target_species})")
    if missing:
        raise ValueError(f"缺少比对所需库文件：{', '.join(missing)}")

    # 脚本存在性
    if not os.path.exists(ALIGN_SCRIPT):
        raise ValueError(f"align_coords_from_blast.py 不存在：{ALIGN_SCRIPT}")

    tmpdir = tempfile.mkdtemp(prefix="align_orth_")
    try:
        # 2) 写 result.blast (6 列带表头 + 1 行占位值)
        #    align_coords 只用 query/target 基因 id 定位 gff/genome,
        #    evalue/pident/alnlen/qcov 不参与坐标计算,给占位值即可。
        result_blast = os.path.join(tmpdir, "result.blast")
        with open(result_blast, "w") as f:
            f.write("query\ttarget\tevalue\tpident\talnlen\tqcov\n")
            f.write(
                f"{query_gene}\t{target_gene}\t0\t100\t0\t1\n"
            )

        out_tsv = os.path.join(tmpdir, "out.tsv")

        # 3) subprocess 调脚本 (参数数组,禁 shell=True,用 sys.executable)
        cmd = [
            sys.executable, ALIGN_SCRIPT,
            "-i", result_blast,
            "--gffA", gff_a,
            "--gffB", gff_b,
            "--genomeA", genome_a,
            "--genomeB", genome_b,
            "--speciesA_name", query_species,
            "--speciesB_name", target_species,
            "-o", out_tsv,
        ]
        p = _run(cmd)
        if p.returncode != 0:
            raise RuntimeError(
                f"align_coords_from_blast.py 失败 (rc={p.returncode})：{p.stderr.strip()}"
            )
        if not os.path.exists(out_tsv):
            raise RuntimeError("align_coords_from_blast.py 未产出 out.tsv")

        # 4) 解析 20 列 out.tsv → list[dict]
        results: list[dict] = []
        with open(out_tsv) as f:
            header = f.readline().rstrip("\n").split("\t")
            for line in f:
                line = line.rstrip("\n")
                if not line:
                    continue
                cols = line.split("\t")
                if len(cols) != len(header):
                    continue
                results.append(dict(zip(header, cols)))

        return results
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
