const AUTH_STORAGE_KEY = 'kaisp.operator.authenticated'
const USER_STORAGE_KEY = 'kaisp.operator.user'
const SYSTEM_STORAGE_KEY = 'kaisp.operator.system'

export const ROLES = Object.freeze({
  ADMINISTRATOR: 'administrator',
  OPERATOR: 'operator',
  VIEWER: 'viewer',
})

export function normalizeRole(role) {
  return String(role || '').trim().toLowerCase().replaceAll(' ', '_')
}

export function getCurrentUserRole() {
  return normalizeRole(getCurrentUser()?.operator_role)
}

export function canManageRules(user = getCurrentUser()) {
  const role = normalizeRole(user?.operator_role)
  return role === ROLES.ADMINISTRATOR || role === ROLES.OPERATOR
}

export function canAccessPath(pathname, user = getCurrentUser()) {
  const role = normalizeRole(user?.operator_role)
  if (role !== ROLES.VIEWER) return true

  const viewerPaths = ['/', '/cpu', '/memory', '/hardware', '/network', '/processes', '/logs', '/alerts', '/policy', '/settings', '/profile']
  return viewerPaths.some(path => path === '/' ? pathname === '/' : pathname === path || pathname.startsWith(`${path}/`))
}

export function getAuthHeaders() {
  const token = getCurrentUser()?.access_token
  return token ? { Authorization: `Bearer ${token}` } : {}
}

export function isAuthenticated() {
  return window.localStorage.getItem(AUTH_STORAGE_KEY) === 'true' ||
    window.sessionStorage.getItem(AUTH_STORAGE_KEY) === 'true'
}

export function setAuthenticated(rememberSession) {
  const storage = rememberSession ? window.localStorage : window.sessionStorage
  const otherStorage = rememberSession ? window.sessionStorage : window.localStorage
  storage.setItem(AUTH_STORAGE_KEY, 'true')
  otherStorage.removeItem(AUTH_STORAGE_KEY)
}

export function clearAuthentication() {
  window.localStorage.removeItem(AUTH_STORAGE_KEY)
  window.sessionStorage.removeItem(AUTH_STORAGE_KEY)
  window.localStorage.removeItem(USER_STORAGE_KEY)
  window.sessionStorage.removeItem(USER_STORAGE_KEY)
  window.localStorage.removeItem(SYSTEM_STORAGE_KEY)
  window.sessionStorage.removeItem(SYSTEM_STORAGE_KEY)
}

export function setCurrentUser(user, rememberSession = true) {
  window.localStorage.removeItem(SYSTEM_STORAGE_KEY)
  window.sessionStorage.removeItem(SYSTEM_STORAGE_KEY)
  const storage = rememberSession ? window.localStorage : window.sessionStorage
  const otherStorage = rememberSession ? window.sessionStorage : window.localStorage
  storage.setItem(USER_STORAGE_KEY, JSON.stringify(user))
  otherStorage.removeItem(USER_STORAGE_KEY)
}

export function updateCurrentUser(updates) {
  const currentUser = getCurrentUser()
  if (!currentUser) return null
  const rememberSession = Boolean(window.localStorage.getItem(USER_STORAGE_KEY))
  const updatedUser = { ...currentUser, ...updates }
  setCurrentUser(updatedUser, rememberSession)
  return updatedUser
}

export function getCurrentUser() {
  const raw = window.localStorage.getItem(USER_STORAGE_KEY) || window.sessionStorage.getItem(USER_STORAGE_KEY)
  if (!raw) return null

  try {
    return JSON.parse(raw)
  } catch {
    return null
  }
}

export function getCurrentUserId() {
  const userId = Number(getCurrentUser()?.user_id)
  return Number.isSafeInteger(userId) && userId > 0 ? userId : null
}
