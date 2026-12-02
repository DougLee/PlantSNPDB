"""Query the same gene window and optional site analyses as the Variations Map."""

import argparse
from collections import defaultdict
from contextlib import closing
import math
import os
from pathlib import Path
import sqlite3
from statistics import fmean

from _common import run_cli


def trait_summary(rows, genotypes):
    """Compare the two most common observed genotypes as in GenoPhenoAssoc.vue."""
    groups = defaultdict(list)
    for row in rows:
        genotype = genotypes.get(row["sample_id"])
        value = row["trait_value"]
        if genotype and genotype not in {"NA", "NN"} and value is not None and math.isfinite(value):
            groups[genotype].append(value)
    top = sorted(groups.items(), key=lambda item: len(item[1]), reverse=True)[:2]
    summary = {
        "groups": [{"genotype": gt, "n": len(values), "values": values} for gt, values in top],
        "f_statistic": None, "significance": None,
    }
    if len(top) < 2:
        summary["note"] = "F requires two genotype groups with matched phenotype observations."
        return summary

    observations = [value for _, values in top for value in values]
    df_within = len(observations) - 2
    if df_within == 0:
        summary["note"] = "No residual degrees of freedom."
        return summary
    overall_mean = fmean(observations)
    between = within = 0.0
    for _, values in top:
        mean = fmean(values)
        between += len(values) * (mean - overall_mean) ** 2
        within += sum((value - mean) ** 2 for value in values)
    if within == 0:
        summary["note"] = "Zero within-group variance."
        if between > 0:
            summary.update(f_statistic="Infinity", significance="***")
        return summary
    f_stat = between / (within / df_within)
    summary.update(
        f_statistic=f_stat,
        significance=next((label for cutoff, label in [(10.8, "***"), (6.6, "**"), (3.8, "*")]
                           if f_stat > cutoff), "ns"),
    )
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--species", required=True, help="Species directory and catalogue ID")
    parser.add_argument("--gene", required=True, help="Gene ID in the species catalogue")
    parser.add_argument("--db", type=Path, help="Existing SQLite catalogue (default: DB_PATH or backend/plantsnpdb.sqlite)")
    parser.add_argument("--data-dir", type=Path, help="Root containing species directories (default: DATA_DIR or data/)")
    parser.add_argument("--position", type=int, help="One-based position from the returned window; include sample genotypes")
    parser.add_argument("--geo", action="store_true", help="Join site genotypes to geographic sample records")
    parser.add_argument("--trait", help="Compare this phenotype between the two most frequent matched genotypes")
    args = parser.parse_args()
    if (args.geo or args.trait is not None) and args.position is None:
        parser.error("--geo and --trait require --position")
    if args.position is not None and args.position < 1:
        parser.error("--position must be positive")
    if args.data_dir is not None:
        if not args.data_dir.is_dir():
            raise NotADirectoryError(f"Missing data directory: {args.data_dir}")
        os.environ["DATA_DIR"] = str(args.data_dir.resolve())

    from fastapi import HTTPException
    from app.config import DB_PATH
    from app.repositories import gene_repo, phenotype_repo
    from app.routers.snp import search_gene, get_genotypes, get_geo_genotypes

    db_path = (args.db or Path(DB_PATH)).resolve()
    if not db_path.is_file():
        raise FileNotFoundError(f"SQLite catalogue not found: {db_path}")
    with closing(sqlite3.connect(f"{db_path.as_uri()}?mode=ro", uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        try:
            result = search_gene(args.gene, args.species, 3000, conn)
        except HTTPException as exc:
            raise ValueError(f"{args.species}/{args.gene}: {exc.detail}") from exc
        result["cds"] = gene_repo.get_cds(args.species, args.gene)
        result["protein"] = gene_repo.get_protein(args.species, args.gene)
        if args.position is None:
            return result
        if not any(variant["pos"] == args.position for variant in result["snps"]):
            raise ValueError(result["vcf_error"] or f"No variant at position {args.position} in {result['region_query']}")
        chrom = result["gene"]["chrom"]
        site = get_genotypes(args.species, chrom, args.position)
        if "error" in site:
            raise ValueError(site["error"])
        result["site"] = site
        if args.geo:
            geo = get_geo_genotypes(args.species, chrom, args.position, conn)
            if "error" in geo:
                raise ValueError(geo["error"])
            site["geography"] = geo
        if args.trait is not None:
            rows = phenotype_repo.get_raw(conn, args.species, args.trait)
            if not rows:
                raise ValueError(f"No observations for trait {args.trait!r} in species {args.species!r}")
            site["phenotype"] = {"trait": args.trait, **trait_summary(rows, site["genotypes"])}
        return result


if __name__ == "__main__":
    run_cli(main)
