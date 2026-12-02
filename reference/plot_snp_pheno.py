import argparse
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from scipy.stats import ttest_ind
import numpy as np
import os

def main():
    parser = argparse.ArgumentParser(description="SNP Phenotype Boxplot and ANOVA")
    parser.add_argument('--snp', required=True, help="SNP ID (e.g. D11_24604906)")
    parser.add_argument('--pheno', required=True, help="Phenotype name (e.g. FS_blup)")
    parser.add_argument('--geno_file', required=True, help="Genotype file path")
    parser.add_argument('--pheno_file', required=True, help="Phenotype file path")
    parser.add_argument('--out', default="boxplot.pdf", help="Output plot filename")
    args = parser.parse_args()

    if not os.path.exists(args.geno_file):
        print(f"Error: Genotype file {args.geno_file} not found.")
        return
    if not os.path.exists(args.pheno_file):
        print(f"Error: Phenotype file {args.pheno_file} not found.")
        return

    # 1. Read Genotype file
    print(f"Reading genotype file: {args.geno_file}...")
    df_geno = pd.read_csv(args.geno_file, sep='\t')
    if args.snp not in df_geno.iloc[:, 0].values:
        print(f"Error: SNP '{args.snp}' not found in the first column of {args.geno_file}")
        return

    # Extract the row for the target SNP
    snp_row = df_geno[df_geno.iloc[:, 0] == args.snp].iloc[0]

    # Process genotypes for all samples (columns from index 1 onwards)
    geno_data = []
    for col in df_geno.columns[1:]:
        allele = str(snp_row[col]).strip()
        if allele != 'NN' and pd.notna(allele) and allele != 'nan':
            geno_data.append({'Sample': col, 'Genotype': allele})

    df_geno_samples = pd.DataFrame(geno_data)
    if df_geno_samples.empty:
        print("Error: No valid genotypes found for this SNP.")
        return

    # 2. Determine Major and Minor alleles
    allele_counts = df_geno_samples['Genotype'].value_counts()
    print("Allele frequencies:")
    print(allele_counts)

    if len(allele_counts) < 2:
        print("Error: Not enough distinct alleles to perform ANOVA (need at least 2).")
        return

    major_allele = allele_counts.index[0]
    minor_allele = allele_counts.index[1]
    print(f"Major allele: {major_allele}, Minor allele: {minor_allele}")

    # Keep only samples with Major or Minor alleles
    df_geno_filtered = df_geno_samples[df_geno_samples['Genotype'].isin([major_allele, minor_allele])]

    # 3. Read Phenotype file
    print(f"Reading phenotype file: {args.pheno_file}...")
    df_pheno = pd.read_excel(args.pheno_file)
    if args.pheno not in df_pheno.columns:
        print(f"Error: Phenotype '{args.pheno}' not found in {args.pheno_file}")
        return
    
    if 'Sample' not in df_pheno.columns:
        print("Error: 'Sample' column not found in phenotype file.")
        return

    df_pheno_filtered = df_pheno[['Sample', args.pheno]].dropna()

    # 4. Merge Genotype and Phenotype
    df_merged = pd.merge(df_geno_filtered, df_pheno_filtered, on='Sample')
    if df_merged.empty:
        print("Error: No overlapping samples between genotype and phenotype files after filtering.")
        return
    
    print(f"Total samples matched: {len(df_merged)}")

    # 5. T-test Analysis
    group_major = df_merged[df_merged['Genotype'] == major_allele][args.pheno].values
    group_minor = df_merged[df_merged['Genotype'] == minor_allele][args.pheno].values

    if len(group_major) == 0 or len(group_minor) == 0:
        print("Error: One of the allele groups has no phenotype data.")
        return

    t_stat, p_val = ttest_ind(group_major, group_minor)
    print(f"T-test Results: t-statistic = {t_stat:.4f}, p-value = {p_val:.4e}")

    # Prepare labels with sample size
    n_major = len(group_major)
    n_minor = len(group_minor)
    label_major = f"{major_allele}\n(n = {n_major})"
    label_minor = f"{minor_allele}\n(n = {n_minor})"
    df_merged['Genotype_Label'] = df_merged['Genotype'].map({
        major_allele: label_major,
        minor_allele: label_minor
    })

    # 6. Plotting Boxplot
    plt.figure(figsize=(6, 6))
    # Box color as light sky blue
    ax = sns.boxplot(x='Genotype_Label', y=args.pheno, data=df_merged, 
                     order=[label_major, label_minor], color='lightskyblue')
    
    # 7. Add significance annotation
    if p_val < 0.001:
        sig = "***"
    elif p_val < 0.01:
        sig = "**"
    elif p_val < 0.05:
        sig = "*"
    else:
        sig = "ns"
    
    print(f"Significance label: {sig}")

    # Calculate positions for annotation
    y_max = df_merged[args.pheno].max()
    y_min = df_merged[args.pheno].min()
    y_range = y_max - y_min
    y_annot = y_max + y_range * 0.05
    h = y_range * 0.02

    # Draw line and text
    plt.plot([0, 0, 1, 1], [y_annot, y_annot + h, y_annot + h, y_annot], lw=1.5, c='k')
    plt.text(0.5, y_annot + h, sig, ha='center', va='bottom', color='k', fontsize=14)

    # Adjust limits and labels
    plt.ylim(y_min - y_range * 0.1, y_max + y_range * 0.2)
    plt.ylabel(args.pheno, fontsize=12)
    plt.xlabel("Genotype", fontsize=12)
    plt.title(f"SNP: {args.snp}  |  Phenotype: {args.pheno}\nt-test p-value = {p_val:.2e}", fontsize=12)
    
    plt.tight_layout()
    plt.savefig(args.out, dpi=300)
    print(f"Plot successfully saved to {args.out}")

if __name__ == "__main__":
    main()
