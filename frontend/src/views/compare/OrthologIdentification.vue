<template>
  <div class="min-h-screen bg-slate-50 flex flex-col">
    <!-- Header: deep-green gradient (mirrors CompareLayout design language) -->
    <div class="bg-gradient-to-r from-emerald-900 to-green-800 text-white py-12 px-8 shadow-lg relative overflow-hidden">
      <div class="max-w-7xl mx-auto relative z-10">
        <div class="flex items-center gap-3 mb-2 flex-wrap">
          <span class="inline-flex items-center justify-center w-11 h-11 rounded-xl bg-white/15 backdrop-blur-md border border-white/25 text-base font-black tracking-tight">S1</span>
          <h1 class="text-4xl font-black tracking-tight">Ortholog Identification</h1>
          <span class="px-3 py-1 rounded-full bg-emerald-400/20 border border-emerald-200/30 text-emerald-100 text-xs font-bold uppercase tracking-widest">MMseqs2</span>
        </div>
        <p class="text-green-100/80 text-lg font-medium max-w-2xl">Find orthologs of a gene across species (≤5 hits, seconds)</p>
      </div>
    </div>

    <div class="max-w-7xl mx-auto px-8 py-10 w-full flex-grow">
      <!-- Input card -->
      <div class="bg-white rounded-3xl shadow-[0_8px_30px_rgb(0,0,0,0.04)] p-8 border border-slate-100 mb-10">
        <!-- Mode switch (segmented control) -->
        <div class="mb-6 flex items-center flex-wrap gap-y-2">
          <div class="inline-flex p-1 bg-slate-100 rounded-2xl gap-1">
            <button
              type="button"
              @click="inputMode = 'gene'"
              class="px-5 py-2.5 rounded-xl text-sm font-bold transition-all duration-200 flex items-center gap-2 cursor-pointer"
              :class="inputMode === 'gene' ? 'bg-white text-emerald-700 shadow-sm' : 'text-slate-500 hover:text-emerald-700'"
            >
              <el-icon :size="15"><Collection /></el-icon> By Gene ID
            </button>
            <button
              type="button"
              @click="inputMode = 'sequence'"
              class="px-5 py-2.5 rounded-xl text-sm font-bold transition-all duration-200 flex items-center gap-2 cursor-pointer"
              :class="inputMode === 'sequence' ? 'bg-white text-emerald-700 shadow-sm' : 'text-slate-500 hover:text-emerald-700'"
            >
              <el-icon :size="15"><Memo /></el-icon> By Sequence
            </button>
          </div>
          <span class="ml-3 text-xs text-slate-400 font-medium">Sequence mode: input a protein sequence to search against the selected species' database</span>
        </div>

        <!-- Left input + Right (Target Species + Run, fixed width, same across modes) -->
        <div class="flex flex-col md:flex-row gap-5 md:items-end">
          <!-- Left: mode-specific input -->
          <div class="flex-grow min-w-0">
            <!-- By Gene ID -->
            <div v-if="inputMode === 'gene'" class="flex flex-col md:flex-row gap-4">
              <div class="flex-grow">
                <label class="block text-sm font-bold text-slate-400 uppercase tracking-widest mb-3 ml-1">Query Species</label>
                <el-select v-model="speciesA" placeholder="Select query species" class="w-full custom-tool-select ortholog-select-h14" @change="onQuerySpeciesChange">
                  <el-option v-for="sp in speciesList" :key="sp.id" :label="`${sp.common_name} (${sp.latin_name})`" :value="sp.id" />
                </el-select>
              </div>
              <div class="flex-grow">
                <label class="block text-sm font-bold text-slate-400 uppercase tracking-widest mb-3 ml-1">Gene ID</label>
                <el-input v-model="gene" placeholder="e.g. Ghir_A01_G00151" class="!h-14 !rounded-2xl text-lg font-bold shadow-sm" @keyup.enter="onRun">
                  <template #prefix><el-icon class="ml-2"><Search /></el-icon></template>
                </el-input>
              </div>
            </div>
            <!-- By Sequence (taller textarea, narrower) -->
            <div v-else>
              <label class="block text-sm font-bold text-slate-400 uppercase tracking-widest mb-3 ml-1">Protein Sequence</label>
              <el-input
                v-model="sequence"
                type="textarea"
                :rows="8"
                placeholder="Paste a protein sequence (plain or FASTA, line breaks allowed). e.g.&#10;MSCFLEILKCILCCEDEDIGIIDNRTSLRDPFSRTSTYNTDHRSSS..."
                class="!rounded-2xl !font-mono !text-sm !leading-relaxed"
                resize="vertical"
              />
            </div>
          </div>

          <!-- Right: Target Species + Run (fixed width, identical in both modes) -->
          <div class="flex md:flex-col gap-4 md:gap-3 shrink-0 md:w-52">
            <div class="flex-grow md:w-full">
              <label class="block text-sm font-bold text-slate-400 uppercase tracking-widest mb-3 ml-1">Target Species</label>
              <el-select v-model="speciesB" placeholder="Select target species" class="w-full custom-tool-select ortholog-select-h14">
                <el-option v-for="sp in speciesList" :key="sp.id" :label="`${sp.common_name} (${sp.latin_name})`" :value="sp.id" />
              </el-select>
            </div>
            <el-button color="#064e3b" class="!h-14 md:w-full !px-8 !rounded-2xl text-lg font-bold shadow-lg hover:shadow-xl transition-all shrink-0" :loading="loading" @click="onRun">Run</el-button>
          </div>
        </div>

        <!-- Advanced parameters(折叠,默认收起;科研用户可调灵敏度/覆盖度/同一性)-->
        <div class="mt-6 border-t border-slate-100 pt-5">
          <button
            class="flex items-center gap-2 text-sm font-bold text-slate-500 hover:text-emerald-700 transition-colors cursor-pointer"
            @click="showAdvanced = !showAdvanced"
          >
            <el-icon class="transition-transform duration-200" :class="showAdvanced ? 'rotate-90' : ''"><ArrowRight /></el-icon>
            Advanced
            <span v-if="hasCustomParams" class="text-[10px] font-black px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-700 uppercase tracking-wider">customized</span>
          </button>

          <div v-show="showAdvanced" class="mt-5 grid grid-cols-1 md:grid-cols-3 gap-6">
            <div v-for="p in params" :key="p.key">
              <div class="flex items-center justify-between mb-2">
                <label class="text-xs font-bold text-slate-600">{{ p.label }}</label>
                <span class="text-xs font-black text-emerald-700 tabular-nums">{{ formatParam(p.value, p.step) }}</span>
              </div>
              <el-slider
                v-model="p.value"
                :min="p.min"
                :max="p.max"
                :step="p.step"
                :show-tooltip="false"
              />
              <div class="flex justify-between text-[10px] text-slate-400 font-bold mt-1 tabular-nums">
                <span>{{ p.min }}</span>
                <span>{{ p.max }}</span>
              </div>
            </div>
            <div class="md:col-span-3 flex justify-end">
              <el-button size="small" plain @click="resetParams">Reset to defaults</el-button>
            </div>
          </div>
        </div>
      </div>

      <!-- Results card (four states) -->
      <div class="bg-white rounded-3xl shadow-sm border border-slate-100 overflow-hidden">
        <div class="px-8 py-5 border-b border-slate-100 flex items-center gap-3">
          <el-icon class="text-emerald-600" :size="18"><DataLine /></el-icon>
          <h3 class="text-sm font-black text-slate-800 uppercase tracking-[0.15em]">Ortholog Hits</h3>
          <span v-if="results.length" class="ml-auto text-xs font-bold text-slate-400">{{ results.length }} of {{ count }}</span>
        </div>

        <!-- Loading -->
        <div v-if="loading" class="p-8 flex items-center justify-center">
          <el-icon class="animate-spin text-emerald-500 mr-3" :size="20"><Loading /></el-icon>
          <span class="text-slate-500 font-medium">Searching orthologs...</span>
        </div>

        <!-- Error -->
        <div v-else-if="error" class="p-8">
          <div class="py-10 text-center bg-red-50 rounded-2xl border border-red-200">
            <el-icon class="text-red-400 mb-2" :size="32"><WarningFilled /></el-icon>
            <p class="text-red-600 font-bold">Search failed</p>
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

        <!-- No results -->
        <div v-else-if="!results.length" class="p-8">
          <div class="py-12 text-center bg-slate-50 rounded-2xl border border-dashed border-slate-200">
            <el-icon class="text-slate-300 mb-2" :size="32"><Connection /></el-icon>
            <p class="text-slate-400 font-medium">No orthologs found</p>
          </div>
        </div>

        <!-- Results table -->
        <div v-else class="p-8">
          <div class="overflow-x-auto rounded-2xl border border-slate-200">
            <table class="w-full text-sm">
              <thead class="bg-slate-50 sticky top-0">
                <tr>
                  <th
                    v-for="col in tableColumns"
                    :key="col.key"
                    class="px-4 py-3 text-left text-[10px] font-black text-slate-800 uppercase tracking-widest border-b-2 border-slate-200 whitespace-nowrap"
                  >
                    {{ col.label }}
                  </th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="(row, idx) in sortedResults"
                  :key="idx"
                  class="border-b border-slate-100 transition-colors"
                  :class="row.evalue < 1e-10 ? 'bg-emerald-50' : (idx % 2 === 0 ? 'bg-white' : 'bg-slate-50/50')"
                >
                  <td class="px-4 py-3 font-bold text-emerald-800 text-xs whitespace-nowrap" :title="row.query">{{ truncate(row.query, 24) }}</td>
                  <td class="px-4 py-3 font-bold text-indigo-800 text-xs whitespace-nowrap" :title="row.target">{{ truncate(row.target, 24) }}</td>
                  <td class="px-4 py-3 font-bold text-slate-700">{{ formatEvalue(row.evalue) }}</td>
                  <td class="px-4 py-3 text-slate-700">{{ row.pident }}%</td>
                  <td class="px-4 py-3 text-slate-700">{{ row.alnlen }}</td>
                  <td class="px-4 py-3 text-slate-700">{{ formatQcov(row.qcov) }}</td>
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
import { ref, computed, reactive } from 'vue'
import { Search, DataLine, Loading, Connection, WarningFilled, ArrowRight, Collection, Memo } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { useRoute } from 'vue-router'
import { useSpecies, getDefaultGene } from '../../composables/useSpecies'
import { fetchOrtholog, fetchOrthologBySequence, type OrthologHit } from '../../api/ortholog'
import { fetchProtein } from '../../api/snp'

