<template>
  <div class="min-h-screen bg-slate-50 flex flex-col">
    <!-- Header: deep-green gradient (mirrors other tools) -->
    <div class="bg-gradient-to-r from-emerald-900 to-green-800 text-white py-12 px-8 shadow-lg relative overflow-hidden">
      <div class="max-w-7xl mx-auto relative z-10">
        <div class="flex items-center gap-3 mb-2 flex-wrap">
          <span class="inline-flex items-center justify-center w-11 h-11 rounded-xl bg-white/15 backdrop-blur-md border border-white/25 text-base font-black tracking-tight">S4</span>
          <h1 class="text-4xl font-black tracking-tight">MK and HKA test</h1>
          <span class="px-3 py-1 rounded-full bg-emerald-400/20 border border-emerald-200/30 text-emerald-100 text-xs font-bold uppercase tracking-widest">scipy</span>
        </div>
        <p class="text-green-100/80 text-lg font-medium max-w-2xl">McDonald-Kreitman selection pressure — divergence (Dn/Ds) vs polymorphism (Pn/Ps)</p>
      </div>
    </div>

    <div class="max-w-7xl mx-auto px-8 py-10 w-full flex-grow">
      <!-- Input card (mirrors Sequence Alignment / Nucleotide Diversity) -->
      <div class="bg-white rounded-3xl shadow-[0_8px_30px_rgb(0,0,0,0.04)] p-8 border border-slate-100 mb-10">
        <div class="flex flex-col md:flex-row gap-6 items-end">
          <div class="flex-grow">
            <label class="block text-sm font-bold text-slate-400 uppercase tracking-widest mb-3 ml-1">Query Species</label>
            <el-select v-model="speciesA" placeholder="Select query species" class="w-full custom-tool-select mk-select-h14" @change="onQuerySpeciesChange">
              <el-option v-for="sp in speciesList" :key="sp.id" :label="`${sp.common_name} (${sp.latin_name})`" :value="sp.id" />
            </el-select>
          </div>
          <div class="flex-grow md:flex-grow-[1.4]">
            <label class="block text-sm font-bold text-slate-400 uppercase tracking-widest mb-3 ml-1">Gene ID</label>
            <el-input v-model="gene" placeholder="e.g. Ghir_A01_G00151" class="!h-14 !rounded-2xl text-lg font-bold shadow-sm" @keyup.enter="onRun">
              <template #prefix><el-icon class="ml-2"><Search /></el-icon></template>
            </el-input>
          </div>
          <div class="flex-grow">
            <label class="block text-sm font-bold text-slate-400 uppercase tracking-widest mb-3 ml-1">Target Species</label>
            <el-select v-model="speciesB" placeholder="Select target species" class="w-full custom-tool-select mk-select-h14">
              <el-option v-for="sp in speciesList" :key="sp.id" :label="`${sp.common_name} (${sp.latin_name})`" :value="sp.id" />
            </el-select>
          </div>
          <el-button color="#064e3b" class="!h-14 !px-10 !rounded-2xl text-lg font-bold shadow-lg hover:shadow-xl transition-all" :loading="orthologLoading || mkLoading" @click="onRun">Run</el-button>
        </div>
      </div>

      <!-- Warnings -->
      <div v-if="warnings.length" class="mb-6">
        <el-alert v-for="(w, i) in warnings" :key="i" type="warning" show-icon :closable="false" class="!rounded-2xl mb-2 border border-amber-200 bg-amber-50">
          <template #title><span class="text-amber-900 font-bold text-xs uppercase tracking-widest">Pi Note</span></template>
          <p class="text-amber-800 font-medium text-sm mt-1">{{ w }}</p>
        </el-alert>
      </div>

      <!-- Selection Pressure (Neutrality Index 指示器) -->
      <div v-if="results.length" class="bg-white rounded-3xl shadow-sm border border-slate-100 overflow-hidden mb-10">
        <div class="px-8 py-5 border-b border-slate-100 flex items-center gap-3 flex-wrap">
          <span class="inline-flex items-center justify-center w-6 h-6 rounded-md bg-amber-100 text-amber-700 text-[11px] font-black">NI</span>
          <el-icon class="text-emerald-600" :size="18"><TrendCharts /></el-icon>
          <h3 class="text-sm font-black text-slate-800 uppercase tracking-[0.15em]">Selection Pressure (Neutrality Index)</h3>
          <span class="ml-auto text-xs font-bold text-slate-400">log scale · NI = (Dn/Ds)/(Pn/Ps)</span>
        </div>
        <div class="p-8">
          <div id="ni-gauge-chart" class="w-full min-h-[260px] relative"></div>
        </div>
      </div>

      <!-- Results -->
      <div class="bg-white rounded-3xl shadow-sm border border-slate-100 overflow-hidden">
        <div class="px-8 py-5 border-b border-slate-100 flex items-center gap-3 flex-wrap">
          <el-icon class="text-emerald-600" :size="18"><DataLine /></el-icon>
          <h3 class="text-sm font-black text-slate-800 uppercase tracking-[0.15em]">Cross-Species MK and HKA Result</h3>
        </div>

        <div v-if="orthologLoading || mkLoading" class="p-8 flex items-center justify-center">
          <el-icon class="animate-spin text-emerald-500 mr-3" :size="20"><Loading /></el-icon>
          <span class="text-slate-500 font-medium">{{ orthologLoading ? 'Searching orthologs...' : 'Running MK test...' }}</span>
        </div>

        <div v-else-if="error" class="p-8">
          <div class="py-10 text-center bg-red-50 rounded-2xl border border-red-200">
            <el-icon class="text-red-400 mb-2" :size="32"><WarningFilled /></el-icon>
            <p class="text-red-600 font-bold">Analysis failed</p>
            <p class="text-red-500 text-sm mt-1 break-words">{{ error }}</p>
          </div>
        </div>

        <div v-else-if="!searched" class="p-8">
          <div class="py-12 text-center bg-slate-50 rounded-2xl border border-dashed border-slate-200">
            <el-icon class="text-slate-300 mb-2" :size="32"><Search /></el-icon>
            <p class="text-slate-400 font-medium">Select species &amp; gene, click Run</p>
          </div>
        </div>

        <div v-else-if="skipped" class="p-8">
          <div class="py-12 text-center bg-slate-50 rounded-2xl border border-dashed border-slate-200">
            <el-icon class="text-slate-300 mb-2" :size="32"><Connection /></el-icon>
            <p class="text-slate-400 font-medium">No ortholog found — cannot run MK test</p>
          </div>
        </div>

        <div v-else-if="results.length" class="p-8">
          <div v-if="bestPair" class="mb-4 text-sm font-bold text-slate-600">
            Best pair:
            <span class="text-emerald-700">{{ bestPair.query }}</span>
            <span class="text-slate-400 mx-1">&harr;</span>
            <span class="text-indigo-700">{{ bestPair.target }}</span>
            <span v-if="bestPair.evalue != null" class="text-slate-500 ml-2">(evalue={{ formatEvalue(bestPair.evalue) }})</span>
          </div>
          <MkResultsTable :results="results" :species-a="speciesA" :species-b="speciesB" />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, nextTick } from 'vue'
