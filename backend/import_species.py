"""
Unified species data importer for PlantSNPDB.
Replaces parse_gff.py and init_omics.py.

Usage:
  # Import all species under data/
  python import_species.py --data-dir ../data/

  # Import a single species
  python import_species.py --data-dir ../data/ --only cotton

Expected directory structure:
  data/{species_id}/
    ├── *.genome.gff          # Gene annotation
    ├── *.CDS.fa              # CDS sequences
    ├── *.pep.fa              # Protein sequences
    ├── vcf/                  # VCF subdirectory
    │   ├── *.vcf.gz
    │   └── *.vcf.gz.tbi
    └── *.csv                 # Phenotype data (optional)
"""

import sqlite3
import pandas as pd
import os
import glob
import gzip
import argparse
import re
import json

DB_PATH = "plantsnpdb.sqlite"

# Slice #14: 蛋白/CDS 序列改读源 .fa 文件(见 app/infra/fasta.py),不再入库。
# 默认跳过序列表创建与导入,避免库重新膨胀(曾因此涨到 14G)。需要旧行为时
# 设环境变量 PLANTSNP_STORE_SEQUENCES=1。
STORE_SEQUENCES = os.environ.get("PLANTSNP_STORE_SEQUENCES") == "1"


# ──────────────────────────────────────────────
# Schema
# ──────────────────────────────────────────────

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # New species metadata table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS species (
            id TEXT PRIMARY KEY,
            latin_name TEXT NOT NULL,
            common_name TEXT,
            family TEXT,
            description TEXT,
            image TEXT,
            genome_assembly TEXT,
            sample_count INTEGER DEFAULT 0,
            has_phenotype INTEGER DEFAULT 0,
            has_genome INTEGER DEFAULT 0,
            genome_fa TEXT DEFAULT ''
        )
    """)

    # genes table — composite PK (id, species_id) to support same gene ID across species
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS genes (
            id TEXT,
            chrom TEXT,
            start INTEGER,
            end INTEGER,
            strand TEXT,
            species_id TEXT,
            PRIMARY KEY (id, species_id)
        )
    """)
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_genes_species ON genes(species_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_chrom_start ON genes(chrom, start)")

    # features table — add species_id column
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS features (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            gene_id TEXT,
            type TEXT,
            start INTEGER,
            end INTEGER,
            phase TEXT
        )
    """)
    _add_column_if_missing(cursor, "features", "species_id", "TEXT")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_features_species ON features(species_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_gene_id ON features(gene_id)")

    # Omics tables (already have species_id)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS phenotypes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            species_id TEXT,
            sample_id TEXT,
            trait_key TEXT,
            trait_value REAL
        )
    """)
    # Slice #14: 序列表默认不再创建(序列改读 .fa)。仅在显式开启时建。
    if STORE_SEQUENCES:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS proteins (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                species_id TEXT,
                gene_id TEXT,
                sequence TEXT
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS cds_sequences (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                species_id TEXT,
                gene_id TEXT,
                sequence TEXT
            )
        """)
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_pheno_species ON phenotypes(species_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_pheno_sample ON phenotypes(sample_id)")
    if STORE_SEQUENCES:
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_protein_species_gene ON proteins(species_id, gene_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_cds_species_gene ON cds_sequences(species_id, gene_id)")

    conn.commit()
    return conn


def _add_column_if_missing(cursor, table, column, col_type):
    """Add a column to a table if it doesn't already exist."""
    cursor.execute(f"PRAGMA table_info({table})")
    existing = [row[1] for row in cursor.fetchall()]
    if column not in existing:
        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_type}")


# ──────────────────────────────────────────────
# File discovery
# ──────────────────────────────────────────────

def find_file(directory, pattern):
    """Find first file matching glob pattern in directory."""
    matches = glob.glob(os.path.join(directory, pattern))
    return matches[0] if matches else None


