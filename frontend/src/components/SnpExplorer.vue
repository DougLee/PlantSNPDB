<template>
  <div class="min-h-screen bg-slate-50 flex flex-col">
    <!-- Tool Header with Species Selector -->
    <div class="bg-gradient-to-r from-emerald-900 to-green-800 text-white py-12 px-8 shadow-lg relative overflow-hidden">
      <div class="max-w-7xl mx-auto relative z-10">
        <div class="flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div>
            <h1 class="text-4xl font-black mb-2 tracking-tight">Genomic Analysis Tool</h1>
            <p class="text-green-100/80 text-lg font-medium">Explore high-resolution variations and gene structures across species.</p>
          </div>

          <div class="bg-white/10 backdrop-blur-md rounded-2xl p-4 border border-white/20 shadow-inner min-w-[300px]">
            <div class="text-[10px] font-black uppercase tracking-[0.2em] text-emerald-200 mb-2">Species Context</div>
            <el-select v-model="currentSpecies" class="w-full custom-tool-select" @change="handleSpeciesChange">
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
      <template v-if="speciesList.some(s => s.id === currentSpecies)">
        <!-- No data placeholder for species without gene data -->
        <div v-if="currentSpeciesObj && !currentSpeciesObj.sample_count" class="h-96 flex flex-col items-center justify-center text-center bg-white rounded-3xl border-2 border-dashed border-slate-200">
          <el-icon :size="60" class="text-slate-300 mb-4"><DataBoard /></el-icon>
          <h3 class="text-2xl font-black text-slate-800 mb-2">{{ currentSpeciesObj.common_name }} Data Coming Soon</h3>
          <p class="text-slate-400 font-medium">Genomic data for this species is being prepared.</p>
        </div>

        <template v-else>
        <div class="bg-white rounded-3xl shadow-[0_8px_30px_rgb(0,0,0,0.04)] p-8 border border-slate-100 mb-10">
          <div class="flex flex-col md:flex-row gap-6 items-end">
            <div class="flex-grow">
              <label class="block text-sm font-bold text-slate-400 uppercase tracking-widest mb-3 ml-1">Gene Identifier</label>
              <el-input v-model="geneId" placeholder="e.g. Ghir_A01_G00004" class="!h-14 !rounded-2xl text-lg font-bold shadow-sm" @keyup.enter="handleSearch">
                <template #prefix><el-icon class="ml-2"><Search /></el-icon></template>
              </el-input>
            </div>
            <el-button color="#064e3b" class="!h-14 !px-10 !rounded-2xl text-lg font-bold shadow-lg hover:shadow-xl transition-all" :loading="loading" @click="handleSearch">Search</el-button>
          </div>
        </div>

        <transition name="fade-up">
          <div v-if="geneData" class="space-y-10">
            <!-- VCF Error Alert (New for Phase 10) -->
            <el-alert v-if="geneData.vcf_error" type="warning" show-icon :closable="false" class="!rounded-2xl !p-6 border border-amber-200 bg-amber-50">
              <template #title>
                <span class="text-amber-900 font-black uppercase tracking-widest text-xs">VCF Analysis Note</span>
              </template>
              <p class="text-amber-800 font-medium mt-1">{{ geneData.vcf_error }}</p>
            </el-alert>

            <!-- Genomic Track Card -->
            <div class="bg-white rounded-3xl shadow-sm border border-slate-100 overflow-hidden relative">
              <div class="bg-slate-50 px-8 py-4 border-b border-slate-100 flex items-center justify-between">
                <span class="text-xs font-black text-slate-800 uppercase tracking-widest">Interactive Genomic View</span>
              </div>
              <div class="p-2 pt-6">
                <div id="gene-track" class="w-full min-h-[520px] relative"></div>
              </div>
              <div id="track-tooltip" class="fixed hidden bg-slate-900/95 backdrop-blur-xl text-white p-5 rounded-2xl text-xs font-medium pointer-events-none z-[100] border border-white/20 shadow-2xl min-w-[240px] leading-relaxed"></div>
            </div>

            <!-- Sequential Detail sections (Replacing Tabs) -->
            <div class="space-y-10 pb-20">

              <!-- Section 1: Genomic Summary -->
              <div class="bg-white rounded-3xl shadow-sm border border-slate-100 overflow-hidden">
                <div class="px-8 py-5 border-b border-slate-100 flex items-center gap-3">
                  <el-icon class="text-emerald-600" :size="18"><InfoFilled /></el-icon>
                  <h3 class="text-sm font-black text-slate-800 uppercase tracking-[0.15em]">Genomic Summary</h3>
                </div>
                <div class="p-8 grid grid-cols-1 md:grid-cols-4 gap-6">
                  <div v-for="(val, key) in summaryItems" :key="key" class="bg-slate-50 p-6 rounded-2xl border border-slate-200/50 hover:bg-emerald-50/30 transition-colors">
                    <div class="text-[10px] font-black uppercase tracking-widest text-slate-400 mb-1">{{ key }}</div>
                    <div class="text-xl font-black text-slate-800">{{ val }}</div>
                  </div>
                </div>
              </div>

              <!-- Section 2: Variant Table -->
              <div class="bg-white rounded-3xl shadow-sm border border-slate-100 overflow-hidden">
                <div class="px-8 py-5 border-b border-slate-100 flex items-center gap-3">
                  <el-icon class="text-emerald-600" :size="18"><TrendCharts /></el-icon>
                  <h3 class="text-sm font-black text-slate-800 uppercase tracking-[0.15em]">Variant Table</h3>
                </div>
                <el-table :data="geneData.snps" style="width: 100%" class="custom-table" height="400">
                  <el-table-column prop="pos" label="Position" width="140" sortable>
                    <template #default="scope">
                      <span class="font-bold text-slate-700">{{ scope.row.pos }}</span>
                    </template>
                  </el-table-column>
                  <el-table-column prop="ref" label="Ref" width="100" />
                  <el-table-column prop="alt" label="Alt" width="100" />
                  <el-table-column label="Variation Accession" min-width="200">
                    <template #default="scope">
                      <span class="text-xs font-bold text-emerald-800 bg-emerald-50 px-2.5 py-1 rounded-md border border-emerald-100/50">{{ scope.row.id }}</span>
                    </template>
                  </el-table-column>
                  <el-table-column prop="qual" label="Qual Score" width="100" />
                  <el-table-column v-if="currentSpeciesObj" label="Phenotype" width="160" align="center">
                    <template #default="scope">
                      <el-button
                        type="primary"
                        size="small"
                        round
                        class="!bg-indigo-600 border-none !font-black !px-4"
                        @click="selectedSnp = scope.row; currentSpeciesObj?.has_phenotype ? (assocVisible = true) : (geoAssocVisible = true)"
                      >
                        Analyze
                      </el-button>
                    </template>
                  </el-table-column>
                </el-table>
              </div>

              <!-- Section 2.5: CDS Sequence (New Phase 6) -->
              <div class="bg-white rounded-3xl shadow-sm border border-slate-100 overflow-hidden">
                <div class="px-8 py-5 border-b border-slate-100 flex items-center justify-between">
                  <div class="flex items-center gap-3">
                    <el-icon class="text-emerald-600" :size="18"><Collection /></el-icon>
                    <h3 class="text-sm font-black text-slate-800 uppercase tracking-[0.15em]">CDS Sequence (DNA)</h3>
                  </div>
                  <div v-if="cdsSequence" class="flex items-center gap-4">
                    <span class="text-[10px] font-black text-slate-400 uppercase tracking-widest">Length: {{ cdsSequence.length }} bp</span>
                    <el-button size="small" type="primary" link @click="copyCDS" class="!font-black uppercase tracking-widest text-[10px] border border-emerald-200 px-3 py-1 rounded-lg bg-emerald-50 hover:bg-emerald-100 transition-colors">Copy FastA</el-button>
                  </div>
                </div>
                <div class="p-8">
                  <div v-if="cdsSequence">
                    <SequenceHighlighter :sequence="cdsSequence" :highlights="cdsHighlights" />
                  </div>
                  <div v-else class="py-20 text-center bg-slate-50 rounded-2xl border border-dashed border-slate-200">
                    <el-icon class="text-slate-300 mb-2" :size="32"><CircleCloseFilled /></el-icon>
                    <p class="text-slate-400 font-medium">CDS sequence data unavailable for this gene model.</p>
                  </div>
                </div>
              </div>

              <!-- Section 3: Protein Sequence -->
              <div class="bg-white rounded-3xl shadow-sm border border-slate-100 overflow-hidden">
                <div class="px-8 py-5 border-b border-slate-100 flex items-center justify-between">
                  <div class="flex items-center gap-3">
                    <el-icon class="text-emerald-600" :size="18"><Memo /></el-icon>
                    <h3 class="text-sm font-black text-slate-800 uppercase tracking-[0.15em]">Protein Sequence</h3>
                  </div>
                  <div v-if="proteinSequence" class="flex items-center gap-4">
                    <span class="text-[10px] font-black text-slate-400 uppercase tracking-widest">AA Count: {{ proteinSequence.length }}</span>
                    <el-button size="small" type="primary" link @click="copySequence" class="!font-black uppercase tracking-widest text-[10px] border border-emerald-200 px-3 py-1 rounded-lg bg-emerald-50 hover:bg-emerald-100 transition-colors">Copy FastA</el-button>
                  </div>
                </div>
                <div class="p-8">
                  <div v-if="proteinSequence">
                    <SequenceHighlighter :sequence="proteinSequence" :highlights="proteinHighlights" class="!bg-slate-950 !text-emerald-400 !border-slate-800" />
                  </div>
                  <div v-else class="py-20 text-center bg-slate-50 rounded-2xl border border-dashed border-slate-200">
                    <el-icon class="text-slate-300 mb-2" :size="32"><CircleCloseFilled /></el-icon>
                    <p class="text-slate-400 font-medium">Protein sequence data unavailable for this gene model.</p>
                  </div>
                </div>
              </div>

            </div>
          </div>
        </transition>
        </template>

        <!-- Cross-Species Comparison -->
        <SpeciesComparison
          v-if="geneId"
          :species-id="currentSpecies"
          :gene-id="geneId"
          :gene-a-data="geneData"
        />
      </template>
      <template v-else>
        <div class="h-96 flex flex-col items-center justify-center text-center bg-white rounded-3xl border-2 border-dashed border-slate-200">
          <el-icon :size="60" class="text-slate-300 mb-4"><DataBoard /></el-icon>
          <h3 class="text-2xl font-black text-slate-800 mb-2">{{ currentSpecies.toUpperCase() }} Analysis Pending</h3>
          <el-button class="mt-8 !rounded-xl !h-12 !px-8 border-emerald-500 text-emerald-700 hover:bg-emerald-50" @click="currentSpecies = 'cotton'; handleSpeciesChange('cotton')">Switch to Cotton</el-button>
        </div>
      </template>
    </div>

    <!-- Population Association Modal -->
    <GenoPhenoAssoc
      v-if="selectedSnp"
      :visible="assocVisible"
      @update:visible="assocVisible = $event"
      :species="currentSpecies"
      :chrom="selectedSnp.chrom"
      :pos="selectedSnp.pos"
      :snp-id="selectedSnp.id"
    />

    <!-- Genotype Geographic Distribution Modal -->
    <GenoGeoAssoc
      v-if="selectedSnp"
      :visible="geoAssocVisible"
      @update:visible="geoAssocVisible = $event"
      :species="currentSpecies"
      :chrom="selectedSnp.chrom"
      :pos="selectedSnp.pos"
      :snp-id="selectedSnp.id"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, computed, watch, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import * as d3 from 'd3'
