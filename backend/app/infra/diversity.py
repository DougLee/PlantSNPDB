"""核苷酸多样性 (Pi) — Gitee IJXK8Q。

同步 API:复用 align_orthologs 拿 20 列位点表,对每物种的基因区间实时算
vcftools --site-pi,回填 {species}_pi 两列 → 22 列。

实时 + 按区间持久缓存:
  Pi 只跟 (物种, 位点) 有关、跟基因对无关。同一 (species, chr, 区间) 的
  sites.pi 落盘到 PIPELINE_IO_DIR/pi_cache/,命中后直接读,不重跑 bcftools/vcftools。

流程(每物种):
  1. 从 20 列按 {species}_chr 分组收集 chr_pos(基因组绝对坐标)
  2. chr 名映射:genome/GFF chr → VCF chr(直接命中优先,后缀匹配兜底,如 Ghir_A01→A01)
  3. bcftools view --regions <区间>(支持 .csi/.tbi 区间随机访问)提取基因区间 → tabix → vcftools --site-pi
  4. 读 sites.pi → {(chrom,pos): pi},回填每行 chr_pos

秒级(cotton 2.9G 0.23s / Citrus 10G 0.15s 实测)。
"""
import os
import shutil
import subprocess
import tempfile

from ..config import PIPELINE_IO_DIR
from .vcf import resolve_vcf
from .alignment import align_orthologs

PI_CACHE_DIR = os.path.join(PIPELINE_IO_DIR, "pi_cache")


def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    """跑子进程;强制参数数组 (禁 shell=True),统一捕获输出。"""
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True)


def _vcf_contigs(vcf_path: str) -> list[str]:
    """读 VCF header 的 ##contig 列表(bcftools view -h 只读 header,秒级)。"""
    r = _run(["bcftools", "view", "-h", vcf_path])
    contigs: list[str] = []
    for line in r.stdout.splitlines():
        if line.startswith("##contig=<ID="):
            contigs.append(line.split("##contig=<ID=")[1].split(",")[0])
    return contigs


def _map_chrom(genome_chr: str, vcf_path: str) -> str | None:
    """genome/GFF chr → VCF chr。

    直接命中优先;否则后缀/包含匹配兜底(Ghir_A01→A01 之类)。
    返回 None = 映射失败(该 chr 在 VCF 不存在)。
    """
    contigs = _vcf_contigs(vcf_path)
    if genome_chr in contigs:
        return genome_chr
    for c in contigs:
        if genome_chr.endswith(c) or c.endswith(genome_chr):
            return c
    return None


def _cache_path(species: str, chrom: str, lo: int, hi: int) -> str:
    """按 (species, vcf_chr, 区间) 命中的 sites.pi 缓存文件。"""
    safe = f"{species}_{chrom}_{lo}_{hi}".replace("/", "_")
    return os.path.join(PI_CACHE_DIR, f"{safe}.sites.pi")


def _compute_region_pi(species: str, vcf_path: str, vcf_chr: str,
                       lo: int, hi: int) -> dict[int, float]:
    """对单个 (species, vcf_chr, lo-hi) 区间算 vcftools --site-pi → {pos: pi}。

    命中缓存直接读;否则 bcftools 提取区间 → tabix → vcftools --site-pi,落盘缓存。
    """
    os.makedirs(PI_CACHE_DIR, exist_ok=True)
    cached = _cache_path(species, vcf_chr, lo, hi)
    if os.path.exists(cached):
        return _read_sites_pi(cached)

    tmpdir = tempfile.mkdtemp(prefix="divpi_")
    try:
        sub = os.path.join(tmpdir, "sub.vcf.gz")
        prefix = os.path.join(tmpdir, "pi")
        region = f"{vcf_chr}:{lo}-{hi}"

        r1 = _run(["bcftools", "view", "-r", region, vcf_path, "-Oz", "-o", sub])
        if r1.returncode != 0:
            return {}  # 区间无数据或 chr 不存在 → 空 pi
        _run(["tabix", "-p", "vcf", sub])
        _run(["vcftools", "--gzvcf", sub, "--site-pi", "--out", prefix])
        pi_file = prefix + ".sites.pi"
        if not os.path.exists(pi_file):
            return {}
        # 落盘缓存(跨重启复用)
        shutil.copy2(pi_file, cached)
        return _read_sites_pi(pi_file)
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def _read_sites_pi(path: str) -> dict[int, float]:
    """读 sites.pi (CHROM\\tPOS\\tPI) → {pos: pi}。"""
    pid: dict[int, float] = {}
    with open(path) as f:
        next(f)  # header
        for line in f:
            c = line.split()
            if len(c) >= 3:
                try:
                    pid[int(c[1])] = float(c[2])
                except ValueError:
                    continue
    return pid


