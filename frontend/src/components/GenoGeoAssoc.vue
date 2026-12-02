<script setup lang="ts">
import { ref, watch, onBeforeUnmount, nextTick } from 'vue'
import axios from 'axios'
import * as echarts from 'echarts'
import { API_BASE } from '../api_config'
import { DataLine } from '@element-plus/icons-vue'

const props = defineProps<{
  species: string
  chrom: string
  pos: number
  snpId: string
  visible: boolean
}>()

const emit = defineEmits(['update:visible'])

const dialogVisible = ref(props.visible)
const mapContainer = ref<HTMLDivElement>()
const chart = ref<echarts.ECharts>()
const loading = ref(false)

interface Sample {
  name: string
  gt: string
  lat: number | null
  lon: number | null
  country: string | null
}
interface Response {
  snp: { chrom: string; pos: number; ref: string; alt: string }
  samples: Sample[]
  stats: { total: number; with_geo: number; gt_counts: Record<string, number> }
}

const data = ref<Response | null>(null)
const errorMsg = ref('')
const visibleGTs = ref<Set<string>>(new Set(['0/0', '0/1', '1/1', './.']))
let resizeHandler: (() => void) | null = null

const GT_COLORS: Record<string, string> = {
  '0/0': '#3b82f6',
  '0/1': '#16a34a',
  '1/1': '#ef4444',
  './.': '#94a3b8',
}

const GT_LABELS: Record<string, string> = {
  '0/0': 'REF/REF',
  '0/1': 'REF/ALT',
  '1/1': 'ALT/ALT',
  './.': 'Missing',
}

const toggleGT = (gt: string) => {
  const next = new Set(visibleGTs.value)
  if (next.has(gt)) next.delete(gt)
  else next.add(gt)
  visibleGTs.value = next
  refreshMap()
}

const refreshMap = () => {
  if (!chart.value || !data.value) return
  if (visibleGTs.value.size === 0) {
    chart.value.setOption({ series: [{ data: [] }] })
    return
  }
  const withGeo = data.value.samples.filter(
    s => s.lat != null && s.lon != null && visibleGTs.value.has(s.gt)
  )
  chart.value.setOption({
    series: [{
      data: withGeo.map(s => ({
        name: s.name,
        value: [s.lon!, s.lat!, s.gt, s.country] as [number, number, string, string | null],
      })),
    }],
  })
}

watch(() => props.visible, (val) => {
  dialogVisible.value = val
  if (val) handleOpen()
})
watch(dialogVisible, (val) => emit('update:visible', val))

watch(() => [props.species, props.chrom, props.pos], () => {
  if (dialogVisible.value) handleOpen()
})

const handleOpen = async () => {
  loading.value = true
  errorMsg.value = ''
  try {
    const res = await axios.get<Response>(
      `${API_BASE}/api/snp/geo-genotypes/${props.species}/${props.chrom}/${props.pos}`
    )
    if ('error' in res.data) {
      errorMsg.value = (res.data as any).error
      data.value = null
    } else {
      data.value = res.data
      await nextTick()
      await initMap()
    }
  } catch (e: any) {
    errorMsg.value = e?.message || 'Failed to load data'
    data.value = null
  } finally {
    loading.value = false
  }
}

const initMap = async () => {
  if (!mapContainer.value || !data.value) return

  try {
    const mapRes = await fetch('/maps/world.json')
    const mapData = await mapRes.json()
    echarts.registerMap('world', mapData)
  } catch (err) {
    console.error('Failed to load world map:', err)
    return
  }

  if (chart.value) chart.value.dispose()
  chart.value = echarts.init(mapContainer.value)

  const withGeo = data.value.samples.filter(
    s => s.lat != null && s.lon != null && visibleGTs.value.has(s.gt)
  )
  const scatterData = withGeo.map(s => ({
    name: s.name,
    value: [s.lon!, s.lat!, s.gt, s.country] as [number, number, string, string | null],
  }))

  const colorByGt = (gt: string) => GT_COLORS[gt] || GT_COLORS['./.']

  const option: echarts.EChartsOption = {
    backgroundColor: 'transparent',
    tooltip: {
      trigger: 'item',
      formatter: (params: any) => {
        const d = params.data
        if (!d || !d.value) return ''
        const [lon, lat, gt, country] = d.value
        return `<div style="font-size:13px;line-height:1.8;min-width:200px;">
          <div style="font-weight:900;font-size:14px;margin-bottom:4px;color:#1e293b;">${d.name}</div>
          <div style="color:#64748b;">Genotype: <b style="color:${colorByGt(gt)};">${gt}</b></div>
          ${country ? `<div style="color:#64748b;">Country: <b style="color:#1e293b;">${country}</b></div>` : ''}
          <div style="color:#64774b;">Lat: <b>${Number(lat).toFixed(3)}</b>, Lon: <b>${Number(lon).toFixed(3)}</b></div>
        </div>`
      },
      backgroundColor: 'rgba(255, 255, 255, 0.95)',
      borderColor: '#e2e8f0',
      borderWidth: 1,
      padding: [12, 16],
      textStyle: { color: '#334155' },
      extraCssText: 'border-radius: 12px; box-shadow: 0 8px 30px rgba(0,0,0,0.12);'
    },
    geo: {
      map: 'world',
      roam: true,
      zoom: 1.5,
      center: [0, 15],
      scaleLimit: { min: 0.5, max: 5 },
      itemStyle: { areaColor: '#f1f5f9', borderColor: '#cbd5e1', borderWidth: 0.5 },
      emphasis: { itemStyle: { areaColor: '#dcfce7', borderColor: '#16a34a' }, label: { show: false } },
      label: { show: false }
    },
    series: [
      {
        type: 'scatter',
        coordinateSystem: 'geo',
        data: scatterData,
        symbolSize: 8,
        itemStyle: {
          color: (params: any) => colorByGt(params.data?.value?.[2] || './.'),
          borderColor: '#fff',
          borderWidth: 1,
          shadowBlur: 3,
          shadowColor: 'rgba(0,0,0,0.15)'
        },
        emphasis: {
          itemStyle: { borderWidth: 2, shadowBlur: 12 },
          scale: 1.5
        }
      }
    ]
  }

  chart.value.setOption(option)
  resizeHandler = () => chart.value?.resize()
  window.addEventListener('resize', resizeHandler)
}

