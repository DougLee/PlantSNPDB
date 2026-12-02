<template>
  <div class="min-h-screen bg-slate-50">
    <!-- Header -->
    <div class="bg-gradient-to-r from-emerald-900 to-green-800 text-white py-20 px-8 shadow-lg relative overflow-hidden">
      <div class="max-w-7xl mx-auto relative z-10 text-center">
        <h1 class="text-5xl font-black mb-6 tracking-tight">About Plant <span class="text-emerald-300">SNP</span> Database</h1>
        <p class="text-green-100 text-xl max-w-3xl mx-auto font-medium leading-relaxed opacity-90">
          A high-performance genomic variation database dedicated to accelerating precision breeding and evolutionary research in economic crops.
        </p>
      </div>
    </div>

    <!-- Content -->
    <div class="max-w-7xl mx-auto px-8 py-20">
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-20 items-center">
        <div class="space-y-8">
          <section>
            <h2 class="text-3xl font-black text-slate-800 mb-4 flex items-center gap-3">
              <div class="w-2 h-8 bg-emerald-500 rounded-full"></div>
              Mission & Vision
            </h2>
            <p class="text-slate-600 text-lg leading-relaxed">
              Plant <span class="font-bold text-emerald-600">SNP</span> Database provides a centralized platform for the storage, visualization, and analysis of multi-omics data from major economic crops. Our mission is to bridge the gap between massive sequencing datasets and actionable biological insights.
            </p>
          </section>

          <section>
            <h2 class="text-3xl font-black text-slate-800 mb-4 flex items-center gap-3">
              <div class="w-2 h-8 bg-emerald-500 rounded-full"></div>
              Core Features
            </h2>
            <ul class="space-y-4">
              <li class="flex items-start gap-3">
                <span class="text-slate-600 font-medium">Whole-genome variation maps with millions of high-quality SNPs.</span>
              </li>
              <li class="flex items-start gap-3">
                <span class="text-slate-600 font-medium">Integrated JBrowse 2 for interactive genomic exploration.</span>
              </li>
              <li class="flex items-start gap-3">
                <span class="text-slate-600 font-medium">High-resolution visualization of gene-variant relationships.</span>
              </li>
              <li class="flex items-start gap-3">
                <span class="text-slate-600 font-medium">Extensible analysis modules (GWAS, Synteny, Haplotype).</span>
              </li>
            </ul>
          </section>
        </div>

        <div class="bg-white rounded-[3rem] p-10 shadow-2xl border border-slate-100 relative">
          <div class="absolute -top-6 -right-6 w-32 h-32 bg-emerald-100 rounded-full opacity-50 blur-2xl"></div>
          <h3 class="text-2xl font-black text-slate-800 mb-6">Consortium Partners</h3>
          <div class="space-y-10">
            <div class="flex items-center gap-6">
              <div class="w-16 h-16 bg-slate-50 rounded-2xl flex items-center justify-center font-black text-emerald-800 text-2xl border border-slate-100">G</div>
              <div>
                <div class="font-black text-slate-800">Genomics Research Institute</div>
                <div class="text-sm text-slate-500 font-bold uppercase tracking-widest">Core Infrastructure</div>
              </div>
            </div>
            <div class="flex items-center gap-6">
              <div class="w-16 h-16 bg-slate-50 rounded-2xl flex items-center justify-center font-black text-emerald-800 text-2xl border border-slate-100">A</div>
              <div>
                <div class="font-black text-slate-800">Agricultural University</div>
                <div class="text-sm text-slate-500 font-bold uppercase tracking-widest">Data Curation</div>
              </div>
            </div>
          </div>
          
          <div class="mt-12 p-6 bg-emerald-50 rounded-2xl border border-emerald-100">
            <div class="text-emerald-800 font-bold mb-1">Contact Us</div>
            <div class="text-emerald-600 text-sm">support@plantsnpdb.org</div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
</script>
