"""Compute MK/MKA statistics or look up precomputed results for a species pair."""
import argparse
from pathlib import Path

from _common import add_pair_args, resolve_pair, run_cli
from app.config import DB_PATH
from app.infra.diversity import diversity_with_pi
from app.services import compare_service


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_pair_args(parser)
    parser.add_argument(
        "--precomputed", action="store_true",
        help="Read existing MK rows from DB_PATH in the requested species direction. "
             "Returns all matching targets unless --target-gene specifies an exact ID.",
    )
    args = parser.parse_args()
    if args.precomputed:
        if not Path(DB_PATH).is_file():
            raise FileNotFoundError(f"Set DB_PATH to an existing SQLite database containing mk_results: {DB_PATH}")
        lookup = compare_service.results(args.query_species, args.target_species, args.query_gene)
        if args.target_gene is not None:
            lookup["results"] = [row for row in lookup["results"] if row["gene2"] == args.target_gene]
        return lookup

    from app.infra.mktest import mk_compute

    query_gene, target_gene = resolve_pair(args)
    rows, warnings = diversity_with_pi(
        args.query_species, args.target_species, query_gene, target_gene
    )
    if not rows:
        raise ValueError("No aligned sites are available for the MK test.")
    result = mk_compute(rows, args.query_species, args.target_species, query_gene, target_gene)
    return {
        "species_a": args.query_species, "species_b": args.target_species,
        "query_gene": query_gene, "target_gene": target_gene,
        "results": [result], "warnings": warnings,
    }


if __name__ == "__main__":
    run_cli(main)
