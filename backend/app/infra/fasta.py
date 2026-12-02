"""FASTA reading by gene_id, cached per file.

Slice #14: protein/CDS sequences move OUT of sqlite (which held them as raw
text, bloating the DB to 8.3G). Now read from the source .fa files on disk,
which already sit in /data/{species}/ alongside the sqlite.
"""
import os
import glob
from ..config import DATA_DIR

# path -> {gene_id: sequence}
_fa_cache: dict[str, dict[str, str]] = {}


def find_fa(species: str, kind: str) -> str | None:
    """kind: 'pep' or 'cds'. Locate the FASTA for a species (handles the
    cotton 04_...pep.fa naming and the {species}_pep.fa convention)."""
    sp_dir = os.path.join(DATA_DIR, species)
    patterns = {
        "pep": ["*pep*.fa", "*pep*.fasta", "*.protein*.fa"],
        "cds": ["*CDS*.fa", "*cds*.fa", "*CDS*.fasta"],
    }.get(kind, [])
    for pat in patterns:
        matches = glob.glob(os.path.join(sp_dir, pat))
        if matches:
            return matches[0]
    return None


def load_fasta(path: str) -> dict[str, str]:
    if path in _fa_cache:
        return _fa_cache[path]
    d: dict[str, str] = {}
    cur_id: str | None = None
    chunks: list[str] = []
    with open(path) as f:
        for line in f:
            line = line.rstrip("\n")
            if line.startswith(">"):
                if cur_id is not None:
                    d[cur_id] = "".join(chunks)
                cur_id = line[1:].strip().split()[0]
                chunks = []
            else:
                chunks.append(line.strip())
        if cur_id is not None:
            d[cur_id] = "".join(chunks)
    _fa_cache[path] = d
    return d


def get_sequence(species: str, kind: str, gene_id: str) -> str | None:
    """Return sequence for gene_id. FASTA header id conventions vary across
    species assemblies — .t1/.t2 for cotton and Beta, .1 for Citrullus, etc. —
    so try the exact id first, then common transcript suffixes, then any header
    whose id is the base or base + '.<suffix>'."""
    path = find_fa(species, kind)
    if not path:
        return None
    fa = load_fasta(path)
    base = gene_id.split(".")[0]
    # Exact id, then common transcript-id conventions across assemblies.
    for candidate in (gene_id, base + ".t1", base + ".t2", base + ".1", base):
        if candidate in fa:
            return fa[candidate]
    # Fallback: any header whose id == base or base + ".<suffix>" (.2, .p01, …).
    for key in fa:
        if key == base or key.startswith(base + "."):
            return fa[key]
    return None