import * as d3 from 'd3'
import { Search, DataLine, Loading, Connection, WarningFilled, TrendCharts } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { useRoute } from 'vue-router'
import { useSpecies, getDefaultGene } from '../../composables/useSpecies'
import { fetchMktest } from '../../api/mktest'
import { fetchOrtholog } from '../../api/ortholog'
import MkResultsTable from '../../components/compare/MkResultsTable.vue'
import type { ComparisonResult } from '../../types'

const { speciesList, fetchSpecies } = useSpecies()

// 支持从 /tool 等页面带参跳转:?species=X&gene_id=Y[&species_b=Z]
const route = useRoute()
const speciesA = ref((route.query.species as string) || '')
const gene = ref((route.query.gene_id as string) || (route.query.gene as string) || '')
const speciesB = ref((route.query.species_b as string) || '')

const orthologLoading = ref(false)
const mkLoading = ref(false)
const searched = ref(false)
const skipped = ref(false)
const error = ref('')
const warnings = ref<string[]>([])
const results = ref<ComparisonResult[]>([])
const bestPair = ref<{ query: string; target: string; evalue?: number } | null>(null)

;(async () => {
  await fetchSpecies()
  if (!speciesA.value && speciesList.value.length) {
    speciesA.value = speciesList.value[0].id
  }
  if (!gene.value && speciesA.value) {
    gene.value = getDefaultGene(speciesA.value)
  }
  if (!speciesB.value && speciesList.value.length > 1) {
    speciesB.value = speciesList.value[1].id
  }
})()

