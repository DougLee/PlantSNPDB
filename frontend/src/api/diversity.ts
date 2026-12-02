/**
 * Nucleotide Diversity API. 在序列比对(工具二)的位点表上,对每物种基因
 * 区间实时算 vcftools --site-pi,回填 {species}_pi 两列 → 22 列。
 *
 * 每行仍是一个核苷酸位点(同 alignment),20 列(工具二)+ {query_species}_pi
 * + {target_species}_pi = 22 列。列 key 带动态物种前缀(如 cotton_pi)。
 */
import { http } from './http'

export type DiversityRow = Record<string, any>

export interface DiversityResponse {
  results: DiversityRow[]
  count: number
  warnings: string[]
}

/**
 * 取 (speciesA.queryGene, speciesB.targetGene) 的 22 列带 Pi 位点表。
 * queryGene/targetGene 由调用方从 ortholog 最佳对取出(同 alignment)。
 */
export async function fetchDiversity(
  speciesA: string,
  speciesB: string,
  queryGene: string,
  targetGene: string
): Promise<DiversityResponse> {
  const res = await http.get('/api/diversity', {
    params: {
      speciesA,
      speciesB,
      query_gene: queryGene,
      target_gene: targetGene,
    },
  })
  const results: DiversityRow[] = res.data?.results || []
  return {
    results,
    count: res.data?.count ?? results.length,
    warnings: res.data?.warnings || [],
  }
}
