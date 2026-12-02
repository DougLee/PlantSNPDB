#!/usr/bin/env python3
"""Add Pi values (vcftools --site-pi) to a single result.tsv file.

Usage:
    python add_pi.py <result.tsv> <vcf_base_dir>

Output:
    result_with_pi.tsv (22 columns, compatible with MKtester.py)

Steps:
    1. Read header → get species names
    2. awk extract unique (chr, pos) for both species
    3. vcftools --site-pi for each species
    4. Merge Pi back into result.tsv (col 10 = pi_a, col 21 = pi_b)
"""

import sys
import os
import subprocess


def extract_species_names(result_tsv):
    with open(result_tsv, 'r') as f:
        header = f.readline().strip().split('\t')
    # "Fragaria_spp_gene" → "Fragaria_spp", "Arabis_alpina_name" → "Arabis_alpina"
    sp_a = header[0].rsplit('_', 1)[0]
    sp_b = header[10].rsplit('_', 1)[0]
    return sp_a, sp_b


def extract_positions(result_tsv, work_dir):
    pos_a = os.path.join(work_dir, 'pos_A.txt')
    pos_b = os.path.join(work_dir, 'pos_B.txt')
    # awk: 1-indexed. Col 2=chr, Col 8=chr_pos for species A; Col 12=chr, Col 18=chr_pos for B
    subprocess.run(
        f"awk -F'\\t' 'NR>1{{print $2\"\\t\"$8}}' '{result_tsv}' | sort -u > '{pos_a}'",
        shell=True, check=True
    )
    subprocess.run(
        f"awk -F'\\t' 'NR>1{{print $12\"\\t\"$18}}' '{result_tsv}' | sort -u > '{pos_b}'",
        shell=True, check=True
    )
    return pos_a, pos_b


def run_vcftools(vcf_path, pos_file, out_prefix):
    cmd = f"vcftools --gzvcf '{vcf_path}' --site-pi --positions '{pos_file}' --out '{out_prefix}'"
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    pi_file = f"{out_prefix}.sites.pi"
    if not os.path.exists(pi_file):
        print(f"[WARN] vcftools did not produce {pi_file}", file=sys.stderr)
        print(result.stderr, file=sys.stderr)
        return None
    return pi_file


def load_pi(pi_file):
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


def merge_pi(result_tsv, pi_a_dict, pi_b_dict, output_file, sp_a, sp_b):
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
            key_a = (parts[1], parts[7])
            pi_a = pi_a_dict.get(key_a, 0.0)
            if pi_a > 0:
                matched_a += 1
            key_b = (parts[11], parts[17])
            pi_b = pi_b_dict.get(key_b, 0.0)
            if pi_b > 0:
                matched_b += 1
            new_row = parts[:10] + [str(pi_a)] + parts[10:] + [str(pi_b)]
            fout.write('\t'.join(new_row) + '\n')
    return total, matched_a, matched_b


def main():
    if len(sys.argv) < 3:
        print(f"Usage: {sys.argv[0]} <result.tsv> <vcf_base_dir>", file=sys.stderr)
        sys.exit(1)

    result_tsv = sys.argv[1]
    vcf_base = sys.argv[2]
    work_dir = os.path.dirname(os.path.abspath(result_tsv))
    output_file = os.path.join(work_dir, 'result_with_pi.tsv')

    if os.path.exists(output_file):
        print(f"[SKIP] {output_file} already exists")
        return

    sp_a, sp_b = extract_species_names(result_tsv)
    print(f"[INFO] {sp_a} vs {sp_b}")

    # Special VCF name mapping
    vcf_names = {
        'cotton': '05_S419.all.SNP.filter.miss0.2.maf0.05',
    }

    def vcf_path(species):
        name = vcf_names.get(species, species)
        return os.path.join(vcf_base, species, 'vcf', f'{name}.vcf.gz')

    vcf_a = vcf_path(sp_a)
    vcf_b = vcf_path(sp_b)
    if not os.path.exists(vcf_a):
        print(f"[SKIP] VCF not found: {vcf_a}")
        return
    if not os.path.exists(vcf_b):
        print(f"[SKIP] VCF not found: {vcf_b}")
        return

    # Step 1: Extract positions
    print("[STEP1] Extracting positions...")
    pos_a, pos_b = extract_positions(result_tsv, work_dir)
    cnt_a = int(subprocess.run(f"wc -l < '{pos_a}'", shell=True, capture_output=True, text=True).stdout.strip())
    cnt_b = int(subprocess.run(f"wc -l < '{pos_b}'", shell=True, capture_output=True, text=True).stdout.strip())
    print(f"  {sp_a}: {cnt_a} unique positions, {sp_b}: {cnt_b} unique positions")

    # Step 2: Run vcftools
    print("[STEP2] Running vcftools --site-pi...")
    pi_a_file = run_vcftools(vcf_a, pos_a, os.path.join(work_dir, 'pi_A'))
    if pi_a_file is None:
        print(f"[FAIL] vcftools failed for {sp_a}")
        return
    pi_b_file = run_vcftools(vcf_b, pos_b, os.path.join(work_dir, 'pi_B'))
    if pi_b_file is None:
        print(f"[FAIL] vcftools failed for {sp_b}")
        return

    # Step 3: Load Pi
    print("[STEP3] Loading Pi values...")
    pi_a_dict = load_pi(pi_a_file)
    pi_b_dict = load_pi(pi_b_file)
    print(f"  {sp_a}: {len(pi_a_dict)} Pi values, {sp_b}: {len(pi_b_dict)} Pi values")

    # Step 4: Merge
    print("[STEP4] Merging Pi into result.tsv...")
    total, matched_a, matched_b = merge_pi(result_tsv, pi_a_dict, pi_b_dict, output_file, sp_a, sp_b)
    print(f"[DONE] {total} rows, {sp_a} Pi>0: {matched_a} ({100*matched_a/total:.1f}%), {sp_b} Pi>0: {matched_b} ({100*matched_b/total:.1f}%)")
    print(f"  Output: {output_file}")


if __name__ == '__main__':
    main()
