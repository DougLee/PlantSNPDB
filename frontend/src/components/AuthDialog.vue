<!--
  Global auth dialog (Slice1). 登录/注册二合一,挂载在 App.vue 顶层。
  样式对齐系统农业绿主题:深绿渐变品牌头 + emerald 输入聚焦 + 卡片圆角。
  邮箱正则即时校验;错误红底提示。注册即登录,成功后存 token 并关闭。
-->
<template>
  <el-dialog v-model="visible" width="420px" append-to-body>
    <template #header>
      <div class="auth-header">
        <div class="auth-header-icon"><el-icon :size="22"><User /></el-icon></div>
        <div>
          <div class="auth-header-title">{{ mode === 'login' ? '欢迎回来' : '创建账号' }}</div>
          <div class="auth-header-sub">{{ mode === 'login' ? '登录以使用在线比对工具' : '注册即可使用在线工具' }}</div>
        </div>
      </div>
    </template>

    <div class="auth-body">
      <el-form label-position="top" @submit.prevent="submit">
        <el-form-item label="邮箱">
          <el-input
            v-model="email"
            type="email"
            placeholder="you@example.com"
            size="large"
            :prefix-icon="Message"
            @input="error = ''"
          />
        </el-form-item>
        <el-form-item label="密码(至少 6 位)">
          <el-input
            v-model="password"
            type="password"
            show-password
            placeholder="≥6 字符"
            size="large"
            :prefix-icon="Lock"
            @input="error = ''"
          />
        </el-form-item>
        <transition name="fade">
          <div v-if="error" class="auth-error">
            <el-icon><WarningFilled /></el-icon><span>{{ error }}</span>
          </div>
        </transition>
      </el-form>

      <button class="auth-btn-primary" :disabled="loading" @click="submit">
        <el-icon v-if="loading" class="is-loading"><Loading /></el-icon>
        <span>{{ mode === 'login' ? '登录' : '注册' }}</span>
      </button>

      <div class="auth-switch">
        {{ mode === 'login' ? '还没有账号?' : '已有账号?' }}
        <button class="auth-link" @click="toggleMode">{{ mode === 'login' ? '去注册' : '去登录' }}</button>
      </div>
    </div>
  </el-dialog>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { User, Message, Lock, WarningFilled, Loading } from '@element-plus/icons-vue'
import { useAuth } from '../composables/useAuth'
import { login, register } from '../api/auth'

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

const { showLoginDialog } = useAuth()
const visible = computed({
  get: () => showLoginDialog.value,
  set: (v) => { showLoginDialog.value = v },
})

const mode = ref<'login' | 'register'>('login')
const email = ref('')
const password = ref('')
const loading = ref(false)
const error = ref('')

function toggleMode() {
  mode.value = mode.value === 'login' ? 'register' : 'login'
  error.value = ''
}

async function submit() {
  error.value = ''
  if (!email.value) { error.value = '请输入邮箱'; return }
  if (!EMAIL_RE.test(email.value)) { error.value = '邮箱格式不正确(如 you@example.com)'; return }
  if (password.value.length < 6) { error.value = '密码至少 6 位'; return }
  loading.value = true
  try {
    if (mode.value === 'login') {
      await login(email.value, password.value)
      ElMessage.success('登录成功')
    } else {
      await register(email.value, password.value)
      ElMessage.success('注册成功,已登录')
    }
    visible.value = false
    password.value = ''
  } catch (e: any) {
    error.value = e.response?.data?.detail || '操作失败'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
/* 品牌头:深绿渐变(对齐 navbar #064e3b) */
.auth-header {
  background: linear-gradient(135deg, #064e3b 0%, #047857 100%);
  padding: 1.5rem;
  display: flex;
  align-items: center;
  gap: 0.875rem;
  margin: -1.5rem -1.5rem 0;
}
.auth-header-icon {
  width: 44px; height: 44px;
  border-radius: 0.75rem;
  background: rgba(255, 255, 255, 0.15);
  display: flex; align-items: center; justify-content: center;
  color: white; flex-shrink: 0;
}
.auth-header-title { color: white; font-weight: 800; font-size: 1.1rem; }
.auth-header-sub { color: rgba(255, 255, 255, 0.82); font-size: 0.8rem; margin-top: 2px; }

.auth-body { padding: 1.5rem 0 0; }

:deep(.el-form-item__label) { color: #334155; font-weight: 600; font-size: 0.8rem; padding-bottom: 4px; }
:deep(.el-input__wrapper) { border-radius: 0.625rem; }
:deep(.el-input__wrapper.is-focus) { box-shadow: 0 0 0 1px #10b981 inset; }
:deep(.el-input__prefix-inner .el-icon) { color: #10b981; }

.auth-error {
  display: flex; align-items: center; gap: 0.5rem;
  background: #fef2f2; color: #b91c1c;
  border: 1px solid #fecaca;
  padding: 0.625rem 0.875rem; border-radius: 0.5rem;
  font-size: 0.8rem;
}

.auth-btn-primary {
  width: 100%;
  padding: 0.75rem;
  border-radius: 0.625rem;
  background: #059669; color: white;
  font-weight: 700; font-size: 0.95rem;
  transition: background-color 0.2s;
  cursor: pointer; border: none;
  display: flex; align-items: center; justify-content: center; gap: 0.5rem;
  margin-top: 0.75rem;
}
.auth-btn-primary:hover { background: #047857; }
.auth-btn-primary:disabled { opacity: 0.7; cursor: not-allowed; }

.auth-switch { text-align: center; margin-top: 1rem; font-size: 0.85rem; color: #64748b; }
.auth-link {
  color: #059669; font-weight: 600; cursor: pointer;
  background: none; border: none; padding: 0 0 0 4px;
}
.auth-link:hover { color: #047857; text-decoration: underline; }

.fade-enter-active, .fade-leave-active { transition: opacity 0.2s; }
.fade-enter-from, .fade-leave-to { opacity: 0; }
</style>
