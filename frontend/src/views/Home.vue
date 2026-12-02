<script setup lang="ts">
import { useRouter } from 'vue-router'
import { onMounted } from 'vue'
import { useSpecies } from '../composables/useSpecies'
import ToolsGrid from '../components/ToolsGrid.vue'

const router = useRouter()
const { speciesList, fetchSpecies } = useSpecies()

onMounted(() => { fetchSpecies() })
</script>

<template>
  <div class="flex flex-col w-full bg-white font-sans text-slate-800 pb-20">
    <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 mt-12 w-full">
      <!-- Welcome Panel matching the legacy structure -->
      <div class="bg-white rounded-xl shadow-sm border border-slate-100 p-8">
        <h2 class="text-3xl font-black text-[#0f2c41] border-b-2 border-slate-100 pb-4 mb-6">Welcome to PSDB</h2>

        <div class="flex flex-col lg:flex-row gap-8 items-stretch mb-12">
          <div class="flex-1 flex flex-col justify-center">
            <p class="text-lg leading-relaxed text-slate-600 bg-slate-50 p-6 rounded-lg border border-slate-100 h-full flex items-center">
              The Plant SNP Database (PSDB) is a database that maintains genetic and molecular biology data on 100+ species of higher plants. Data available from PSDB includes the complete genome sequence along with gene structure, gene product information, gene expression, DNA and seed stocks, genome maps, genetic and physical markers, and publications.
            </p>
          </div>
          <div class="flex-1 flex justify-center items-center bg-slate-50 rounded-lg p-2 border border-slate-100 max-h-80 overflow-hidden">
            <el-image src="/static/home/flower.png" alt="Flower/Wheat showcase" class="w-full h-full object-contain" lazy>
              <template #placeholder>
                <div class="w-full h-full flex items-center justify-center bg-slate-100 animate-pulse text-slate-400">Loading Image...</div>
              </template>
            </el-image>
          </div>
        </div>

        <h2 class="text-3xl font-black text-[#0f2c41] border-b-2 border-slate-100 pb-4 mb-10">Tools</h2>

        <div class="mb-20">
          <ToolsGrid />
        </div>

        <!-- Added Species List Section -->
        <div class="flex items-center justify-between mb-8 border-b-2 border-slate-100 pb-4">
          <h2 class="text-3xl font-black text-[#0f2c41]">Supported Species</h2>
          <el-button link type="primary" class="font-bold text-lg" @click="router.push('/data')">View all →</el-button>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-3 gap-8">
          <div
            v-for="sp in speciesList"
            :key="sp.id"
            class="group bg-white rounded-2xl overflow-hidden shadow-sm border border-slate-100 hover:shadow-xl transition-all cursor-pointer flex flex-col"
            @click="router.push(`/species/${sp.id}`)"
          >
            <div class="h-48 w-full overflow-hidden relative">
              <img :src="sp.image" class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500" />
              <div class="absolute inset-0 bg-gradient-to-t from-black/60 to-transparent"></div>
              <div class="absolute bottom-4 left-4 text-white font-bold text-xl">{{ sp.common_name }}</div>
            </div>
            <div class="p-6 flex-grow flex flex-col">
              <div class="text-sm text-slate-500 font-medium mb-4 italic">{{ sp.latin_name }}</div>
              <div class="flex justify-between text-xs mt-auto border-t border-slate-100 pt-4">
                <div><span class="block text-slate-400 font-bold uppercase tracking-tighter mb-1">Assembly</span><span class="font-bold text-slate-700">{{ sp.genome_assembly }}</span></div>
                <div class="text-right"><span class="block text-slate-400 font-bold uppercase tracking-tighter mb-1">Samples</span><span class="font-bold text-sky-600">{{ sp.sample_count }}</span></div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
