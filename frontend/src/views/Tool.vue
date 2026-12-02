<template>
  <div class="min-h-screen bg-slate-50 pb-20">
    <!-- Unified Header(参考 Species Data Portal)-->
    <div class="bg-gradient-to-r from-emerald-900 to-green-800 text-white py-12 px-8 shadow-lg mb-12 relative overflow-hidden">
      <div class="max-w-7xl mx-auto relative z-10 flex flex-col md:flex-row md:items-center justify-between gap-6">
        <div>
          <h1 class="text-4xl font-black mb-2 tracking-tight">Analysis Tools</h1>
          <p class="text-green-100/80 text-lg font-medium max-w-2xl">
            Online genomic analysis toolkit — variation exploration, cross-species comparison, and selection pressure testing.
          </p>
        </div>

        <!-- Floating context badge -->
        <div class="hidden md:block bg-white/10 backdrop-blur-md rounded-2xl p-4 border border-white/20 shadow-inner">
          <div class="text-[10px] font-black uppercase tracking-[0.2em] text-emerald-200 mb-1">Toolkit</div>
          <div class="text-white font-bold text-sm flex items-center gap-2">
            <el-icon class="text-emerald-400"><Tools /></el-icon>
            {{ toolsCount }} Tools
          </div>
        </div>
      </div>

      <!-- Subtle brand element -->
      <div class="absolute right-0 bottom-0 opacity-10 transform translate-x-1/4 translate-y-1/4 scale-150 pointer-events-none">
        <el-icon :size="400"><Cpu /></el-icon>
      </div>
    </div>

    <!-- Tools Grid -->
    <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
      <ToolsGrid ref="gridRef" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, useTemplateRef } from 'vue'
import { Tools, Cpu } from '@element-plus/icons-vue'
import ToolsGrid from '../components/ToolsGrid.vue'

// ToolsGrid 暴露 toolsCount(defineExpose),用于 header badge 显示工具数
const gridRef = useTemplateRef('gridRef')
const toolsCount = computed(() => gridRef.value?.toolsCount ?? 0)
</script>
