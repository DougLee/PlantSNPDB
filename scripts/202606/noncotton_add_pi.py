#!/usr/bin/env python3
"""
noncotton_add_pi.py: Pipeline for non-cotton pairs — merge + MKtester.
Pi files from cotton pipeline are reused. Only species missing Pi need vcftools.

Usage:
    cd scripts/202606
    python3 noncotton_add_pi.py
"""

import sys
import os
import subprocess
from datetime import datetime
from concurrent.futures import ProcessPoolExecutor, as_completed

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(os.path.dirname(SCRIPT_DIR))
VCF_BASE = os.environ.get("DATA_DIR", os.path.join(PROJECT_DIR, "data"))
WORK_DIR = os.environ.get("WORK_DIR", os.path.join(PROJECT_DIR, ".local", "pipeline-work"))
PI_DIR = os.path.join(WORK_DIR, "pi_cache")
OUTPUT_DIR = os.path.join(WORK_DIR, "output")

SKIP_SPECIES = {"Brassica_rapa", "Cucurbita_pepo", "Secale_cereale"}
VCF_NAMES = {
    "cotton": "05_S419.all.SNP.filter.miss0.2.maf0.05",
    "Eucalyptus_albens": "Eucalyptus_albens.zz.Eucalyptus.raw",
}

CONCURRENCY = 8


def log(msg):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def get_vcf_path(species):
    name = VCF_NAMES.get(species, species)
    return os.path.join(VCF_BASE, species, "vcf", f"{name}.vcf.gz")


def scan_pairs():
    """Return list of (sp_a, sp_b, result_tsv, output_tsv, mk_result) for unprocessed pairs."""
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
        if name.startswith("cotton_vs_"):
            continue
        result_tsv = os.path.join(dpath, "result.tsv")
        output_tsv = os.path.join(dpath, "result_with_pi.tsv")
        mk_result = os.path.join(dpath, "mk_results_batch.tsv")
        if not os.path.exists(result_tsv):
            continue
        if os.path.exists(mk_result):
            continue
        pairs.append((sp_a, sp_b, result_tsv, output_tsv, mk_result))
    return pairs


def acquire_lock(species):
    """Atomically create a lock file. Returns True if lock acquired."""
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


def ensure_pi(species, result_tsv=None, col_chr="$2", col_pos="$8"):
    """Ensure Pi file exists for a species. Returns True on success."""
    pi_file = os.path.join(PI_DIR, f"{species}.sites.pi")
    if os.path.exists(pi_file):
        return True

    if not acquire_lock(species):
        return False  # Another process has the lock

    try:
        # Double-check after acquiring lock
        if os.path.exists(pi_file):
            return True

        vcf = get_vcf_path(species)
        if not os.path.exists(vcf):
            log(f"    [WARN] {species}: VCF not found")
            return False

        # Extract positions from result.tsv
        pos_file = os.path.join(PI_DIR, f"{species}_positions.txt")
        if not os.path.exists(pos_file) and result_tsv:
            raw_file = os.path.join(PI_DIR, f"{species}_raw_{os.getpid()}.txt")
            cmd = f"awk -F'\\t' 'NR>1{{print {col_chr}\"\\t\"{col_pos}}}' '{result_tsv}' > '{raw_file}'"
            subprocess.run(cmd, shell=True, check=True)
            subprocess.run(f"sort -u '{raw_file}' > '{pos_file}'", shell=True, check=True)
            if os.path.exists(raw_file):
                os.remove(raw_file)

        out_prefix = os.path.join(PI_DIR, species)
        cmd = f"vcftools --gzvcf '{vcf}' --site-pi --positions '{pos_file}' --out '{out_prefix}'"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)

        if os.path.exists(pi_file):
            cnt = int(subprocess.run(
                f"wc -l < '{pi_file}'", shell=True, capture_output=True, text=True
            ).stdout.strip()) - 1
            log(f"    vcftools done: {species} ({cnt} sites)")
            return True
        else:
            log(f"    [FAIL] vcftools {species}: {result.stderr[-200:] if result.stderr else 'unknown'}")
            return False
    finally:
        if os.path.exists(pi_file):
            release_lock(species)