import { Search, DataBoard, InfoFilled, TrendCharts, Memo, CircleCloseFilled, Collection } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { searchGene, fetchProtein, fetchCds } from '../api/snp'
import { drawGeneStructure } from '../lib/geneTrack'
import { useSpecies, getDefaultGene } from '../composables/useSpecies'
import SequenceHighlighter from './SequenceHighlighter.vue'
import GenoPhenoAssoc from './GenoPhenoAssoc.vue'
import GenoGeoAssoc from './GenoGeoAssoc.vue'
import SpeciesComparison from './SpeciesComparison.vue'

const props = defineProps<{
  speciesId: string
}>()

const route = useRoute()
const router = useRouter()
const { speciesList, fetchSpecies, getSpeciesById } = useSpecies()

const currentSpecies = ref(props.speciesId)
const currentSpeciesObj = getSpeciesById(currentSpecies.value)
const geneId = ref((route.query.gene_id as string) || (route.query.gene as string) || getDefaultGene(currentSpecies.value))
const geneData = ref<any>(null)
const proteinSequence = ref('')
const cdsSequence = ref('')
const loading = ref(false)

// Association Dialog State
const assocVisible = ref(false)
const geoAssocVisible = ref(false)
const selectedSnp = ref<any>(null)

const handleSpeciesChange = (v: string) => {
  geneId.value = getDefaultGene(v)
  router.push({ query: { ...route.query, species: v } })
}
watch(() => route.query.species, (ns) => {
  if (ns) {
    currentSpecies.value = ns as string
    geneId.value = getDefaultGene(ns as string)
  }
})

