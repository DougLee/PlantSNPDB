/**
 * Global auth state (Slice1). Module-level refs so all components share one
 * logged-in state. Token + email persist in localStorage.
 */
import { ref, computed } from 'vue'

const TOKEN_KEY = 'plantsnp_access'
const EMAIL_KEY = 'plantsnp_email'

const token = ref<string>(localStorage.getItem(TOKEN_KEY) || '')
const email = ref<string>(localStorage.getItem(EMAIL_KEY) || '')
const showLoginDialog = ref(false)

export function useAuth() {
  const isLoggedIn = computed(() => !!token.value)

  function setAuth(t: string, e: string) {
    token.value = t
    email.value = e
    localStorage.setItem(TOKEN_KEY, t)
    localStorage.setItem(EMAIL_KEY, e)
  }

  function logout() {
    token.value = ''
    email.value = ''
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(EMAIL_KEY)
  }

  function openLogin() {
    showLoginDialog.value = true
  }

  return { token, email, isLoggedIn, setAuth, logout, showLoginDialog, openLogin }
}
