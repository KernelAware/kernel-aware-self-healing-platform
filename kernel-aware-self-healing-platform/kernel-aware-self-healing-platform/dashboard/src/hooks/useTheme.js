import { useSyncExternalStore } from 'react'

// index.html reads the same key before the first paint.
const STORAGE_KEY = 'kaisp.theme'
const BROWSER_BAR = { light: '#ffffff', dark: '#0a0f14' }

const listeners = new Set()

const getTheme = () => (document.documentElement.classList.contains('dark') ? 'dark' : 'light')

function applyTheme(theme) {
  document.documentElement.classList.toggle('dark', theme === 'dark')
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', BROWSER_BAR[theme])
  listeners.forEach(listener => listener())
}

function setTheme(theme) {
  try {
    window.localStorage.setItem(STORAGE_KEY, theme)
  } catch {
    // Storage can be blocked; the theme then lasts until the page is closed.
  }
  applyTheme(theme)
}

// Keep other open tabs in step.
window.addEventListener('storage', event => {
  if (event.key === STORAGE_KEY) applyTheme(event.newValue === 'dark' ? 'dark' : 'light')
})

function subscribe(listener) {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

export function useTheme() {
  const theme = useSyncExternalStore(subscribe, getTheme)
  return { theme, toggleTheme: () => setTheme(theme === 'dark' ? 'light' : 'dark') }
}
