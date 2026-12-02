"""Search a target species' protein database with the PlantSNPDB ortholog method."""
import argparse
from pathlib import Path

from _common import run_cli
from app.infra.mmseqs import (
    DEFAULT_COVERAGE,
    DEFAULT_MIN_SEQ_ID,
    DEFAULT_SENSITIVITY,
    mmseqs_ortholog,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target-species", required=True, help="Target protein database species ID")
    parser.add_argument("--query-species", help="Source species ID when querying by gene")
    query = parser.add_mutually_exclusive_group(required=True)
    query.add_argument("--query-gene", help="Gene ID in the source species' protein FASTA")
    query.add_argument("--protein-file", type=Path, help="File containing a protein sequence (FASTA or plain text)")
    parser.add_argument("--sensitivity", type=float, default=DEFAULT_SENSITIVITY,
                        help="MMseqs2 search sensitivity (default: %(default)s)")
    parser.add_argument("--coverage", type=float, default=DEFAULT_COVERAGE,
                        help="Minimum query coverage as a fraction (default: %(default)s)")
    parser.add_argument("--min-seq-id", type=float, default=DEFAULT_MIN_SEQ_ID,
                        help="Minimum sequence identity as a fraction (default: %(default)s)")
    args = parser.parse_args()

    sequence = None
    if args.protein_file is not None:
        if args.query_species:
            parser.error("--query-species applies only to --query-gene")
        sequence = args.protein_file.read_text(encoding="utf-8").strip()
        if not sequence:
            raise ValueError("The protein file is empty.")
    elif not args.query_species:
        parser.error("--query-gene requires --query-species")
    elif args.query_species == args.target_species:
        parser.error("Query and target species must differ.")

    results = mmseqs_ortholog(
        args.query_species, args.query_gene, args.target_species,
        query_sequence=sequence, sensitivity=args.sensitivity,
        coverage=args.coverage, min_seq_id=args.min_seq_id,
    )
    results.sort(key=lambda hit: (hit["evalue"], -hit["pident"]))
    return {
        "species_a": args.query_species, "gene": args.query_gene,
        "species_b": args.target_species, "results": results, "count": len(results),
    }


if __name__ == "__main__":
    run_cli(main)
