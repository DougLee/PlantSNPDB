import { ref, computed } from 'vue'
import axios from 'axios'
import { API_BASE } from '../api_config'

export interface Species {
  id: string
  latin_name: string
  common_name: string
  family: string
  description: string
  image: string
  genome_assembly: string
  sample_count: number
  has_phenotype: number
  has_genome: number
  genome_fa: string
}

/**
 * Centralized default gene IDs for each species.
 * Single source of truth — used by SnpExplorer and SpeciesDetail.
 *
 * Criteria for selecting default genes:
 *   - Multi-exon (≥2 CDS blocks) for rich gene structure visualization
 *   - Has UTR features when available
 *   - Has SNP variants both inside and outside CDS regions
 */
export const DEFAULT_GENE: Record<string, string> = {
  cotton: 'Ghir_A01_G00151',
  Acanthochlamys_bracteata: 'EVM0014720',
  Allium_fistulosum: 'AfisC1G00001',
  Amborella_trichopoda: 'gene-AmtrCp013',
  Ananas_comosus: 'gene:Aco009737.1.path1',
  Arabis_alpina: 'gene:AALP_AA1G000100',
  Arachis_hypogaea: 'gene-DS421_1g00010',
  Benincasa_hispida: 'gene-LOC120083353',
  Brachypodium_distachyon: 'Bradi1g00200.v3.2',
  Brassica_oleracea: 'BolK_6g38090',
  Brassica_rapa: 'BraA01g000010.4C.1',
  Cajanus_cajan: 'gene-BKH98_gp071',
  Citrullus_lanatus: 'Cla97C01G000010',
  Citrus: 'Cg2g000470',
  Cucumis_melo: 'gene:MELO3C027031.2',
  Cucurbita_pepo: 'Cp4.1LG00g12660',
  Dimocarpus_longan: 'D.long039581',
  Dioscorea_rotundata: 'gene:DRNTG_29170',
  Echinochloa_crusgalli: 'scaffold1.1',
  Erigeron_breviscapus: 'evm.model.opera_scaffold_1.1',
  Eucalyptus_albens: 'Eucgr.A00001.v2.0',
  Fagopyrum_tataricum: 'FtPinG0001518900.01',
  Fragaria_spp: 'FvH4_2g37060',
  Ginkgo_biloba: 'evm.TU.chr7.2092',
  Lablab_purpureus: 'gene1',
  Lacryma_jobi: 'Cl016951',
  Lotus_japonicus: 'Lj0g3v0320649',
  Macadamia_integrifolia: 'Mi03Gene70163',
  Mangifera_indica: 'gene-LOC123218660',
  Medicago_sativa: 'MS.gene00001',
  Medicago_truncatula: 'gene:MTR_1g004930',
  Melilotus_albus: 'Malbus0303881',
  Panicum_hallii: 'PhHAL.1G000100.v2.2',
  Phaseolus_lunatus: 'Pl01G0000000100.v1',
  Pisum_sativum: 'Psat01G0000100',
  Populus_davidiana: 'Potri.001G000400.v4.1',
  Populus_euphratica: 'POPULUS_EUPHRATICA_33173',
  Populus_tremula: 'Potra2n12c23713',
  Prunus_armeniaca: 'PruarM.1G000100',
  Prunus_mume: 'LOC103343447',
  Prunus_salicina: 'evm.TU.Chr1.5929',
  Raphanus_sativus: 'Rsa1g029940',
  Ricinus_communis: 'J2O13_01G000001',
  Saccharum_spontaneum: 'Sspon.03G0012650-1P',
  Sapindus_mukorossi: 'whz_025217',
  Secale_cereale: 'SECCE1Rv1G0000010',
  Solanum_tuberosum: 'Soltu.DM.01G000010.v6.1',
  Theobroma_cacao: 'Tc01v2_g000010',
  Trapa_spp_Lythraceae: 'evm.TU.CHR_10At.300',
  Vanilla_planifolia: 'gene-HPP92_000001',
  Vigna_radiata: 'jg26270',
  Vigna_umbellata: 'Vum_05G00090',
  Vigna_unguiculata: 'evm.TU.Chr03.471',
  Vitis_vinifera: 'gene:VIT_01s0011g00010',
  Setaria_italica: 'Seita.1G000200.v2.2',
}

export function getDefaultGene(speciesId: string): string {
  return DEFAULT_GENE[speciesId] || ''
}

const speciesList = ref<Species[]>([])
const loaded = ref(false)

export async function fetchSpecies(): Promise<Species[]> {
  if (loaded.value) return speciesList.value
  try {
    const res = await axios.get(`${API_BASE}/api/species`)
    speciesList.value = res.data
    loaded.value = true
  } catch (err) {
    console.error('Failed to fetch species:', err)
  }
  return speciesList.value
}

export function useSpecies() {
  const speciesWithPhenotype = computed(() =>
    speciesList.value.filter(s => s.has_phenotype === 1)
  )

  const getSpeciesById = (id: string) =>
    computed(() => speciesList.value.find(s => s.id === id))

  return {
    speciesList,
    loaded,
    fetchSpecies,
    speciesWithPhenotype,
    getSpeciesById
  }
}
