"""Report site-wise nucleotide diversity for both species in a gene alignment."""
import argparse

from _common import add_pair_args, resolve_pair, run_cli
from app.infra.diversity import diversity_with_pi


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_pair_args(parser)
    args = parser.parse_args()
    query_gene, target_gene = resolve_pair(args)
    results, warnings = diversity_with_pi(
        args.query_species, args.target_species, query_gene, target_gene
    )
    return {
        "species_a": args.query_species, "species_b": args.target_species,
        "query_gene": query_gene, "target_gene": target_gene,
        "results": results, "count": len(results), "warnings": warnings,
    }


if __name__ == "__main__":
    run_cli(main)
