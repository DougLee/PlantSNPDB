"""Species repository: pure SQL access, returns plain dicts."""
import json
import os
from ..infra import vcf
from ..config import DATA_DIR, PIPELINE_IO_DIR  # noqa: F401  (DATA_DIR used for vcf_files relpath)

CACHE_FILE = os.path.join(PIPELINE_IO_DIR, "species_list_cache.json")

# Process-wide cache for the full species list + VCF inventory. Both are
# static once data is loaded, so we compute once per process and serve from
# memory — this makes /api/species resilient to a busy shared server (it no
# longer re-globs 50 species dirs on every request).
# The result is also persisted to CACHE_FILE so container restarts do not
# require a slow re-scan. Delete CACHE_FILE to refresh after data changes.
_species_list_cache: list[dict] | None = None


def _load_from_file() -> list[dict] | None:
    if not os.path.exists(CACHE_FILE):
        return None
    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _save_to_file(species: list[dict]) -> None:
    try:
        os.makedirs(PIPELINE_IO_DIR, exist_ok=True)
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(species, f)
    except Exception:
        pass


def list_all(conn) -> list[dict]:
    """All species + VCF file list, ordered: cotton, sugarcane first, then by
    common_name. Cached process-wide and persisted across container restarts."""
    global _species_list_cache
    if _species_list_cache is not None:
        return _species_list_cache
    cached = _load_from_file()
    if cached is not None:
        _species_list_cache = cached
        return _species_list_cache
    cur = conn.execute("""
        SELECT id, latin_name, common_name, family, description,
               image, genome_assembly, sample_count, has_phenotype, has_genome, genome_fa
        FROM species
        ORDER BY CASE id
            WHEN 'cotton' THEN 0
            WHEN 'sugarcane' THEN 1
            ELSE 2
        END, common_name
    """)
    species = [dict(row) for row in cur.fetchall()]
    # Attach VCF file list (relative to species data dir) for each species
    for sp in species:
        vcfs = vcf.find_vcfs(sp["id"])
        sp["vcf_files"] = [os.path.relpath(v, os.path.join(DATA_DIR, sp["id"])) for v in vcfs]
    _species_list_cache = species
    _save_to_file(species)
    return species
