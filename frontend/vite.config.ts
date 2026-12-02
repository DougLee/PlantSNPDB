import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'

// https://vite.dev/config/
// 后端地址默认 localhost:8000;本地若端口冲突(如被其他项目占用),
// 设 VITE_BACKEND=http://localhost:8001 再启动,无需改本文件。
const backend = process.env.VITE_BACKEND || 'http://localhost:8000'

export default defineConfig({
  plugins: [
    vue(),
    tailwindcss(),
  ],
  server: {
    host: '0.0.0.0',
    port: 5173,
    proxy: {
      '/api': backend,
      '/data': backend
    }
  }
})
