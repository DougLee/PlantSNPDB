<template>
  <div class="min-h-screen bg-slate-50 flex flex-col">
    <!-- Header: deep-green gradient (mirrors OrthologIdentification design language) -->
    <div class="bg-gradient-to-r from-emerald-900 to-green-800 text-white py-12 px-8 shadow-lg relative overflow-hidden">
      <div class="max-w-7xl mx-auto relative z-10">
        <div class="flex items-center gap-3 mb-2 flex-wrap">
          <span class="inline-flex items-center justify-center w-11 h-11 rounded-xl bg-white/15 backdrop-blur-md border border-white/25 text-base font-black tracking-tight">S2</span>
          <h1 class="text-4xl font-black tracking-tight">Sequence Alignment</h1>
          <span class="px-3 py-1 rounded-full bg-emerald-400/20 border border-emerald-200/30 text-emerald-100 text-xs font-bold uppercase tracking-widest">Bio.Align</span>
        </div>
        <p class="text-green-100/80 text-lg font-medium max-w-2xl">Pairwise alignment of orthologs across species (codon-level)</p>
      </div>
    </div>

    <div class="max-w-7xl mx-auto px-8 py-10 w-full flex-grow">
      <!-- Input card (mirrors OrthologIdentification) -->
      <div class="bg-white rounded-3xl shadow-[0_8px_30px_rgb(0,0,0,0.04)] p-8 border border-slate-100 mb-10">
        <div class="flex flex-col md:flex-row gap-6 items-end">
          <!-- Query Species -->
          <div class="flex-grow">
            <label class="block text-sm font-bold text-slate-400 uppercase tracking-widest mb-3 ml-1">Query Species</label>
            <el-select
              v-model="speciesA"
              placeholder="Select query species"
              class="w-full custom-tool-select alignment-select-h14"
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
              class="w-full custom-tool-select alignment-select-h14"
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
            :loading="orthologLoading || alignLoading"
            @click="onRun"
          >
            Run
          </el-button>
        </div>
      </div>

      <!-- ============ Stage 1: Ortholog Hits (upper) ============ -->
      <div class="bg-white rounded-3xl shadow-sm border border-slate-100 overflow-hidden mb-10">
        <div class="px-8 py-5 border-b border-slate-100 flex items-center gap-3 flex-wrap">
          <span class="inline-flex items-center justify-center w-6 h-6 rounded-md bg-emerald-100 text-emerald-700 text-[11px] font-black">1</span>
          <el-icon class="text-emerald-600" :size="18"><DataLine /></el-icon>
          <h3 class="text-sm font-black text-slate-800 uppercase tracking-[0.15em]">Ortholog Hits</h3>
          <span v-if="orthologHits.length" class="ml-auto text-xs font-bold text-slate-400">{{ orthologHits.length }} of {{ orthologCount }}</span>
        </div>

        <!-- Loading -->
        <div v-if="orthologLoading" class="p-8 flex items-center justify-center">
          <el-icon class="animate-spin text-emerald-500 mr-3" :size="20"><Loading /></el-icon>
          <span class="text-slate-500 font-medium">Searching orthologs...</span>
        </div>

        <!-- Error -->
        <div v-else-if="orthologError" class="p-8">
          <div class="py-10 text-center bg-red-50 rounded-2xl border border-red-200">
            <el-icon class="text-red-400 mb-2" :size="32"><WarningFilled /></el-icon>
            <p class="text-red-600 font-bold">Ortholog search failed</p>
            <p class="text-red-500 text-sm mt-1 break-words">{{ orthologError }}</p>
          </div>
        </div>

        <!-- Idle -->
        <div v-else-if="!orthologSearched" class="p-8">
          <div class="py-12 text-center bg-slate-50 rounded-2xl border border-dashed border-slate-200">
            <el-icon class="text-slate-300 mb-2" :size="32"><Search /></el-icon>
            <p class="text-slate-400 font-medium">Select species &amp; gene, click Run</p>
          </div>
        </div>

        <!-- No results -->
        <div v-else-if="!orthologHits.length" class="p-8">
          <div class="py-12 text-center bg-slate-50 rounded-2xl border border-dashed border-slate-200">
            <el-icon class="text-slate-300 mb-2" :size="32"><Connection /></el-icon>
            <p class="text-slate-400 font-medium">No orthologs found</p>
          </div>
        </div>

        <!-- Results: 6-column ortholog table (mirrors OrthologIdentification) -->
        <div v-else class="p-8">
          <div class="overflow-x-auto rounded-2xl border border-slate-200">
            <table class="w-full text-sm">
              <thead class="bg-slate-50 sticky top-0">
                <tr>
                  <th
                    v-for="col in orthologColumns"
                    :key="col.key"
                    class="px-4 py-3 text-left text-[10px] font-black text-slate-800 uppercase tracking-widest border-b-2 border-slate-200 whitespace-nowrap"
                  >
                    {{ col.label }}
                  </th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="(row, idx) in sortedOrthologHits"
                  :key="idx"
                  class="border-b border-slate-100 transition-colors cursor-pointer"
                  :class="[
                    row.evalue < 1e-10 ? 'bg-emerald-50' : (idx % 2 === 0 ? 'bg-white' : 'bg-slate-50/50'),
                    isBestPair(row) ? 'ring-2 ring-inset ring-emerald-400' : '',
                  ]"
                  :title="isBestPair(row) ? 'Best pair (used for alignment)' : ''"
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
          <p class="mt-3 text-xs text-slate-400 font-medium">
            Best pair
            <span class="text-emerald-700 font-bold">{{ bestPair?.query }}</span>
            <span class="mx-1">&harr;</span>
            <span class="text-indigo-700 font-bold">{{ bestPair?.target }}</span>
            <span v-if="bestPair?.evalue != null" class="ml-1">(evalue={{ formatEvalue(bestPair.evalue) }})</span>
            is sent to step 2.
          </p>
        </div>
      </div>

      <!-- ============ Stage 2: Alignment Sites (lower) ============ -->
      <div class="bg-white rounded-3xl shadow-sm border border-slate-100 overflow-hidden">
        <div class="px-8 py-5 border-b border-slate-100 flex items-center gap-3 flex-wrap">
          <span class="inline-flex items-center justify-center w-6 h-6 rounded-md bg-emerald-100 text-emerald-700 text-[11px] font-black">2</span>
          <el-icon class="text-emerald-600" :size="18"><DataLine /></el-icon>
          <h3 class="text-sm font-black text-slate-800 uppercase tracking-[0.15em]">Alignment Sites</h3>
          <span v-if="alignResults.length" class="ml-auto text-xs font-bold text-slate-400">{{ alignResults.length }} of {{ alignCount }} sites</span>
        </div>

        <!-- Loading -->
        <div v-if="alignLoading" class="p-8 flex items-center justify-center">
          <el-icon class="animate-spin text-emerald-500 mr-3" :size="20"><Loading /></el-icon>
          <span class="text-slate-500 font-medium">Aligning orthologs...</span>
        </div>

        <!-- Error -->
        <div v-else-if="alignError" class="p-8">
          <div class="py-10 text-center bg-red-50 rounded-2xl border border-red-200">
            <el-icon class="text-red-400 mb-2" :size="32"><WarningFilled /></el-icon>
            <p class="text-red-600 font-bold">Alignment failed</p>
            <p class="text-red-500 text-sm mt-1 break-words">{{ alignError }}</p>
          </div>
        </div>

        <!-- Idle: waiting for step 1 to produce a best pair -->
        <div v-else-if="!alignSearched" class="p-8">
          <div class="py-12 text-center bg-slate-50 rounded-2xl border border-dashed border-slate-200">
            <el-icon class="text-slate-300 mb-2" :size="32"><Connection /></el-icon>
            <p class="text-slate-400 font-medium">Waiting for best ortholog pair from step 1</p>
          </div>
        </div>

        <!-- Skipped: ortholog step had no hits / failed -->
        <div v-else-if="alignSkipped" class="p-8">
          <div class="py-12 text-center bg-slate-50 rounded-2xl border border-dashed border-slate-200">
            <el-icon class="text-slate-300 mb-2" :size="32"><Connection /></el-icon>
            <p class="text-slate-400 font-medium">No ortholog found — cannot align</p>
          </div>
        </div>

        <!-- No results -->
        <div v-else-if="!alignResults.length" class="p-8">
          <div class="py-12 text-center bg-slate-50 rounded-2xl border border-dashed border-slate-200">
            <el-icon class="text-slate-300 mb-2" :size="32"><Connection /></el-icon>
            <p class="text-slate-400 font-medium">No alignment sites returned</p>
          </div>
        </div>

        <!-- Results: 20-column scrollable table -->
        <div v-else class="p-8">
          <!-- Best pair summary -->
          <div v-if="bestPair" class="mb-4 text-sm font-bold text-slate-600">
            Best pair:
            <span class="text-emerald-700">{{ bestPair.query || speciesA }}</span>
            <span class="text-slate-400 mx-1">&harr;</span>
            <span class="text-indigo-700">{{ bestPair.target || speciesB }}</span>
            <span v-if="bestPair.evalue != null" class="text-slate-500 ml-2">(evalue={{ formatEvalue(bestPair.evalue) }})</span>
          </div>

          <!-- Outer: scroll both horizontally (20 cols) and vertically (thousands of rows); sticky header -->
          <div class="overflow-auto rounded-2xl border border-slate-200" style="max-height: 70vh">
            <table class="w-full text-sm border-separate border-spacing-0">
              <thead class="bg-slate-50 sticky top-0 z-10">
                <tr>
                  <th
                    v-for="col in tableColumns"
                    :key="col.key"
                    class="px-4 py-3 text-left text-[10px] font-black text-slate-800 uppercase tracking-widest border-b-2 border-slate-200 whitespace-nowrap"
                    :class="is4dCol(col.key) ? 'text-emerald-700 bg-emerald-50' : ''"
                  >
                    {{ col.label }}
                  </th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="(row, idx) in alignResults"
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
                    {{ row[col.key] }}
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
import { ref, computed } from 'vue'
import { Search, DataLine, Loading, Connection, WarningFilled } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { useRoute } from 'vue-router'
import { useSpecies, getDefaultGene } from '../../composables/useSpecies'
import { fetchAlignment, type AlignmentRow } from '../../api/alignment'
import { fetchOrtholog, type OrthologHit } from '../../api/ortholog'

