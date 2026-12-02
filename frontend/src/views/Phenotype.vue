<template>
  <div class="min-h-screen bg-slate-50 flex flex-col pb-20">
    <!-- Phenotype Header -->
    <div class="bg-gradient-to-r from-emerald-900 to-green-800 text-white py-12 px-8 shadow-lg relative overflow-hidden">
      <div class="max-w-7xl mx-auto relative z-10">
        <div class="flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div>
            <h1 class="text-4xl font-black mb-2 tracking-tight">Phenotype Explorer</h1>
            <p class="text-green-100/80 text-lg font-medium">Analyze phenotypic variations and trait distributions across accessions.</p>
          </div>

          <div class="flex flex-col md:flex-row gap-4">
            <div class="bg-white/10 backdrop-blur-md rounded-2xl p-4 border border-white/20 shadow-inner min-w-[240px]">
              <div class="text-[10px] font-black uppercase tracking-[0.2em] text-emerald-200 mb-2">Species</div>
              <el-select v-model="currentSpecies" class="w-full custom-select-trans" @change="handleSpeciesChange">
                <el-option
                  v-for="sp in speciesWithPhenotype"
                  :key="sp.id"
                  :label="`${sp.common_name} (${sp.latin_name})`"
                  :value="sp.id"
                />
              </el-select>
            </div>
            <div v-if="traits.length > 0" class="bg-white/10 backdrop-blur-md rounded-2xl p-4 border border-white/20 shadow-inner min-w-[240px]">
              <div class="text-[10px] font-black uppercase tracking-[0.2em] text-emerald-200 mb-2">Select Trait</div>
              <el-select v-model="selectedTrait" class="w-full custom-select-trans" @change="fetchTraitData">
                <el-option v-for="t in traits" :key="t.trait_key" :label="t.trait_key.replace('_blup', '')" :value="t.trait_key" />
              </el-select>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div class="max-w-7xl mx-auto px-8 py-10 w-full flex-grow">
      <div v-if="loading" class="h-64 flex items-center justify-center">
        <el-skeleton :rows="5" animated />
      </div>

      <div v-else-if="selectedTraitData.length > 0" class="space-y-8">

        <!-- Statistics Row (Consolidated into 3 core metrics) -->
        <div class="grid grid-cols-1 md:grid-cols-3 gap-6">
          <div v-for="stat in summaryStats.slice(0,3)" :key="stat.label"
               class="bg-white rounded-3xl p-8 border border-slate-100 shadow-sm flex flex-col items-center text-center group hover:bg-emerald-50 transition-all duration-300">
            <div class="w-12 h-12 rounded-2xl bg-emerald-50 flex items-center justify-center mb-4 border border-emerald-100 group-hover:bg-emerald-500 group-hover:border-emerald-500 transition-all">
               <el-icon class="text-emerald-600 transition-colors group-hover:text-white" :size="20">
                 <component :is="stat.icon" />
               </el-icon>
            </div>
            <div class="text-[10px] font-black uppercase tracking-[0.2em] text-slate-400 mb-2">{{ stat.label }}</div>
            <div class="text-3xl font-black text-slate-900 tracking-tight">{{ stat.value }}</div>
            <div class="mt-2 text-[10px] font-bold text-emerald-600/60 uppercase tracking-widest">{{ stat.sub }}</div>
          </div>
        </div>

        <!-- Main Chart Area -->
        <div class="grid grid-cols-1 lg:grid-cols-4 gap-8">
          <!-- Histogram (Larger) -->
          <div class="lg:col-span-3 bg-white rounded-3xl shadow-sm border border-slate-100 p-8">
            <div class="flex items-center justify-between mb-8">
               <div class="flex items-center gap-3">
                 <div class="w-1 h-6 bg-emerald-500 rounded-full"></div>
                 <h3 class="text-xl font-black text-slate-800 tracking-tight">Trait Distribution Visualization</h3>
               </div>
               <div class="text-[10px] font-black text-slate-400 uppercase tracking-widest bg-slate-50 px-3 py-1 rounded-lg">
                 {{ selectedTrait.replace('_blup', '') }}
               </div>
            </div>
            <div id="histogram-container" class="w-full h-[480px] relative"></div>
          </div>

          <!-- Dataset Highlight (Side Card) -->
          <div class="flex flex-col gap-6">
            <div class="bg-emerald-900 rounded-3xl p-8 text-white relative overflow-hidden shadow-xl group border border-emerald-800/20 flex-grow" style="background-color: #064e3b;">
              <div class="relative z-10 h-full flex flex-col">
                <h4 class="text-xl font-black mb-4 tracking-tight">Population Scope</h4>
                <p class="text-emerald-50/70 text-sm leading-relaxed mb-10 opacity-90">
                  BLUP (Best Linear Unbiased Prediction) ensures accurate genetic evaluation for this <strong>{{ selectedTraitData.length }} accession</strong> panel.
                </p>
                <div class="mt-auto flex items-center gap-4 bg-white/10 rounded-2xl p-5 border border-white/20 backdrop-blur-md">
                  <div class="w-12 h-12 rounded-xl bg-emerald-400/20 flex items-center justify-center border border-emerald-400/20">
                     <el-icon :size="24" class="text-emerald-300"><Collection /></el-icon>
                  </div>
                  <div>
                    <div class="text-[9px] font-black text-emerald-300 uppercase tracking-[0.2em] mb-1">Density</div>
                    <div class="text-2xl font-black text-white leading-none">{{ selectedTraitData.length }} Samples</div>
                  </div>
                </div>
              </div>
              <div class="absolute -right-8 -bottom-8 opacity-5 transform scale-150 rotate-12 transition-transform group-hover:rotate-0 duration-1000">
                <el-icon :size="200" class="text-white"><DataAnalysis /></el-icon>
              </div>
            </div>

            <!-- Range Info Card -->
            <div class="bg-white rounded-3xl p-8 border border-slate-100 shadow-sm">
               <div class="text-[10px] font-black uppercase tracking-widest text-slate-400 mb-4">Value Range</div>
               <div class="flex items-center justify-between">
                 <span class="text-xs font-bold text-slate-500">Min</span>
                 <span class="font-black text-slate-800">{{ minVal.toFixed(2) }}</span>
               </div>
               <div class="my-4 h-1.5 bg-slate-50 rounded-full overflow-hidden border border-slate-100">
                 <div class="h-full bg-emerald-500 w-full opacity-30"></div>
               </div>
               <div class="flex items-center justify-between">
                 <span class="text-xs font-bold text-slate-500">Max</span>
                 <span class="font-black text-slate-800">{{ maxVal.toFixed(2) }}</span>
               </div>
            </div>
          </div>
        </div>
      </div>

      <div v-else class="py-40 text-center">
        <el-icon :size="80" class="text-slate-200 mb-6"><Histogram /></el-icon>
        <h3 class="text-2xl font-black text-slate-400">No phenotypic data found for this species</h3>
        <el-button class="mt-8 !rounded-xl !h-12 !px-8 border-emerald-500 text-emerald-700 hover:bg-emerald-50" @click="currentSpecies = 'cotton'; handleSpeciesChange('cotton')">Switch to Cotton</el-button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, computed, watch, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { fetchPhenotypeStats, fetchPhenotypeRaw } from '../api/species'
