import { useCallback, useMemo, useState } from 'react'
import { getOpenIncidents, getUserRules, triggerHealingAction } from '@/services/api'
import { buildHistory, buildQueue, incidentPid, readError, readResult } from '@/services/healing'
import { fetchEngineHealth, fetchIncidents, fetchMonitoringReadiness } from '@/services/incidents'
import { getAuditLog, getSettings } from '@/services/settings'
import { getConfiguredSystemId } from '@/services/system'
import { useIncidentUpdates, usePolled } from '@/hooks/useOverview'

const AUDIT_LIMIT = 200 // The most the backend returns.

export function useHealing() {
  const openIncidents = usePolled(() => getOpenIncidents(), 15000)
  const resolvedIncidents = usePolled(() => fetchIncidents(getConfiguredSystemId(), { status: 'RESOLVED' }), 60000)
  const rules = usePolled(() => getUserRules(), 60000)
  const settings = usePolled(async () => (await getSettings()).healing, 30000)
  const audit = usePolled(() => getAuditLog(AUDIT_LIMIT), 30000)
  const engines = usePolled(fetchEngineHealth, 15000)
  const readiness = usePolled(() => fetchMonitoringReadiness(getConfiguredSystemId()), 15000)
  const [runs, setRuns] = useState({})

  useIncidentUpdates(openIncidents.refresh, resolvedIncidents.refresh)

  const queue = useMemo(
    () => (openIncidents.data && rules.data ? buildQueue(openIncidents.data, rules.data, settings.data) : null),
    [openIncidents.data, rules.data, settings.data],
  )

  const incidents = useMemo(
    () => [...(openIncidents.data || []), ...(resolvedIncidents.data || [])],
    [openIncidents.data, resolvedIncidents.data],
  )

  // Outcomes need the incidents too, so there is no history until both are known.
  const history = useMemo(
    () => (audit.data && openIncidents.data && resolvedIncidents.data
      ? buildHistory(audit.data, incidents, getConfiguredSystemId())
      : null),
    [audit.data, openIncidents.data, resolvedIncidents.data, incidents],
  )

  const refreshAudit = audit.refresh
  const refreshOpen = openIncidents.refresh
  const runAction = useCallback(async (incident, action, command) => {
    const save = run => setRuns(current => ({ ...current, [incident.id]: { ...current[incident.id], ...run } }))
    save({ action, state: 'running', message: '', output: '', startedAt: new Date().toISOString(), finishedAt: null })
    let result
    try {
      result = readResult(await triggerHealingAction(incident.id, {
        action,
        target: incident.target,
        system_id: incident.system_id,
        category: incident.category,
        pid: incidentPid(incident),
        ...(command ? { script: command } : {}),
      }))
    } catch (error) {
      result = readError(error)
    }
    save({ ...result, finishedAt: new Date().toISOString() })
    refreshAudit()
    refreshOpen()
  }, [refreshAudit, refreshOpen])

  const sources = { openIncidents, resolvedIncidents, rules, settings, audit, engines, readiness }
  return {
    ...sources,
    incidents,
    queue,
    history,
    runs,
    runAction,
    refreshAll: () => Object.values(sources).forEach(source => source.refresh()),
  }
}
