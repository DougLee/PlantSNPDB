/**
 * SNP / gene API (slice #15).
 */
import { http } from './http'
import type { SnpSearchResponse } from '../types'

export async function searchGene(geneId: string, species: string, padding = 1000): Promise<SnpSearchResponse> {
  const res = await http.get('/api/snp/search', { params: { gene_id: geneId, species, padding } })
  return res.data
}

export async function fetchProtein(species: string, geneId: string): Promise<string> {
  const res = await http.get(`/api/gene/protein/${species}/${geneId}`)
  return res.data.sequence
}

export async function fetchCds(species: string, geneId: string): Promise<string> {
  const res = await http.get(`/api/gene/cds/${species}/${geneId}`)
  return res.data.sequence
}
