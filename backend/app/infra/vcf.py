"""VCF resolution + genotype/snp extraction.

Wraps bcftools (uses .tbi/.csi index) with a pure-Python fallback. Migrated
from main.py verbatim — slice #4 will switch genotypes to bcftools index too.
"""
import gzip
import os
import glob
import subprocess
import time
from ..config import DATA_DIR
from . import cache


def find_vcfs(species_id: str) -> list[str]:
    """Find all VCF files for a species. Prefer vcf/ subdir, fallback to root."""
    species_dir = os.path.join(DATA_DIR, species_id)
    vcf_dir = os.path.join(species_dir, "vcf")
    if os.path.isdir(vcf_dir):
        return sorted(glob.glob(os.path.join(vcf_dir, "*.vcf.gz")))
    return sorted(glob.glob(os.path.join(species_dir, "*.vcf.gz")))


def _build_chrom_map(species_id: str, vcfs: list[str]):
    for vcf in vcfs:
        try:
            with gzip.open(vcf, "rt") as f:
                for line in f:
                    if line.startswith("#"):
                        continue
                    chrom = line.split("\t", 2)[0]
                    cache.vcf_chrom_map[(species_id, chrom)] = vcf
                    break
        except Exception:
            pass


def resolve_vcf(species_id: str, chrom: str) -> str | None:
    vcfs = find_vcfs(species_id)
    if not vcfs:
        return None
    if len(vcfs) == 1:
        return vcfs[0]
    key = (species_id, chrom)
    if key not in cache.vcf_chrom_map:
        _build_chrom_map(species_id, vcfs)
    return cache.vcf_chrom_map.get(key)


def get_vcf_samples(species_id: str, vcf_path: str) -> list[str]:
    if species_id in cache.vcf_samples_cache:
        return cache.vcf_samples_cache[species_id]
    try:
        if os.path.exists(vcf_path):
            with gzip.open(vcf_path, "rt") as f:
                for line in f:
                    if line.startswith("#CHROM"):
                        samples = line.strip().split("\t")[9:]
                        cache.vcf_samples_cache[species_id] = samples
                        return samples
    except Exception:
        pass
    return []


def query_region_bcftools(region: str, vcf_path: str, timeout: int = 10) -> tuple[list[dict], str | None]:
    """Query a region via bcftools (indexed). Returns (snps, error)."""
    snps: list[dict] = []
    error = None
    try:
        cmd = ["bcftools", "view", "-G", "-H", "-r", region, vcf_path]
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, timeout=timeout)
        if result.returncode == 0 and result.stdout:
            for line in result.stdout.strip().split("\n"):
                cols = line.split("\t")
                if len(cols) >= 8:
                    info = {x.split("=")[0]: x.split("=")[1]
                            for x in cols[7].split(";") if "=" in x}
                    snps.append({
                        "chrom": cols[0], "pos": int(cols[1]),
                        "id": cols[2] if cols[2] != "." else f"SNP_{cols[1]}",
                        "ref": cols[3], "alt": cols[4], "qual": cols[5],
                        "af": info.get("AF", "N/A"),
                    })
        else:
            snps, error = pure_python_scan(region, vcf_path)
    except subprocess.TimeoutExpired:
        error = "没有检索到bcftools导致检索超时"
    except (FileNotFoundError, Exception):
        snps, error = pure_python_scan(region, vcf_path)
    return snps, error


def pure_python_scan(region: str, vcf_path: str) -> tuple[list[dict], str | None]:
    """Fallback: scan VCF line by line (no index)."""
    snps: list[dict] = []
    error = None
    try:
        chrom_target, pos_range = region.split(":")
        start_target, end_target = map(int, pos_range.split("-"))
        start_time = time.time()
        with gzip.open(vcf_path, "rt") as f:
            for line in f:
                if line.startswith("#"):
                    continue
                if chrom_target not in line[:20]:
                    continue
                cols = line.split("\t", 8)
                if cols[0] == chrom_target:
                    pos = int(cols[1])
                    if pos > end_target:
                        break
                    if pos >= start_target:
                        info = {x.split("=")[0]: x.split("=")[1]
                                for x in cols[7].split(";") if "=" in x}
                        snps.append({
                            "chrom": cols[0], "pos": pos,
                            "id": cols[2] if cols[2] != "." else f"SNP_{pos}",
                            "ref": cols[3], "alt": cols[4], "qual": cols[5],
                            "af": info.get("AF", "N/A"),
                        })
                if time.time() - start_time > 10:
                    error = "没有检索到bcftools导致检索超时"
                    break
    except Exception as e:
        error = f"Scan failed: {e}"
    return snps, error


def scan_site(vcf_path: str, chrom: str, pos: int) -> tuple[str, str, list[str]] | None:
    """Find a single site; return (ref, alt, [per-sample geno field]) or None.
    Slice #4 will switch this to bcftools index lookup."""
    try:
        with gzip.open(vcf_path, "rt") as f:
            for line in f:
                if line.startswith("#"):
                    continue
                if chrom not in line[:30]:
                    continue
                cols = line.rstrip("\r\n").split("\t", 9)
                if cols[0] == chrom and int(cols[1]) == pos:
                    return cols[3], cols[4], cols[9].split("\t")
    except Exception:
        return None
    return None
