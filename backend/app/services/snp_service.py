"""SNP business logic: CDS/protein offset calculation (extracted from old main.py
to make it unit-testable)."""


def compute_cds_offsets(snps: list[dict], features: list[dict], gene: dict) -> list[dict]:
    """Annotate each snp with cds_pos and protein_pos based on CDS feature layout."""
    cds_features = sorted([f for f in features if f["type"].upper() == "CDS"],
                          key=lambda x: x["start"])
    is_reverse = gene.get("strand") == "-"
    for snp in snps:
        snp["cds_pos"] = None
        snp["protein_pos"] = None
        cumulative = 0
        for f in cds_features:
            if f["start"] <= snp["pos"] <= f["end"]:
                if not is_reverse:
                    offset = cumulative + (snp["pos"] - f["start"])
                else:
                    offset = cumulative + (f["end"] - snp["pos"])
                snp["cds_pos"] = offset
                snp["protein_pos"] = offset // 3
                break
            cumulative += (f["end"] - f["start"] + 1)
    return snps
