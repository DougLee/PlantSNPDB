/**
 * Compare API (slice #15). Consolidates the duplicated /api/compare/available
 * and /api/compare/results calls that were copy-pasted in SpeciesComparison.vue
 * and MkMkaTest.vue (MK and HKA test).
 */
import { http } from './http'
import type { ComparisonEntry, ComparisonResult } from '../types'

export async function fetchAvailableComparisons(species: string, gene: string): Promise<ComparisonEntry[]> {
  const res = await http.get('/api/compare/available', { params: { species, gene } })
  return res.data.comparisons || []
}

export async function fetchComparisonResults(
  speciesA: string,
  speciesB: string,
  geneA: string
): Promise<ComparisonResult[]> {
  const res = await http.get('/api/compare/results', {
    params: { species_a: speciesA, species_b: speciesB, gene_a: geneA },
  })
  return res.data.results || []
}
