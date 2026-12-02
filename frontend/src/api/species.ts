/**
 * Species / geo / phenotype API (slice #15).
 */
import { http } from './http'

export async function fetchSpeciesList<T = unknown>(): Promise<T[]> {
  const res = await http.get('/api/species')
  return res.data
}

export interface GeoSample {
  sample_name: string
  latitude: number
  longitude: number
  country: string | null
  elevation: number | null
  bio1: number | null
  bio12: number | null
}

interface GeoData {
  samples: GeoSample[]
  stats: {
    total: number
    country_count: number
    elev_min: number | null
    elev_max: number | null
  } | null
}

export async function fetchGeoData(speciesId: string) {
  const res = await http.get<GeoData>(`/api/geo/${encodeURIComponent(speciesId)}`)
  return res.data
}

export async function fetchPhenotypeStats(speciesId: string) {
  const res = await http.get(`/api/phenotypes/stats/${speciesId}`)
  return res.data
}

export async function fetchPhenotypeRaw(speciesId: string, traitKey: string) {
  const res = await http.get(`/api/phenotypes/raw/${speciesId}/${traitKey}`)
  return res.data
}
