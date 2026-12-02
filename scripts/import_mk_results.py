#!/usr/bin/env python3
"""Slice #5: import mk_results tsv → sqlite (indexed) for ms-level available/results.

Run on the host (writes the sqlite file; container mounts it :ro and only reads).
Re-runnable (DROPs + recreates mk_results table each run).

Usage: python import_mk_results.py [db_path] [comparisons_dir]
"""
import sqlite3
import os
import glob
import sys

DB = sys.argv[1] if len(sys.argv) > 1 else "plantsnpdb.sqlite"
COMPARISONS_DIR = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
    os.path.dirname(os.path.abspath(DB)), "..", "data", "comparisons"
)


def to_num(v):
    try:
        f = float(v)
        return int(f) if f == int(f) else f
    except (ValueError, TypeError):
        return v


def main():
    conn = sqlite3.connect(DB)
    conn.execute("DROP INDEX IF EXISTS idx_mk_a_g1")
    conn.execute("DROP INDEX IF EXISTS idx_mk_b_g2")
    conn.execute("DROP INDEX IF EXISTS idx_mk_pair")
    conn.execute("DROP TABLE IF EXISTS mk_results")
    conn.execute("""CREATE TABLE mk_results (
        species_a TEXT, species_b TEXT,
        gene1 TEXT, gene1_base TEXT, gene2 TEXT, gene2_base TEXT,
        Dn REAL, Ds REAL, Pn REAL, Ps REAL,
        num_test_div REAL, num_ref_div REAL,
        pi_test_mean REAL, pi_ref_mean REAL,
        NI_MK REAL, p_val_MK REAL, NI_MKA REAL, p_val_MKA REAL
    )""")

    tsvs = glob.glob(os.path.join(COMPARISONS_DIR, "*", "mk_results_batch.tsv"))
    count = 0
    pairs = 0
    for tsv in tsvs:
        pair = os.path.basename(os.path.dirname(tsv))
        a, _, b = pair.partition("_vs_")
        if not a or not b:
            continue
        pairs += 1
        with open(tsv) as f:
            f.readline()  # header
            for line in f:
                parts = line.strip().split("\t")
                if len(parts) < 14:
                    continue
                vals = [to_num(parts[i]) for i in range(14)]
                g1, g2 = vals[0], vals[1]
                conn.execute(
                    "INSERT INTO mk_results VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    [a, b, g1, str(g1).split(".")[0], g2, str(g2).split(".")[0]] + vals[2:],
                )
                count += 1

    # Indexes after insert (faster). These make available/results ms-level.
    conn.execute("CREATE INDEX idx_mk_a_g1 ON mk_results(species_a, gene1_base)")
    conn.execute("CREATE INDEX idx_mk_b_g2 ON mk_results(species_b, gene2_base)")
    conn.execute("CREATE INDEX idx_mk_pair ON mk_results(species_a, species_b)")
    conn.commit()
    conn.close()
    print(f"imported {count} rows from {pairs} pairs → {DB}")


if __name__ == "__main__":
    main()