def find_gff(directory):
    return find_file(directory, "*.gff") or find_file(directory, "*.gff3") or find_file(directory, "*.genome.gff")


def find_cds(directory):
    return find_file(directory, "*CDS*.fa") or find_file(directory, "*cds*.fa")


def find_pep(directory):
    return find_file(directory, "*pep*.fa") or find_file(directory, "*PEP*.fa")


def find_genome_fa(directory):
    """Find genome FASTA (excluding CDS/pep)."""
    for f in glob.glob(os.path.join(directory, "*.fa")):
        basename = os.path.basename(f).lower()
        if 'cds' not in basename and 'pep' not in basename:
            return f
    return None


def find_vcfs(directory):
    """Find all VCF files. Prefer vcf/ subdirectory, fallback to root."""
    vcf_dir = os.path.join(directory, "vcf")
    if os.path.isdir(vcf_dir):
        return sorted(glob.glob(os.path.join(vcf_dir, "*.vcf.gz")))
    # Fallback: root of species directory (legacy layout)
    return sorted(glob.glob(os.path.join(directory, "*.vcf.gz")))


def find_phenotype_csv(directory):
    """Find phenotype CSV file."""
    for f in glob.glob(os.path.join(directory, "*.csv")):
        basename = os.path.basename(f).lower()
        if any(kw in basename for kw in ['phenotype', 'biaoxing', 'trait']):
            return f
    # Fallback: any CSV
    csvs = glob.glob(os.path.join(directory, "*.csv"))
    return csvs[0] if csvs else None


def read_vcf_sample_count(vcf_path):
    """Read the #CHROM header line to count samples."""
    try:
        with gzip.open(vcf_path, 'rt') as f:
            for line in f:
                if line.startswith("#CHROM"):
                    cols = line.strip().split('\t')
                    return len(cols) - 9  # First 9 cols are fixed VCF fields
    except Exception:
        pass
    return 0


def read_vcf_first_chrom(vcf_path):
    """Read the first data line of a VCF to get the CHROM column value."""
    try:
        with gzip.open(vcf_path, 'rt') as f:
            for line in f:
                if line.startswith('#'):
                    continue
                cols = line.split('\t', 2)
                if len(cols) >= 1:
                    return cols[0]
    except Exception:
        pass
    return None


# ──────────────────────────────────────────────
# Import functions
# ──────────────────────────────────────────────