const onQuerySpeciesChange = (v: string) => {
  gene.value = getDefaultGene(v)
}

const formatEvalue = (val: number): string => {
  if (val === 0) return '0'
  if (Math.abs(val) < 1e-4 || Math.abs(val) >= 1e6) return val.toExponential(2)
  return val.toPrecision(4)
}

// Neutrality Index 指示器(结论导向):对数水平轴,NI=1 中性线,
// 左区(NI<1)正选择 / 右区(NI>1)净化选择。
// 语义修正(2026-11-18,道哥指正):NI=(Pn/Ps)/(Dn/Ds),NI<1 分歧过剩=正选择,
// NI>1 多态过剩=净化选择;原代码两区标注反了。
function drawNiGauge() {
  const container = document.getElementById('ni-gauge-chart')
  if (!container || !results.value.length) return
  container.innerHTML = ''
  const r = results.value[0]
  const niMK = Number(r.NI_MK)
  const niMKA = Number(r.NI_MKA)

  const width = container.clientWidth
  const height = 260
  const margin = { top: 56, right: 60, bottom: 90, left: 60 }
  const svg = d3.select('#ni-gauge-chart').append('svg')
    .attr('width', width).attr('height', height).attr('viewBox', `0 0 ${width} ${height}`)

  // 对数刻度 NI 0.01 ~ 100(中点 NI=1 = 中性)
  const x = d3.scaleLog().domain([0.01, 100]).range([margin.left, width - margin.right]).clamp(true)
  const xMid = x(1)
  const barTop = margin.top
  const barH = 56

  // 左区(NI<1 正选择)浅橙 / 右区(NI>1 净化选择)浅蓝
  svg.append('rect').attr('x', margin.left).attr('y', barTop).attr('width', xMid - margin.left).attr('height', barH).attr('fill', '#ffedd5').attr('rx', 8)
  svg.append('rect').attr('x', xMid).attr('y', barTop).attr('width', width - margin.right - xMid).attr('height', barH).attr('fill', '#dbeafe').attr('rx', 8)
  // 区标签
  svg.append('text').attr('x', (margin.left + xMid) / 2).attr('y', barTop + barH / 2 + 4).attr('text-anchor', 'middle')
    .attr('font-size', '12px').attr('font-weight', '800').attr('fill', '#9a3412').text('← Positive (NI<1)')
  svg.append('text').attr('x', (xMid + width - margin.right) / 2).attr('y', barTop + barH / 2 + 4).attr('text-anchor', 'middle')
    .attr('font-size', '12px').attr('font-weight', '800').attr('fill', '#1e40af').text('Purifying (NI>1) →')
  // 中性线 NI=1
  svg.append('line').attr('x1', xMid).attr('x2', xMid).attr('y1', barTop - 10).attr('y2', barTop + barH + 6)
    .attr('stroke', '#475569').attr('stroke-width', 2).attr('stroke-dasharray', '4,3')
  svg.append('text').attr('x', xMid).attr('y', barTop - 16).attr('text-anchor', 'middle')
    .attr('font-size', '11px').attr('font-weight', '800').attr('fill', '#475569').text('Neutral (NI=1)')

  // 指针(NI_MK emerald / NI_MKA indigo)
  const drawPointer = (ni: number, color: string, label: string, yOff: number, pVal: number) => {
    if (!ni || !isFinite(ni)) return
    const px = x(Math.max(0.01, Math.min(100, ni)))
    svg.append('line').attr('x1', px).attr('x2', px).attr('y1', barTop).attr('y2', barTop + barH)
      .attr('stroke', color).attr('stroke-width', 3)
    svg.append('circle').attr('cx', px).attr('cy', barTop + barH / 2 + yOff).attr('r', 7)
      .attr('fill', color).attr('stroke', '#fff').attr('stroke-width', 2)
    const labelText = svg.append('text').attr('x', px).attr('y', barTop + barH + 24 + yOff).attr('text-anchor', 'middle')
      .attr('font-size', '12px').attr('font-weight', '800').attr('fill', color)
    labelText.append('tspan').text(`${label}=${ni.toFixed(2)} (`)
    labelText.append('tspan').attr('font-style', 'italic').text('p')
    labelText.append('tspan').text(`=${pVal.toFixed(3)})`)
  }
  drawPointer(niMK, '#059669', 'NI_MK', -6, Number(r.p_val_MK))
  // 显示名 NI_HKA(数据字段仍是 NI_MKA,2026-11-19 终版)
  drawPointer(niMKA, '#4f46e5', 'NI_HKA', 12, Number(r.p_val_MKA))

  // x 轴(对数刻度)
  svg.append('g').attr('transform', `translate(0, ${barTop + barH + 44})`)
    .call(d3.axisBottom(x).tickValues([0.01, 0.1, 1, 10, 100]).tickFormat((d: any) => d))
    .selectAll('text').attr('class', 'font-bold text-slate-500 text-xs')

  // 解读文字(语义同上修正:NI>1=净化,NI<1=正选择)
  const interp = (ni: number, p: number) => {
    if (!ni || !isFinite(ni)) return 'N/A'
    const sig = p < 0.05 ? 'significant' : 'not significant'
    if (ni > 1) return `Purifying selection (${sig})`
    if (ni < 1) return `Positive selection (${sig})`
    return `Neutral (${sig})`
  }
  svg.append('text').attr('x', width / 2).attr('y', height - 14).attr('text-anchor', 'middle')
    .attr('font-size', '13px').attr('font-weight', '700').attr('fill', '#334155')
    .text(`MK: ${interp(niMK, Number(r.p_val_MK))}  |  HKA: ${interp(niMKA, Number(r.p_val_MKA))}`)
}

