"""Cross-species comparison (MK test) logic.

Slice #5: reads from sqlite mk_results table (indexed) instead of scanning
TSV files. available drops from 9-88s to milliseconds.

Direction policy: STRICT. mk_results rows are directional — Pn/Ps/pi_test are
computed from species_a's population VCF, so A_vs_B and B_vs_A are different
analyses. Both endpoints serve only the exact requested direction.
"""
import sqlite3
from ..config import DB_PATH


def _connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _gene_base(gene: str) -> str:
    return gene.split(".")[0]


_MK_COLS = "gene1, gene2, Dn, Ds, Pn, Ps, num_test_div, num_ref_div, pi_test_mean, pi_ref_mean, NI_MK, p_val_MK, NI_MKA, p_val_MKA"


def available(species: str, gene: str) -> dict:
    """List species + gene_pairs that have precomputed comparisons for (species, gene).
    Strict direction: only records where species is species_a. The reverse
    direction (species as B) is a DIFFERENT analysis — Pn/Ps/pi are anchored
    on species_a's population — so it must not be merged in here."""
    gene_base = _gene_base(gene)
    conn = _connect()
    seen: dict[str, list[dict]] = {}

    for r in conn.execute(
        "SELECT gene1, gene2, species_b FROM mk_results WHERE species_a=? AND gene1_base=?",
        (species, gene_base),
    ).fetchall():
        seen.setdefault(r["species_b"], []).append({"gene1": r["gene1"], "gene2": r["gene2"]})

    conn.close()
    comparisons = [{"species": sp, "gene_pairs": ps} for sp, ps in seen.items()]
    return {"comparisons": comparisons}


def results(species_a: str, species_b: str, gene_a: str) -> dict:
    """Full MK rows for all ortholog pairs of gene_a between two species.
    Strict direction: exact (species_a, species_b) match only, no reverse
    fallback — B_vs_A rows hold B-anchored polymorphism stats and must not
    be served for an A-side query."""
    gene_base = _gene_base(gene_a)
    conn = _connect()
    rows = conn.execute(
        f"SELECT {_MK_COLS} FROM mk_results WHERE species_a=? AND species_b=? AND gene1_base=?",
        (species_a, species_b, gene_base),
    ).fetchall()
    conn.close()
    return {"species_a": species_a, "species_b": species_b, "results": [dict(r) for r in rows]}
