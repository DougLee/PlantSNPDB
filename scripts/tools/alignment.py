"""Align a pair of plant genes and report coding and genomic coordinates."""
import argparse

from _common import add_pair_args, resolve_pair, run_cli
from app.infra.alignment import align_orthologs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_pair_args(parser)
    args = parser.parse_args()
    query_gene, target_gene = resolve_pair(args)
    results = align_orthologs(args.query_species, args.target_species, query_gene, target_gene)
    return {
        "species_a": args.query_species, "species_b": args.target_species,
        "query_gene": query_gene, "target_gene": target_gene,
        "results": results, "count": len(results),
    }


if __name__ == "__main__":
    run_cli(main)
