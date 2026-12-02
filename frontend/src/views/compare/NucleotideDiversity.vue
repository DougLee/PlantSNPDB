<template>
  <div class="min-h-screen bg-slate-50 flex flex-col">
    <!-- Header: deep-green gradient (mirrors Sequence Alignment design language) -->
    <div class="bg-gradient-to-r from-emerald-900 to-green-800 text-white py-12 px-8 shadow-lg relative overflow-hidden">
      <div class="max-w-7xl mx-auto relative z-10">
        <div class="flex items-center gap-3 mb-2 flex-wrap">
          <span class="inline-flex items-center justify-center w-11 h-11 rounded-xl bg-white/15 backdrop-blur-md border border-white/25 text-base font-black tracking-tight">S3</span>
          <h1 class="text-4xl font-black tracking-tight">Nucleotide Diversity</h1>
          <span class="px-3 py-1 rounded-full bg-emerald-400/20 border border-emerald-200/30 text-emerald-100 text-xs font-bold uppercase tracking-widest">vcftools Pi</span>
        </div>
        <p class="text-green-100/80 text-lg font-medium max-w-2xl">Within-species nucleotide diversity (Pi) across aligned ortholog sites</p>
      </div>
    </div>

    <div class="max-w-7xl mx-auto px-8 py-10 w-full flex-grow">
      <!-- Input card (mirrors Sequence Alignment) -->
      <div class="bg-white rounded-3xl shadow-[0_8px_30px_rgb(0,0,0,0.04)] p-8 border border-slate-100 mb-10">
        <div class="flex flex-col md:flex-row gap-6 items-end">
          <!-- Query Species -->
          <div class="flex-grow">
            <label class="block text-sm font-bold text-slate-400 uppercase tracking-widest mb-3 ml-1">Query Species</label>
            <el-select
              v-model="speciesA"
              placeholder="Select query species"
              class="w-full custom-tool-select diversity-select-h14"
              @change="onQuerySpeciesChange"
            >
              <el-option
                v-for="sp in speciesList"
                :key="sp.id"
                :label="`${sp.common_name} (${sp.latin_name})`"
                :value="sp.id"
              />
            </el-select>
          </div>

          <!-- Gene ID -->
          <div class="flex-grow md:flex-grow-[1.4]">
            <label class="block text-sm font-bold text-slate-400 uppercase tracking-widest mb-3 ml-1">Gene ID</label>
            <el-input
              v-model="gene"
              placeholder="e.g. Ghir_A01_G00151"
              class="!h-14 !rounded-2xl text-lg font-bold shadow-sm"
              @keyup.enter="onRun"
            >
              <template #prefix><el-icon class="ml-2"><Search /></el-icon></template>
            </el-input>
          </div>

          <!-- Target Species -->
          <div class="flex-grow">
            <label class="block text-sm font-bold text-slate-400 uppercase tracking-widest mb-3 ml-1">Target Species</label>
            <el-select
              v-model="speciesB"
              placeholder="Select target species"
              class="w-full custom-tool-select diversity-select-h14"
            >
              <el-option
                v-for="sp in speciesList"
                :key="sp.id"
                :label="`${sp.common_name} (${sp.latin_name})`"
                :value="sp.id"
              />
            </el-select>
          </div>

          <!-- Run -->
          <el-button
            color="#064e3b"
            class="!h-14 !px-10 !rounded-2xl text-lg font-bold shadow-lg hover:shadow-xl transition-all"
            :loading="orthologLoading || diversityLoading"
            @click="onRun"
          >
            Run
          </el-button>
        </div>
      </div>

      <!-- Warnings (no population VCF / chr mapping failure — non-blocking) -->
      <div v-if="warnings.length" class="mb-6">
        <el-alert
          v-for="(w, i) in warnings"
          :key="i"
          type="warning"
          show-icon
          :closable="false"
          class="!rounded-2xl mb-2 border border-amber-200 bg-amber-50"
        >
          <template #title>
            <span class="text-amber-900 font-bold text-xs uppercase tracking-widest">Pi Note</span>
          </template>
          <p class="text-amber-800 font-medium text-sm mt-1">{{ w }}</p>
        </el-alert>
      </div>

      <!-- ============ Upper: Gene Structure Comparison (figure) ============ -->
      <div class="bg-white rounded-3xl shadow-sm border border-slate-100 overflow-hidden mb-10">
        <div class="px-8 py-5 border-b border-slate-100 flex items-center gap-3 flex-wrap">
          <span class="inline-flex items-center justify-center w-6 h-6 rounded-md bg-emerald-100 text-emerald-700 text-[11px] font-black">1</span>
          <el-icon class="text-emerald-600" :size="18"><DataLine /></el-icon>
          <h3 class="text-sm font-black text-slate-800 uppercase tracking-[0.15em]">Gene Structure Comparison</h3>
        </div>

        <!-- Loading -->
        <div v-if="orthologLoading || diversityLoading" class="p-8 flex items-center justify-center">
          <el-icon class="animate-spin text-emerald-500 mr-3" :size="20"><Loading /></el-icon>
          <span class="text-slate-500 font-medium">{{ orthologLoading ? 'Searching orthologs...' : 'Computing Pi...' }}</span>
        </div>

        <!-- Error -->
        <div v-else-if="error" class="p-8">
          <div class="py-10 text-center bg-red-50 rounded-2xl border border-red-200">
            <el-icon class="text-red-400 mb-2" :size="32"><WarningFilled /></el-icon>
            <p class="text-red-600 font-bold">Analysis failed</p>
            <p class="text-red-500 text-sm mt-1 break-words">{{ error }}</p>
          </div>
        </div>

        <!-- Idle -->
        <div v-else-if="!searched" class="p-8">
          <div class="py-12 text-center bg-slate-50 rounded-2xl border border-dashed border-slate-200">
            <el-icon class="text-slate-300 mb-2" :size="32"><Search /></el-icon>
            <p class="text-slate-400 font-medium">Select species &amp; gene, click Run</p>
          </div>
        </div>

        <!-- No ortholog -->
        <div v-else-if="skipped" class="p-8">
          <div class="py-12 text-center bg-slate-50 rounded-2xl border border-dashed border-slate-200">
            <el-icon class="text-slate-300 mb-2" :size="32"><Connection /></el-icon>
            <p class="text-slate-400 font-medium">No ortholog found — cannot compute diversity</p>
          </div>
        </div>

        <!-- Figure -->
        <div v-else class="p-8">
          <!-- Best pair summary -->
          <div v-if="bestPair" class="mb-4 text-sm font-bold text-slate-600">
            Best pair:
            <span class="text-emerald-700">{{ bestPair.query }}</span>
            <span class="text-slate-400 mx-1">&harr;</span>
            <span class="text-indigo-700">{{ bestPair.target }}</span>
            <span v-if="bestPair.evalue != null" class="text-slate-500 ml-2">(evalue={{ formatEvalue(bestPair.evalue) }})</span>
          </div>
          <div class="bg-slate-50 rounded-2xl border border-slate-200/50 p-6">
            <div id="comparison-track" class="w-full min-h-[460px] relative"></div>
            <div id="comparison-tooltip" class="fixed hidden bg-slate-900/95 backdrop-blur-xl text-white p-5 rounded-2xl text-xs font-medium pointer-events-none z-[100] border border-white/20 shadow-2xl min-w-[240px] leading-relaxed"></div>
          </div>
        </div>
      </div>

      <!-- ============ Middle: Pi Distribution (box plot, 差异分析) ============ -->
      <div v-if="diversityResults.length" class="bg-white rounded-3xl shadow-sm border border-slate-100 overflow-hidden mb-10">
        <div class="px-8 py-5 border-b border-slate-100 flex items-center gap-3 flex-wrap">
          <span class="inline-flex items-center justify-center w-6 h-6 rounded-md bg-amber-100 text-amber-700 text-[11px] font-black">π</span>
          <el-icon class="text-emerald-600" :size="18"><TrendCharts /></el-icon>
          <h3 class="text-sm font-black text-slate-800 uppercase tracking-[0.15em]">Pi Distribution</h3>
          <span class="ml-auto text-xs font-bold text-slate-400">box plot · polymorphic sites · ANOVA</span>
        </div>
        <div class="p-8">
          <div id="pi-box-chart" class="w-full min-h-[360px] relative"></div>
        </div>
      </div>

      <!-- ============ Lower: Diversity Sites (22-column table) ============ -->
      <div class="bg-white rounded-3xl shadow-sm border border-slate-100 overflow-hidden">
        <div class="px-8 py-5 border-b border-slate-100 flex items-center gap-3 flex-wrap">
          <span class="inline-flex items-center justify-center w-6 h-6 rounded-md bg-emerald-100 text-emerald-700 text-[11px] font-black">2</span>
          <el-icon class="text-emerald-600" :size="18"><DataLine /></el-icon>
          <h3 class="text-sm font-black text-slate-800 uppercase tracking-[0.15em]">Diversity Sites</h3>
          <span v-if="diversityResults.length" class="ml-auto text-xs font-bold text-slate-400">{{ diversityResults.length }} of {{ diversityCount }} sites</span>
        </div>

        <!-- Loading / skipped states handled by upper card; here only show table or placeholder -->
        <div v-if="!diversityResults.length" class="p-8">
          <div class="py-12 text-center bg-slate-50 rounded-2xl border border-dashed border-slate-200">
            <el-icon class="text-slate-300 mb-2" :size="32"><Connection /></el-icon>
            <p class="text-slate-400 font-medium">No diversity sites</p>
          </div>
        </div>

        <!-- Results: 22-column scrollable table (mirrors Sequence Alignment) -->
        <div v-else class="p-8">
          <div class="overflow-auto rounded-2xl border border-slate-200" style="max-height: 70vh">
            <table class="w-full text-sm border-separate border-spacing-0">
              <thead class="bg-slate-50 sticky top-0 z-10">
                <tr>
                  <th
                    v-for="col in tableColumns"
                    :key="col.key"
                    class="px-4 py-3 text-left text-[10px] font-black text-slate-800 uppercase tracking-widest border-b-2 border-slate-200 whitespace-nowrap"
                    :class="colClass(col.key)"
                  >
                    {{ col.label }}
                  </th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="(row, idx) in diversityResults"
                  :key="idx"
                  class="transition-colors"
                  :class="is4dRow(row) ? 'bg-emerald-50/60' : (idx % 2 === 0 ? 'bg-white' : 'bg-slate-50/50')"
                >
                  <td
                    v-for="col in tableColumns"
                    :key="col.key"
                    class="px-4 py-2 whitespace-nowrap tabular-nums"
                    :class="cellClass(col.key, row[col.key])"
                  >
                    {{ formatCell(col.key, row[col.key]) }}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, nextTick } from 'vue'