const summaryItems = computed(() => {
  if (!geneData.value || !geneData.value.gene) return {}
  const g = geneData.value.gene
  return {
    'Gene ID': g.id,
    'Chromosome': g.chrom,
    'Variants Found': geneData.value.snps.length,
    'Locus Range': `${g.start} - ${g.end}`
  }
})

const cdsHighlights = computed(() => {
  if (!geneData.value) return []
  return geneData.value.snps.filter((s: any) => s.cds_pos !== null).map((s: any) => ({
    pos: s.cds_pos, ref: s.ref, alt: s.alt, id: s.id
  }))
})

const proteinHighlights = computed(() => {
  if (!geneData.value) return []
  return geneData.value.snps.filter((s: any) => s.protein_pos !== null).map((s: any) => ({
    pos: s.protein_pos, ref: s.ref, alt: s.alt, id: s.id
  }))
})

const handleSearch = async () => {
  if (!geneId.value) return
  loading.value = true
  try {
    const data = await searchGene(geneId.value, currentSpecies.value, 3000)
    geneData.value = data

    if (data.vcf_error) {
      ElMessage({
        message: data.vcf_error,
        type: 'warning',
        duration: 8000,
        showClose: true
      })
    }

    try {
      proteinSequence.value = await fetchProtein(currentSpecies.value, geneId.value)
    } catch (e) {
      proteinSequence.value = ''
    }

    try {
      cdsSequence.value = await fetchCds(currentSpecies.value, geneId.value)
    } catch (e) {
      cdsSequence.value = ''
    }

    nextTick(() => drawTrack())
  } catch (err) {
    console.error(err)
    geneData.value = null
  } finally {
    loading.value = false
  }
}

