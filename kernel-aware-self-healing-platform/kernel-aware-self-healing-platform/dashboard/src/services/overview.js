// Pure helpers for the Overview page.

const CATEGORIES = ['cpu', 'memory', 'disk', 'network', 'process', 'service', 'hardware']

export function severityTone(severity) {
  return {
    critical: 'danger',
    high: 'warning',
    warning: 'warning',
    medium: 'info',
  }[String(severity || '').toLowerCase()] || 'muted'
}

export function isCritical(incident) {
  return String(incident.severity || '').toLowerCase() === 'critical'
}

export function isToday(value, now = new Date()) {
  const date = new Date(value || NaN)
  return date.toDateString() === now.toDateString()
}

export function formatAge(value, now = Date.now()) {
  const seconds = Math.max(0, Math.floor((now - Date.parse(value || '')) / 1000))
  if (!Number.isFinite(seconds)) return '—'
  if (seconds < 60) return `${seconds}s ago`
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`
  if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`
  return `${Math.floor(seconds / 86400)}d ago`
}

/** Open incidents per category. The usual categories are always listed. */
export function countByCategory(incidents) {
  const counts = new Map(CATEGORIES.map(name => [name, 0]))
  incidents.forEach(incident => {
    let name = String(incident.category || 'other').toLowerCase()
    if (name === 'services') name = 'service'
    counts.set(name, (counts.get(name) || 0) + 1)
  })
  return [...counts].map(([name, count]) => ({ name, count }))
}

export function openedTime(incident) {
  return Date.parse(incident.opened_at || incident.created_at || '') || 0
}

export function newestFirst(incidents) {
  return [...incidents].sort((a, b) => openedTime(b) - openedTime(a))
}

/** Critical incidents first, then the newest. */
export function mostUrgent(incidents, limit = 5) {
  const rank = { danger: 0, warning: 1, info: 2, muted: 3 }
  return [...incidents]
    .sort((a, b) =>
      rank[severityTone(a.severity)] - rank[severityTone(b.severity)] ||
      (Date.parse(b.opened_at) || 0) - (Date.parse(a.opened_at) || 0))
    .slice(0, limit)
}

function round(value) {
  const number = Number(value)
  return value !== null && value !== '' && Number.isFinite(number) ? String(Number(number.toFixed(2))) : String(value)
}

/** For example "cpu_usage_percent 93.4 (limit > 85)". */
export function conditionText(incident) {
  const trigger = incident.detail?.trigger || {}
  const alert = incident.alert || {}
  const current = trigger.currentValue ?? alert.current_value
  const threshold = trigger.threshold ?? alert.threshold
  const operator = trigger.operator || alert.operator || ''
  let text = trigger.metric || incident.metric || 'Unknown metric'
  if (current !== undefined && current !== null) text += ` ${round(current)}`
  if (threshold !== undefined && threshold !== null) text += ` (limit ${`${operator} ${round(threshold)}`.trim()})`
  return text
}

export function recommendedAction(incident) {
  return incident.detail?.decision?.recommendedAction || incident.detail?.operatorAction?.recommendedAction || null
}

/** The root filesystem, or the fullest real one when the agent reports no "/". */
export function mainDisk(series) {
  const disks = series
    .filter(({ metric }) => metric.filesystem !== 'squashfs' && !String(metric.device).includes('/loop'))
    .map(({ metric, value }) => ({ mount: metric.mountpoint, value: Number(value[1]) }))
    .filter(disk => Number.isFinite(disk.value))
  return disks.find(disk => disk.mount === '/') || disks.sort((a, b) => b.value - a.value)[0] || null
}
