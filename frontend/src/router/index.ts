import { createRouter, createWebHistory } from 'vue-router'
import Home from '../views/Home.vue'

const router = createRouter({
    history: createWebHistory(import.meta.env.BASE_URL),
    routes: [
        {
            path: '/',
            name: 'home',
            component: Home
        },
        {
            path: '/tool',
            name: 'tool',
            component: () => import('../views/Tool.vue')
        },
        {
            path: '/tool/variation',
            name: 'tool-variation',
            component: () => import('../views/ToolVariation.vue')
        },
        {
            path: '/data',
            name: 'data',
            component: () => import('../views/Species.vue')
        },
        {
            path: '/about',
            name: 'about',
            component: () => import('../views/About.vue')
        },
        {
            path: '/jbrowse',
            name: 'jbrowse',
            component: () => import('../views/JBrowse.vue')
        },
        {
            path: '/phenotype',
            name: 'phenotype',
            component: () => import('../views/Phenotype.vue')
        },
        {
            path: '/tool/ortholog',
            name: 'tool-ortholog',
            component: () => import('../views/compare/OrthologIdentification.vue'),
            meta: { title: 'Ortholog Identification', stage: 1 }
        },
        {
            path: '/tool/alignment',
            name: 'tool-alignment',
            component: () => import('../views/compare/SequenceAlignment.vue'),
            meta: { title: 'Sequence Alignment', stage: 2 }
        },
        {
            path: '/tool/diversity',
            name: 'tool-diversity',
            component: () => import('../views/compare/NucleotideDiversity.vue'),
            meta: { title: 'Nucleotide Diversity', stage: 3 }
        },
        {
            path: '/tool/compare',
            name: 'tool-compare',
            component: () => import('../views/compare/MkMkaTest.vue'),
            meta: { title: 'MK and HKA test', stage: 4 }
        },
        {
            path: '/species/:id',
            name: 'species-detail',
            component: () => import('../views/SpeciesDetail.vue')
        }
    ],
    // Ensure every navigation starts at the top of the page
    scrollBehavior(_to, _from, savedPosition) {
        if (savedPosition) {
            return savedPosition
        } else {
            return { top: 0 }
        }
    }
})

export default router
