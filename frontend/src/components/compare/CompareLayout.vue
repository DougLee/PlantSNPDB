<template>
  <div class="min-h-screen bg-slate-50 flex flex-col">
    <!-- Header: stage badge + title + algorithm + species selector -->
    <div class="bg-gradient-to-r from-emerald-900 to-green-800 text-white py-12 px-8 shadow-lg relative overflow-hidden">
      <div class="max-w-7xl mx-auto relative z-10">
        <div class="flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div>
            <div class="flex items-center gap-3 mb-2 flex-wrap">
              <span class="inline-flex items-center justify-center w-11 h-11 rounded-xl bg-white/15 backdrop-blur-md border border-white/25 text-base font-black tracking-tight">S{{ stage }}</span>
              <h1 class="text-4xl font-black tracking-tight">{{ title }}</h1>
              <span class="px-3 py-1 rounded-full bg-emerald-400/20 border border-emerald-200/30 text-emerald-100 text-xs font-bold uppercase tracking-widest">{{ algorithm }}</span>
            </div>
            <p class="text-green-100/80 text-lg font-medium max-w-2xl">{{ desc }}</p>
          </div>

          <div class="bg-white/10 backdrop-blur-md rounded-2xl p-4 border border-white/20 shadow-inner min-w-[300px]">
            <div class="text-[10px] font-black uppercase tracking-[0.2em] text-emerald-200 mb-2">Species Context</div>
            <el-select :model-value="species" class="w-full custom-tool-select" @change="onSpeciesChange">
              <el-option
                v-for="sp in speciesList"
                :key="sp.id"
                :label="`${sp.common_name} (${sp.latin_name})`"
                :value="sp.id"
              />
            </el-select>
          </div>
        </div>
      </div>
    </div>

    <div class="max-w-7xl mx-auto px-8 py-10 w-full flex-grow">
      <!-- Gene input + Run -->
      <div class="bg-white rounded-3xl shadow-[0_8px_30px_rgb(0,0,0,0.04)] p-8 border border-slate-100 mb-10">
        <div class="flex flex-col md:flex-row gap-6 items-end">
          <div class="flex-grow">
            <label class="block text-sm font-bold text-slate-400 uppercase tracking-widest mb-3 ml-1">Gene Identifier</label>
            <el-input
              :model-value="gene"
              placeholder="e.g. Ghir_A01_G00004"
              class="!h-14 !rounded-2xl text-lg font-bold shadow-sm"
              @update:model-value="emit('update:gene', $event)"
              @keyup.enter="emit('run')"
            >
              <template #prefix><el-icon class="ml-2"><Search /></el-icon></template>
            </el-input>
          </div>
          <el-button
            color="#064e3b"
            class="!h-14 !px-10 !rounded-2xl text-lg font-bold shadow-lg hover:shadow-xl transition-all"
            :loading="loading"
            @click="emit('run')"
          >
            Run
          </el-button>
        </div>
      </div>

      <!-- Results slot (filled by each stage page) -->
      <slot />
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Search } from '@element-plus/icons-vue'
import { useSpecies, getDefaultGene } from '../../composables/useSpecies'

const props = withDefaults(defineProps<{
  stage: number
  title: string
  algorithm: string
  desc: string
  species: string
  gene: string
  loading?: boolean
}>(), {
  loading: false
})

const emit = defineEmits<{
  (e: 'update:species', v: string): void
  (e: 'update:gene', v: string): void
  (e: 'run'): void
}>()

const route = useRoute()
const router = useRouter()
const { speciesList, fetchSpecies } = useSpecies()

// Switching species resets the default gene + keeps ?species= in sync (shareable URLs)
const onSpeciesChange = (v: string) => {
  emit('update:species', v)
  emit('update:gene', getDefaultGene(v))
  router.push({ query: { ...route.query, species: v } })
}

onMounted(async () => {
  await fetchSpecies()
  // Initialize defaults if the parent page didn't supply values
  if (!props.species) {
    const q = (route.query.species as string) || 'cotton'
    emit('update:species', q)
    emit('update:gene', getDefaultGene(q))
  } else if (!props.gene) {
    emit('update:gene', getDefaultGene(props.species))
  }
})
</script>