function resetState() {
  searched.value = false
  skipped.value = false
  error.value = ''
  warnings.value = []
  results.value = []
  bestPair.value = null
}

const onRun = async () => {
  if (!speciesA.value || !gene.value || !speciesB.value) {
    ElMessage.warning('Please select both species and enter a gene.')
    return
  }
  if (speciesA.value === speciesB.value) {
    ElMessage.warning('Query and target species must differ.')
    return
  }

  resetState()

  // Step 1: ortholog search → best pair
  orthologLoading.value = true
  searched.value = true
  let hits: any[] = []
  try {
    const data = await fetchOrtholog(speciesA.value, gene.value, speciesB.value)
    hits = data.results
  } catch (e: any) {
    error.value = e?.response?.data?.detail || e?.message || 'Ortholog search failed'
    orthologLoading.value = false
    return
  }
  orthologLoading.value = false

  if (!hits.length) {
    skipped.value = true
    return
  }

  const sorted = [...hits].sort((a, b) => a.evalue - b.evalue || b.pident - a.pident)
  const best = sorted[0]
  bestPair.value = { query: best.query, target: best.target, evalue: best.evalue }

  // Step 2: MK test (full pipeline: alignment + Pi + MK)
  mkLoading.value = true
  try {
    const data = await fetchMktest(speciesA.value, speciesB.value, bestPair.value.query, bestPair.value.target)
    results.value = data.results
    warnings.value = data.warnings
  } catch (e: any) {
    error.value = e?.response?.data?.detail || e?.message || 'MK test failed'
    results.value = []
  } finally {
    mkLoading.value = false
    nextTick(() => drawNiGauge())
  }
}
</script>

<style scoped>
.mk-select-h14 :deep(.el-select__wrapper) {
  min-height: 56px;
  border-radius: 1rem;
  font-weight: 700;
  font-size: 1.125rem;
}
</style>
