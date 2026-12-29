import { getAuthHeaders } from '@/services/auth'
import { errorText } from '@/services/settingsFormat'

const API_BASE_URL = (
  import.meta.env.VITE_BACKEND_URL ||
  import.meta.env.VITE_API_URL ||
  'http://localhost:8000'
).replace(/\/+$/, '')

async function request(path = '', options = {}) {
  const response = await fetch(`${API_BASE_URL}/settings${path}`, {
    ...options,
    headers: { 'Content-Type': 'application/json', ...getAuthHeaders() },
  })
  const body = await response.json().catch(() => null)
  if (response.status === 401) throw new Error('Your session has expired. Sign out and sign in again.')
  if (!response.ok) throw new Error(errorText(body, response.status))
  return body
}

export const getSettings = () => request()
export const saveSettings = (section, values) =>
  request(`/${section}`, { method: 'PUT', body: JSON.stringify(values) })
export const getPlatformHealth = () => request('/health')
export const getStorage = () => request('/storage')
export const getEmailStatus = () => request('/email')
export const sendTestEmail = () => request('/email/test', { method: 'POST' })
export const getAuditLog = (limit = 50) => request(`/audit?limit=${limit}`)
