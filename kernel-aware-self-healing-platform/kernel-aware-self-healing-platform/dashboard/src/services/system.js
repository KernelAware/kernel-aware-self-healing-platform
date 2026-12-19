const API_BASE_URL = (
  import.meta.env.VITE_BACKEND_URL ||
  import.meta.env.VITE_API_URL ||
  'http://localhost:8000'
).replace(/\/+$/, '')

const SELECTED_SYSTEM_STORAGE_KEY = 'kaisp.operator.system'
let configuredSystemId = null

export async function loadConfiguredSystemId() {
  const response = await fetch(`${API_BASE_URL}/system-config`)
  if (!response.ok) {
    throw new Error(`Unable to load KAISP system configuration (${response.status})`)
  }

  const configuration = await response.json()
  const systemId = Number(configuration?.system_id)
  if (!Number.isSafeInteger(systemId) || systemId <= 0) {
    throw new Error('Backend returned an invalid system_id configuration')
  }

  const selectedSystemId = Number(
    window.localStorage.getItem(SELECTED_SYSTEM_STORAGE_KEY) ||
    window.sessionStorage.getItem(SELECTED_SYSTEM_STORAGE_KEY)
  )
  configuredSystemId = Number.isSafeInteger(selectedSystemId) && selectedSystemId > 0
    ? String(selectedSystemId)
    : String(systemId)
  return configuredSystemId
}

export function setConfiguredSystemId(systemId, rememberSession = true) {
  const normalizedSystemId = Number(systemId)
  if (!Number.isSafeInteger(normalizedSystemId) || normalizedSystemId <= 0) {
    throw new Error('Cannot select an invalid system')
  }

  const storage = rememberSession ? window.localStorage : window.sessionStorage
  const otherStorage = rememberSession ? window.sessionStorage : window.localStorage
  storage.setItem(SELECTED_SYSTEM_STORAGE_KEY, String(normalizedSystemId))
  otherStorage.removeItem(SELECTED_SYSTEM_STORAGE_KEY)
  configuredSystemId = String(normalizedSystemId)
  return configuredSystemId
}

export function getConfiguredSystemId() {
  if (configuredSystemId == null) {
    throw new Error('KAISP system configuration has not been loaded')
  }
  return configuredSystemId
}