import * as d3 from 'd3'
import { Search, DataLine, Loading, Connection, WarningFilled, TrendCharts } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { useRoute } from 'vue-router'
import { useSpecies, getDefaultGene } from '../../composables/useSpecies'
import { fetchDiversity, type DiversityRow } from '../../api/diversity'
import { fetchOrtholog } from '../../api/ortholog'
import { searchGene } from '../../api/snp'
import { renderComparisonTrack } from '../../lib/comparisonTrack'

const { speciesList, fetchSpecies } = useSpecies()

// 支持从 /tool 等页面带参跳转:?species=X&gene_id=Y[&species_b=Z]
const route = useRoute()
const speciesA = ref((route.query.species as string) || '')
const gene = ref((route.query.gene_id as string) || (route.query.gene as string) || '')
const speciesB = ref((route.query.species_b as string) || '')

// ---- run state ----
const orthologLoading = ref(false)
const diversityLoading = ref(false)
const searched = ref(false)
const skipped = ref(false)
const error = ref('')
const warnings = ref<string[]>([])

const diversityResults = ref<DiversityRow[]>([])
const diversityCount = ref(0)
const bestPair = ref<{ query: string; target: string; evalue?: number } | null>(null)

// geneA/geneB structure (gene/features/snps) for the figure; fetched via searchGene.
const geneAData = ref<any>(null)
const geneBData = ref<any>(null)

