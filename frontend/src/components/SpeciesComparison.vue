<template>
  <div v-if="geneId" class="bg-white rounded-3xl shadow-sm border border-slate-100 overflow-hidden">
    <div class="px-8 py-5 border-b border-slate-100 flex items-center gap-3">
      <el-icon class="text-emerald-600" :size="18"><DataLine /></el-icon>
      <h3 class="text-sm font-black text-slate-800 uppercase tracking-[0.15em]">Cross-Species Comparison</h3>
    </div>

    <!-- Loading state -->
    <div v-if="loadingAvailable" class="p-8 flex items-center justify-center">
      <el-icon class="animate-spin text-emerald-500 mr-3" :size="20"><Loading /></el-icon>
      <span class="text-slate-500 font-medium">Checking available comparisons...</span>
    </div>

    <!-- Empty state: no comparisons available -->
    <div v-else-if="!comparisons.length" class="p-8">
      <div class="py-12 text-center bg-slate-50 rounded-2xl border border-dashed border-slate-200">
        <el-icon class="text-slate-300 mb-2" :size="32"><Connection /></el-icon>
        <p class="text-slate-400 font-medium">No cross-species comparisons available for this gene.</p>
      </div>
    </div>

    <!-- Comparison content -->
    <div v-else class="p-8 space-y-8">
      <!-- Species selector chips -->
      <div>
        <div class="text-[10px] font-black uppercase tracking-widest text-slate-400 mb-3 ml-1">
          Compare with ({{ comparisons.length }} species available)
        </div>
        <div class="flex flex-wrap gap-3">
          <button
            v-for="comp in comparisons"
            :key="comp.species"
            class="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl border font-bold text-sm transition-all cursor-pointer"
            :class="selectedSpecies === comp.species
              ? 'bg-emerald-900 text-white border-emerald-900 shadow-lg shadow-emerald-900/20'
              : 'bg-white text-slate-700 border-slate-200 hover:border-emerald-400 hover:bg-emerald-50'"
            @click="selectSpecies(comp.species)"
          >
            <span>{{ formatSpeciesName(comp.species) }}</span>
            <span
              class="text-[10px] font-black px-2 py-0.5 rounded-md"
              :class="selectedSpecies === comp.species
                ? 'bg-white/20 text-white'
                : 'bg-slate-100 text-slate-500'"
            >{{ comp.gene_pairs.length }} pair{{ comp.gene_pairs.length > 1 ? 's' : '' }}</span>
          </button>
        </div>
      </div>

      <!-- Loading results -->
      <div v-if="loadingResults" class="flex items-center justify-center py-10">
        <el-icon class="animate-spin text-emerald-500 mr-3" :size="20"><Loading /></el-icon>
        <span class="text-slate-500 font-medium">Loading comparison results...</span>
      </div>

      <!-- Results -->
      <template v-if="results.length && !loadingResults">
        <!-- Gene Structure Comparison Track -->
        <div v-if="geneBData && geneAData" class="bg-white rounded-2xl border border-slate-200/50 p-6 shadow-sm">
          <div class="flex items-center gap-3 mb-4">
            <el-icon class="text-emerald-600" :size="16"><DataLine /></el-icon>
            <div class="text-[10px] font-black uppercase tracking-widest text-slate-400">Gene Structure Comparison</div>
          </div>
          <div id="comparison-track" class="w-full min-h-[460px] relative"></div>
          <div id="comparison-tooltip" class="fixed hidden bg-slate-900/95 backdrop-blur-xl text-white p-5 rounded-2xl text-xs font-medium pointer-events-none z-[100] border border-white/20 shadow-2xl min-w-[240px] leading-relaxed"></div>
        </div>

        <!-- Summary cards + detail table: reused from MkResultsTable (slice #15) -->
        <MkResultsTable :results="results" :species-a="speciesId" :species-b="selectedSpecies!" />
      </template>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, nextTick } from 'vue'
