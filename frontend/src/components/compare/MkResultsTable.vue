<script lang="ts">
// Shared type for MK/HKA comparison rows (mirrors the 14-column mk_results_batch.tsv).
// Exported via a plain <script> block so stage pages can import it.
export interface ComparisonResult {
  gene1: string
  gene2: string
  Dn: number
  Ds: number
  Pn: number
  Ps: number
  num_test_div: number
  num_ref_div: number
  pi_test_mean: number
  pi_ref_mean: number
  NI_MK: number
  p_val_MK: number
  NI_MKA: number
  p_val_MKA: number
}
</script>

<template>
  <!-- Empty state -->
  <div v-if="!results.length" class="py-12 text-center bg-slate-50 rounded-2xl border border-dashed border-slate-200">
    <el-icon class="text-slate-300 mb-2" :size="32"><Connection /></el-icon>
    <p class="text-slate-400 font-medium">No MK and HKA results for this gene pair.</p>
  </div>

  <div v-else class="space-y-8">
    <!-- Summary Cards -->
    <div>
      <div class="text-[10px] font-black uppercase tracking-widest text-slate-400 mb-4 ml-1">Summary Cards</div>
      <div :class="results.length === 1 ? 'max-w-2xl mx-auto' : 'grid grid-cols-1 md:grid-cols-2 gap-5'">
        <div
          v-for="(r, idx) in results"
          :key="idx"
          class="bg-slate-50 rounded-2xl border border-slate-200/50 p-6 hover:bg-emerald-50/30 transition-colors"
        >
          <!-- Gene pair header -->
          <div class="flex items-center gap-2 mb-5 pb-4 border-b border-slate-200">
            <span class="text-xs font-black text-emerald-800 bg-emerald-100 px-2.5 py-1 rounded-md truncate max-w-[180px]" :title="r.gene1">{{ r.gene1 }}</span>
            <span class="text-slate-300 text-lg">&#8596;</span>
            <span class="text-xs font-black text-indigo-800 bg-indigo-100 px-2.5 py-1 rounded-md truncate max-w-[180px]" :title="r.gene2">{{ r.gene2 }}</span>
          </div>

          <!-- Pi values -->
          <div class="grid grid-cols-2 gap-3 mb-5">
            <div class="bg-white rounded-xl p-3 border border-slate-100">
              <div class="text-[9px] font-black uppercase tracking-widest text-slate-400 mb-1">Pi ({{ formatSpeciesName(speciesA) }})</div>
              <div class="text-lg font-black text-slate-800">{{ formatNum(r.pi_test_mean) }}</div>
            </div>
            <div class="bg-white rounded-xl p-3 border border-slate-100">
              <div class="text-[9px] font-black uppercase tracking-widest text-slate-400 mb-1">Pi ({{ formatSpeciesName(speciesB) }})</div>
              <div class="text-lg font-black text-slate-800">{{ formatNum(r.pi_ref_mean) }}</div>
            </div>
          </div>

          <!-- MK / HKA test results -->
          <div class="grid grid-cols-2 gap-3">
            <div class="bg-white rounded-xl p-3 border border-slate-100">
              <div class="text-[9px] font-black uppercase tracking-widest text-slate-400 mb-2">MK Test</div>
              <div class="space-y-1">
                <div class="flex justify-between">
                  <span class="text-[10px] text-slate-500 font-medium">NI</span>
                  <span class="text-xs font-bold text-slate-700">{{ formatNum(r.NI_MK) }}</span>
                </div>
                <div class="flex justify-between">
                  <span class="text-[10px] text-slate-500 font-medium">p-value</span>
                  <span class="text-xs font-bold" :class="r.p_val_MK < 0.05 ? 'text-red-600' : 'text-slate-700'">{{ formatNum(r.p_val_MK) }}</span>
                </div>
              </div>
            </div>
            <div class="bg-white rounded-xl p-3 border border-slate-100">
              <div class="text-[9px] font-black uppercase tracking-widest text-slate-400 mb-2">HKA Test</div>
              <div class="space-y-1">
                <div class="flex justify-between">
                  <span class="text-[10px] text-slate-500 font-medium">NI</span>
                  <span class="text-xs font-bold text-slate-700">{{ formatNum(r.NI_MKA) }}</span>
                </div>
                <div class="flex justify-between">
                  <span class="text-[10px] text-slate-500 font-medium">p-value</span>
                  <span class="text-xs font-bold" :class="r.p_val_MKA < 0.05 ? 'text-red-600' : 'text-slate-700'">{{ formatNum(r.p_val_MKA) }}</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Detail Table -->
    <div>
      <div class="text-[10px] font-black uppercase tracking-widest text-slate-400 mb-4 ml-1">Detail Table</div>
      <div class="overflow-x-auto rounded-2xl border border-slate-200">
        <table class="w-full text-sm">
          <thead class="bg-slate-50 sticky top-0">
            <tr>
              <th
                v-for="col in tableColumns"
                :key="col.key"
                class="px-4 py-3 text-left text-[10px] font-black text-slate-800 uppercase tracking-widest border-b-2 border-slate-200 cursor-pointer hover:bg-slate-100 select-none whitespace-nowrap"
                @click="sortBy(col.key)"
              >
                {{ col.label }}
                <span v-if="sortKey === col.key" class="ml-1">
                  {{ sortOrder === 'asc' ? '&#9650;' : '&#9660;' }}
                </span>
              </th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="(row, idx) in sortedResults"
              :key="idx"
              class="border-b border-slate-100 transition-colors"
              :class="idx % 2 === 0 ? 'bg-white' : 'bg-slate-50/50'"
            >
              <td class="px-4 py-3 font-bold text-emerald-800 text-xs whitespace-nowrap" :title="row.gene1">{{ truncate(row.gene1, 20) }}</td>
              <td class="px-4 py-3 font-bold text-indigo-800 text-xs whitespace-nowrap" :title="row.gene2">{{ truncate(row.gene2, 20) }}</td>
              <td class="px-4 py-3 text-slate-700">{{ row.Dn }}</td>
              <td class="px-4 py-3 text-slate-700">{{ row.Ds }}</td>
              <td class="px-4 py-3 text-slate-700">{{ row.Pn }}</td>
              <td class="px-4 py-3 text-slate-700">{{ row.Ps }}</td>
              <td class="px-4 py-3 text-slate-700">{{ formatNum(row.pi_test_mean) }}</td>
              <td class="px-4 py-3 text-slate-700">{{ formatNum(row.pi_ref_mean) }}</td>
              <td class="px-4 py-3 text-slate-700">{{ formatNum(row.NI_MK) }}</td>
              <td class="px-4 py-3 font-bold" :class="row.p_val_MK < 0.05 ? 'text-red-600' : 'text-slate-700'">{{ formatNum(row.p_val_MK) }}</td>
              <td class="px-4 py-3 text-slate-700">{{ formatNum(row.NI_MKA) }}</td>
              <td class="px-4 py-3 font-bold" :class="row.p_val_MKA < 0.05 ? 'text-red-600' : 'text-slate-700'">{{ formatNum(row.p_val_MKA) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { Connection } from '@element-plus/icons-vue'

const props = defineProps<{
  results: ComparisonResult[]
  speciesA: string
  speciesB: string
}>()

const sortKey = ref<string>('')
const sortOrder = ref<'asc' | 'desc'>('asc')

const tableColumns = [
  { key: 'gene1', label: 'Gene A' },
  { key: 'gene2', label: 'Gene B' },
  { key: 'Dn', label: 'Dn' },
  { key: 'Ds', label: 'Ds' },
  { key: 'Pn', label: 'Pn' },
  { key: 'Ps', label: 'Ps' },
  { key: 'pi_test_mean', label: 'Pi (A)' },
  { key: 'pi_ref_mean', label: 'Pi (B)' },
  { key: 'NI_MK', label: 'NI (MK)' },
  { key: 'p_val_MK', label: 'p (MK)' },
  { key: 'NI_MKA', label: 'NI (HKA)' },
  { key: 'p_val_MKA', label: 'p (HKA)' },
]

const sortedResults = computed(() => {
  if (!sortKey.value) return props.results
  const sorted = [...props.results].sort((a, b) => {
    const aVal = (a as any)[sortKey.value]
    const bVal = (b as any)[sortKey.value]
    if (typeof aVal === 'string' && typeof bVal === 'string') {
      return sortOrder.value === 'asc' ? aVal.localeCompare(bVal) : bVal.localeCompare(aVal)
    }
    const na = Number(aVal) || 0
    const nb = Number(bVal) || 0
    return sortOrder.value === 'asc' ? na - nb : nb - na
  })
  return sorted
})

const formatSpeciesName = (name: string): string => name.replace(/_/g, ' ')

const formatNum = (val: number | null | undefined): string => {
  if (val === null || val === undefined) return 'N/A'
  if (val === 0) return '0'
  const abs = Math.abs(val)
  if (abs >= 0.01) return val.toFixed(4)
  const decimals = Math.max(4, Math.ceil(-Math.log10(abs)) + 2)
  return val.toFixed(decimals)
}

const truncate = (str: string, max: number): string => str.length > max ? str.slice(0, max) + '...' : str

const sortBy = (key: string) => {
  if (sortKey.value === key) {
    sortOrder.value = sortOrder.value === 'asc' ? 'desc' : 'asc'
  } else {
    sortKey.value = key
    sortOrder.value = 'asc'
  }
}
</script>
