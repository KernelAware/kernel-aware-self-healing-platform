import { useCallback, useEffect, useRef, useState } from 'react'
import { getOpenIncidents, getUserRules, getUserSystems, queryPrometheus } from '@/services/api'
import { getCurrentUserId } from '@/services/auth'
import { fetchEBPFEvents } from '@/services/ebpfEvents'
import { fetchEngineHealth, fetchIncidents, fetchMonitoringReadiness } from '@/services/incidents'
import { mainDisk } from '@/services/overview'
import { getConfiguredSystemId } from '@/services/system'
import { wsBroker } from '@/services/websocket'

// Rare events that point to a problem. Routine ones such as sched_switch
// happen thousands of times a second and would hide these.
const NOTABLE_EVENTS = [
  'oom_kill',
  'mm_vmscan_direct_reclaim_begin',
  'block_io_latency',
  'tcp_retransmit',
  'tcp_reset',
  'thermal_zone_trip',
  'nvme_async_event',
]
const EVENTS_PER_TYPE = 5

/** Load now and after every interval. A failed refresh keeps the last data. */
export function usePolled(load, intervalMs) {
  const [state, setState] = useState({ data: null, error: null })
  const loadRef = useRef(load)
  const latest = useRef(0)

  const refresh = useCallback(async () => {
    const request = ++latest.current
    try {
      const data = await loadRef.current()
      if (request === latest.current) setState({ data, error: null })
    } catch (error) {
      if (request === latest.current) {
        setState(previous => ({ ...previous, error: error.message || 'Request failed' }))
      }
    }
  }, [])

  useEffect(() => {
    let timer
    let active = true
    const run = async () => {
      await refresh()
      if (active) timer = setTimeout(run, intervalMs)
    }
    run()
    return () => {
      active = false
      latest.current += 1
      clearTimeout(timer)
    }
  }, [refresh, intervalMs])

  return { ...state, refresh }
}

/** Refresh soon after an incident changes; a burst causes one refresh. */
export function useIncidentUpdates(refreshOpen, refreshResolved) {
  useEffect(() => {
    let timer = null
    let resolved = false
    wsBroker.connect(getConfiguredSystemId())
    const unsubscribe = wsBroker.subscribe(message => {
      if (message?.type !== 'incident_update') return
      resolved = resolved || message.event === 'resolved'
      if (timer) return
      timer = setTimeout(() => {
        timer = null
        refreshOpen()
        if (resolved) refreshResolved()
        resolved = false
      }, 1000)
    })
    return () => {
      unsubscribe()
      clearTimeout(timer)
    }
  }, [refreshOpen, refreshResolved])
}

async function loadMetrics() {
  const selector = `{system_id="${getConfiguredSystemId()}"}`
  const [up, cpu, memory, disk, uptime, kernel] = await Promise.all([
    'up', 'cpu_usage_percent', 'system_memory_usage_percent', 'disk_usage_percent',
    'hardware_system_uptime_seconds', 'hardware_kernel_info',
  ].map(name => queryPrometheus(name + selector)))
  const number = series => (series.length ? Number(series[0].value[1]) : null)
  return {
    agentUp: up.length ? number(up) === 1 : null,
    cpu: number(cpu),
    memory: number(memory),
    disk: mainDisk(disk),
    uptime: number(uptime),
    kernel: kernel[0]?.metric.kernel || null,
  }
}

async function loadSystem() {
  const userId = getCurrentUserId()
  if (!userId) return null
  const systems = await getUserSystems(userId)
  return systems.find(system => String(system.id) === getConfiguredSystemId()) || null
}

async function loadKernelEvents() {
  const systemId = getConfiguredSystemId()
  const [newest, ...groups] = await Promise.all([
    fetchEBPFEvents(systemId, { limit: 1 }),
    ...NOTABLE_EVENTS.map(eventType => fetchEBPFEvents(systemId, { eventType, limit: EVENTS_PER_TYPE })),
  ])
  return {
    lastEventAt: newest[0]?.timestamp || null,
    events: groups.flat().sort((a, b) => Date.parse(b.timestamp) - Date.parse(a.timestamp)),
  }
}

export function useOverview() {
  const metrics = usePolled(loadMetrics, 5000)
  const system = usePolled(loadSystem, 300000)
  const openIncidents = usePolled(() => getOpenIncidents(), 15000)
  const resolvedIncidents = usePolled(() => fetchIncidents(getConfiguredSystemId(), { status: 'RESOLVED' }), 60000)
  const rules = usePolled(() => getUserRules(), 60000)
  const readiness = usePolled(() => fetchMonitoringReadiness(getConfiguredSystemId()), 10000)
  const engines = usePolled(fetchEngineHealth, 15000)
  const kernel = usePolled(loadKernelEvents, 15000)

  useIncidentUpdates(openIncidents.refresh, resolvedIncidents.refresh)

  const sources = { metrics, system, openIncidents, resolvedIncidents, rules, readiness, engines, kernel }
  return {
    ...sources,
    refreshAll: () => Object.values(sources).forEach(source => source.refresh()),
  }
}