// Initialize species list + defaults on mount.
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

// ---- 22-column table (dynamic, mirrors Sequence Alignment) ----
const tableColumns = computed(() => {
  if (!diversityResults.value.length) return []
  return Object.keys(diversityResults.value[0]).map((key) => ({ key, label: prettyLabel(key) }))
})

const SUFFIX_LABELS: Record<string, string> = {
  gene: 'Gene',
  chr: 'Chr',
  aa_pos: 'AA Pos',
  aa_base: 'AA',
  pos_oncds: 'CDS Pos',
  cds_base: 'CDS Base',
  strand: 'Strand',
  chr_pos: 'Chr Pos',
  chr_base: 'Chr Base',
  '4d': '4D',
  pi: 'Pi',
}

function prettyLabel(key: string): string {
  const idx = key.lastIndexOf('_')
  let prefix = key
  let suffix = ''
  if (idx > -1) {
    prefix = key.slice(0, idx)
    suffix = key.slice(idx + 1)
  }
  const mapped = SUFFIX_LABELS[suffix]
  if (mapped) return `${prefix} ${mapped}`
  return key
}

function is4dCol(key: string): boolean {
  return key.endsWith('_4d')
}

function is4dRow(row: DiversityRow): boolean {
  return tableColumns.value.some((c) => is4dCol(c.key) && String(row[c.key]) === '1')
}

