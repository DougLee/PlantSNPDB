import sqlite3
import gzip
import os
import sys

# Change to script directory to handle relative paths easily
os.chdir(os.path.dirname(os.path.abspath(__file__)))

db_path = '../plantsnpdb.sqlite'
vcf_path = '../../data/cotton/05_S419.all.SNP.filter.miss0.2.maf0.05.vcf.gz'

if not os.path.exists(db_path):
    print(f"Error: Database not found at {db_path}")
    sys.exit(1)
if not os.path.exists(vcf_path):
    print(f"Error: VCF not found at {vcf_path}")
    sys.exit(1)

conn = sqlite3.connect(db_path)
c = conn.cursor()

print("Searching for a gene with exonic SNPs...")

# Get some genes to check (first 500)
c.execute("SELECT id, chrom, start, end FROM genes LIMIT 500")
genes = c.fetchall()

found_count = 0
for gid, chrom, gstart, gend in genes:
    # Get CDS for this gene (handling hierarchy)
    c.execute("SELECT id FROM features WHERE type='mRNA' AND gene_id = ?", (gid,))
    mRNAs = [r[0] for r in c.fetchall()]
    
    parent_ids = [gid] + mRNAs
    placeholders = ','.join(['?']*len(parent_ids))
    c.execute(f"SELECT start, end FROM features WHERE type='CDS' AND gene_id IN ({placeholders})", parent_ids)
    cds_regions = c.fetchall()
    
    if not cds_regions:
        continue
        
    # Check VCF for this gene's region
    # We scan for the specific region
    with gzip.open(vcf_path, 'rt') as f:
        found_in_gene = False
        for line in f:
            if line.startswith('#'): continue
            parts = line.split('\t', 3)
            if parts[0] != chrom: continue
            vpos = int(parts[1])
            if vpos > gend: 
                if vpos > gend + 100000: # Limit overshoot
                   break
                continue
            if vpos < gstart: continue
            
            # Is it in CDS?
            for cs, ce in cds_regions:
                if cs <= vpos <= ce:
                    print(f"SUCCESS: Gene {gid} has exonic SNP at {chrom}:{vpos}")
                    found_in_gene = True
                    break
            if found_in_gene: break
    
    if found_in_gene:
        found_count += 1
        if found_count >= 3:
            break

conn.close()
