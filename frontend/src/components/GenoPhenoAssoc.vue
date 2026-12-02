<script setup lang="ts">
import { ref, watch, nextTick, onMounted } from 'vue'
import axios from 'axios'
import * as d3 from 'd3'
import { API_BASE } from '../api_config'
import { TrendCharts } from '@element-plus/icons-vue'

const props = defineProps<{
  species: string
  chrom: string
  pos: number
  snpId: string
  visible: boolean
}>()

const emit = defineEmits(['update:visible'])

const activeTrait = ref('')
const traitOptions = ref<any[]>([])
const genotypes = ref<Record<string, string>>({})
const phenoData = ref<any[]>([])
const loading = ref(false)
const dialogVisible = ref(props.visible)

// Watch props
watch(() => props.visible, (val) => { 
  dialogVisible.value = val 
  if (val) handleOpen()
})
watch(dialogVisible, (val) => { emit('update:visible', val) })

const handleOpen = () => {
    if (traitOptions.value.length === 0) {
        fetchInitialData()
    } else {
        // If traits already fetched, just refresh genotypes and render
        fetchGenotypesAndRender()
    }
}

const fetchInitialData = async () => {
  loading.value = true
  try {
    // 1. Fetch Traits
    const traitsRes = await axios.get(`${API_BASE}/api/phenotypes/traits/${props.species}`)
    traitOptions.value = traitsRes.data
    if (traitOptions.value.length > 0 && !activeTrait.value) {
      activeTrait.value = traitOptions.value[0].trait_key
    }

    await fetchGenotypesAndRender()
  } catch (err) {
    console.error(err)
  } finally {
    loading.value = false
  }
}

const fetchGenotypesAndRender = async () => {
    loading.value = true
    try {
        // Fetch Genotypes
        const genoRes = await axios.get(`${API_BASE}/api/snp/genotypes/${props.species}/${props.chrom}/${props.pos}`)
        genotypes.value = genoRes.data.genotypes || {}
        
        await fetchPhenoAndRender()
    } catch (err) {
        console.error(err)
    } finally {
        loading.value = false
    }
}

const fetchPhenoAndRender = async () => {
  if (!activeTrait.value) return
  loading.value = true
  try {
    const res = await axios.get(`${API_BASE}/api/phenotypes/raw/${props.species}/${activeTrait.value}`)
    phenoData.value = res.data
    await nextTick()
    renderChart()
  } catch (err) {
    console.error(err)
  } finally {
    loading.value = false
  }
}

// Statistical Results
const statsResult = ref({ fStat: 0, pVal: 1, sig: 'ns', groups: [] as any[] })