function isPiCol(key: string): boolean {
  return key.endsWith('_pi')
}

// Header cell class: 4D / Pi columns get emphasis tint.
function colClass(key: string): string {
  if (is4dCol(key)) return 'text-emerald-700 bg-emerald-50'
  if (isPiCol(key)) return 'text-amber-700 bg-amber-50'
  return ''
}

// Body cell class (mirrors Sequence Alignment + Pi emphasis).
function cellClass(key: string, value: any): string {
  if (key.endsWith('_gene')) return 'font-bold text-emerald-800 text-xs'
  if (is4dCol(key)) return value === 1 || value === '1' ? 'font-black text-emerald-700' : 'text-slate-400'
  if (isPiCol(key)) return value > 0 ? 'font-black text-amber-700' : 'text-slate-300'
  if (key.endsWith('_strand')) return 'font-bold text-slate-500'
  return 'text-slate-700'
}

// Pi cells render as fixed-decimal; others as-is.
function formatCell(key: string, value: any): string {
  if (isPiCol(key) && value != null && value !== '' && value !== '-') {
    const n = Number(value)
    if (!Number.isNaN(n)) return n.toFixed(6)
  }
  return value
}

const formatEvalue = (val: number): string => {
  if (val === 0) return '0'
  if (Math.abs(val) < 1e-4 || Math.abs(val) >= 1e6) return val.toExponential(2)
  return val.toPrecision(4)
}

