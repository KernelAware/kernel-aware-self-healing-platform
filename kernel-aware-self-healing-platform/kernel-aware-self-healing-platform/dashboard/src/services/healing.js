// Pure helpers for the Self-Healing page.

const SCRIPT_ACTIONS = ['run-command', 'run-automation', 'run-script']
const SERVICE_ACTIONS = ['restart-service', 'start-service', 'stop-service']

export const ACTION_LABELS = {
  'restart-service': 'Restart service',
  'start-service': 'Start service',
  'stop-service': 'Stop service',
  'kill-process': 'Kill process',
  'run-script': 'Run script',
  'run-command': 'Run command',
  'run-automation': 'Run automation',
  'send-notification': 'Send notification',
}

export const actionLabel = action => ACTION_LABELS[action] || action

/** Rules store the same action as "restart_service" and "RESTART-SERVICE". */
export const normalizeAction = action => String(action || '').trim().toLowerCase().replace(/[_\s]+/g, '-')

const categoryOf = incident => {
  const category = String(incident.category || '').toLowerCase()
  return category === 'services' ? 'service' : category
}

/** What the healing engine really does; keep in step with effective_healing_action() in the backend. */
export function effectiveAction(action, category) {
  const name = normalizeAction(action)
  if (SCRIPT_ACTIONS.includes(name) || name === 'send-notification') return name
  return category === 'process' ? 'kill-process' : name
}

/** The remediation actions a rule offers for an incident, without alerts and notifications. */
export function remediationActions(incident, rule) {
  const category = categoryOf(incident)
  if (!rule || category === 'disk' || category === 'network') return [] // Alert-only by design.
  const actions = rule.actions
    .map(({ action_type: type }) => normalizeAction(type))
    .filter(name => ACTION_LABELS[name] && name !== 'send-notification')
    .map(name => effectiveAction(name, category))
  return [...new Set(actions)]
}

/** Why an action cannot run now, or null. */
export function blockReason(action, incident, settings) {
  const category = categoryOf(incident)
  if (settings && !settings.enabled) return 'Self-healing is turned off in System Settings.'
  if (settings && !settings.allowed_actions.includes(action)) return `${actionLabel(action)} is not allowed in System Settings.`
  if (action === 'run-automation' || action === 'run-script') return 'The backend does not send the rule’s script to the healing engine yet.'
  if (SERVICE_ACTIONS.includes(action) && category !== 'service') return `The healing engine can only do this for service incidents, not ${category}.`
  if (action === 'kill-process') {
    if (category !== 'process') return `The healing engine can only do this for process incidents, not ${category}.`
    if (!incidentPid(incident)) return 'This incident has no process ID.'
  }
  return null
}

export const incidentPid = incident => incident.pid ?? incident.detail?.pid ?? null

/** Open incidents that have a remediation, one entry per rule and target, runnable ones first. */
export function buildQueue(incidents, rules, settings) {
  const rulesById = new Map(rules.map(item => [String(item.rule.id), item]))
  const groups = new Map()
  incidents.forEach(incident => {
    const rule = rulesById.get(String(incident.rule_id))
    const actions = remediationActions(incident, rule)
    if (!actions.length) return
    const key = `${incident.rule_id}|${incident.target}`
    const group = groups.get(key)
    if (group) group.incidents.push(incident)
    else groups.set(key, { key, rule, actions, incidents: [incident] })
  })
  return [...groups.values()]
    .map(group => {
      const sorted = [...group.incidents].sort((a, b) => time(b.opened_at) - time(a.opened_at))
      return { ...group, incidents: sorted, incident: sorted[0], runnable: group.actions.some(action => !blockReason(action, sorted[0], settings)) }
    })
    .sort((a, b) => b.runnable - a.runnable || time(b.incident.opened_at) - time(a.incident.opened_at))
}

const time = value => Date.parse(value || '') || 0

/** Healing requests of one system from the audit log, joined with how the incident ended. */
export function buildHistory(audit, incidents, systemId) {
  const byId = new Map(incidents.map(incident => [incident.id, incident]))
  return audit.filter(entry => entry.action === 'healing_requested').flatMap(entry => {
    // "system 3 / nginx / restart-service"; the target itself may contain " / ".
    const [, system, target, action] = /^system (\d+) \/ (.*) \/ ([^/]+)$/.exec(entry.subject) || []
    if (system !== String(systemId)) return []
    const incidentId = entry.detail?.incident_id || null
    const incident = byId.get(incidentId)
    return [{ id: entry.id, requestedAt: entry.created_at, target, action, incidentId, ...recovery(incident, entry.created_at) }]
  })
}

function recovery(incident, requestedAt) {
  if (!incident) return { outcome: 'unknown', recoverySeconds: null }
  if (!incident.resolved_at) return { outcome: 'open', recoverySeconds: null }
  const seconds = Math.round((time(incident.resolved_at) - time(requestedAt)) / 1000)
  return seconds >= 0 ? { outcome: 'recovered', recoverySeconds: seconds } : { outcome: 'earlier', recoverySeconds: null }
}

export const OUTCOMES = {
  recovered: ['success', 'Recovered'],
  open: ['warning', 'Still open'],
  earlier: ['muted', 'Already resolved'],
  unknown: ['muted', 'Unknown'],
}

/** Read the reply of the healing engine. */
export function readResult(response) {
  const execution = response?.healing_result?.execution || {}
  const output = [execution.stdout, execution.stderr].filter(Boolean).join('\n').trim()
  // Ansible exits with 0 when the inventory does not contain the system.
  if (/no hosts matched|could not match supplied host pattern/i.test(output)) {
    return { state: 'failed', message: 'Nothing ran: this system is not in the healing engine’s Ansible inventory.', output }
  }
  if (execution.success) return { state: 'success', message: 'The healing engine reported success.', output }
  return { state: 'failed', message: execution.reason || 'The healing engine reported a failure.', output }
}

/** An error before the engine answered. A timeout does not mean that the action stopped. */
export function readError(error) {
  const message = error?.message || 'Request failed'
  const uncertain = /^Healing engine request failed/.test(message) || error instanceof TypeError
  return uncertain
    ? { state: 'unknown', message: 'No result came back. The action may still have run; check the target before you try again.', output: message }
    : { state: 'failed', message, output: '' }
}

export function formatSeconds(seconds) {
  if (seconds == null) return '—'
  if (seconds < 60) return `${seconds}s`
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m ${seconds % 60}s`
  if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ${Math.floor((seconds % 3600) / 60)}m`
  return `${Math.floor(seconds / 86400)}d ${Math.floor((seconds % 86400) / 3600)}h`
}

export function historyCsv(rows) {
  const cell = value => {
    const text = String(value ?? '')
    // A leading formula character would be run by a spreadsheet.
    return `"${(/^[=+\-@]/.test(text) ? `'${text}` : text).replaceAll('"', '""')}"`
  }
  return [
    ['Requested at', 'Action', 'Target', 'Incident', 'Outcome', 'Seconds to recovery'],
    ...rows.map(row => [row.requestedAt, actionLabel(row.action), row.target, row.incidentId, OUTCOMES[row.outcome][1], row.recoverySeconds]),
  ].map(line => line.map(cell).join(',')).join('\r\n')
}
