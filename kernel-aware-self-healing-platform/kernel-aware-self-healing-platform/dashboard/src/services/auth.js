const AUTH_STORAGE_KEY = 'kaisp.operator.authenticated'

export function isAuthenticated() {
  return window.localStorage.getItem(AUTH_STORAGE_KEY) === 'true' ||
    window.sessionStorage.getItem(AUTH_STORAGE_KEY) === 'true'
}

export function setAuthenticated(rememberSession) {
  const storage = rememberSession ? window.localStorage : window.sessionStorage
  storage.setItem(AUTH_STORAGE_KEY, 'true')
}

export function clearAuthentication() {
  window.localStorage.removeItem(AUTH_STORAGE_KEY)
  window.sessionStorage.removeItem(AUTH_STORAGE_KEY)
}
