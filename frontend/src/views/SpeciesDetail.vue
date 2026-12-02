<template>
  <div class="relative h-[calc(100svh-4rem)] min-h-[28rem] w-full overflow-hidden bg-slate-50">
    <!-- Interactive standard world map -->
    <div ref="mapContainer" class="absolute inset-0 z-0" role="region" aria-label="Sample geographic distribution map"></div>

    <!-- Top gradient overlay for readability -->
    <div class="absolute inset-x-0 top-0 z-10 bg-gradient-to-b from-emerald-900/70 via-emerald-900/30 to-transparent pointer-events-none" style="height: 400px;"></div>

    <!-- Content overlay — positioned in upper portion -->
    <div class="relative z-20 h-full flex flex-col items-center justify-start pt-[6vh] pointer-events-none">
      <!-- Species info -->
      <template v-if="speciesData">
        <h1 class="text-5xl font-black text-white mb-2 tracking-tight drop-shadow-lg text-center">
          {{ speciesData.common_name }}
        </h1>

        <!-- Stats badges -->
        <div v-if="geoStats" class="flex items-center gap-3 mb-8">
          <span class="px-4 py-1.5 rounded-full text-sm font-bold bg-white/20 backdrop-blur-md text-white border border-white/30">
            {{ geoStats.total }} Samples
          </span>
          <span class="px-4 py-1.5 rounded-full text-sm font-bold bg-white/20 backdrop-blur-md text-white border border-white/30">
            {{ geoStats.country_count }} Countries
          </span>
          <span class="px-4 py-1.5 rounded-full text-sm font-bold bg-white/20 backdrop-blur-md text-white border border-white/30">
            {{ geoStats.elev_min }}m - {{ geoStats.elev_max }}m Elev.
          </span>
        </div>

        <!-- Search box (like CottonPub) -->
        <div class="pointer-events-auto w-full max-w-2xl px-4">
          <div class="bg-white/95 backdrop-blur-xl rounded-2xl shadow-2xl border border-white/50 overflow-hidden flex items-center h-14">
            <div class="pl-5 text-slate-400">
              <el-icon :size="20"><Search /></el-icon>
            </div>
            <input
              v-model="geneInput"
              type="text"
              :placeholder="`Enter Gene ID (e.g. ${defaultGene})`"
              class="flex-1 h-full px-4 text-base font-medium text-slate-800 placeholder-slate-400 bg-transparent outline-none"
              @keyup.enter="handleSearch"
            />
            <button
              class="h-full px-8 bg-emerald-900 hover:bg-emerald-800 text-white font-bold text-sm tracking-wide transition-colors"
              @click="handleSearch"
            >
              Search
            </button>
          </div>
        </div>

        <!-- Genome + Phenotype buttons -->
        <div class="pointer-events-auto flex items-center gap-4 mt-5">
          <el-button
            color="#064e3b"
            class="!rounded-xl !h-11 !px-8 font-bold shadow-lg"
            @click="router.push(`/jbrowse?species=${speciesId}`)"
          >
            Genome
          </el-button>
          <el-button
            v-if="speciesData.has_phenotype"
            color="#064e3b"
            class="!rounded-xl !h-11 !px-8 font-bold shadow-lg"
            @click="router.push(`/phenotype?species=${speciesId}`)"
          >
            Phenotype
          </el-button>
        </div>
      </template>

      <!-- Empty state -->
      <div v-if="geoLoaded && !geoStats && speciesData" class="mt-6">
        <div class="bg-white/90 backdrop-blur-md rounded-2xl px-8 py-5 shadow-xl border border-white/30 text-center">
          <p class="text-lg font-bold text-slate-500">No geographic distribution data</p>
          <p class="text-slate-400 text-sm mt-1">暂无地理分布数据</p>
        </div>
      </div>

      <!-- Loading -->
      <div v-if="!speciesData" class="animate-pulse space-y-4 text-center">
        <div class="h-12 bg-white/20 rounded-xl w-80 mx-auto"></div>
        <div class="h-6 bg-white/10 rounded-lg w-60 mx-auto"></div>
      </div>
    </div>

    <a
      :href="standardWorldMap.source"
      target="_blank"
      rel="noopener"
      class="absolute bottom-3 right-3 z-30 rounded-md border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-800 shadow-sm hover:underline"
    >
      Basemap approval no. {{ standardWorldMap.approvalNumber }}
    </a>

    <!-- Loading overlay -->
    <div v-if="loading" class="fixed inset-0 z-50 bg-white/80 backdrop-blur-sm flex items-center justify-center">
      <el-icon :size="48" class="text-emerald-600 animate-spin"><Loading /></el-icon>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import * as echarts from 'echarts'
import { Search, Loading } from '@element-plus/icons-vue'
import { fetchGeoData } from '../api/species'
import { getDefaultGene, useSpecies } from '../composables/useSpecies'
import { projectToStandardWorldMap, standardWorldMap } from '../lib/standardWorldMap'

