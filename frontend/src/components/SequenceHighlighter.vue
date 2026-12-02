<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{
  sequence: string
  highlights: any[] // Array of { pos: number, ref: string, alt: string, id: string }
}>()

const highlightMap = computed(() => {
  const map: Record<number, any> = {}
  props.highlights.forEach(h => {
    if (h.pos !== null && h.pos !== undefined) {
      map[h.pos] = h
    }
  })
  return map
})

const getHighlightClass = (index: number) => {
  if (highlightMap.value[index]) {
    return 'bg-amber-200 text-amber-900 font-bold rounded px-0.5 border border-amber-300 shadow-sm animate-pulse'
  }
  return ''
}

const getHighlightTitle = (index: number) => {
  const h = highlightMap.value[index]
  if (h) {
    return `SNP: ${h.id} (${h.ref} -> ${h.alt}) at pos ${h.pos + 1}`
  }
  return ''
}
</script>

<template>
  <div class="sequence-container font-mono text-sm leading-8 p-4 bg-white border border-slate-200 rounded-xl break-all shadow-inner overflow-y-auto max-h-[300px]">
    <span v-for="(char, i) in sequence" :key="i" 
          :class="getHighlightClass(i)" 
          :title="getHighlightTitle(i)"
          class="transition-all duration-300 hover:bg-sky-100 cursor-pointer select-none">
      <template v-if="highlightMap[i]">
        <span class="inline-flex items-center px-1">
          <span class="opacity-60">{{ char }}</span>
          <span class="mx-0.5 opacity-30">→</span>
          <span class="text-rose-600 underline decoration-2">{{ highlightMap[i].alt }}</span>
        </span>
      </template>
      <template v-else>
        {{ char }}
      </template>
    </span>
  </div>
</template>

<style scoped>
.sequence-container {
  letter-spacing: 0.1em;
}
</style>
