/**
 * Ortholog API. Find orthologs of a gene (or protein sequence) across species
 * via MMseqs2 search. Returns up to 5 hits, sorted by evalue ascending.
 *
 * POST /api/ortholog —— Gene ID 模式 {speciesA, gene, speciesB} 或
 *                      序列模式 {query_sequence, speciesB}。
 */
import { http } from './http'

export interface OrthologHit {
  query: string
  target: string
  evalue: number
  pident: number
  alnlen: number
  qcov: number
}

export interface OrthologResponse {
  results: OrthologHit[]
  count: number
}

export interface OrthologParams {
  sensitivity?: number
  coverage?: number
  min_seq_id?: number
}

/** Gene ID 模式:在 speciesB 的预建 db 中搜 speciesA.gene 的同源。 */
export async function fetchOrtholog(
  speciesA: string,
  gene: string,
  speciesB: string,
  params?: OrthologParams
): Promise<OrthologResponse> {
  const res = await http.post('/api/ortholog', { speciesA, gene, speciesB, ...params })
  const results: OrthologHit[] = res.data?.results || []
  return { results, count: res.data?.count ?? results.length }
}

/** 序列模式:在 speciesB 的预建 db 中搜用户输入蛋白序列的同源。 */
export async function fetchOrthologBySequence(
  querySequence: string,
  speciesB: string,
  params?: OrthologParams
): Promise<OrthologResponse> {
  const res = await http.post('/api/ortholog', { query_sequence: querySequence, speciesB, ...params })
  const results: OrthologHit[] = res.data?.results || []
  return { results, count: res.data?.count ?? results.length }
}
