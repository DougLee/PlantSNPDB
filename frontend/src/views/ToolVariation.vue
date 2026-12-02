<template>
  <SnpExplorer :species-id="initialSpecies" />
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import SnpExplorer from '../components/SnpExplorer.vue'

const route = useRoute()
const initialSpecies = computed(() => (route.query.species as string) || 'cotton')
</script>
