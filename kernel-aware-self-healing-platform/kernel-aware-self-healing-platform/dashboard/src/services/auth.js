const AUTH_STORAGE_KEY = 'kaisp.operator.authenticated'
const USER_STORAGE_KEY = 'kaisp.operator.user'
const SYSTEM_STORAGE_KEY = 'kaisp.operator.system'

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
