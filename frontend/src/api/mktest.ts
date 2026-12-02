/**
 * MK and HKA test API (工具四,阶段4)。
 * 复用 diversity(22 列带 Pi)+ MK 统计 → 14 列选择压力结果(Dn/Ds/Pn/Ps/Pi/NI/p-value)。
 */
import { http } from './http'
import type { ComparisonResult } from '../types'

export interface MktestResponse {
  results: ComparisonResult[]
  warnings: string[]
}

/** 取 (speciesA.queryGene, speciesB.targetGene) 的 MK/HKA 结果(14 列)。 */
export async function fetchMktest(
  speciesA: string,
  speciesB: string,
  queryGene: string,
  targetGene: string
): Promise<MktestResponse> {
  const res = await http.get('/api/mktest', {
    params: {
      speciesA,
      speciesB,
      query_gene: queryGene,
      target_gene: targetGene,
    },
  })
  return {
    results: res.data?.results || [],
    warnings: res.data?.warnings || [],
  }
}