import { DataLine, Loading, Connection } from '@element-plus/icons-vue'
import MkResultsTable from './compare/MkResultsTable.vue'
import { fetchAvailableComparisons, fetchComparisonResults } from '../api/compare'
import { searchGene } from '../api/snp'
import { renderComparisonTrack } from '../lib/comparisonTrack'
import type { ComparisonEntry, ComparisonResult } from '../types'

const props = defineProps<{
  speciesId: string
  geneId: string
  geneAData?: any
}>()

const comparisons = ref<ComparisonEntry[]>([])
const selectedSpecies = ref<string | null>(null)
const results = ref<ComparisonResult[]>([])
const loadingAvailable = ref(false)
const loadingResults = ref(false)
const geneBData = ref<any>(null)

const formatSpeciesName = (name: string): string => name.replace(/_/g, ' ')

const fetchAvailable = async () => {
  if (!props.geneId || !props.speciesId) {
    comparisons.value = []
    selectedSpecies.value = null
    results.value = []
    return
  }

  loadingAvailable.value = true
  try {
    comparisons.value = await fetchAvailableComparisons(props.speciesId, props.geneId)
    // Reset selection
    selectedSpecies.value = null
    results.value = []
  } catch (e) {
    console.error('Failed to fetch available comparisons:', e)
    comparisons.value = []
  } finally {
    loadingAvailable.value = false
  }
}

const selectSpecies = async (species: string) => {
  selectedSpecies.value = species
  results.value = []
  loadingResults.value = true
  geneBData.value = null

  try {
    results.value = await fetchComparisonResults(props.speciesId, species, props.geneId)

    // Fetch Gene B structure for the first gene pair
    // The gene2 ID from comparison data may differ from the genes table ID,
    // so we try multiple transformations: exact → strip suffix → strip prefix.
    if (results.value.length > 0) {
      const rawId = results.value[0].gene2
      const candidates = [rawId]
      // e.g. "FvH4_6g16080.1" → "FvH4_6g16080", "Ghir_A05_G03165.t1" → "Ghir_A05_G03165"
      const stripped = rawId.split('.')[0]
      if (stripped !== rawId) candidates.push(stripped)
      // e.g. "rna-gnl|PRJNA480120|mrna.DS421_16g542560A" → "gene-DS421_16g542560"
      const mrnaMatch = rawId.match(/mrna\.(.+)/)
      if (mrnaMatch) {
        const base = mrnaMatch[1].replace(/[AB]$/, '')
        candidates.push(`gene-${base}`)
      }
      for (const id of candidates) {
        try {
          geneBData.value = await searchGene(id, species, 3000)
          break
        } catch { /* try next candidate */ }
      }
    }
  } catch (e) {
    console.error('Failed to fetch comparison results:', e)
    results.value = []
  } finally {
    loadingResults.value = false
    if (geneBData.value && props.geneAData) {
      nextTick(() => drawComparisonTrack())
    }
  }
}

const drawComparisonTrack = () => {
  const container = document.getElementById('comparison-track')
  if (!container || !results.value.length || !geneBData.value || !props.geneAData) return

  renderComparisonTrack({
    container,
    tooltipSelector: '#comparison-tooltip',
    geneA: {
      gene: props.geneAData.gene,
      features: props.geneAData.features || [],
      snps: (props.geneAData.snps || []).map((s: any) => ({ pos: s.pos, ref: s.ref, alt: s.alt, id: s.id })),
    },
    geneB: {
      gene: geneBData.value.gene,
      features: geneBData.value.features || [],
      snps: (geneBData.value.snps || []).map((s: any) => ({ pos: s.pos, ref: s.ref, alt: s.alt, id: s.id })),
    },
    speciesA: formatSpeciesName(props.speciesId),
    speciesB: formatSpeciesName(selectedSpecies.value || ''),
    preferCdsSnps: false,
  })
}

// Watch for geneId changes to refetch available comparisons
watch(() => props.geneId, () => {
  fetchAvailable()
}, { immediate: true })
</script>