onBeforeUnmount(() => {
  if (resizeHandler) window.removeEventListener('resize', resizeHandler)
  chart.value?.dispose()
})
</script>

<template>
  <el-dialog
    v-model="dialogVisible"
    :title="`Genotype Geographic Distribution — ${props.snpId}`"
    width="960px"
    custom-class="geo-assoc-dialog"
    destroy-on-close
  >
    <div v-if="loading" class="flex items-center justify-center py-32">
      <el-icon class="animate-spin text-emerald-500 mr-3" :size="20"><DataLine /></el-icon>
      <span class="text-slate-500 font-medium">Loading genotype data...</span>
    </div>

    <div v-else-if="errorMsg" class="py-20 text-center">
      <p class="text-rose-600 font-medium">{{ errorMsg }}</p>
    </div>

    <div v-else-if="data" class="space-y-5">
      <!-- Stats bar -->
      <div class="flex flex-wrap items-center gap-3 bg-slate-50 p-4 rounded-2xl border border-slate-100">
        <div class="flex items-center gap-2 text-sm font-bold text-slate-700">
          <span class="text-slate-400 uppercase tracking-widest text-[10px]">SNP</span>
          <span class="text-slate-900">{{ data.snp.chrom }}:{{ data.snp.pos }}</span>
          <span class="text-slate-500">({{ data.snp.ref }}/{{ data.snp.alt }})</span>
        </div>
        <div class="h-6 w-px bg-slate-200"></div>
        <div class="text-sm font-bold text-slate-700">
          共 <span class="text-slate-900">{{ data.stats.total }}</span> 样本，
          <span class="text-emerald-600">{{ data.stats.with_geo }}</span> 有地理数据
        </div>
        <div class="flex flex-wrap items-center gap-2 ml-auto">
          <span
            v-for="(count, gt) in data.stats.gt_counts"
            :key="gt"
            class="px-3 py-1 rounded-full text-xs font-black flex items-center gap-1.5"
            :style="{ backgroundColor: GT_COLORS[gt] + '20', color: GT_COLORS[gt] }"
          >
            <span class="w-2 h-2 rounded-full" :style="{ backgroundColor: GT_COLORS[gt] }"></span>
            {{ gt }}: {{ count }}
          </span>
        </div>
      </div>

      <!-- Map -->
      <div ref="mapContainer" class="w-full rounded-2xl border border-slate-200 bg-white" style="height: 480px;"></div>

      <!-- Legend -->
      <div class="flex flex-wrap items-center justify-center gap-3 pt-2">
        <button
          v-for="(color, gt) in GT_COLORS"
          :key="gt"
          type="button"
          class="flex items-center gap-2 text-sm font-bold px-3 py-1.5 rounded-xl border transition-all"
          :class="visibleGTs.has(gt)
            ? 'text-slate-700 border-slate-200 bg-white hover:border-slate-300'
            : 'text-slate-300 border-slate-100 bg-slate-50 hover:border-slate-200 line-through'"
          @click="toggleGT(gt)"
        >
          <span
            class="w-4 h-4 rounded-sm transition-opacity"
            :class="visibleGTs.has(gt) ? 'opacity-100' : 'opacity-30'"
            :style="{ backgroundColor: color }"
          ></span>
          <span>{{ gt }}</span>
          <span class="text-slate-400 text-xs">{{ GT_LABELS[gt] }}</span>
        </button>
      </div>
    </div>
  </el-dialog>
</template>
