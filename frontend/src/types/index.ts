/**
 * Shared domain types (slice #15). Replaces the `any` scattered in
 * SnpExplorer / SpeciesComparison (geneData: ref<any>, etc.).
 */

export interface Gene {
  id: string
  species_id: string
  chrom: string
  start: number
  end: number
  strand: string
  [k: string]: unknown
}

export interface Feature {
  id: string
  gene_id: string
  species_id: string
  type: string  // gene / mRNA / CDS / exon / five_prime_UTR / three_prime_UTR
  start: number
  end: number
  strand?: string
  [k: string]: unknown
}

export interface Snp {
  chrom: string
  pos: number
  id: string
  ref: string
  alt: string
  qual: string
  af: string
  cds_pos: number | null
  protein_pos: number | null
}

export interface SnpSearchResponse {
  gene: Gene
  features: Feature[]
  snps: Snp[]
  region_query: string
  vcf_error: string | null
}

/** MK/HKA comparison row (mirrors mk_results_batch.tsv, 14 cols). */
export interface ComparisonResult {
  gene1: string
  gene2: string
  Dn: number
  Ds: number
  Pn: number
  Ps: number
  num_test_div: number
  num_ref_div: number
  pi_test_mean: number
  pi_ref_mean: number
  NI_MK: number
  p_val_MK: number
  NI_MKA: number
  p_val_MKA: number
}

export interface ComparisonEntry {
  species: string
  role: string
  gene_pairs: { gene1: string; gene2: string }[]
}
