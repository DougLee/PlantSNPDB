#!/usr/bin/env python3
"""
add_pi_batch_v2.py: Fully optimized batch Pi computation.

Optimizations over v1:
1. Phase 1: Parallel position extraction (4 pairs concurrently)
2. Phase 2: Parallel vcftools (4 species concurrently)
3. Phase 3: Single-pass awk merge (replaces slow Python line-by-line merge)

Usage:
    cd scripts/202606
    python3 add_pi_batch_v2.py
"""

import sys
import os
import subprocess
import glob
from datetime import datetime
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(os.path.dirname(SCRIPT_DIR))
VCF_BASE = os.environ.get("DATA_DIR", os.path.join(PROJECT_DIR, "data"))
WORK_DIR = os.environ.get("WORK_DIR", os.path.join(PROJECT_DIR, ".local", "pipeline-work"))
PI_DIR = os.path.join(WORK_DIR, "pi_cache")
OUTPUT_DIR = os.environ.get("OUTPUT_DIR", os.path.join(VCF_BASE, "comparisons"))

SKIP_SPECIES = {"Brassica_rapa", "Cucurbita_pepo", "Secale_cereale"}
VCF_NAMES = {
    "cotton": "05_S419.all.SNP.filter.miss0.2.maf0.05",
    "Eucalyptus_albens": "Eucalyptus_albens.zz.Eucalyptus.raw",
    "Cicer_arietinum": "Cicer_arietinum.Cultivated",
    "Hordeum_vulgare": "Hordeum_vulgare.chrUn.snp",  # 选chrUn汇总(其它按需)
}

CONCURRENCY_PHASE1 = int(os.environ.get("CONCURRENCY_PHASE1", 8))
CONCURRENCY_PHASE2 = int(os.environ.get("CONCURRENCY_PHASE2", 12))
CONCURRENCY_PHASE3 = int(os.environ.get("CONCURRENCY_PHASE3", 2))  # B+流水线: merge并发, 可env调高


def log(msg):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def get_vcf_path(species):
    name = VCF_NAMES.get(species, species)
    return os.path.join(VCF_BASE, species, "vcf", f"{name}.vcf.gz")


def scan_pairs():
    """Return list of (sp_a, sp_b, result_tsv, output_tsv) for unprocessed pairs."""
    pairs = []
    for name in sorted(os.listdir(OUTPUT_DIR)):
        dpath = os.path.join(OUTPUT_DIR, name)
        if not os.path.isdir(dpath):
            continue
        parts = name.split("_vs_", 1)
        if len(parts) != 2:
            continue
        sp_a, sp_b = parts
        if sp_a in SKIP_SPECIES or sp_b in SKIP_SPECIES:
            continue
        result_tsv = os.path.join(dpath, "result.tsv")
        output_tsv = os.path.join(dpath, "result_with_pi.tsv")
        if not os.path.exists(result_tsv):
            continue
        if os.path.exists(output_tsv):
            continue
        pairs.append((sp_a, sp_b, result_tsv, output_tsv))
    return pairs


# === Phase 1: Parallel position extraction ===

def extract_pair_positions(sp_a, sp_b, result_tsv, pair_name):
    """Extract positions for both species from one pair into temp files."""
    out_a = os.path.join(PI_DIR, f"{sp_a}__{pair_name}_raw.txt")
    cmd_a = f"awk -F'\\t' 'NR>1{{print $2\"\\t\"$8}}' '{result_tsv}' > '{out_a}'"
    subprocess.run(cmd_a, shell=True, check=True)

    out_b = os.path.join(PI_DIR, f"{sp_b}__{pair_name}_raw.txt")
    cmd_b = f"awk -F'\\t' 'NR>1{{print $12\"\\t\"$18}}' '{result_tsv}' > '{out_b}'"
    subprocess.run(cmd_b, shell=True, check=True)


def extract_one_pos(args):
    """Extract one species' positions from one pair (top-level for pickling)."""
    sp, tsv, role = args
    pair_name = os.path.basename(os.path.dirname(tsv))
    raw = os.path.join(PI_DIR, f"{sp}__{pair_name}_raw.txt")
    cols = '2,8' if role == 'a' else '12,18'
    subprocess.run(f"cut -f{cols} '{tsv}' | tail -n +2 > '{raw}'", shell=True, check=True)
    return raw


