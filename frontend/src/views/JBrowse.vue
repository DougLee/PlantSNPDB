<template>
  <div class="h-screen w-full bg-white overflow-hidden flex flex-col">
    <!-- Unified Header (Matches Tool.vue) -->
    <div class="bg-gradient-to-r from-emerald-900 to-green-800 text-white py-10 px-8 shadow-lg relative overflow-hidden z-20">
      <div class="max-w-7xl mx-auto relative z-10 flex flex-col md:flex-row md:items-center justify-between gap-6">
        <div>
          <h1 class="text-3xl font-black mb-1 tracking-tight">Genome Browser</h1>
          <p class="text-green-100/80 text-sm font-medium">Interactive navigation of assembly, variants, and annotations via JBrowse 2.</p>
        </div>

        <!-- Standardized Species Selector -->
        <div v-if="genomeSpecies.length > 0" class="bg-white/10 backdrop-blur-md rounded-2xl p-3 border border-white/20 shadow-inner min-w-[280px]">
          <div class="text-[9px] font-black uppercase tracking-[0.2em] text-emerald-200 mb-1">Active Assembly</div>
          <el-select
            v-model="currentSpecies"
            class="w-full jbrowse-header-select"
            @change="handleSpeciesChange"
          >
            <el-option
              v-for="sp in genomeSpecies"
              :key="sp.id"
              :label="`${sp.common_name} (${sp.latin_name})`"
              :value="sp.id"
            />
          </el-select>
        </div>
      </div>

      <!-- Assembly Badge -->
      <div class="absolute right-4 bottom-2 opacity-40">
        <span class="text-[10px] font-black text-emerald-300 uppercase tracking-widest">
          Ref: {{ currentSpeciesObj?.genome_assembly || currentSpecies }}
        </span>
      </div>
    </div>

    <!-- Main Viewport (Self-correcting height) -->
    <div class="flex-grow w-full relative bg-slate-100">
       <iframe
         v-if="renderIframe"
         class="w-full h-full border-none"
         :src="jbrowseUrl"
         title="JBrowse Web Embedded"
       ></iframe>

       <!-- Loading overlay -->
       <div v-if="!renderIframe" class="absolute inset-0 flex items-center justify-center bg-white/50 backdrop-blur-sm">
          <el-icon class="is-loading text-emerald-600" :size="40"><Loading /></el-icon>
       </div>

       <!-- No genome data -->
       <div v-if="loaded && genomeSpecies.length === 0" class="absolute inset-0 flex flex-col items-center justify-center text-slate-400">
         <el-icon :size="60" class="mb-4"><Warning /></el-icon>
         <h3 class="text-xl font-black text-slate-800 mb-2">No Genome Data Available</h3>
         <p class="text-sm">No species with genome FASTA data found.</p>
       </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted, computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Loading, Warning } from '@element-plus/icons-vue'
import { API_BASE } from '../api_config'
import { useSpecies } from '../composables/useSpecies'

const route = useRoute()
const router = useRouter()
const { speciesList, fetchSpecies } = useSpecies()
const renderIframe = ref(false)
const patchedConfigUrl = ref('')
const loaded = ref(false)

const currentSpecies = ref((route.query.species as string) || 'cotton')

const genomeSpecies = computed(() => speciesList.value.filter(s => s.has_genome))
const currentSpeciesObj = computed(() => genomeSpecies.value.find(s => s.id === currentSpecies.value))

// Species display configs — cotton uses static config.json's assembly name
const speciesConfigs: Record<string, { assembly: string; loc: string; tracks: string[] }> = {
  cotton: { assembly: 'Cotton_T2T_V2', loc: 'A01:38200..38350', tracks: ['Cotton_T2T_V2-ReferenceSequenceTrack', 'Cotton_SNPs'] },
}

const getSpeciesConfig = (sp: any) => {
  // Known species → use hardcoded config
  if (speciesConfigs[sp.id]) return speciesConfigs[sp.id]
  // Unknown species → generate from API data
  const tracks = [`${sp.id}-ReferenceSequenceTrack`]
  if (sp.sample_count > 0 && sp.vcf_files?.length > 0) {
    tracks.push(`${sp.id}_SNPs`)
  }
  return { assembly: sp.id, loc: '', tracks }
}

const jbrowseUrl = computed(() => {
  if (!patchedConfigUrl.value || !currentSpeciesObj.value) return ''
  const cfg = getSpeciesConfig(currentSpeciesObj.value)
  const loc = cfg.loc || defaultLoc.value || ''
  return `/jbrowse/index.html?config=${patchedConfigUrl.value}&loc=${loc}&assembly=${cfg.assembly}&tracks=${cfg.tracks.join(',')}&session=null`
})

const defaultLoc = ref('')

const fetchDefaultLoc = async (sp: any) => {
  if (speciesConfigs[sp.id]) return // known species use hardcoded loc
  try {
    const faiUrl = `${API_BASE}/data/${sp.id}/${sp.genome_fa}.fai`
    const resp = await fetch(faiUrl)
    const text = await resp.text()
    const firstLine = text.split('\n')[0]
    if (firstLine) {
      const chrom = firstLine.split('\t')[0]
      defaultLoc.value = `${chrom}:1000..3000`
    }
  } catch (e) {
    defaultLoc.value = ''
  }
}

