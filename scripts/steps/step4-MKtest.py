#!/usr/bin/env python3
"""
Batch MK test: single-pass over result_with_pi.tsv
Outputs one line per gene pair with MK + MKA test results.
"""

import sys
from scipy.stats import chisquare, fisher_exact


def flush(gene_a, gene_b, stats):
    Dn = stats['Dn']
    Ds = stats['Ds']
    Pn = stats['Pn']
    Ps = stats['Ps']
    num_ref_div = stats['num_ref_div']
    num_test_div = stats['num_test_div']
    num_ref_pol = stats['num_ref_pol']
    num_test_pol = stats['num_test_pol']
    pi_ref_sum = stats['pi_ref_sum']
    pi_test_sum = stats['pi_test_sum']

    # MK test
    NI_MK = (Dn / Ds) / (Pn / Ps) if Ds > 0 and Ps > 0 else float('nan')
    p_val_MK = fisher_exact([[Dn, Ds], [Pn, Ps]], alternative='two-sided')[1]

    # MKA test
    pi_ref_mean = pi_ref_sum / num_ref_pol if num_ref_pol > 0 else 0
    pi_test_mean = pi_test_sum / num_test_pol if num_test_pol > 0 else 0
    NI_MKA = (pi_test_mean / pi_ref_mean) / (num_test_div / num_ref_div) if pi_ref_mean > 0 and num_ref_div > 0 else float('nan')
    if pi_ref_mean + pi_test_mean > 0 and num_test_div + num_ref_div > 0:
        p_val_MKA = chisquare(
            f_obs=[pi_test_mean / (pi_ref_mean + pi_test_mean), pi_ref_mean / (pi_ref_mean + pi_test_mean)],
            f_exp=[num_test_div / (num_test_div + num_ref_div), num_ref_div / (num_test_div + num_ref_div)]
        )[1]
    else:
        p_val_MKA = float('nan')

    print(f"{gene_a}\t{gene_b}\t{Dn}\t{Ds}\t{Pn}\t{Ps}\t{num_test_div}\t{num_ref_div}\t{pi_test_mean}\t{pi_ref_mean}\t{NI_MK}\t{p_val_MK}\t{NI_MKA}\t{p_val_MKA}")


def new_stats():
    return {
        'Dn': 1, 'Ds': 1, 'Pn': 1, 'Ps': 1,
        'num_ref_div': 1, 'num_test_div': 1,
        'num_ref_pol': 1, 'num_test_pol': 1,
        'pi_ref_sum': 0.001, 'pi_test_sum': 0.001,
    }


def main():
    if len(sys.argv) != 2:
        print(f"Usage: {sys.argv[0]} <result_with_pi.tsv>", file=sys.stderr)
        sys.exit(1)

    infile = sys.argv[1]
    cur_pair = None
    stats = None
    count = 0

    # header
    print("gene1\tgene2\tDn\tDs\tPn\tPs\tnum_test_div\tnum_ref_div\tpi_test_mean\tpi_ref_mean\tNI_MK\tp_val_MK\tNI_MKA\tp_val_MKA")

    with open(infile, 'r') as f:
        for line in f:
            if line.startswith('oat') or line.startswith('#'):
                continue

            cols = line.rstrip().split('\t')
            if len(cols) < 22:
                continue

            # skip header
            try:
                int(cols[9])
            except ValueError:
                continue

            gene_a = cols[0]
            gene_b = cols[11]
            pair = (gene_a, gene_b)

            AA_a = cols[3]
            AA_b = cols[14]
            if AA_a == '-' or AA_b == '-':
                continue

            # flush previous pair when gene pair changes
            if pair != cur_pair:
                if cur_pair is not None:
                    flush(cur_pair[0], cur_pair[1], stats)
                    count += 1
                    if count % 1000 == 0:
                        print(f"[progress] {count} gene pairs processed", file=sys.stderr)
                cur_pair = pair
                stats = new_stats()

            NT_a = cols[5]
            NT_b = cols[16]
            deg_a = int(cols[9])
            pi_a = float(cols[10])
            pi_b = float(cols[21])

            # MK test
            if pi_a == 0 and pi_b == 0:
                if NT_a != NT_b:
                    if AA_a == AA_b:
                        stats['Ds'] += 1
                    else:
                        stats['Dn'] += 1
            elif pi_a > 0:
                if NT_a != NT_b:
                    if AA_a == AA_b:
                        stats['Ps'] += 1
                    else:
                        stats['Pn'] += 1

            # MKA test
            if NT_a != NT_b:
                if deg_a == 4:
                    stats['num_ref_div'] += 1
                else:
                    stats['num_test_div'] += 1

            if deg_a == 4:
                stats['pi_ref_sum'] += pi_a
                stats['num_ref_pol'] += 1
            else:
                stats['pi_test_sum'] += pi_a
                stats['num_test_pol'] += 1

        # flush last pair
        if cur_pair is not None:
            flush(cur_pair[0], cur_pair[1], stats)
            count += 1

        print(f"[done] {count} gene pairs processed", file=sys.stderr)


if __name__ == '__main__':
    main()