function resetState() {
  searched.value = false
  skipped.value = false
  error.value = ''
  warnings.value = []
  diversityResults.value = []
  diversityCount.value = 0
  bestPair.value = null
  geneAData.value = null
  geneBData.value = null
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

  // ---- Step 1: ortholog search → best pair ----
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

  // ---- Step 2: diversity (22 cols) for the best pair ----
  diversityLoading.value = true
  try {
    const data = await fetchDiversity(
      speciesA.value,
      speciesB.value,
      bestPair.value.query,
      bestPair.value.target
    )
    diversityResults.value = data.results
    diversityCount.value = data.count
    warnings.value = data.warnings
  } catch (e: any) {
    error.value = e?.response?.data?.detail || e?.message || 'Diversity computation failed'
    diversityLoading.value = false
    return
  }

  // ---- Step 3: fetch gene A/B structure (for figure) in parallel ----
  // gene id 可能带转录本后缀(如 Cg7g014040.1)而库里是去后缀的(Cg7g014040),
  // 需多候选回退(逻辑同 SpeciesComparison.vue)。
  const trySearchGene = async (rawId: string, species: string): Promise<any | null> => {
    const candidates = [rawId]
    const stripped = rawId.split('.')[0]
    if (stripped !== rawId) candidates.push(stripped)
    const mrnaMatch = rawId.match(/mrna\.(.+)/)
    if (mrnaMatch) {
      const base = mrnaMatch[1].replace(/[AB]$/, '')
      candidates.push(`gene-${base}`)
    }
    for (const id of candidates) {
      try {
        return await searchGene(id, species, 3000)
      } catch {
        /* try next candidate */
      }
    }
    return null
  }

  // 串行取基因结构(非 Promise.all 并发):后端 snp search 共用 sqlite 连接,
  // 并发会触发 "SQLite objects created in a thread" 跨线程错误(既有后端 bug)。
  // 串行 ~400ms 用户无感,且不碰后端。
  try {
    geneAData.value = await trySearchGene(bestPair.value.query, speciesA.value)
    geneBData.value = await trySearchGene(bestPair.value.target, speciesB.value)
  } catch {
    geneAData.value = null
    geneBData.value = null
  }

  diversityLoading.value = false

  nextTick(() => drawPiBoxPlot())
  if (geneAData.value && geneBData.value) {
    nextTick(() => drawComparisonTrack())
  }
}

// ============================================================================
// Gene Structure Comparison figure (shared via lib/comparisonTrack.ts).
// ============================================================================
const formatSpeciesName = (name: string): string => name.replace(/_/g, ' ')

// Pi 摘要统计:每物种的 mean π(所有位点) + 非0(多态)位点数。
// mean = sum(所有位点 Pi) / 总位点数 —— 标准 per-site π,与 SpeciesComparison 的
// pi_test_mean 一致。cotton 等 low-diversity 物种 mean 会被大量 0 位点稀释。
const piStats = computed(() => {
  if (!diversityResults.value.length) return null
  const rows = diversityResults.value
  const stat = (sp: string) => {
    const col = `${sp}_pi`
    const vals = rows.map((r: any) => Number(r[col])).filter((v: number) => !Number.isNaN(v))
    const sum = vals.reduce((a: number, b: number) => a + b, 0)
    const nonZeroVals = vals.filter((v: number) => v > 0)
    return {
      mean: vals.length ? sum / vals.length : 0,
      nonzero: nonZeroVals.length,
      total: vals.length,
      nonZeroVals,
    }
  }
  return {
    query: { name: speciesA.value, ...stat(speciesA.value) },
    target: { name: speciesB.value, ...stat(speciesB.value) },
  }
})