def phase1_extract_positions(pairs):
    os.makedirs(PI_DIR, exist_ok=True)

    # 清理v1残留
    for f in glob.glob(os.path.join(PI_DIR, "*_raw_positions.txt")):
        os.remove(f)

    all_species = set()
    for sp_a, sp_b, _, _ in pairs:
        all_species.add(sp_a)
        all_species.add(sp_b)

    need_species = sorted([sp for sp in all_species
                          if not os.path.exists(os.path.join(PI_DIR, f"{sp}_positions.txt"))])
    if not need_species:
        log("  All positions already extracted")
        return

    # species -> 涉及的对(tsv, role)
    sp_pairs = defaultdict(list)
    for sp_a, sp_b, tsv, _ in pairs:
        if sp_a in need_species:
            sp_pairs[sp_a].append((sp_a, tsv, 'a'))
        if sp_b in need_species:
            sp_pairs[sp_b].append((sp_b, tsv, 'b'))

    log(f"  按species提取 {len(need_species)} species (pi_cache瞬时单species避免爆盘), {CONCURRENCY_PHASE1} concurrent...")
    for idx, sp in enumerate(need_species):
        pos_file = os.path.join(PI_DIR, f"{sp}_positions.txt")
        # 并发extract该species所有对的位点
        with ProcessPoolExecutor(max_workers=CONCURRENCY_PHASE1) as executor:
            raw_files = list(executor.map(extract_one_pos, sp_pairs[sp]))
        # 合并去重
        cat_cmd = "cat " + " ".join(f"'{f}'" for f in raw_files)
        subprocess.run(f"{cat_cmd} | LC_ALL=C sort -u --parallel=8 -S 50% -T '{PI_DIR}' > '{pos_file}'", shell=True, check=True)
        # 立即删raw (释放pi_cache,只留positions.txt)
        for f in raw_files:
            os.remove(f)
        cnt = int(subprocess.run(
            f"wc -l < '{pos_file}'", shell=True, capture_output=True, text=True
        ).stdout.strip())
        log(f"  [{idx+1}/{len(need_species)}] {sp}: {cnt} positions ({len(raw_files)} pairs, raw已删)")


# === Phase 2: Parallel vcftools ===

def acquire_lock(species):
    """Atomically create a lock file. Returns True if lock acquired, False if locked by another process."""
    lock_file = os.path.join(PI_DIR, f"{species}.lock")
    pi_file = os.path.join(PI_DIR, f"{species}.sites.pi")
    if os.path.exists(pi_file):
        if os.path.exists(lock_file):
            os.remove(lock_file)
        return True
    try:
        fd = os.open(lock_file, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, f"{os.getpid()}\n".encode())
        os.close(fd)
        return True
    except FileExistsError:
        return False


def release_lock(species):
    lock_file = os.path.join(PI_DIR, f"{species}.lock")
    try:
        os.remove(lock_file)
    except FileNotFoundError:
        pass


def run_vcftools_species(species):
    pi_file = os.path.join(PI_DIR, f"{species}.sites.pi")
    if os.path.exists(pi_file) and os.path.getsize(pi_file) > 1000:
        return (species, True, "already done")

    if not acquire_lock(species):
        return (species, True, "locked by other process, skipping")

    try:
        vcf = get_vcf_path(species)
        if not os.path.exists(vcf):
            return (species, False, "VCF not found")

        pos_file = os.path.join(PI_DIR, f"{species}_positions.txt")
        out_prefix = os.path.join(PI_DIR, species)

        # 方案A: 大VCF(>10G) + 有索引(.tbi/.csi) → bcftools view -R 预处理(区域访问, 不全扫描)
        vcf_size_gb = os.path.getsize(vcf) / 1024**3
        has_index = os.path.exists(vcf + '.tbi') or os.path.exists(vcf + '.csi')
        use_bcftools = vcf_size_gb > 10 and has_index

        if use_bcftools:
            # positions.txt(chr\tpos) → regions.bed(chr\tstart\tend, 0-based)
            bed_file = os.path.join(PI_DIR, f"{species}_regions.bed")
            with open(pos_file) as f_in, open(bed_file, 'w') as f_out:
                for line in f_in:
                    p = line.rstrip('\n').split('\t')
                    if len(p) >= 2 and p[1].isdigit():
                        f_out.write(f"{p[0]}\t{int(p[1])-1}\t{p[1]}\n")
            # bcftools view -R 提取子集(索引区域访问, 只读目标位点)
            subset_vcf = os.path.join(PI_DIR, f"{species}_subset.vcf.gz")
            log(f"    {species}: VCF={vcf_size_gb:.0f}G, bcftools view -R 提取子集...")
            cmd_bcftools = f"bcftools view -R '{bed_file}' -Oz -o '{subset_vcf}' '{vcf}' 2>/dev/null"
            subprocess.run(cmd_bcftools, shell=True)
            subset_size = os.path.getsize(subset_vcf) / 1024**3 if os.path.exists(subset_vcf) else 0
            log(f"    {species}: 子集 {subset_size:.1f}G (原{vcf_size_gb:.0f}G), vcftools算Pi...")
            cmd = f"vcftools --gzvcf '{subset_vcf}' --site-pi --out '{out_prefix}'"
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
            # 清理临时子集(脚本生成的, 非数据文件)
            for tmp in [subset_vcf, subset_vcf + '.tbi', bed_file]:
                try: os.remove(tmp)
                except: pass
        else:
            # 原方式: 直接 vcftools --positions (小VCF 或 无索引)
            cmd = f"vcftools --gzvcf '{vcf}' --site-pi --positions '{pos_file}' --out '{out_prefix}'"
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True)

        if os.path.exists(pi_file) and os.path.getsize(pi_file) > 1000:
            method = " (bcftools预处理)" if use_bcftools else ""
            return (species, True, "done" + method)
        else:
            return (species, False, result.stderr[-200:] if result.stderr else "unknown error")
    finally:
        if os.path.exists(pi_file) and os.path.getsize(pi_file) > 1000:
            release_lock(species)