import * as d3 from 'd3'
import { DataAnalysis, Collection, Histogram, Memo, TrendCharts } from '@element-plus/icons-vue'
// api_config replaced by ../api/species (slice #15)
import { useSpecies } from '../composables/useSpecies'

const route = useRoute()
const router = useRouter()
const { speciesWithPhenotype, fetchSpecies } = useSpecies()
const currentSpecies = ref((route.query.species as string) || 'cotton')
const traits = ref<any[]>([])
const selectedTrait = ref('')
const selectedTraitData = ref<any[]>([])
const loading = ref(false)

let resizeObserver: ResizeObserver | null = null

const handleSpeciesChange = async (s: string) => {
  router.push({ query: { ...route.query, species: s } })
  await fetchTraits()
}

const fetchTraits = async () => {
  loading.value = true
  try {
    traits.value = trails_sort(await fetchPhenotypeStats(currentSpecies.value))
    if (traits.value.length > 0) {
      selectedTrait.value = traits.value[0].trait_key
      await fetchTraitData()
    } else {
      selectedTraitData.value = []
    }
  } catch (err) {
    traits.value = []
  } finally {
    loading.value = false
  }
}

const trails_sort = (arr: any[]) => [...arr].sort((a: any, b: any) => a.trait_key.localeCompare(b.trait_key))

const fetchTraitData = async () => {
  if (!selectedTrait.value) return
  try {
    selectedTraitData.value = await fetchPhenotypeRaw(currentSpecies.value, selectedTrait.value)
    setTimeout(() => { drawHistogram() }, 100)
  } catch (err) {
    console.error(err)
  }
}