const copySequence = () => {
  navigator.clipboard.writeText(`>${geneId.value} (protein)\n${proteinSequence.value}`)
  ElMessage.success('Protein sequence copied to clipboard!')
}

const copyCDS = () => {
  navigator.clipboard.writeText(`>${geneId.value} (CDS)\n${cdsSequence.value}`)
  ElMessage.success('CDS sequence copied to clipboard!')
}

const drawTrack = () => {
  if (!geneData.value || !geneData.value.gene) return
  const container = document.getElementById('gene-track')
  const tooltip = d3.select('#track-tooltip')
  if (!container) return
  container.innerHTML = ''

  const width = container.clientWidth
  const height = 520
  const margin = { top: 80, right: 80, bottom: 80, left: 220 }
  const svg = d3.select('#gene-track').append('svg')
    .attr('width', width).attr('height', height)
    .attr('viewBox', `0 0 ${width} ${height}`)

  const gD = geneData.value.gene
  const pad = (gD.end - gD.start) * 0.05
  const x = d3.scaleLinear()
    .domain([gD.start - pad, gD.end + pad])
    .range([margin.left, width - margin.right])

  const trackY = 220
  const trackHeight = 24

  const features = geneData.value.features || []
  const snps = geneData.value.snps || []
  drawGeneStructure(svg, {
    features,
    snps,
    x,
    y: trackY,
    trackHeight,
    relFn: (p: number) => p,
    onCds: (rect, f) => {
      rect
        .on('mouseover', (e: MouseEvent) => {
          tooltip.style('display', 'block').html(`
          <div class="flex items-center gap-2 mb-2"><div class="w-3 h-3 rounded-sm" style="background:#1e293b"></div><div class="text-emerald-300 font-black uppercase tracking-wider text-[10px]">CDS</div></div>
          <div class="space-y-1"><div class="flex justify-between gap-4"><span class="text-slate-400">Position</span><span class="font-bold">${f.start} - ${f.end}</span></div><div class="flex justify-between gap-4"><span class="text-slate-400">Length</span><span class="font-bold">${f.end - f.start} bp</span></div></div>
        `).style('left', (e.clientX + 20) + 'px').style('top', (e.clientY - 40) + 'px')
        })
        .on('mouseout', () => tooltip.style('display', 'none'))
    },
  })

  // 5. SNP markers with clustering, branch lines, vertical labels
  const trackTop = trackY - trackHeight / 2
  const dotY = trackTop - 30

  const clusterGap = 45
  const sorted = snps.map((s: any) => ({ ...s, sx: x(s.pos) })).sort((a: any, b: any) => a.sx - b.sx)
  const clusters: any[][] = []
  sorted.forEach((s: any) => {
    if (clusters.length === 0) { clusters.push([s]); return }
    const last = clusters[clusters.length - 1]
    if (s.sx - last[last.length - 1].sx < clusterGap) { last.push(s) } else { clusters.push([s]) }
  })

  clusters.forEach((cluster) => {
    const n = cluster.length
    const baseHeight = 55
    const heightStep = 18

    cluster.forEach((snp: any, idx: number) => {
      let hOffset = 0
      if (n > 1) {
        const maxOffset = Math.min(60, (n - 1) * 14)
        const step = n === 1 ? 0 : (2 * maxOffset) / (n - 1)
        hOffset = -maxOffset + idx * step
      }

      const vOffset = baseHeight + idx * heightStep + (n > 1 ? 10 : 0)
      const labelX = snp.sx + hOffset
      const labelY = trackTop - vOffset

      // Vertical dashed line (from track top edge to red dot)
      const vertLine = svg.append('line')
        .attr('x1', snp.sx).attr('x2', snp.sx)
        .attr('y1', trackTop).attr('y2', dotY + 4)
        .attr('stroke', '#e8412e').attr('stroke-width', 1).attr('stroke-dasharray', '2,2').attr('opacity', 0.7)

      // Branch dashed line (from red dot to label)
      const branchLine = svg.append('line')
        .attr('x1', snp.sx).attr('x2', labelX)
        .attr('y1', dotY).attr('y2', labelY + 6)
        .attr('stroke', '#e8412e').attr('stroke-width', 1).attr('stroke-dasharray', '2,2').attr('opacity', 0.7)

      // Red dot
      const redDot = svg.append('circle')
        .attr('cx', snp.sx).attr('cy', dotY)
        .attr('r', 3.5).attr('fill', '#e8412e')

      // Vertical text label (rotated -90°)
      const labelG = svg.append('g')
        .attr('transform', `translate(${labelX}, ${labelY}) rotate(-90)`)
        .style('cursor', 'pointer')
      const labelText = labelG.append('text')
        .attr('x', 3).attr('y', 0)
        .attr('text-anchor', 'start')
        .attr('font-size', '9px')
        .attr('font-weight', '700')
        .attr('fill', '#1e293b')
        .text(`${snp.pos}(${snp.ref}/${snp.alt})`)

      // Hover highlight + tooltip
      const setHighlight = (on: boolean) => {
        if (on) {
          tooltip.style('display', 'block').html(`
            <div class="flex items-center gap-2 mb-2"><div class="w-3 h-3 rounded-full" style="background:#e8412e"></div><div class="text-red-300 font-black uppercase tracking-wider text-[10px]">SNP</div></div>
            <div class="space-y-1">
              <div class="flex justify-between gap-4"><span class="text-slate-400">Position</span><span class="font-bold">${snp.pos}</span></div>
              <div class="flex justify-between gap-4"><span class="text-slate-400">Alleles</span><span class="font-bold">${snp.ref} / ${snp.alt}</span></div>
              <div class="flex justify-between gap-4"><span class="text-slate-400">ID</span><span class="font-bold">${snp.id}</span></div>
            </div>
          `)
          redDot.attr('r', 6).attr('fill', '#b91c1c')
          vertLine.attr('stroke-width', 2).attr('opacity', 1)
          branchLine.attr('stroke-width', 2).attr('opacity', 1)
          labelText.attr('fill', '#b91c1c')
        } else {
          tooltip.style('display', 'none')
          redDot.attr('r', 3.5).attr('fill', '#e8412e')
          vertLine.attr('stroke-width', 1).attr('opacity', 0.7)
          branchLine.attr('stroke-width', 1).attr('opacity', 0.7)
          labelText.attr('fill', '#1e293b')
        }
      }
      labelG
        .on('mouseover', () => { setHighlight(true) })
        .on('mousemove', (e: MouseEvent) => {
          tooltip.style('left', (e.clientX + 14) + 'px').style('top', (e.clientY - 30) + 'px')
        })
        .on('mouseout', () => { setHighlight(false) })
    })
  })

  // 6. Gene name label
  svg.append('text')
    .attr('x', margin.left - 12)
    .attr('y', trackY + 5)
    .attr('text-anchor', 'end')
    .attr('font-size', '13px')
    .attr('font-weight', '800')
    .attr('font-style', 'italic')
    .attr('fill', '#1e293b')
    .text(gD.id)

  // 7. Axis
  const axisY = trackY + 60
  svg.append('g')
    .attr('transform', `translate(0, ${axisY})`)
    .call(d3.axisBottom(x).tickFormat(d3.format(',.0f')).ticks(8))
    .attr('class', 'text-slate-800 font-bold')
  svg.append('text')
    .attr('x', width / 2).attr('y', axisY + 50)
    .attr('text-anchor', 'middle')
    .attr('class', 'text-xs font-black fill-slate-950 uppercase tracking-widest')
    .text('Genomic Position (bp)')

  // 8. Legend
  const legY = axisY + 75
  const legG = svg.append('g').attr('transform', `translate(${width / 2 - 120}, ${legY})`)
  const addLeg = (lx: number, c: string, t: string, h = 14, w = 18) => {
    const g = legG.append('g').attr('transform', `translate(${lx}, 0)`)
    g.append('rect').attr('width', w).attr('height', h).attr('y', -h / 2).attr('fill', c).attr('rx', 2)
    g.append('text').attr('x', w + 5).attr('y', 3).attr('font-size', '10px').attr('font-weight', '700').attr('fill', '#444').text(t)
  }
  addLeg(0, '#1e293b', 'CDS', 14, 18)
  const intronLeg = legG.append('g').attr('transform', 'translate(60, 0)')
  intronLeg.append('line').attr('x1', 0).attr('x2', 18).attr('y1', 0).attr('y2', 0).attr('stroke', '#64748b').attr('stroke-width', 2)
  intronLeg.append('text').attr('x', 24).attr('y', 3).attr('font-size', '10px').attr('font-weight', '700').attr('fill', '#444').text('Intron')
  addLeg(120, '#94a3b8', 'UTR', 14, 18)
  addLeg(180, '#e8412e', 'SNP', 6, 6)
}

onMounted(async () => {
  await fetchSpecies()
  const queryGene = route.query.gene_id as string
  if (queryGene) {
    geneId.value = queryGene
    handleSearch()
  } else if (geneId.value) {
    handleSearch()
  }
})
</script>

<style scoped>
.fade-up-enter-active { transition: all 0.6s cubic-bezier(0.22, 1, 0.36, 1); }
.fade-up-enter-from { opacity: 0; transform: translateY(30px); }
.custom-tool-select :deep(.el-input__wrapper) { background-color: transparent !important; box-shadow: none !important; border: none !important; padding: 0 !important; }
.custom-tool-select :deep(.el-input__inner) { color: white !important; font-weight: 800 !important; font-size: 1.1rem !important; }
.custom-table :deep(.el-table__header-wrapper th) { background-color: #f8fafc; color: #1e293b; font-weight: 800; text-transform: uppercase; font-size: 0.65rem; padding: 12px 0; border-bottom: 2px solid #e2e8f0; }
</style>
