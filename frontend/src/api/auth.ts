/**
 * Authentication API (Slice1). Email+password register/login → JWT access token.
 * Token persisted via useAuth composable.
 */
import { http } from './http'
import { useAuth } from '../composables/useAuth'

export async function register(email: string, password: string): Promise<void> {
  const res = await http.post('/api/auth/register', { email, password })
  useAuth().setAuth(res.data.access_token, res.data.email)
}

export async function login(email: string, password: string): Promise<void> {
  const res = await http.post('/api/auth/login', { email, password })
  useAuth().setAuth(res.data.access_token, res.data.email)
}

export function logout(): void {
  useAuth().logout()
}
