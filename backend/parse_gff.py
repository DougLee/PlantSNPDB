import os
import sqlite3
import pandas as pd

DB_PATH = 'plantsnpdb.sqlite'
GFF_PATH = '../data/cotton/02_ZM113_T2T_V2.genome.gff'

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    # Create tables
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS genes (
            id TEXT PRIMARY KEY,
            chrom TEXT,
            start INTEGER,
            end INTEGER,
            strand TEXT
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS features (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            gene_id TEXT,
            type TEXT,
            start INTEGER,
            end INTEGER,
            phase TEXT,
            FOREIGN KEY(gene_id) REFERENCES genes(id)
        )
    ''')
    # Create indexes for fast lookup
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_gene_id ON features(gene_id);')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_chrom_start ON genes(chrom, start);')
    conn.commit()
    return conn

def parse_and_insert():
    if not os.path.exists(GFF_PATH):
        print(f"Error: {GFF_PATH} not found.")
        return

    print("Parsing GFF file...")
    conn = init_db()
    cursor = conn.cursor()
    
    # Check if data already exists
    cursor.execute('SELECT COUNT(*) FROM genes')
    if cursor.fetchone()[0] > 0:
        print("Database already seeded.")
        conn.close()
        return

    # Read GFF, filter out comments
    # We read in chunks or fully. 125MB is perfectly fine to read fully into memory via pandas.
    col_names = ['chrom', 'source', 'type', 'start', 'end', 'score', 'strand', 'phase', 'attributes']
    df = pd.read_csv(GFF_PATH, sep='\t', comment='#', names=col_names, dtype={'start': int, 'end': int})
    
    genes_data = []
    features_data = []

    print(f"Total features in GFF: {len(df)}")
    
    for idx, row in df.iterrows():
        attrs = {k.split('=')[0]: k.split('=')[1] for k in row['attributes'].split(';') if '=' in k}
        
        if row['type'] == 'gene':
            gene_id = attrs.get('ID', '')
            if gene_id:
                genes_data.append((gene_id, row['chrom'], row['start'], row['end'], row['strand']))
        
        elif row['type'] in ['CDS', 'exon', 'three_prime_UTR', 'five_prime_UTR', 'mRNA']:
            # The parent is usually the mRNA for exons/CDS, but for simplicity of the visualization,
            # we want to link features back to the main Gene ID.
            parent = attrs.get('Parent', '')
            # If parent is an mRNA (e.g. Ghir_A01_G00001.t1), strip the .tX to get the gene ID.
            # In T2T cotton, IDs look like Ghir_A01_G00001.t1
            gene_id = parent.split('.')[0] if '.' in parent else parent
            features_data.append((gene_id, row['type'], row['start'], row['end'], row['phase']))

    print(f"Inserting {len(genes_data)} genes and {len(features_data)} features into SQLite...")
    
    cursor.executemany("INSERT INTO genes (id, chrom, start, end, strand) VALUES (?, ?, ?, ?, ?)", genes_data)
    cursor.executemany("INSERT INTO features (gene_id, type, start, end, phase) VALUES (?, ?, ?, ?, ?)", features_data)
    
    conn.commit()
    conn.close()
    print("Database seeded successfully.")

if __name__ == "__main__":
    parse_and_insert()