const renderChart = () => {
  const container = document.getElementById('boxplot-canvas')
  if (!container) {
      console.warn('Boxplot canvas not found in DOM')
      return
  }
  container.innerHTML = ''

  // Merge Data
  const merged = phenoData.value
     .filter(p => genotypes.value[p.sample_id] && genotypes.value[p.sample_id] !== 'NA' && genotypes.value[p.sample_id] !== 'NN')
    .map(p => ({
      sample: p.sample_id,
      val: p.trait_value,
      geno: genotypes.value[p.sample_id]
    }))

  if (merged.length === 0) return

  // Group by Genotype and find Major/Minor (top 2)
  const allGroups = d3.groups(merged, d => d.geno)
    .sort((a, b) => b[1].length - a[1].length) // Allele count desc
  
  const groups = allGroups.slice(0, 2) // Reference matches plot_snp_pheno.py: Major and Minor only

  if (groups.length < 2) {
      statsResult.value = { fStat: 0, pVal: 1, sig: 'Not enough groups', groups: [] }
      return
  }

  // ANOVA Calculation (One-Way for the 2 groups - equivalent to T-test squared)
  const allVals = groups.flatMap(g => g[1].map(d => d.val))
  const grandMean = d3.mean(allVals) || 0
  let ssb = 0, ssw = 0
  groups.forEach(g => {
    const vals = g[1].map(d => d.val)
    const m = d3.mean(vals) || 0
    ssb += vals.length * Math.pow(m - grandMean, 2)
    ssw += d3.sum(vals, v => Math.pow(v - m, 2))
  })
  
  const df_b = groups.length - 1
  const df_w = allVals.length - groups.length
  const msb = ssb / df_b
  const msw = ssw / df_w
  const fStat = msb / msw
  
  // High-level p-value approximation
  let sig = 'ns'
  if (fStat > 10.8) sig = '***'
  else if (fStat > 6.6) sig = '**'
  else if (fStat > 3.8) sig = '*'

  statsResult.value = { fStat, pVal: 0, sig, groups: groups.map(g => ({ label: g[0], n: g[1].length })) }

  // D3 Rendering
  const width = container.clientWidth || 720
  const height = container.clientHeight || 450
  const margin = { top: 80, right: 40, bottom: 80, left: 60 }
  const svg = d3.select(container).append('svg')
    .attr('width', '100%')
    .attr('height', '100%')
    .attr('viewBox', `0 0 ${width} ${height}`)
    .attr('preserveAspectRatio', 'xMidYMid meet')

  const x = d3.scaleBand()
    .range([margin.left, width - margin.right])
    .domain(groups.map(g => g[0]))
    .padding(0.5)

  const y = d3.scaleLinear()
    .range([height - margin.bottom, margin.top])
    .domain([d3.min(allVals) as number || 0, d3.max(allVals) as number || 100])
    .nice()

  // Grid
  svg.append('g')
    .attr('class', 'grid')
    .attr('transform', `translate(${margin.left},0)`)
    .call(d3.axisLeft(y).tickSize(-(width - margin.left - margin.right)).tickFormat(() => ''))
    .attr('stroke-opacity', 0.1)

  // Axes
  svg.append('g')
    .attr('transform', `translate(0,${height - margin.bottom})`)
    .call(d3.axisBottom(x))
    .selectAll('text')
    .attr('class', 'font-black text-slate-600 text-sm')

  svg.append('g')
    .attr('transform', `translate(${margin.left},0)`)
    .call(d3.axisLeft(y))
    .attr('class', 'font-bold text-slate-500')

  // Boxes
  groups.forEach((g: any) => {
    const vals = g[1].map((d: any) => d.val).sort(d3.ascending)
    const q1 = d3.quantile(vals, 0.25) as number || 0
    const q2 = d3.quantile(vals, 0.5) as number || 0
    const q3 = d3.quantile(vals, 0.75) as number || 0
    const minorVal = Number(d3.min(vals)) || 0
    const majorVal = Number(d3.max(vals)) || 0
    const posX = x(g[0]) || 0
    const bw = x.bandwidth()

    const gBox = svg.append('g')
    
    // Vertical line (whisker)
    gBox.append('line')
      .attr('x1', posX + bw/2).attr('x2', posX + bw/2)
      .attr('y1', y(minorVal)).attr('y2', y(majorVal))
      .attr('stroke', '#64748b').attr('stroke-width', 1.5).attr('stroke-dasharray', '4,2')
    
    // Box
    const h = Math.abs(y(q1) - y(q3))
    gBox.append('rect')
      .attr('x', posX).attr('y', y(q3)).attr('width', bw).attr('height', h)
      .attr('fill', '#87cefa') // Light Sky Blue matching reference
      .attr('stroke', '#0284c7').attr('stroke-width', 2).attr('rx', 6)
      .attr('class', 'hover:fill-sky-300 transition-colors duration-300')
    
    // Median
    gBox.append('line')
      .attr('x1', posX).attr('x2', posX + bw)
      .attr('y1', y(q2)).attr('y2', y(q2))
      .attr('stroke', '#0369a1').attr('stroke-width', 3)

    // Sample count label (at bottom)
    svg.append('text')
      .attr('x', posX + bw/2).attr('y', height - 40)
      .attr('text-anchor', 'middle')
      .attr('class', 'text-xs font-black fill-slate-400')
      .text(`(n = ${vals.length})`)
    
    // Genotype Label (at bottom)
    svg.append('text')
      .attr('x', posX + bw/2).attr('y', height - 20)
      .attr('text-anchor', 'middle')
      .attr('class', 'text-sm font-black fill-slate-800 uppercase')
      .text(g[0])
  })

  // Significance Connector
  if (groups.length === 2) {
    const yMax = y.domain()[1]
    const yLine = y(yMax) - 20
    const x1 = (x(groups[0][0]) || 0) + x.bandwidth()/2
    const x2 = (x(groups[1][0]) || 0) + x.bandwidth()/2
    
    svg.append('path')
      .attr('d', `M${x1},${yLine+10} L${x1},${yLine} L${x2},${yLine} L${x2},${yLine+10}`)
      .attr('stroke', '#1e293b').attr('fill', 'none').attr('stroke-width', 2)
    
    svg.append('text')
      .attr('x', (x1 + x2) / 2).attr('y', yLine - 5)
      .attr('text-anchor', 'middle')
      .attr('class', 'text-xl font-black fill-rose-600')
      .text(sig)
  }
}