const { speciesList, fetchSpecies } = useSpecies()

// 支持从 /tool 等页面带参跳转:?species=X&gene_id=Y[&species_b=Z]
const route = useRoute()
const speciesA = ref((route.query.species as string) || '')
const gene = ref((route.query.gene_id as string) || (route.query.gene as string) || '')
const speciesB = ref((route.query.species_b as string) || '')
const inputMode = ref<'gene' | 'sequence'>('gene')
const sequence = ref('')

const loading = ref(false)
const searched = ref(false)
const error = ref('')
const results = ref<OrthologHit[]>([])
const count = ref(0)

// Advanced 参数(默认值 = 后端默认;非默认时 onRun 传给 API)
// coverage 默认 0.6(与后端 DEFAULT_COVERAGE 同步调整,2026-11-18)
const PARAM_DEFAULTS = { sensitivity: 6.5, coverage: 0.6, min_seq_id: 0.3 }
const showAdvanced = ref(false)
const params = reactive({
  sensitivity: { key: 'sensitivity', label: 'Sensitivity (-s)', value: 6.5, min: 1.0, max: 7.5, step: 0.1 },
  coverage:    { key: 'coverage',    label: 'Coverage (-c)',    value: 0.6, min: 0.5, max: 1.0, step: 0.05 },
  min_seq_id:  { key: 'min_seq_id',  label: 'Min seq-id',       value: 0.3, min: 0.0, max: 1.0, step: 0.05 },
})