def import_species_metadata(cursor, species_id, data_dir):
    """Insert or update species metadata row."""
    # Derive names from directory: e.g., 'cotton' or 'arabidopsis_thaliana'
    # Use species_id as-is for common_name if no mapping exists
    latin_name = species_id.replace('_', ' ')
    # Capitalize first letter of each word for display
    common_name = species_id.replace('_', ' ').title()

    # Try to get sample count from VCF
    vcfs = find_vcfs(data_dir)
    sample_count = 0
    if vcfs:
        sample_count = read_vcf_sample_count(vcfs[0])

    # Check for phenotype data
    pheno_csv = find_phenotype_csv(data_dir)
    has_phenotype = 1 if pheno_csv else 0

    # Check for genome FASTA
    genome_fa_path = find_genome_fa(data_dir)
    has_genome = 1 if genome_fa_path else 0
    genome_fa = os.path.basename(genome_fa_path) if genome_fa_path else ''

    # Derive genome assembly name from GFF filename
    gff_path = find_gff(data_dir)
    genome_assembly = ''
    if gff_path:
        basename = os.path.basename(gff_path)
        # Remove .genome.gff extension
        genome_assembly = re.sub(r'\.(genome\.)?gff3?$', '', basename)

    # Image path convention
    image = f'/images/{species_id}.png'

    cursor.execute("""
        INSERT OR REPLACE INTO species
        (id, latin_name, common_name, family, description, image, genome_assembly,
         sample_count, has_phenotype, has_genome, genome_fa)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        species_id, latin_name, common_name, '', '', image,
        genome_assembly, sample_count, has_phenotype, has_genome, genome_fa
    ))

    return {
        'sample_count': sample_count,
        'has_phenotype': has_phenotype,
        'vcf_count': len(vcfs)
    }


def import_gff(cursor, species_id, gff_path):
    """Parse GFF3 file, insert into genes and features tables."""
    if not gff_path or not os.path.exists(gff_path):
        print(f"  [SKIP] GFF not found")
        return 0, 0

    print(f"  [GFF] {os.path.basename(gff_path)}")
    col_names = ['chrom', 'source', 'type', 'start', 'end', 'score', 'strand', 'phase', 'attributes']
    df = pd.read_csv(gff_path, sep='\t', comment='#', names=col_names, dtype={'start': int, 'end': int})

    genes_data = []
    features_data = []

    for _, row in df.iterrows():
        attrs = {k.split('=')[0]: k.split('=')[1] for k in str(row['attributes']).split(';') if '=' in k}

        if row['type'] == 'gene':
            gene_id = attrs.get('ID', '')
            if gene_id:
                genes_data.append((gene_id, row['chrom'], row['start'], row['end'], row['strand'], species_id))

        elif row['type'] in ['CDS', 'exon', 'three_prime_UTR', 'five_prime_UTR', 'mRNA']:
            parent = attrs.get('Parent', '')
            gene_id = parent.split('.')[0] if '.' in parent else parent
            if gene_id:
                features_data.append((gene_id, row['type'], row['start'], row['end'], row['phase'], species_id))

    cursor.executemany(
        "INSERT OR IGNORE INTO genes (id, chrom, start, end, strand, species_id) VALUES (?, ?, ?, ?, ?, ?)",
        genes_data
    )
    cursor.executemany(
        "INSERT INTO features (gene_id, type, start, end, phase, species_id) VALUES (?, ?, ?, ?, ?, ?)",
        features_data
    )

    print(f"    → {len(genes_data)} genes, {len(features_data)} features")
    return len(genes_data), len(features_data)


def import_fasta(cursor, species_id, fa_path, table_name, label):
    """Parse FASTA file, insert into proteins or cds_sequences table."""
    if not fa_path or not os.path.exists(fa_path):
        print(f"  [SKIP] {label} FASTA not found")
        return 0

    print(f"  [{label}] {os.path.basename(fa_path)}")
    data = []
    current_id = None
    current_seq = []

    with open(fa_path, 'r') as f:
        for line in f:
            line = line.strip()
            if line.startswith('>'):
                if current_id:
                    gene_id = current_id.split('.')[0]
                    data.append((species_id, gene_id, ''.join(current_seq)))
                current_id = line[1:]
                current_seq = []
            else:
                current_seq.append(line)

        if current_id:
            gene_id = current_id.split('.')[0]
            data.append((species_id, gene_id, ''.join(current_seq)))

    cursor.executemany(
        f"INSERT INTO {table_name} (species_id, gene_id, sequence) VALUES (?, ?, ?)",
        data
    )
    print(f"    → {len(data)} sequences")
    return len(data)


def import_phenotypes(cursor, species_id, csv_path):
    """Parse phenotype CSV, insert into phenotypes table."""
    if not csv_path or not os.path.exists(csv_path):
        print(f"  [SKIP] Phenotype CSV not found")
        return 0

    print(f"  [PHENO] {os.path.basename(csv_path)}")
    df = pd.read_csv(csv_path)
    traits = df.columns[1:]

    data = []
    for _, row in df.iterrows():
        sample_id = str(row.iloc[0])
        for trait in traits:
            val = row[trait]
            try:
                val = float(val)
                data.append((species_id, sample_id, trait, val))
            except (ValueError, TypeError):
                continue

    cursor.executemany(
        "INSERT INTO phenotypes (species_id, sample_id, trait_key, trait_value) VALUES (?, ?, ?, ?)",
        data
    )
    print(f"    → {len(data)} records, {len(traits)} traits")
    return len(data)


def import_vcf_info(cursor, species_id, data_dir):
    """Scan VCF files for metadata (sample count). Returns vcf file count."""
    vcfs = find_vcfs(data_dir)
    if not vcfs:
        print(f"  [SKIP] No VCF files found in vcf/")
        return 0

    for vcf in vcfs:
        has_index = os.path.exists(vcf + '.tbi') or os.path.exists(vcf + '.csi')
        status = "✓ indexed" if has_index else "⚠ NO INDEX"
        chrom = read_vcf_first_chrom(vcf) or "?"
        print(f"  [VCF] {os.path.basename(vcf)} → chrom={chrom} {status}")

    return len(vcfs)


def clean_species_data(cursor, species_id):
    """Delete all data for a species (for idempotent re-import)."""
    tables = ['genes', 'features', 'phenotypes']
    if STORE_SEQUENCES:
        tables += ['proteins', 'cds_sequences']
    for table in tables:
        cursor.execute(f"DELETE FROM {table} WHERE species_id = ?", (species_id,))
    cursor.execute("DELETE FROM species WHERE id = ?", (species_id,))


# ──────────────────────────────────────────────
# Species name overrides
# ──────────────────────────────────────────────

# Common name overrides for well-known species
SPECIES_NAMES = {
    'cotton': {'common_name': 'Cotton', 'latin_name': 'Gossypium hirsutum', 'family': 'Malvaceae'},
    'sugarcane': {'common_name': 'Sugarcane', 'latin_name': 'Saccharum officinarum', 'family': 'Poaceae'},
    'rapeseed': {'common_name': 'Rapeseed', 'latin_name': 'Brassica napus', 'family': 'Brassicaceae'},
    'cabbage': {'common_name': 'Cabbage', 'latin_name': 'Brassica rapa', 'family': 'Brassicaceae'},
    'tomato': {'common_name': 'Tomato', 'latin_name': 'Solanum lycopersicum', 'family': 'Solanaceae'},
    'soybean': {'common_name': 'Soybean', 'latin_name': 'Glycine max', 'family': 'Fabaceae'},
    'millet': {'common_name': 'Millet', 'latin_name': 'Setaria italica', 'family': 'Poaceae'},
    'rice': {'common_name': 'Rice', 'latin_name': 'Oryza sativa', 'family': 'Poaceae'},
    'wheat': {'common_name': 'Wheat', 'latin_name': 'Triticum aestivum', 'family': 'Poaceae'},
    'maize': {'common_name': 'Maize', 'latin_name': 'Zea mays', 'family': 'Poaceae'},
    'arabidopsis_thaliana': {'common_name': 'Thale Cress', 'latin_name': 'Arabidopsis thaliana', 'family': 'Brassicaceae'},
    'potato': {'common_name': 'Potato', 'latin_name': 'Solanum tuberosum', 'family': 'Solanaceae'},
    'barley': {'common_name': 'Barley', 'latin_name': 'Hordeum vulgare', 'family': 'Poaceae'},
    'tea': {'common_name': 'Tea', 'latin_name': 'Camellia sinensis', 'family': 'Theaceae'},
    'apple': {'common_name': 'Apple', 'latin_name': 'Malus domestica', 'family': 'Rosaceae'},
    'peach': {'common_name': 'Peach', 'latin_name': 'Prunus persica', 'family': 'Rosaceae'},
    'grape': {'common_name': 'Grape', 'latin_name': 'Vitis vinifera', 'family': 'Vitaceae'},
    'peanut': {'common_name': 'Peanut', 'latin_name': 'Arachis hypogaea', 'family': 'Fabaceae'},
    'poplar': {'common_name': 'Poplar', 'latin_name': 'Populus trichocarpa', 'family': 'Salicaceae'},
    'sorghum': {'common_name': 'Sorghum', 'latin_name': 'Sorghum bicolor', 'family': 'Poaceae'},
}


def get_species_display_names(species_id):
    """Get display names for a species, falling back to formatted directory name."""
    if species_id in SPECIES_NAMES:
        return SPECIES_NAMES[species_id]
    return {
        'common_name': species_id.replace('_', ' ').title(),
        'latin_name': species_id.replace('_', ' '),
        'family': ''
    }


# ──────────────────────────────────────────────
# Main import logic
# ──────────────────────────────────────────────

def import_one_species(conn, species_id, data_dir):
    """Import all data for a single species."""
    cursor = conn.cursor()

    print(f"\n{'='*60}")
    print(f"Importing: {species_id}")
    print(f"Directory: {data_dir}")
    print(f"{'='*60}")

    # Clean existing data for idempotency
    clean_species_data(cursor, species_id)

    # 1. Species metadata
    meta = import_species_metadata(cursor, species_id, data_dir)
    names = get_species_display_names(species_id)
    # Update with proper display names
    cursor.execute("""
        UPDATE species SET common_name = ?, latin_name = ?, family = ?
        WHERE id = ?
    """, (names['common_name'], names['latin_name'], names['family'], species_id))

    print(f"  Display: {names['common_name']} ({names['latin_name']})")
    print(f"  Samples: {meta['sample_count']}, VCFs: {meta['vcf_count']}, Phenotype: {'Yes' if meta['has_phenotype'] else 'No'}")

    # 2. GFF → genes + features
    gff_path = find_gff(data_dir)
    import_gff(cursor, species_id, gff_path)

    # 3/4. CDS + Protein FASTA — Slice #14 起默认跳过(序列改读 .fa,不再入库)
    if STORE_SEQUENCES:
        import_fasta(cursor, species_id, find_cds(data_dir), 'cds_sequences', 'CDS')
        import_fasta(cursor, species_id, find_pep(data_dir), 'proteins', 'PEP')
    else:
        print("  skip sequence import (read from .fa; set PLANTSNP_STORE_SEQUENCES=1 to store)")

    # 5. Phenotype CSV
    pheno_path = find_phenotype_csv(data_dir)
    import_phenotypes(cursor, species_id, pheno_path)

    # 6. VCF info
    import_vcf_info(cursor, species_id, data_dir)

    conn.commit()
    print(f"  ✓ Committed")


def main():
    global DB_PATH

    parser = argparse.ArgumentParser(description='Import species data into PlantSNPDB')
    parser.add_argument('--data-dir', default='../data/', help='Root data directory')
    parser.add_argument('--only', help='Import only this species (directory name)')
    parser.add_argument('--db', default=DB_PATH, help='SQLite database path')
    args = parser.parse_args()

    data_dir = os.path.abspath(args.data_dir)
    DB_PATH = args.db

    print(f"Data directory: {data_dir}")
    print(f"Database: {DB_PATH}")

    conn = init_db()

    if args.only:
        species_dir = os.path.join(data_dir, args.only)
        if os.path.isdir(species_dir):
            import_one_species(conn, args.only, species_dir)
        else:
            print(f"ERROR: Directory not found: {species_dir}")
    else:
        # Pipeline output and indexes share the data root with species directories.
        auxiliary_dirs = {'comparisons', 'mmseqs2_db', 'pair-work', 'pipeline-work',
                          'pipeline_io', 'stage34_tmp'}
        with os.scandir(data_dir) as entries:
            species_dirs = sorted(
                entry.name for entry in entries
                if entry.is_dir() and not entry.name.startswith('.') and entry.name not in auxiliary_dirs
            )

        print(f"Found {len(species_dirs)} species directories: {species_dirs}")

        for species_id in species_dirs:
            species_dir = os.path.join(data_dir, species_id)
            try:
                import_one_species(conn, species_id, species_dir)
            except Exception as e:
                print(f"  ✗ ERROR: {e}")
                conn.rollback()

    conn.close()
    print("\n✓ Import complete.")


if __name__ == "__main__":
    main()