onMounted(() => {
    if (props.visible) handleOpen()
})
</script>

<template>
  <el-dialog v-model="dialogVisible" title="Population Genotype-Phenotype Association" width="800px" custom-class="assoc-dialog" destroy-on-close>
    <div class="p-4">
      <!-- Header with Summary and Stats -->
      <div class="flex items-stretch justify-between mb-8 gap-4">
        <div class="flex-1 bg-slate-50 p-6 rounded-3xl border border-slate-100 shadow-sm flex items-center justify-between">
            <div class="flex items-center gap-6">
                <div class="bg-indigo-600 p-4 rounded-2xl shadow-xl shadow-indigo-100 animate-pulse">
                    <el-icon color="white" :size="24"><TrendCharts /></el-icon>
                </div>
                <div>
                    <h3 class="text-2xl font-black text-slate-800 tracking-tight leading-none mb-1">{{ snpId }}</h3>
                    <p class="text-[10px] font-black text-slate-400 uppercase tracking-widest">{{ chrom }}:{{ pos }}</p>
                </div>
            </div>
            
            <div class="flex flex-col items-end border-l border-slate-200 pl-6 ml-6">
                <span class="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-1 text-right">Trait Selection:</span>
                <el-select v-model="activeTrait" class="w-60 custom-trait-select" @change="fetchPhenoAndRender">
                    <el-option v-for="t in traitOptions" :key="t.trait_key" :label="t.trait_key" :value="t.trait_key" />
                </el-select>
            </div>
        </div>

        <!-- Stat Card in Header -->
        <div v-if="!loading && statsResult.groups.length > 0" class="w-48 bg-white p-6 rounded-3xl border border-slate-100 shadow-sm flex flex-col justify-center text-center">
            <p class="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-1">F-Statistic</p>
            <p class="text-2xl font-black text-indigo-600">{{ statsResult.fStat.toFixed(4) }}</p>
            <p v-if="statsResult.sig !== 'ns'" class="text-[10px] font-black text-emerald-500 uppercase mt-1">{{ statsResult.sig }} Significant</p>
            <p v-else class="text-[10px] font-bold text-slate-300 uppercase mt-1">Not Significant</p>
        </div>
      </div>

      <div v-loading="loading" class="relative min-h-[450px] bg-slate-50/50 rounded-3xl overflow-hidden border border-dashed border-slate-200">
        <div id="boxplot-canvas" class="w-full h-[450px]"></div>
        
        <!-- Empty State -->
        <div v-if="!loading && statsResult.groups.length === 0" class="absolute inset-0 flex flex-col items-center justify-center text-slate-400">
            <el-icon :size="48" class="mb-4 opacity-20"><TrendCharts /></el-icon>
            <p class="font-black uppercase tracking-widest text-xs">Insufficient population data for analysis</p>
        </div>
      </div>
    </div>
  </el-dialog>
</template>

<style>
.assoc-dialog { border-radius: 32px !important; overflow: hidden; box-shadow: 0 25px 50px -12px rgb(0 0 0 / 0.15) !important; }
.assoc-dialog .el-dialog__header { margin: 0; padding: 32px 32px 16px; border-bottom: none; background: #fff; }
.assoc-dialog .el-dialog__title { font-size: 1.25rem; font-weight: 900; color: #1e293b; letter-spacing: -0.02em; }
.assoc-dialog .el-dialog__body { padding: 0 32px 32px; }
.custom-trait-select .el-input__wrapper { border-radius: 14px; border: none !important; background: transparent; box-shadow: none !important; }
.custom-trait-select .el-input__inner { font-weight: 800; color: #4338ca; }
.custom-trait-select .el-input__wrapper.is-focus { background: #f5f3ff; }

.grid line { stroke: #cbd5e1; }
.grid path { stroke-width: 0; }
</style>