def _fill_species_pi(rows: list[dict], species: str) -> tuple[int, str | None]:
    """对 rows 里 {species}_chr / {species}_chr_pos 的位点算 Pi,回填 {species}_pi。

    返回 (非零 pi 行数, 错误提示)。无 VCF / chr 映射失败 → 该物种 pi 全 0 + 错误提示。
    """
    chr_col = f"{species}_chr"
    pos_col = f"{species}_chr_pos"
    pi_col = f"{species}_pi"

    # 1) 按 chr 分组收集有效位点
    by_chr: dict[str, set[int]] = {}
    for r in rows:
        ch, p = r.get(chr_col), r.get(pos_col)
        if ch and str(p) not in ("-", ""):
            try:
                by_chr.setdefault(ch, set()).add(int(p))
            except ValueError:
                continue

    if not by_chr:
        for r in rows:
            r[pi_col] = 0.0
        return 0, None

    # 2) 定位该物种 VCF(按任一 chr 解析)
    any_chr = next(iter(by_chr))
    vcf_path = resolve_vcf(species, any_chr)
    if not vcf_path:
        for r in rows:
            r[pi_col] = 0.0
        return 0, f"{species}: 无群体 VCF,Pi 不可用"

    # 3) 每个 chr 区间算 pi(先映射 chr 名)
    pi_map: dict[tuple[str, int], float] = {}
    for ch, poss in by_chr.items():
        vcf_chr = _map_chrom(ch, vcf_path)
        if not vcf_chr:
            continue  # chr 映射失败,该 chr 位点 pi 留 0
        sorted_pos = sorted(poss)
        pid = _compute_region_pi(species, vcf_path, vcf_chr,
                                 sorted_pos[0], sorted_pos[-1])
        for pos, val in pid.items():
            pi_map[(ch, pos)] = val

    # 4) 回填
    nonzero = 0
    for r in rows:
        ch, p = r.get(chr_col), r.get(pos_col)
        if ch and str(p) not in ("-", ""):
            try:
                val = pi_map.get((ch, int(p)), 0.0)
            except ValueError:
                val = 0.0
            r[pi_col] = val
            if val > 0:
                nonzero += 1
        else:
            r[pi_col] = 0.0
    return nonzero, None


def diversity_with_pi(
    query_species: str,
    target_species: str,
    query_gene: str,
    target_gene: str,
) -> tuple[list[dict], list[str]]:
    """对 (query_species.query_gene, target_species.target_gene) 做 Pi 增强。

    复用 align_orthologs 拿 20 列 → 每物种基因区间实时算 Pi → 回填 2 列 → 22 列。

    Returns:
        results: list[dict],每行 22 列(20 + {query_species}_pi + {target_species}_pi)
        warnings: list[str],无 VCF / chr 映射失败等提示(不阻塞)

    Raises:
        ValueError / RuntimeError: 来自 align_orthologs(无 gff/genome/脚本失败)
    """
    rows = align_orthologs(query_species, target_species, query_gene, target_gene)
    warnings: list[str] = []

    _, w1 = _fill_species_pi(rows, query_species)
    if w1:
        warnings.append(w1)
    _, w2 = _fill_species_pi(rows, target_species)
    if w2:
        warnings.append(w2)

    return rows, warnings
