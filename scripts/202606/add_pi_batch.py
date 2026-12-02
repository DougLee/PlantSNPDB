#!/usr/bin/env python3
"""
add_pi_batch.py: Per-species vcftools optimization.

Instead of running vcftools per pair (~250 calls), run vcftools once per species (~50 calls).

Phase 1: Extract positions per species from all pairs
Phase 2: Run vcftools once per species
Phase 3: Merge Pi values into each pair's result.tsv

Usage:
    cd scripts/202606
    python3 add_pi_batch.py
"""

import sys
import os
import subprocess
from collections import defaultdict

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(os.path.dirname(SCRIPT_DIR))
VCF_BASE = os.environ.get("DATA_DIR", os.path.join(PROJECT_DIR, "data"))
WORK_DIR = os.environ.get("WORK_DIR", os.path.join(PROJECT_DIR, ".local", "pipeline-work"))
PI_DIR = os.path.join(WORK_DIR, "pi_cache")
OUTPUT_DIR = os.path.join(WORK_DIR, "output")

SKIP_SPECIES = {"Brassica_rapa", "Cucurbita_pepo", "Secale_cereale"}
VCF_NAMES = {"cotton": "05_S419.all.SNP.filter.miss0.2.maf0.05"}


def log(msg):
    import datetime
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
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


def phase1_extract_positions(pairs):
    """For each species, collect all positions from all its pairs, sort -u."""
    os.makedirs(PI_DIR, exist_ok=True)

    # Build species -> list of (result_tsv, role)
    species_files = defaultdict(list)
    for sp_a, sp_b, result_tsv, _ in pairs:
        species_files[sp_a].append((result_tsv, "A"))
        species_files[sp_b].append((result_tsv, "B"))

    for species in sorted(species_files.keys()):
        pos_file = os.path.join(PI_DIR, f"{species}_positions.txt")
        if os.path.exists(pos_file):
            cnt = int(subprocess.run(
                f"wc -l < '{pos_file}'", shell=True, capture_output=True, text=True
            ).stdout.strip())
            log(f"  [SKIP] {species}: positions already extracted ({cnt} positions)")
            continue

        log(f"  Extracting positions for {species} ({len(species_files[species])} pairs)...")
        raw_file = os.path.join(PI_DIR, f"{species}_raw_positions.txt")
        # truncate
        open(raw_file, 'w').close()

        for result_tsv, role in species_files[species]:
            if role == "A":
                awk_cols = '$2"\\t"$8'
            else:
                awk_cols = '$12"\\t"$18'
            cmd = f"awk -F'\\t' 'NR>1{{print {awk_cols}}}' '{result_tsv}' >> '{raw_file}'"
            subprocess.run(cmd, shell=True, check=True)

        # sort and dedup
        log(f"  Sorting positions for {species}...")
        subprocess.run(f"sort -u '{raw_file}' > '{pos_file}'", shell=True, check=True)
        os.remove(raw_file)

        cnt = int(subprocess.run(
            f"wc -l < '{pos_file}'", shell=True, capture_output=True, text=True
        ).stdout.strip())
        log(f"  {species}: {cnt} unique positions")


def phase2_run_vcftools():
    """Run vcftools once per species."""
    for fname in sorted(os.listdir(PI_DIR)):
        if not fname.endswith("_positions.txt"):
            continue
        species = fname.replace("_positions.txt", "")

        pi_file = os.path.join(PI_DIR, f"{species}.sites.pi")
        if os.path.exists(pi_file):
            continue

        vcf = get_vcf_path(species)
        if not os.path.exists(vcf):
            log(f"  [SKIP] {species}: VCF not found ({vcf})")
            continue

        pos_file = os.path.join(PI_DIR, fname)
        out_prefix = os.path.join(PI_DIR, species)

        log(f"  Running vcftools for {species}...")
        cmd = f"vcftools --gzvcf '{vcf}' --site-pi --positions '{pos_file}' --out '{out_prefix}'"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)

        if os.path.exists(pi_file):
            cnt = int(subprocess.run(
                f"grep -cv '^CHROM' '{pi_file}'", shell=True, capture_output=True, text=True
            ).stdout.strip())
            log(f"  Done: {species} ({cnt} Pi values)")
        else:
            log(f"  [FAIL] vcftools failed for {species}")
            if result.stderr:
                print(result.stderr[-500:], file=sys.stderr)


def load_pi(species):
    pi_file = os.path.join(PI_DIR, f"{species}.sites.pi")
    if not os.path.exists(pi_file):
        log(f"  [WARN] No Pi file for {species}")
        return {}
    pi_dict = {}
    with open(pi_file, 'r') as f:
        for line in f:
            if line.startswith('CHROM'):
                continue
            parts = line.strip().split('\t')
            if len(parts) < 3:
                continue
            pi_dict[(parts[0], parts[1])] = float(parts[2])
    return pi_dict


def do_merge(result_tsv, pi_a_dict, pi_b_dict, output_file, sp_a, sp_b):
    matched_a = 0
    matched_b = 0
    total = 0
    with open(result_tsv, 'r') as fin, open(output_file, 'w') as fout:
        header = fin.readline().rstrip('\n').split('\t')
        new_header = header[:10] + [f'{sp_a}_pi'] + header[10:] + [f'{sp_b}_pi']
        fout.write('\t'.join(new_header) + '\n')
        for line in fin:
            total += 1
            parts = line.rstrip('\n').split('\t')
            pi_a = pi_a_dict.get((parts[1], parts[7]), 0.0)
            if pi_a > 0:
                matched_a += 1
            pi_b = pi_b_dict.get((parts[11], parts[17]), 0.0)
            if pi_b > 0:
                matched_b += 1
            new_row = parts[:10] + [str(pi_a)] + parts[10:] + [str(pi_b)]
            fout.write('\t'.join(new_row) + '\n')
    return total, matched_a, matched_b


def phase3_merge(pairs):
    """Merge Pi values into each pair's result.tsv."""
    pi_cache = {}

    def get_pi(species):
        if species not in pi_cache:
            pi_cache[species] = load_pi(species)
            log(f"  Loaded {species}: {len(pi_cache[species])} Pi values")
        return pi_cache[species]

    for sp_a, sp_b, result_tsv, output_tsv in pairs:
        pi_a = get_pi(sp_a)
        pi_b = get_pi(sp_b)

        log(f"  Merging {sp_a}_vs_{sp_b}...")
        total, matched_a, matched_b = do_merge(
            result_tsv, pi_a, pi_b, output_tsv, sp_a, sp_b
        )
        pct_a = 100 * matched_a / total if total > 0 else 0
        pct_b = 100 * matched_b / total if total > 0 else 0
        log(f"  Done: {total} rows, {sp_a} Pi>0: {matched_a} ({pct_a:.1f}%), "
            f"{sp_b} Pi>0: {matched_b} ({pct_b:.1f}%)")


def main():
    log("Scanning pairs...")
    pairs = scan_pairs()
    log(f"Found {len(pairs)} pairs to process")

    if not pairs:
        log("Nothing to do.")
        return

    log("Phase 1: Extracting positions per species...")
    phase1_extract_positions(pairs)

    log("Phase 2: Running vcftools per species...")
    phase2_run_vcftools()

    log("Phase 3: Merging Pi values...")
    phase3_merge(pairs)

    log("All done.")


if __name__ == '__main__':
    main()
