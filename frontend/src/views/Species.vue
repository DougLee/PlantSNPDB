<template>
  <div class="min-h-screen bg-slate-50 pb-20">
    <!-- Unified Header (Matches Tool.vue) -->
    <div class="bg-gradient-to-r from-emerald-900 to-green-800 text-white py-12 px-8 shadow-lg mb-12 relative overflow-hidden">
      <div class="max-w-7xl mx-auto relative z-10 flex flex-col md:flex-row md:items-center justify-between gap-6">
        <div>
          <h1 class="text-4xl font-black mb-2 tracking-tight line-height-[1.1]">Species Data Portal</h1>
          <p class="text-green-100/80 text-lg font-medium max-w-2xl">
            Access high-quality genomic resources and multi-omics integration for major crops.
          </p>
        </div>

        <!-- Standardized "Floating" context badge -->
        <div class="hidden md:block bg-white/10 backdrop-blur-md rounded-2xl p-4 border border-white/20 shadow-inner">
          <div class="text-[10px] font-black uppercase tracking-[0.2em] text-emerald-200 mb-1">Database Scope</div>
          <div class="text-white font-bold text-sm flex items-center gap-2">
             <el-icon class="text-emerald-400"><Collection /></el-icon>
             {{ speciesList.length }} Species
          </div>
        </div>
      </div>

      <!-- Subtle Brand element -->
      <div class="absolute right-0 bottom-0 opacity-10 transform translate-x-1/4 translate-y-1/4 scale-150 pointer-events-none">
        <el-icon :size="400"><Lollipop /></el-icon>
      </div>
    </div>

    <!-- Species Grid -->
    <div class="max-w-7xl mx-auto px-8">
      <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-10">
        <div v-for="species in speciesList" :key="species.id"
             class="group bg-white rounded-3xl overflow-hidden shadow-[0_10px_40px_-15px_rgba(0,0,0,0.1)] hover:shadow-[0_20px_60px_-15px_rgba(0,0,0,0.2)] transition-all duration-500 hover:-translate-y-2 border border-slate-100">

          <div class="h-64 overflow-hidden relative border-b border-slate-50">
            <img :src="species.image" :alt="species.common_name" class="w-full h-full object-cover transition-transform duration-700 group-hover:scale-110" />
            <div class="absolute inset-0 bg-gradient-to-t from-black/60 to-transparent opacity-60"></div>
            <div class="absolute bottom-4 left-6">
              <span class="px-3 py-1 bg-emerald-500/20 backdrop-blur-md border border-white/30 text-white text-xs font-bold rounded-full uppercase tracking-widest leading-none">
                {{ species.family }}
              </span>
            </div>
          </div>

          <div class="p-8">
            <h3 class="text-2xl font-black text-slate-800 mb-2">{{ species.common_name }}</h3>
            <p class="text-emerald-700 italic font-medium text-sm mb-4">{{ species.latin_name }}</p>
            <p class="text-slate-500 text-sm leading-relaxed mb-8 line-clamp-3">
              {{ species.description }}
            </p>

            <el-button
              color="#064e3b"
              class="w-full !rounded-xl !h-12 text-sm font-bold shadow-sm"
              @click="goToDetail(species.id)"
            >
              View Details
            </el-button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { useRouter } from 'vue-router'
import { onMounted } from 'vue'
import { Lollipop, Collection } from '@element-plus/icons-vue'
import { useSpecies } from '../composables/useSpecies'

const router = useRouter()
const { speciesList, fetchSpecies } = useSpecies()

onMounted(() => { fetchSpecies() })

const goToDetail = (id: string) => { router.push(`/species/${id}`) }
</script>