// Pi 分布 box plot(d3,非0位点;样式照 GenoPhenoAssoc:whisker+圆角箱体+中位数线)。
// 叠加:散点(每个非0位点)、mean◆、n 标注、ANOVA 显著性(ns/*/**/***)。
function drawPiBoxPlot() {
  const container = document.getElementById('pi-box-chart')
  if (!container || !piStats.value) return
  container.innerHTML = ''

  const s = piStats.value
  const rawGroups = [
    { name: formatSpeciesName(s.query.name), vals: s.query.nonZeroVals, stroke: '#059669', fill: '#a7f3d0' },
    { name: formatSpeciesName(s.target.name), vals: s.target.nonZeroVals, stroke: '#4f46e5', fill: '#c7d2fe' },
  ]
  const groups = rawGroups.filter((g) => g.vals.length > 0)
  if (!groups.length) {
    container.innerHTML = '<div class="text-center text-slate-400 py-16 font-medium">No polymorphic sites (all Pi = 0 in both species)</div>'
    return
  }

  // ANOVA(两组等价 t-test²,复用 GenoPhenoAssoc 近似)→ F-stat → 显著性
  const allVals = groups.flatMap((g) => g.vals)
  const grandMean = d3.mean(allVals) || 0
  let ssb = 0, ssw = 0
  groups.forEach((g) => {
    const m = d3.mean(g.vals) || 0
    ssb += g.vals.length * Math.pow(m - grandMean, 2)
    ssw += d3.sum(g.vals, (v: number) => Math.pow(v - m, 2))
  })
  const dfB = groups.length - 1
  const dfW = allVals.length - groups.length
  const fStat = dfW > 0 && ssw > 0 ? ssb / dfB / (ssw / dfW) : 0
  let sig = 'ns'
  if (fStat > 10.8) sig = '***'
  else if (fStat > 6.6) sig = '**'
  else if (fStat > 3.8) sig = '*'

  const width = container.clientWidth
  const height = 360
  const margin = { top: 64, right: 40, bottom: 80, left: 70 }
  const svg = d3.select('#pi-box-chart').append('svg')
    .attr('width', width).attr('height', height).attr('viewBox', `0 0 ${width} ${height}`)

  const yMax = ((d3.max(allVals) as number) || 0.01) * 1.18
  const y = d3.scaleLinear().domain([0, yMax]).range([height - margin.bottom, margin.top]).nice()
  const x = d3.scaleBand().domain(groups.map((g) => g.name)).range([margin.left, width - margin.right]).padding(0.5)

  // grid
  svg.append('g').attr('transform', `translate(${margin.left},0)`)
    .call(d3.axisLeft(y).tickSize(-(width - margin.left - margin.right)).tickFormat(() => '').ticks(6))
    .attr('stroke-opacity', 0.1)
  // 轴
  svg.append('g').attr('transform', `translate(0,${height - margin.bottom})`)
    .call(d3.axisBottom(x)).selectAll('text').attr('class', 'font-black text-slate-700 text-sm')
  svg.append('g').attr('transform', `translate(${margin.left},0)`)
    .call(d3.axisLeft(y).ticks(6).tickFormat((d: any) => Number(d).toFixed(3))).attr('class', 'font-bold text-slate-500')
  svg.append('text').attr('transform', 'rotate(-90)').attr('x', -(height / 2)).attr('y', 20)
    .attr('text-anchor', 'middle').attr('font-size', '11px').attr('font-weight', '700').attr('fill', '#64748b')
    .text('Pi (polymorphic sites)')

  // 每个物种的 box
  groups.forEach((g, gi) => {
    const vals = [...g.vals].sort(d3.ascending)
    const q1 = (d3.quantile(vals, 0.25) as number) || 0
    const q2 = (d3.quantile(vals, 0.5) as number) || 0
    const q3 = (d3.quantile(vals, 0.75) as number) || 0
    const minV = Number(d3.min(vals)) || 0
    const maxV = Number(d3.max(vals)) || 0
    const meanV = d3.mean(vals) || 0
    const posX = (x(g.name) as number) || 0
    const bw = x.bandwidth()
    const cx = posX + bw / 2

    // whisker(min-max 虚线)
    svg.append('line').attr('x1', cx).attr('x2', cx).attr('y1', y(minV)).attr('y2', y(maxV))
      .attr('stroke', g.stroke).attr('stroke-width', 1.5).attr('stroke-dasharray', '4,2')
    // 箱体(Q1-Q3 圆角)
    const boxH = Math.abs(y(q1) - y(q3))
    svg.append('rect').attr('x', posX).attr('y', y(q3)).attr('width', bw).attr('height', boxH || 3)
      .attr('fill', g.fill).attr('stroke', g.stroke).attr('stroke-width', 2).attr('rx', 6)
    // 中位数线
    svg.append('line').attr('x1', posX).attr('x2', posX + bw).attr('y1', y(q2)).attr('y2', y(q2))
      .attr('stroke', g.stroke).attr('stroke-width', 3)
    // 散点(每个非0位点,确定性 jitter 避免重叠)
    vals.forEach((v, i) => {
      const jx = cx + (Math.sin(i * 2.4 + gi) * bw * 0.22)
      svg.append('circle').attr('cx', jx).attr('cy', y(v)).attr('r', 3)
        .attr('fill', g.stroke).attr('opacity', 0.55)
    })
    // mean ◆(白填充 + 物种色描边)
    svg.append('path')
      .attr('d', `M${cx},${y(meanV) - 7} L${cx + 7},${y(meanV)} L${cx},${y(meanV) + 7} L${cx - 7},${y(meanV)} Z`)
      .attr('fill', '#fff').attr('stroke', g.stroke).attr('stroke-width', 2.5)
    // mean 数值(标在箱体右侧)
    svg.append('text').attr('x', posX + bw + 6).attr('y', y(meanV) + 4)
      .attr('font-size', '11px').attr('font-weight', '800').attr('fill', g.stroke)
      .text(`mean=${meanV.toFixed(4)}`)
    // n 标注(物种名由 x 轴 axisBottom 画,这里只补 n,避免重复)
    svg.append('text').attr('x', cx).attr('y', height - margin.bottom + 34).attr('text-anchor', 'middle')
      .attr('class', 'text-xs font-black fill-slate-400').text(`n = ${vals.length}`)
  })

  // 显著性连接线(两箱间)
  if (groups.length === 2) {
    const yLine = y(yMax) - 16
    const x1 = ((x(groups[0].name) as number) || 0) + x.bandwidth() / 2
    const x2 = ((x(groups[1].name) as number) || 0) + x.bandwidth() / 2
    svg.append('path')
      .attr('d', `M${x1},${yLine + 8} L${x1},${yLine} L${x2},${yLine} L${x2},${yLine + 8}`)
      .attr('stroke', '#1e293b').attr('fill', 'none').attr('stroke-width', 2)
    svg.append('text').attr('x', (x1 + x2) / 2).attr('y', yLine - 6).attr('text-anchor', 'middle')
      .attr('class', 'text-lg font-black fill-rose-600').text(`${sig}  (F=${fStat.toFixed(2)})`)
  }
}

function drawComparisonTrack() {
  const container = document.getElementById('comparison-track')
  if (!container || !diversityResults.value.length || !geneAData.value || !geneBData.value) return

  renderComparisonTrack({
    container,
    tooltipSelector: '#comparison-tooltip',
    geneA: {
      gene: geneAData.value.gene,
      features: geneAData.value.features || [],
      snps: (geneAData.value.snps || []).map((s: any) => ({ pos: s.pos, ref: s.ref, alt: s.alt, id: s.id })),
    },
    geneB: {
      gene: geneBData.value.gene,
      features: geneBData.value.features || [],
      snps: (geneBData.value.snps || []).map((s: any) => ({ pos: s.pos, ref: s.ref, alt: s.alt, id: s.id })),
    },
    speciesA: formatSpeciesName(speciesA.value),
    speciesB: formatSpeciesName(speciesB.value),
    preferCdsSnps: true,
  })
}
</script>

<style scoped>
/* Make the el-select trigger the same 56px height as the gene input + Run button. */
.diversity-select-h14 :deep(.el-select__wrapper) {
  min-height: 56px;
  border-radius: 1rem;
  font-weight: 700;
  font-size: 1.125rem;
}
</style>