def process_one_pair(sp_a, sp_b, result_tsv, output_tsv, mk_result):
    """Pipeline for one pair: ensure Pi → merge → MKtester."""
    steps_done = []

    # 1. Ensure Pi for both species
    pi_a = os.path.join(PI_DIR, f"{sp_a}.sites.pi")
    pi_b = os.path.join(PI_DIR, f"{sp_b}.sites.pi")

    if not os.path.exists(pi_a):
        ok = ensure_pi(sp_a, result_tsv, "$2", "$8")
        if not ok:
            return (f"{sp_a}_vs_{sp_b}", False, f"{sp_a} Pi unavailable")

    if not os.path.exists(pi_b):
        ok = ensure_pi(sp_b, result_tsv, "$12", "$18")
        if not ok:
            return (f"{sp_a}_vs_{sp_b}", False, f"{sp_b} Pi unavailable")

    # Check again after ensure
    if not os.path.exists(pi_a) or not os.path.exists(pi_b):
        return (f"{sp_a}_vs_{sp_b}", False, "Pi files missing")

    # 2. Merge (skip if done)
    if not os.path.exists(output_tsv):
        awk_script = (
            'BEGIN { OFS="\\t" }\n'
            '$1 == "CHROM" { next }\n'
            'FILENAME == fn_a { pi_a[$1,$2] = $3; next }\n'
            'FILENAME == fn_b { pi_b[$1,$2] = $3; next }\n'
            'FNR == 1 { print $1,$2,$3,$4,$5,$6,$7,$8,$9,$10,pa_name,$11,$12,$13,$14,$15,$16,$17,$18,$19,$20,pb_name; next }\n'
            '{ pa = (($2,$8) in pi_a) ? pi_a[$2,$8]+0 : 0; pb = (($12,$18) in pi_b) ? pi_b[$12,$18]+0 : 0; print $1,$2,$3,$4,$5,$6,$7,$8,$9,$10,pa,$11,$12,$13,$14,$15,$16,$17,$18,$19,$20,pb }\n'
        )
        cmd = (
            f"awk -F'\\t' -v fn_a='{pi_a}' -v fn_b='{pi_b}' "
            f"-v pa_name='{sp_a}_pi' -v pb_name='{sp_b}_pi' "
            f"'{awk_script}' '{pi_a}' '{pi_b}' '{result_tsv}' > '{output_tsv}'"
        )
        subprocess.run(cmd, shell=True, check=True)
        steps_done.append("merge")

    # 3. MKtester (skip if done)
    if not os.path.exists(mk_result):
        mk_script = os.path.join(SCRIPT_DIR, "batch_mk_test.py")
        cmd = f"/usr/bin/python3 '{mk_script}' '{output_tsv}' > '{mk_result}' 2>/dev/null"
        subprocess.run(cmd, shell=True, check=True)
        steps_done.append("mk")

    return (f"{sp_a}_vs_{sp_b}", True, "+".join(steps_done) if steps_done else "already done")


def main():
    os.makedirs(PI_DIR, exist_ok=True)

    log("=== Non-cotton pipeline: ensure Pi → merge → MKtester ===")

    pairs = scan_pairs()
    log(f"Found {len(pairs)} non-cotton pairs to process")
    if not pairs:
        log("Nothing to do.")
        return

    # Count how many can skip vcftools
    both_pi = sum(1 for sp_a, sp_b, _, _, _ in pairs
                  if os.path.exists(os.path.join(PI_DIR, f"{sp_a}.sites.pi"))
                  and os.path.exists(os.path.join(PI_DIR, f"{sp_b}.sites.pi")))
    log(f"  {both_pi}/{len(pairs)} pairs have both Pi files ready (skip vcftools)")

    log(f"Processing {len(pairs)} pairs ({CONCURRENCY} concurrent)...")
    with ProcessPoolExecutor(max_workers=CONCURRENCY) as executor:
        futures = {
            executor.submit(process_one_pair, sp_a, sp_b, tsv, out, mk): f"{sp_a}_vs_{sp_b}"
            for sp_a, sp_b, tsv, out, mk in pairs
        }
        done = 0
        for future in as_completed(futures):
            name = futures[future]
            done += 1
            try:
                pair_name, success, msg = future.result()
                status = "" if success else "[FAIL] "
                log(f"  [{done}/{len(pairs)}] {status}{pair_name}: {msg}")
            except Exception as e:
                log(f"  [{done}/{len(pairs)}] [FAIL] {name}: {e}")

    log("=== All done ===")


if __name__ == '__main__':
    main()
