"""Shared command-line support for running PlantSNPDB methods from a checkout."""

import argparse
import json
import math
import sqlite3
import sys
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))


def add_pair_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--query-species", required=True, help="Query species directory name")
    parser.add_argument("--query-gene", required=True, help="Query gene ID")
    parser.add_argument("--target-species", required=True, help="Target species directory name")
    parser.add_argument("--target-gene", help="Target gene ID (default: best MMseqs2 hit)")


def resolve_pair(args: argparse.Namespace) -> tuple[str, str]:
    if args.query_species == args.target_species:
        raise ValueError("Choose two different species for a cross-species comparison.")
    if args.target_gene:
        return args.query_gene, args.target_gene

    from app.infra.mmseqs import mmseqs_ortholog

    hits = mmseqs_ortholog(args.query_species, args.query_gene, args.target_species)
    if not hits:
        raise ValueError(f"No ortholog candidate for {args.query_gene} in {args.target_species}.")
    best = min(hits, key=lambda hit: (hit["evalue"], -hit["pident"]))
    return best["query"], best["target"]


def _json_value(value):
    # VCFtools can report a non-finite site estimate when too few alleles are called.
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {key: _json_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_value(item) for item in value]
    return value


def run_cli(main) -> None:
    try:
        result = main()
        json.dump(_json_value(result), sys.stdout, ensure_ascii=False, indent=2, allow_nan=False)
        print()
    except BrokenPipeError:
        raise SystemExit(0)
    except (ImportError, OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
        print(f"{Path(sys.argv[0]).name}: {exc}", file=sys.stderr)
        raise SystemExit(1)
