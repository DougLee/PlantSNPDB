/**
 * Sequence Alignment API. Pairwise alignment of orthologs across species
 * at codon level (Bio.Align on the backend).
 *
 * Each result row is one nucleotide site in the alignment, with 10 columns
 * per species (20 columns total). Column keys carry a dynamic species-id
 * prefix, e.g. `cotton_gene`, `arabidopsis_chr`, so the shape depends on the
 * query/target species. We type it as a flexible record.
 *
 * Per-species columns (10):
 *   {species}_gene         gene id
 *   {species}_chr          chromosome
 *   {species}_aa_pos       amino-acid position (1-based)
 *   {species}_aa_base      amino-acid residue
 *   {species}_pos_oncds    position within the CDS
 *   {species}_cds_base     nucleotide at that CDS position
 *   {species}_strand       strand (+/-)
 *   {species}_chr_pos      genomic coordinate on the chromosome
 *   {species}_chr_base     nucleotide at that genomic coordinate
 *   {species}_4d           4D-degenerate site flag (0/1)
 */
import { http } from './http'

/**
 * One alignment site. 20 keys total (10 per species, prefixed by species id).
 * Typed loosely because the species prefix is dynamic.
 */
export type AlignmentRow = Record<string, any>

export interface AlignmentResponse {
  results: AlignmentRow[]
  count: number
}

/**
 * Fetch the pairwise codon-level alignment for a specific query/target gene
 * pair across two species.
 *
 * @param speciesA    query species id
 * @param speciesB    target species id
 * @param queryGene   query-side gene id (from the ortholog hit's `query`)
 * @param targetGene  target-side gene id (from the ortholog hit's `target`)
 */
export async function fetchAlignment(
  speciesA: string,
  speciesB: string,
  queryGene: string,
  targetGene: string
): Promise<AlignmentResponse> {
  const res = await http.get('/api/alignment', {
    params: {
      speciesA,
      speciesB,
      query_gene: queryGene,
      target_gene: targetGene,
    },
  })
  const results: AlignmentRow[] = res.data?.results || []
  return {
    results,
    count: res.data?.count ?? results.length,
  }
}
