import sqlite3
import pandas as pd
import os
import re

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.environ.get("DB_PATH", os.path.join(BACKEND_DIR, "plantsnpdb.sqlite"))
DATA_DIR = os.path.join(os.environ.get("DATA_DIR", os.path.join(BACKEND_DIR, "..", "data")), "cotton")

def init_tables(cursor):
    # Phenotypes Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS phenotypes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            species_id TEXT,
            sample_id TEXT,
            trait_key TEXT,
            trait_value REAL
        )
    """)
    
    # Protein Sequences Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS proteins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            species_id TEXT,
            gene_id TEXT,
            sequence TEXT
        )
    """)

    # CDS Sequences Table (New for Phase 6)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS cds_sequences (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            species_id TEXT,
            gene_id TEXT,
            sequence TEXT
        )
    """)
    
    # Indexing
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_pheno_sample ON phenotypes(sample_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_protein_gene ON proteins(gene_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_cds_gene ON cds_sequences(gene_id)")

def import_phenotypes(cursor, species_id="cotton"):
    csv_path = os.path.join(DATA_DIR, "06_biaoxing.csv")
    if not os.path.exists(csv_path):
        print(f"File not found: {csv_path}")
        return
    
    df = pd.read_csv(csv_path)
    traits = df.columns[1:]
    
    data = []
    for _, row in df.iterrows():
        sample_id = row['Sample']
        for trait in traits:
            val = row[trait]
            try:
                val = float(val)
                data.append((species_id, sample_id, trait, val))
            except:
                continue
    
    cursor.executemany("INSERT INTO phenotypes (species_id, sample_id, trait_key, trait_value) VALUES (?, ?, ?, ?)", data)
    print(f"Imported {len(data)} phenotype records.")

def import_sequences(cursor, file_name, table_name, species_id="cotton"):
    fa_path = os.path.join(DATA_DIR, file_name)
    if not os.path.exists(fa_path):
        print(f"File not found: {fa_path}")
        return
    
    data = []
    current_id = None
    current_seq = []
    
    with open(fa_path, "r") as f:
        for line in f:
            line = line.strip()
            if line.startswith(">"):
                if current_id:
                    gene_id = current_id.split(".")[0]
                    data.append((species_id, gene_id, "".join(current_seq)))
                current_id = line[1:]
                current_seq = []
            else:
                current_seq.append(line)
        
        if current_id:
            gene_id = current_id.split(".")[0]
            data.append((species_id, gene_id, "".join(current_seq)))
    
    cursor.executemany(f"INSERT INTO {table_name} (species_id, gene_id, sequence) VALUES (?, ?, ?)", data)
    print(f"Imported {len(data)} sequences into {table_name}.")

if __name__ == "__main__":
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    init_tables(cursor)
    
    # Clear existing data for re-run safety
    cursor.execute("DELETE FROM phenotypes WHERE species_id='cotton'")
    cursor.execute("DELETE FROM proteins WHERE species_id='cotton'")
    cursor.execute("DELETE FROM cds_sequences WHERE species_id='cotton'")
    
    import_phenotypes(cursor)
    import_sequences(cursor, "04_ZM113_T2T_V2.pep.fa", "proteins")
    import_sequences(cursor, "03_ZM113_T2T_V2.CDS.fa", "cds_sequences")
    
    conn.commit()
    conn.close()
    print("Optimization Complete.")