const { speciesList, fetchSpecies } = useSpecies()

// 支持从 /tool 等页面带参跳转:?species=X&gene_id=Y[&species_b=Z]
const route = useRoute()
const speciesA = ref((route.query.species as string) || '')
const gene = ref((route.query.gene_id as string) || (route.query.gene as string) || '')
const speciesB = ref((route.query.species_b as string) || '')

// ---- Stage 1: ortholog hits state ----
const orthologLoading = ref(false)
const orthologSearched = ref(false)
const orthologError = ref('')
const orthologHits = ref<OrthologHit[]>([])
const orthologCount = ref(0)

// ---- Stage 2: alignment state ----
const alignLoading = ref(false)
const alignSearched = ref(false)
const alignError = ref('')
const alignResults = ref<AlignmentRow[]>([])
const alignCount = ref(0)
const alignSkipped = ref(false)

// Best pair derived from step 1 (lowest evalue); used to drive step 2.
const bestPair = ref<{ query: string; target: string; evalue?: number } | null>(null)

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

// ---- Ortholog table (mirrors OrthologIdentification) ----
const orthologColumns = [
  { key: 'query', label: 'Query' },
  { key: 'target', label: 'Target' },
  { key: 'evalue', label: 'E-value' },
  { key: 'pident', label: 'Identity' },
  { key: 'alnlen', label: 'Aln Len' },
  { key: 'qcov', label: 'Q-Cov' },
]

