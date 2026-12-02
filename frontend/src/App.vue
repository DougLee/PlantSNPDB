<template>
  <div class="min-h-screen bg-slate-50 flex flex-col font-sans text-slate-900">
    
    <!-- Global Navigation Bar: Agricultural Green Theme -->
    <nav class="bg-[#064e3b] shadow-lg sticky top-0 z-50 border-b border-emerald-800">
      <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div class="flex justify-between h-16">
          
          <div class="flex items-center cursor-pointer" @click="router.push('/')">
            <span class="text-3xl tracking-tighter text-white font-black">
              Plant <span class="text-emerald-400">SNP</span> Database
            </span>
          </div>

          <!-- Restructured Navigation -->
          <div class="hidden md:flex space-x-10 items-center">
            <router-link to="/" class="text-emerald-50 hover:text-white font-bold text-base transition-all hover:scale-105" active-class="text-white border-b-2 border-emerald-400 pb-1">
              Home
            </router-link>
            <router-link to="/data" class="text-emerald-50 hover:text-white font-bold text-base transition-all hover:scale-105" active-class="text-white border-b-2 border-emerald-400 pb-1">
              Data
            </router-link>
            <router-link to="/tool" class="text-emerald-50 hover:text-white font-bold text-base transition-all hover:scale-105" active-class="text-white border-b-2 border-emerald-400 pb-1">
              Tools
            </router-link>
            <router-link to="/jbrowse" class="text-emerald-50 hover:text-white font-bold text-base transition-all hover:scale-105" active-class="text-white border-b-2 border-emerald-400 pb-1">
              JBrowse
            </router-link>
            <router-link to="/about" class="text-emerald-50 hover:text-white font-bold text-base transition-all hover:scale-105" active-class="text-white border-b-2 border-emerald-400 pb-1">
              About Us
            </router-link>
          </div>

          <!-- Auth (Slice1): 登录按钮 / 用户态 + 登出 — 暂时隐藏(在线工具重新设计后再显示) -->
          <!--
          <div class="flex items-center ml-6">
            <template v-if="auth.isLoggedIn.value">
              <span class="text-emerald-100 text-sm mr-3 hidden sm:inline font-medium">{{ auth.email.value }}</span>
              <button
                class="px-3 py-1.5 rounded-lg border border-emerald-400/50 text-emerald-50 hover:bg-emerald-800 hover:border-emerald-300 font-bold text-sm transition-colors cursor-pointer"
                @click="auth.logout()"
              >
                登出
              </button>
            </template>
            <button
              v-else
              class="px-4 py-1.5 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-white font-bold text-sm transition-colors cursor-pointer shadow-sm"
              @click="auth.openLogin()"
            >
              登录 / 注册
            </button>
          </div>
          -->

        </div>
      </div>
    </nav>

    <main class="flex-grow w-full">
      <router-view />
    </main>

    <!-- 全局登录/注册弹窗 — 暂时隐藏(随登录按钮一起) -->
    <!-- <AuthDialog /> -->

    <!-- Global Footer -->
    <footer class="bg-white border-t border-slate-200 mt-auto py-10">
      <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex items-center justify-center">
        <div class="text-slate-500 font-medium text-sm">
          &copy; 2026 PlantSNPDB Consortium. All rights reserved.
        </div>
      </div>
    </footer>
  </div>
</template>

<script setup lang="ts">
import { useRouter } from 'vue-router'
// 暂时隐藏(在线工具重新设计后再启用)
// import { useAuth } from './composables/useAuth'
// import AuthDialog from './components/AuthDialog.vue'

const router = useRouter()
// const auth = useAuth()
</script>

<style>
/* Modern typography */
body {
  margin: 0;
  padding: 0;
  -webkit-font-smoothing: antialiased;
}
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.2s ease;
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>
