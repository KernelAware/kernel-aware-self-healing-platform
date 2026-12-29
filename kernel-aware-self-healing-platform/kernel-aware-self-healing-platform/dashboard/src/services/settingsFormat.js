// Pure helpers for the Settings page.

const label = value => String(value).replaceAll('_', ' ')

/** Readable text for a backend error, including field validation errors. */
export function errorText(body, status) {
  if (Array.isArray(body?.detail)) {
    return body.detail.map(({ loc = [], msg }) => {
      const field = loc.filter(part => typeof part === 'string').map(label).join(' › ')
      const text = String(msg).replace(/^Value error, /, '')
      return field ? `${field}: ${text}` : text
    }).join('. ')
  }
  return body?.detail || `Request failed (${status})`
}

/** ISO time to the browser-local value of a datetime-local input. */
export function toLocalInput(iso) {
  const date = new Date(iso || NaN)
  if (Number.isNaN(date.getTime())) return ''
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
}

export function fromLocalInput(value) {
  const date = new Date(value || NaN)
  return Number.isNaN(date.getTime()) ? '' : date.toISOString()
}

export function windowState({ starts_at, ends_at }, now = Date.now()) {
  if (now >= Date.parse(ends_at)) return 'Ended'
  return now >= Date.parse(starts_at) ? 'Active now' : 'Scheduled'
}

function show(value) {
  if (typeof value === 'boolean') return value ? 'on' : 'off'
  if (Array.isArray(value)) {
    return value.length ? value.map(item => (typeof item === 'object' ? item.name : item)).join(', ') : 'none'
  }
  if (value && typeof value === 'object') {
    return Object.entries(value).map(([key, item]) => `${label(key)} ${show(item)}`).join(', ')
  }
  return String(value)
}

/** One line for each change in an audit entry. */
export function auditLines({ action, detail }) {
  if (action !== 'settings_updated') return detail?.incident_id ? [`Incident ${detail.incident_id}`] : []
  return Object.entries(detail || {}).map(([key, { from, to }]) => `${label(key)}: ${show(from)} → ${show(to)}`)
}