const hasCustomParams = computed(() =>
  params.sensitivity.value !== PARAM_DEFAULTS.sensitivity ||
  params.coverage.value !== PARAM_DEFAULTS.coverage ||
  params.min_seq_id.value !== PARAM_DEFAULTS.min_seq_id
)

function resetParams() {
  params.sensitivity.value = PARAM_DEFAULTS.sensitivity
  params.coverage.value = PARAM_DEFAULTS.coverage
  params.min_seq_id.value = PARAM_DEFAULTS.min_seq_id
}

function formatParam(v: number, step: number): string {
  const decimals = step < 0.1 ? 2 : 1
  return v.toFixed(decimals)
}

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
  // By Sequence 默认填入 cotton Ghir_A01_G00151 蛋白序列(示例,方便用户直接体验)
  try {
    sequence.value = await fetchProtein('cotton', 'Ghir_A01_G00151')
  } catch {
    /* 取不到留空 */
  }
})()

const tableColumns = [
  { key: 'query', label: 'Query' },
  { key: 'target', label: 'Target' },
  { key: 'evalue', label: 'E-value' },
  { key: 'pident', label: 'Identity' },
  { key: 'alnlen', label: 'Aln Len' },
  { key: 'qcov', label: 'Q-Cov' },
]

// evalue ascending; stable tie-break by pident desc.
const sortedResults = computed(() =>
  [...results.value].sort((a, b) => a.evalue - b.evalue || b.pident - a.pident)
)