const route = useRoute()
const router = useRouter()
const speciesId = computed(() => route.params.id as string)
const { fetchSpecies, getSpeciesById } = useSpecies()
const speciesData = computed(() => getSpeciesById(speciesId.value).value)
const defaultGene = computed(() => getDefaultGene(speciesId.value))

const mapContainer = ref<HTMLDivElement>()
const geneInput = ref('')
const geo = ref<Awaited<ReturnType<typeof fetchGeoData>>>()
const geoStats = computed(() => geo.value?.stats ?? null)
const geoLoaded = ref(false)
const loading = ref(true)
let chart: echarts.ECharts | undefined
let resizeObserver: ResizeObserver | undefined

function handleSearch() {
  const gene = geneInput.value.trim()
  router.push({ path: '/tool', query: { species: speciesId.value, ...(gene && { gene_id: gene }) } })
}

function drawMap() {
  const points = (geo.value?.samples ?? []).flatMap((sample) => {
    const point = projectToStandardWorldMap(sample.longitude, sample.latitude)
    return point ? [{ sample, value: point }] : []
  })

  const option: echarts.EChartsOption = {
    geo: {
      map: standardWorldMap.id,
      roam: true,
      zoom: 1,
      scaleLimit: { min: 0.5, max: 5 },
      left: 0,
      top: 0,
      width: '100%',
      height: '100%',
      preserveAspect: 'contain',
    },
    tooltip: {
      trigger: 'item',
      formatter: (params) => {
        if (Array.isArray(params)) return ''
        const point = points[params.dataIndex]
        if (!point) return ''
        const sample = point.sample
        const escape = echarts.format.encodeHTML
        const rows = [`<div style="font-weight:900;font-size:14px;margin-bottom:4px;color:#1e293b">${escape(sample.sample_name)}</div>`]
        if (sample.country) rows.push(`Country: <b>${escape(sample.country)}</b>`)
        rows.push(`Lat: <b>${sample.latitude.toFixed(4)}</b>, Lon: <b>${sample.longitude.toFixed(4)}</b>`)
        if (sample.elevation != null) rows.push(`Elevation: <b>${sample.elevation}m</b>`)
        if (sample.bio1 != null) rows.push(`Annual Mean Temp: <b>${sample.bio1.toFixed(1)}°C</b>`)
        if (sample.bio12 != null) rows.push(`Annual Precipitation: <b>${sample.bio12}mm</b>`)
        return `<div style="font-size:13px;line-height:1.8;min-width:220px">${rows.join('<br>')}</div>`
      },
      backgroundColor: 'rgba(255, 255, 255, 0.95)',
      borderColor: '#e2e8f0',
      borderWidth: 1,
      padding: [12, 16],
      textStyle: { color: '#334155' },
      extraCssText: 'border-radius: 12px; box-shadow: 0 8px 30px rgba(0,0,0,0.12);',
    },
    series: [{
      type: 'scatter',
      coordinateSystem: 'geo',
      data: points.map(({ sample, value }) => ({ name: sample.sample_name, value })),
      symbolSize: 6,
      itemStyle: {
        color: '#16a34a',
        borderColor: '#fff',
        borderWidth: 1,
        shadowBlur: 3,
        shadowColor: 'rgba(0,0,0,0.15)',
      },
      emphasis: {
        itemStyle: {
          color: '#064e3b',
          borderColor: '#064e3b',
          borderWidth: 2,
          shadowBlur: 12,
          shadowColor: 'rgba(6,78,59,0.4)',
        },
        scale: 1.5,
      },
    }],
  }
  chart?.setOption(option, true)
}

onMounted(() => {
  const container = mapContainer.value
  if (!container) return

  const { id, imageUrl, width, height } = standardWorldMap
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}"><image href="${imageUrl}" width="${width}" height="${height}"/></svg>`
  echarts.registerMap(id, { svg })
  chart = echarts.init(container)
  drawMap()

  resizeObserver = new ResizeObserver(() => chart?.resize())
  resizeObserver.observe(container)

  watch(speciesId, async (id, previousId, onCleanup) => {
    let stale = false
    onCleanup(() => { stale = true })
    if (previousId) geneInput.value = ''
    loading.value = true
    geoLoaded.value = false
    try {
      const [, data] = await Promise.all([fetchSpecies(), fetchGeoData(id)])
      if (!stale) geo.value = data
    } catch (error) {
      if (!stale) {
        console.error('Failed to fetch geo data:', error)
        geo.value = undefined
      }
    } finally {
      if (!stale) {
        geoLoaded.value = true
        loading.value = false
        drawMap()
      }
    }
  }, { immediate: true })
})

onBeforeUnmount(() => {
  resizeObserver?.disconnect()
  chart?.dispose()
})
</script>
