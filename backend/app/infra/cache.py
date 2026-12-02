"""Process-level caches. Module-level mutable dicts (single uvicorn worker
assumed). Replaced when we add Redis-backed cache later."""
from collections import defaultdict

# species_id -> sample names from VCF header
vcf_samples_cache: dict[str, list[str]] = {}

# (species_id, chrom) -> vcf_path
vcf_chrom_map: dict[tuple[str, str], str] = {}

# comparison pair dir -> parsed MK rows
mk_cache: dict[str, list[dict]] = defaultdict(list)
