"""Gene / feature / sequence repository (pure SQL)."""


def get_gene(conn, gene_id: str, species: str):
    return conn.execute(
        "SELECT * FROM genes WHERE id = ? AND species_id = ?", (gene_id, species)
    ).fetchone()


def get_features_for_gene(conn, gene_id: str, species: str) -> list[dict]:
    # Hierarchical: Gene -> mRNA -> CDS/Exon (same as old main.py)
    sub_ids = [r[0] for r in conn.execute(
        "SELECT id FROM features WHERE gene_id = ? AND species_id = ?", (gene_id, species)
    ).fetchall()]
    all_ids = [gene_id] + sub_ids
    placeholders = ",".join(["?"] * len(all_ids))
    cur = conn.execute(
        f"SELECT * FROM features WHERE gene_id IN ({placeholders}) ORDER BY start", all_ids
    )
    return [dict(r) for r in cur.fetchall()]


def get_protein(species: str, gene_id: str):
    """Read protein sequence from pep.fa (slice #14: out of sqlite)."""
    from ..infra import fasta
    seq = fasta.get_sequence(species, "pep", gene_id)
    return {"sequence": seq} if seq is not None else None


def get_cds(species: str, gene_id: str):
    """Read CDS sequence from cds.fa (slice #14)."""
    from ..infra import fasta
    seq = fasta.get_sequence(species, "cds", gene_id)
    return {"sequence": seq} if seq is not None else None