def phase2_run_vcftools():
    species_list = []
    for fname in sorted(os.listdir(PI_DIR)):
        if not fname.endswith("_positions.txt"):
            continue
        species = fname.replace("_positions.txt", "")
        pi_file = os.path.join(PI_DIR, f"{species}.sites.pi")
        if os.path.exists(pi_file):
            continue
        vcf = get_vcf_path(species)
        if not os.path.exists(vcf):
            log(f"  [SKIP] {species}: VCF not found")
            continue
        species_list.append(species)

    if not species_list:
        log("  All vcftools already done")
        return

    log(f"  Running vcftools for {len(species_list)} species ({CONCURRENCY_PHASE2} concurrent)...")

    with ProcessPoolExecutor(max_workers=CONCURRENCY_PHASE2) as executor:
        futures = {executor.submit(run_vcftools_species, sp): sp for sp in species_list}
        for future in as_completed(futures):
            sp = futures[future]
            try:
                species, success, msg = future.result()
                if success:
                    log(f"  {species}: {msg}")
                else:
                    log(f"  [FAIL] {species}: {msg}")
            except Exception as e:
                log(f"  [FAIL] {sp}: {e}")


# === Phase 3: awk merge ===

def merge_pair_awk(sp_a, sp_b, result_tsv, output_tsv):
    """Single-pass awk merge: load both Pi files into arrays, process result.tsv once."""
    pi_a_file = os.path.join(PI_DIR, f"{sp_a}.sites.pi")
    pi_b_file = os.path.join(PI_DIR, f"{sp_b}.sites.pi")

    awk_script = (
        'BEGIN { OFS="\\t" }\n'
        '$1 == "CHROM" { next }\n'
        'FILENAME == fn_a { pi_a[$1,$2] = $3; next }\n'
        'FILENAME == fn_b { pi_b[$1,$2] = $3; next }\n'
        'FNR == 1 { print $1,$2,$3,$4,$5,$6,$7,$8,$9,$10,pa_name,$11,$12,$13,$14,$15,$16,$17,$18,$19,$20,pb_name; next }\n'
        '{ pa = (($2,$8) in pi_a) ? pi_a[$2,$8]+0 : 0; pb = (($12,$18) in pi_b) ? pi_b[$12,$18]+0 : 0; print $1,$2,$3,$4,$5,$6,$7,$8,$9,$10,pa,$11,$12,$13,$14,$15,$16,$17,$18,$19,$20,pb }\n'
    )

    cmd = (
        f"awk -F'\\t' -v fn_a='{pi_a_file}' -v fn_b='{pi_b_file}' "
        f"-v pa_name='{sp_a}_pi' -v pb_name='{sp_b}_pi' "
        f"'{awk_script}' '{pi_a_file}' '{pi_b_file}' '{result_tsv}' > '{output_tsv}'"
    )
    subprocess.run(cmd, shell=True, check=True)


def phase3_merge(pairs):
    ready_pairs = []
    for sp_a, sp_b, result_tsv, output_tsv in pairs:
        pi_a = os.path.join(PI_DIR, f"{sp_a}.sites.pi")
        pi_b = os.path.join(PI_DIR, f"{sp_b}.sites.pi")
        if os.path.exists(pi_a) and os.path.exists(pi_b):
            ready_pairs.append((sp_a, sp_b, result_tsv, output_tsv))
        else:
            log(f"  [SKIP] {sp_a}_vs_{sp_b}: missing Pi data")

    if not ready_pairs:
        log("  No pairs ready for merge")
        return

    log(f"  Merging {len(ready_pairs)} pairs ({CONCURRENCY_PHASE3} concurrent, awk)...")

    with ProcessPoolExecutor(max_workers=CONCURRENCY_PHASE3) as executor:
        futures = {}
        for sp_a, sp_b, result_tsv, output_tsv in ready_pairs:
            name = f"{sp_a}_vs_{sp_b}"
            future = executor.submit(merge_pair_awk, sp_a, sp_b, result_tsv, output_tsv)
            futures[future] = name

        done = 0
        for future in as_completed(futures):
            name = futures[future]
            try:
                future.result()
                done += 1
                log(f"  [{done}/{len(ready_pairs)}] {name}")
            except Exception as e:
                log(f"  [FAIL] {name}: {e}")


# === Main ===

def main():
    log(f"Concurrency: Phase1={CONCURRENCY_PHASE1}, Phase2={CONCURRENCY_PHASE2}, Phase3={CONCURRENCY_PHASE3}")

    log("Scanning pairs...")
    pairs = scan_pairs()
    log(f"Found {len(pairs)} pairs to process")

    if not pairs:
        log("Nothing to do.")
        return

    log("Phase 1: Extracting positions (parallel)...")
    phase1_extract_positions(pairs)

    log("Phase 2: Running vcftools (parallel)...")
    phase2_run_vcftools()

    log("Phase 3: Merging Pi values (awk, parallel)...")
    phase3_merge(pairs)

    log("All done.")


if __name__ == '__main__':
    main()