/**
 * Read static config.json, patch URLs, and add dynamic assemblies for new species.
 * Same approach as old code — just extended for multi-species.
 */
const patchConfig = async () => {
  try {
    // 1. Read static config.json (known to work with JBrowse)
    const res = await fetch(`/jbrowse/config.json?v=${Date.now()}`)
    // The iframe receives a blob URL, so resolve root-relative track URIs first.
    const config = JSON.parse(await res.text(), (key, value) =>
      key === 'uri' && typeof value === 'string' && value.startsWith('/')
        ? new URL(value, window.location.origin).href
        : value
    )

    // 3. Add dynamic assemblies/tracks for species NOT already in static config
    const existingAssemblies = new Set(config.assemblies.map((a: any) => a.name))
    const existingTracks = new Set(config.tracks.map((t: any) => t.trackId))

    for (const sp of genomeSpecies.value) {
      const assemblyName = sp.id

      if (!existingAssemblies.has(assemblyName)) {
        config.assemblies.push({
          name: assemblyName,
          displayName: sp.common_name,
          sequence: {
            type: 'ReferenceSequenceTrack',
            trackId: `${assemblyName}-ReferenceSequenceTrack`,
            adapter: {
              type: 'IndexedFastaAdapter',
              fastaLocation: { uri: `${window.location.origin}/data/${sp.id}/${sp.genome_fa}`, locationType: 'UriLocation' },
              faiLocation: { uri: `${window.location.origin}/data/${sp.id}/${sp.genome_fa}.fai`, locationType: 'UriLocation' }
            }
          }
        })
      }

      if (sp.sample_count > 0 && (sp as any).vcf_files?.length > 0) {
        const trackId = `${assemblyName}_SNPs`
        if (!existingTracks.has(trackId)) {
          const vcfFile = (sp as any).vcf_files[0]
          config.tracks.push({
            type: 'VariantTrack',
            trackId,
            name: `${sp.common_name} SNPs (${sp.sample_count} samples)`,
            assemblyNames: [assemblyName],
            adapter: {
              type: 'VcfTabixAdapter',
              vcfGzLocation: { uri: `${window.location.origin}/data/${sp.id}/${vcfFile}`, locationType: 'UriLocation' },
              index: {
                location: { uri: `${window.location.origin}/data/${sp.id}/${vcfFile}.csi`, locationType: 'UriLocation' },
                indexType: 'CSI'
              }
            }
          })
        }
      }
    }

    const blob = new Blob([JSON.stringify(config)], { type: 'application/json' })
    if (patchedConfigUrl.value) URL.revokeObjectURL(patchedConfigUrl.value)
    patchedConfigUrl.value = URL.createObjectURL(blob)
  } catch (e) {
    console.error('Failed to patch JBrowse config:', e)
  }
}

const handleSpeciesChange = (val: string) => {
  router.push({ query: { ...route.query, species: val } })
}

watch(() => route.query.species, async (newSpecies) => {
  if (newSpecies) {
    currentSpecies.value = newSpecies as string
    if (currentSpeciesObj.value) {
      await fetchDefaultLoc(currentSpeciesObj.value)
    }
    renderIframe.value = false
    setTimeout(() => { renderIframe.value = true }, 50)
  }
})

onMounted(async () => {
  try {
    // Only clear JBrowse-related storage, not the entire site storage
    const keysToRemove: string[] = []
    for (let i = 0; i < localStorage.length; i++) {
      const key = localStorage.key(i)
      if (key && (key.startsWith('jbrowse') || key.startsWith('jb-') || key.startsWith('localPlugin')))
        keysToRemove.push(key)
    }
    keysToRemove.forEach(k => localStorage.removeItem(k))
    for (let i = 0; i < sessionStorage.length; i++) {
      const key = sessionStorage.key(i)
      if (key && (key.startsWith('jbrowse') || key.startsWith('jb-') || key.startsWith('localPlugin')))
        sessionStorage.removeItem(key)
    }
  } catch (e) {
    console.error(e)
  }
  await fetchSpecies()
  loaded.value = true

  if (!genomeSpecies.value.find(s => s.id === currentSpecies.value)) {
    if (genomeSpecies.value.length > 0) {
      currentSpecies.value = genomeSpecies.value[0].id
    }
  }

  await patchConfig()
  if (currentSpeciesObj.value) {
    await fetchDefaultLoc(currentSpeciesObj.value)
  }
  renderIframe.value = true
})

onUnmounted(() => {
  if (patchedConfigUrl.value) URL.revokeObjectURL(patchedConfigUrl.value)
})
</script>

<style scoped>
/* Full height minus the header height (roughly) */
.h-screen {
  height: 100vh;
}

.jbrowse-header-select :deep(.el-input__wrapper) {
  background-color: transparent !important;
  box-shadow: none !important;
  border: none !important;
  padding: 0 !important;
}

.jbrowse-header-select :deep(.el-input__inner) {
  color: white !important;
  font-weight: 800 !important;
}
</style>