// evalue ascending; stable tie-break by pident desc.
const sortedOrthologHits = computed(() =>
  [...orthologHits.value].sort((a, b) => a.evalue - b.evalue || b.pident - a.pident)
)

function isBestPair(row: OrthologHit): boolean {
  return !!bestPair.value && row.query === bestPair.value.query && row.target === bestPair.value.target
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

// ---- Alignment table (20 columns, dynamic) ----
// Columns are generated dynamically from the keys of the first result row
// (20 keys expected: 10 per species, prefixed by species id).
const tableColumns = computed(() => {
  if (!alignResults.value.length) return []
  return Object.keys(alignResults.value[0]).map((key) => ({ key, label: prettyLabel(key) }))
})

// Suffix → human-readable column label. The species-id prefix is kept as-is
// (it identifies which side of the pair the column belongs to).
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
}

function prettyLabel(key: string): string {
  // Split on the last underscore to separate suffix. Suffixes like "4d" have no
  // underscore before them, so handle the bare-species + "4d" case too.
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

// A column is a 4D flag if its key ends with "_4d".
function is4dCol(key: string): boolean {
  return key.endsWith('_4d')
}

// A row is highlighted when both species mark the site as 4D-degenerate (value 1).
function is4dRow(row: AlignmentRow): boolean {
  return tableColumns.value.some((c) => is4dCol(c.key) && String(row[c.key]) === '1')
}

// Per-cell styling: gene ids get emphasis, 4D flag cells glow when set.
function cellClass(key: string, value: any): string {
  if (key.endsWith('_gene')) return 'font-bold text-emerald-800 text-xs'
  if (is4dCol(key)) return value === 1 || value === '1' ? 'font-black text-emerald-700' : 'text-slate-400'
  if (key.endsWith('_strand')) return 'font-bold text-slate-500'
  return 'text-slate-700'
}

const onQuerySpeciesChange = (v: string) => {
  gene.value = getDefaultGene(v)
}

// Reset all stage state to a clean slate before a new run.
function resetStages() {
  orthologSearched.value = false
  orthologError.value = ''
  orthologHits.value = []
  orthologCount.value = 0

  alignSearched.value = false
  alignError.value = ''
  alignResults.value = []
  alignCount.value = 0
  alignSkipped.value = false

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

  resetStages()

  // ---- Step 1: ortholog search ----
  orthologLoading.value = true
  orthologSearched.value = true
  try {
    const data = await fetchOrtholog(speciesA.value, gene.value, speciesB.value)
    orthologHits.value = data.results
    orthologCount.value = data.count
  } catch (e: any) {
    const detail = e?.response?.data?.detail
    orthologError.value = detail || e?.message || 'Network error'
    orthologHits.value = []
  } finally {
    orthologLoading.value = false
  }

  // No ortholog → skip alignment.
  if (orthologError.value || !orthologHits.value.length) {
    alignSearched.value = true
    alignSkipped.value = true
    return
  }

  // Pick best pair (lowest evalue; tie-break pident desc).
  const sorted = [...orthologHits.value].sort(
    (a, b) => a.evalue - b.evalue || b.pident - a.pident
  )
  const best = sorted[0]
  bestPair.value = { query: best.query, target: best.target, evalue: best.evalue }

  // ---- Step 2: alignment for the best pair ----
  alignLoading.value = true
  alignSearched.value = true
  try {
    const data = await fetchAlignment(
      speciesA.value,
      speciesB.value,
      bestPair.value.query,
      bestPair.value.target
    )
    alignResults.value = data.results
    alignCount.value = data.count
  } catch (e: any) {
    const detail = e?.response?.data?.detail
    alignError.value = detail || e?.message || 'Network error'
    alignResults.value = []
  } finally {
    alignLoading.value = false
  }
}
</script>

<style scoped>
/* Make the el-select trigger the same 56px height as the gene input + Run button. */
.alignment-select-h14 :deep(.el-select__wrapper) {
  min-height: 56px;
  border-radius: 1rem;
  font-weight: 700;
  font-size: 1.125rem;
}
</style>
