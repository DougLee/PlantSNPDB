<!--
  ToolsGrid:工具卡片网格(共用组件)。首页 Tools 区 + /tool 列表页都用它。
  卡片数据 + 点击跳转逻辑集中在此,一处改两处生效。
-->
<template>
  <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-10">
    <div
      v-for="item in toolsData"
      :key="item.id"
      class="resource-card group cursor-pointer flex flex-col items-center bg-white p-6 rounded-2xl border border-transparent hover:border-slate-200 hover:shadow-xl hover:bg-slate-50 transition-all duration-300 transform hover:-translate-y-2"
      @click="go(item.url)"
    >
      <div class="w-40 h-40 mb-6 bg-white rounded-full flex items-center justify-center p-4 shadow-sm border border-slate-100 group-hover:shadow-md transition-shadow">
        <el-image :src="item.img" :alt="item.title" class="w-full h-full object-contain" lazy>
          <template #placeholder>
            <div class="w-full h-full flex items-center justify-center text-slate-300">...</div>
          </template>
        </el-image>
      </div>
      <div class="text-center w-full">
        <h3 class="text-xl font-bold text-slate-800 mb-2 group-hover:text-sky-600 transition-colors">{{ item.title }}</h3>
        <p class="text-sm text-slate-500 font-medium leading-relaxed">{{ item.desc }}</p>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { useRouter, useRoute } from 'vue-router'
import { computed } from 'vue'

const router = useRouter()
const route = useRoute()

const toolsData = [
  { id: 'r1', img: '/static/home/variation.png', url: '/tool/variation', title: 'Variations Map', desc: 'SNP & Indel in 1000+ accessions' },
  { id: 'o1', img: '/static/home/orthologous.png', url: '/tool/ortholog', title: 'Ortholog Identification', desc: 'Identify orthologous genes across species (MMseqs2)' },
  { id: 'o2', img: '/static/home/synteny.png', url: '/tool/alignment', title: 'Sequence Alignment', desc: 'Multi-species sequence alignment (topos)' },
  { id: 'o3', img: '/static/home/haplotype.png', url: '/tool/diversity', title: 'Nucleotide Diversity', desc: 'Nucleotide diversity across accessions (vcftools Pi)' },
  { id: 'o4', img: '/static/home/gene.png', url: '/tool/compare', title: 'MK and HKA test', desc: 'Selection pressure test (McDonald-Kreitman)' },
  { id: 'r6', img: '/static/home/igvBrowser.png', url: '/jbrowse', title: 'JBrowse Web', desc: 'A genome browser integrated internally to show genome details' }
]

const toolsCount = computed(() => toolsData.length)

// 跳转时带上当前页的 query(species/gene_id 等),保证工具间上下文不丢
function go(url: string) {
  router.push({ path: url, query: { ...route.query } })
}

defineExpose({ toolsCount })
</script>
