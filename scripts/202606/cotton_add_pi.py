#!/usr/bin/env python3
"""
cotton_add_pi.py: Pipeline for all cotton pairs — vcftools → merge → MKtester.

Step 1: cotton vcftools (full VCF, no position filter) - run once
Step 2: For each pair, pipeline: extract positions → vcftools → merge → MKtester (8 parallel)

Usage:
    cd scripts/202606
    python3 cotton_add_pi.py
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
COTTON = "cotton"
VCF_NAMES = {"cotton": "05_S419.all.SNP.filter.miss0.2.maf0.05"}

CONCURRENCY = 8


def log(msg):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def get_vcf_path(species):
    name = VCF_NAMES.get(species, species)
    return os.path.join(VCF_BASE, species, "vcf", f"{name}.vcf.gz")


def scan_cotton_pairs():
    """Return list of (species_b, result_tsv, output_tsv, mk_result) for unprocessed cotton pairs."""
    pairs = []
    for name in sorted(os.listdir(OUTPUT_DIR)):
        if not name.startswith("cotton_vs_"):
            continue
        dpath = os.path.join(OUTPUT_DIR, name)
        if not os.path.isdir(dpath):
            continue
        sp_b = name.replace("cotton_vs_", "")
        result_tsv = os.path.join(dpath, "result.tsv")
        output_tsv = os.path.join(dpath, "result_with_pi.tsv")
        mk_result = os.path.join(dpath, "mk_results_batch.tsv")
        if not os.path.exists(result_tsv):
            continue
        # Skip only if MK result already exists (final output)
        if os.path.exists(mk_result):
            continue
        pairs.append((sp_b, result_tsv, output_tsv, mk_result))
    return pairs


# === Step 1: cotton vcftools ===

def step1_cotton_vcftools():
    """Run vcftools for cotton on full VCF (no position filter)."""
    pi_file = os.path.join(PI_DIR, f"{COTTON}.sites.pi")
    if os.path.exists(pi_file):
        cnt = int(subprocess.run(
            f"wc -l < '{pi_file}'", shell=True, capture_output=True, text=True
        ).stdout.strip()) - 1
        log(f"  Cotton Pi already exists ({cnt} sites)")
        return

    vcf = get_vcf_path(COTTON)
    if not os.path.exists(vcf):
        log(f"  [FAIL] Cotton VCF not found: {vcf}")
        sys.exit(1)

    out_prefix = os.path.join(PI_DIR, COTTON)
    log(f"  Running vcftools for cotton (full VCF)...")
    cmd = f"vcftools --gzvcf '{vcf}' --site-pi --out '{out_prefix}'"
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)

    if os.path.exists(pi_file):
        cnt = int(subprocess.run(
            f"wc -l < '{pi_file}'", shell=True, capture_output=True, text=True
        ).stdout.strip()) - 1
        log(f"  Cotton Pi done: {cnt} sites")
    else:
        log(f"  [FAIL] vcftools failed for cotton")
        if result.stderr:
            print(result.stderr[-500:], file=sys.stderr)
        sys.exit(1)


# === Pipeline: one pair end-to-end ===

def process_one_pair(sp_b, result_tsv, output_tsv, mk_result):
    """Pipeline for one cotton pair: extract → vcftools → merge → MKtester."""
    steps_done = []
    pi_file = os.path.join(PI_DIR, f"{sp_b}.sites.pi")

    # 1. Check VCF
    vcf = get_vcf_path(sp_b)
    if not os.path.exists(vcf):
        return (sp_b, False, "VCF not found")

    # 2. Extract positions + vcftools (skip if Pi already exists)
    if not os.path.exists(pi_file):
        pos_file = os.path.join(PI_DIR, f"{sp_b}_positions.txt")
        if not os.path.exists(pos_file):
            raw_file = os.path.join(PI_DIR, f"{sp_b}_cotton_raw.txt")
            cmd = f"awk -F'\\t' 'NR>1{{print $12\"\\t\"$18}}' '{result_tsv}' > '{raw_file}'"
            subprocess.run(cmd, shell=True, check=True)
            subprocess.run(f"sort -u '{raw_file}' > '{pos_file}'", shell=True, check=True)
            if os.path.exists(raw_file):
                os.remove(raw_file)
            steps_done.append("extract")

        out_prefix = os.path.join(PI_DIR, sp_b)
        cmd = f"vcftools --gzvcf '{vcf}' --site-pi --positions '{pos_file}' --out '{out_prefix}'"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        if not os.path.exists(pi_file):
            return (sp_b, False, "vcftools failed: " + (result.stderr[-200:] if result.stderr else ""))
        steps_done.append("vcftools")

    # 3. Merge (skip if already done)
    if not os.path.exists(output_tsv):
        cotton_pi = os.path.join(PI_DIR, f"{COTTON}.sites.pi")
        sp_b_pi = pi_file

        awk_script = (
            'BEGIN { OFS="\\t" }\n'
            '$1 == "CHROM" { next }\n'
            'FILENAME == fn_c { pi_c[$1,$2] = $3; next }\n'
            'FILENAME == fn_b { pi_b[$1,$2] = $3; next }\n'
            'FNR == 1 { print $1,$2,$3,$4,$5,$6,$7,$8,$9,$10,pa_name,$11,$12,$13,$14,$15,$16,$17,$18,$19,$20,pb_name; next }\n'
            '{ pa = (($2,$8) in pi_c) ? pi_c[$2,$8]+0 : 0; pb = (($12,$18) in pi_b) ? pi_b[$12,$18]+0 : 0; print $1,$2,$3,$4,$5,$6,$7,$8,$9,$10,pa,$11,$12,$13,$14,$15,$16,$17,$18,$19,$20,pb }\n'
        )

        cmd = (
            f"awk -F'\\t' -v fn_c='{cotton_pi}' -v fn_b='{sp_b_pi}' "
            f"-v pa_name='cotton_pi' -v pb_name='{sp_b}_pi' "
            f"'{awk_script}' '{cotton_pi}' '{sp_b_pi}' '{result_tsv}' > '{output_tsv}'"
        )
        subprocess.run(cmd, shell=True, check=True)
        steps_done.append("merge")

    # 4. MKtester (skip if already done)
    if not os.path.exists(mk_result):
        mk_script = os.path.join(SCRIPT_DIR, "batch_mk_test.py")
        cmd = f"/usr/bin/python3 '{mk_script}' '{output_tsv}' > '{mk_result}' 2>/dev/null"
        subprocess.run(cmd, shell=True, check=True)
        steps_done.append("mk")

    return (sp_b, True, "+".join(steps_done) if steps_done else "already done")


# === Main ===

def main():
    os.makedirs(PI_DIR, exist_ok=True)

    log("=== Cotton pipeline: vcftools → merge → MKtester ===")

    pairs = scan_cotton_pairs()
    log(f"Found {len(pairs)} cotton pairs to process")
    if not pairs:
        log("Nothing to do.")
        return

    log("Step 1: Cotton vcftools (full VCF)...")
    step1_cotton_vcftools()

    log(f"Step 2: Pipeline all pairs ({CONCURRENCY} concurrent)...")
    with ProcessPoolExecutor(max_workers=CONCURRENCY) as executor:
        futures = {
            executor.submit(process_one_pair, sp_b, tsv, out, mk): sp_b
            for sp_b, tsv, out, mk in pairs
        }
        done = 0
        for future in as_completed(futures):
            sp_b = futures[future]
            done += 1
            try:
                species, success, msg = future.result()
                status = "" if success else "[FAIL] "
                log(f"  [{done}/{len(pairs)}] {status}cotton_vs_{species}: {msg}")
            except Exception as e:
                log(f"  [{done}/{len(pairs)}] [FAIL] cotton_vs_{sp_b}: {e}")

    log("=== All done ===")


if __name__ == '__main__':
    main()
