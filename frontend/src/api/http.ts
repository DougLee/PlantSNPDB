/**
 * Shared axios instance + error interceptor.
 *
 * Replaces the scattered `axios.get(${API_BASE}/api/...)` calls across
 * components (slice #15). Base URL comes from api_config; one place to add
 * timeout / auth headers / error toasts later.
 */
import axios from 'axios'
import { ElMessage } from 'element-plus'
import { API_BASE } from '../api_config'
import { useAuth } from '../composables/useAuth'

export const http = axios.create({
  baseURL: API_BASE,
  timeout: 30000,
})

// Request interceptor: attach JWT for pipeline endpoints.
http.interceptors.request.use((config) => {
  const token = useAuth().token.value
  if (token && config.url?.startsWith('/api/pipeline')) {
    config.headers = config.headers || {}
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// Response interceptor: surface network/server errors uniformly.
http.interceptors.response.use(
  (res) => res,
  (err) => {
    const status = err.response?.status
    const detail = err.response?.data?.detail
    if (status === 404) {
      // 404 is expected flow (gene not found etc.) — let caller handle.
      return Promise.reject(err)
    }
    ElMessage.error(detail || `请求失败 (${status || '网络'})`)
    return Promise.reject(err)
  }
)
