import { useEffect, useState } from "react"
import { fetchEBPFEvents } from "@/services/ebpfEvents"

export function useEBPFEvents(incident) {
  const [state, setState] = useState({ events: [], loading: false, error: null })
  useEffect(() => {
    if (!incident?.system_id || !incident?.created_at) {
      setState({ events: [], loading: false, error: null })
      return undefined
    }
    const detection = new Date(incident.created_at)
    // Two minutes either side of the alert, as in the backend's incident route.
    const start = new Date(detection.getTime() - 2 * 60_000)
    const end = new Date(detection.getTime() + 2 * 60_000)
    let cancelled = false
    setState({ events: [], loading: true, error: null })
    // Fetch complete system context: related process, TCP, scheduler,
    // memory, and I/O events may not share the incident PID/service.
    fetchEBPFEvents({ systemId: incident.system_id, startTime: start, endTime: end })
      .then(events => { if (!cancelled) setState({ events: events.sort((a, b) => new Date(a.timestamp) - new Date(b.timestamp)), loading: false, error: null }) })
      .catch(error => { if (!cancelled) setState({ events: [], loading: false, error: error.message }) })
    return () => { cancelled = true }
  }, [incident?.id, incident?.system_id, incident?.created_at, incident?.pid, incident?.service])
  return state
}