const onQuerySpeciesChange = (v: string) => {
  gene.value = getDefaultGene(v)
}

const onRun = async () => {
  // 序列模式:需 sequence + speciesB
  if (inputMode.value === 'sequence') {
    if (!sequence.value.trim()) {
      ElMessage.warning('Please paste a protein sequence.')
      return
    }
    if (!speciesB.value) {
      ElMessage.warning('Please select a target species.')
      return
    }
    loading.value = true
    searched.value = true
    error.value = ''
    results.value = []
    try {
      const opts: { sensitivity?: number; coverage?: number; min_seq_id?: number } = {}
      if (params.sensitivity.value !== PARAM_DEFAULTS.sensitivity) opts.sensitivity = params.sensitivity.value
      if (params.coverage.value !== PARAM_DEFAULTS.coverage) opts.coverage = params.coverage.value
      if (params.min_seq_id.value !== PARAM_DEFAULTS.min_seq_id) opts.min_seq_id = params.min_seq_id.value
      const data = await fetchOrthologBySequence(sequence.value, speciesB.value, opts)
      results.value = data.results
      count.value = data.count
    } catch (e: any) {
      const detail = e?.response?.data?.detail
      error.value = detail || e?.message || 'Network error'
      results.value = []
    } finally {
      loading.value = false
    }
    return
  }

  // Gene ID 模式(现状)
  if (!speciesA.value || !gene.value || !speciesB.value) {
    ElMessage.warning('Please select both species and enter a gene.')
    return
  }
  if (speciesA.value === speciesB.value) {
    ElMessage.warning('Query and target species must differ.')
    return
  }
  loading.value = true
  searched.value = true
  error.value = ''
  results.value = []
  try {
    // 只传非默认的参数(默认值后端会用)
    const opts: { sensitivity?: number; coverage?: number; min_seq_id?: number } = {}
    if (params.sensitivity.value !== PARAM_DEFAULTS.sensitivity) opts.sensitivity = params.sensitivity.value
    if (params.coverage.value !== PARAM_DEFAULTS.coverage) opts.coverage = params.coverage.value
    if (params.min_seq_id.value !== PARAM_DEFAULTS.min_seq_id) opts.min_seq_id = params.min_seq_id.value
    const data = await fetchOrtholog(speciesA.value, gene.value, speciesB.value, opts)
    results.value = data.results
    count.value = data.count
  } catch (e: any) {
    const detail = e?.response?.data?.detail
    error.value = detail || e?.message || 'Network error'
    results.value = []
  } finally {
    loading.value = false
  }
}

const truncate = (str: string, max: number): string =>
  str.length > max ? str.slice(0, max) + '...' : str

// Scientific notation for small evalues; plain for larger ones.
const formatEvalue = (val: number): string => {
  if (val === 0) return '0'
  if (Math.abs(val) < 1e-4 || Math.abs(val) >= 1e6) return val.toExponential(2)
  return val.toPrecision(4)
}

const formatQcov = (val: number): string => val.toFixed(2)
</script>

<style scoped>
/* Make the el-select trigger the same 56px height as the gene input + Run button. */
.ortholog-select-h14 :deep(.el-select__wrapper) {
  min-height: 56px;
  border-radius: 1rem;
  font-weight: 700;
  font-size: 1.125rem;
}
</style>