const minVal = computed(() => d3.min(selectedTraitData.value, d => d.trait_value) || 0)
const maxVal = computed(() => d3.max(selectedTraitData.value, d => d.trait_value) || 0)

const summaryStats = computed(() => {
  if (selectedTraitData.value.length === 0) return []
  const vals = selectedTraitData.value.map(d => d.trait_value).sort((a, b) => a - b)
  const mean = d3.mean(vals) || 0
  const median = d3.median(vals) || 0
  const stdev = d3.deviation(vals) || 0

  return [
    { label: 'Arithmetic Mean', value: mean.toFixed(4), sub: 'Average Score', icon: TrendCharts },
    { label: 'Median Population', value: median.toFixed(4), sub: 'Center point', icon: Memo },
    { label: 'Standard Deviation', value: stdev.toFixed(4), sub: 'Data Spread', icon: DataAnalysis }
  ]
})

const drawHistogram = () => {
  const container = document.getElementById('histogram-container')
  if (!container || selectedTraitData.value.length === 0) return
  const width = container.clientWidth; const height = 480
  if (width < 50) return
  container.innerHTML = ''
  const margin = { top: 30, right: 30, bottom: 60, left: 60 }
  const svg = d3.select('#histogram-container').append('svg').attr('width', width).attr('height', height).attr('viewBox', `0 0 ${width} ${height}`)
  const x = d3.scaleLinear().domain([minVal.value, maxVal.value]).nice().range([margin.left, width - margin.right])
  const bins = d3.bin().domain([x.domain()[0], x.domain()[1]]).thresholds(x.ticks(30))(selectedTraitData.value.map(d => d.trait_value))
  const y = d3.scaleLinear().domain([0, d3.max(bins, d => d.length) as number]).nice().range([height - margin.bottom, margin.top])
  const grad = svg.append('defs').append('linearGradient').attr('id', 'bar-grad').attr('x1', '0%').attr('y1', '100%').attr('x2', '0%').attr('y2', '0%')
  grad.append('stop').attr('offset', '0%').attr('stop-color', '#10b981').attr('stop-opacity', 0.8)
  grad.append('stop').attr('offset', '100%').attr('stop-color', '#34d399').attr('stop-opacity', 1)

  svg.append('g').attr('class', 'grid-lines opacity-10').attr('transform', `translate(${margin.left},0)`).call(d3.axisLeft(y).ticks(5).tickSize(-width + margin.left + margin.right).tickFormat(() => ''))
  svg.append('g').selectAll('rect').data(bins).join('rect').attr('x', d => x(d.x0 as number) + 1).attr('width', d => Math.max(1, x(d.x1 as number) - x(d.x0 as number) - 1)).attr('y', y(0)).attr('height', 0).attr('fill', 'url(#bar-grad)').attr('rx', 3)
    .transition().duration(800).delay((_: any, i: number) => i * 15).attr('y', (d: any) => y(d.length)).attr('height', (d: any) => y(0) - y(d.length))

  svg.append('g').attr('transform', `translate(0,${height - margin.bottom})`).attr('class', 'axis-text').call(d3.axisBottom(x).ticks(8).tickFormat(d3.format('.2f')))
    .append('text').attr('x', width/2).attr('y', 45).attr('class', 'text-[11px] font-black fill-slate-400 capitalize').text('Biological Value Range')
  svg.append('g').attr('transform', `translate(${margin.left},0)`).attr('class', 'axis-text').call(d3.axisLeft(y).ticks(5))
}

onMounted(async () => {
  await fetchSpecies()
  fetchTraits()
  resizeObserver = new ResizeObserver(() => { drawHistogram() })
  const container = document.getElementById('histogram-container')
  if (container) resizeObserver.observe(container)
})

onBeforeUnmount(() => { if (resizeObserver) resizeObserver.disconnect() })

watch(() => route.query.species, (ns) => {
  if (ns && ns !== currentSpecies.value) { currentSpecies.value = ns as string; fetchTraits() }
})
</script>

<style scoped>
.custom-select-trans :deep(.el-input__wrapper) { background-color: transparent !important; box-shadow: none !important; border: none !important; padding: 0 !important; }
.custom-select-trans :deep(.el-input__inner) { color: white !important; font-weight: 800 !important; font-size: 1.1rem !important; }
.custom-select-trans :deep(.el-select__caret) { color: rgba(255,255,255,0.6) !important; }
.axis-text :deep(text) { fill: #94a3b8; font-weight: 700; font-size: 11px; }
.axis-text :deep(line), .axis-text :deep(path) { stroke: #e2e8f0; }
</style>
