const BACKEND_URL = (import.meta.env.VITE_BACKEND_URL || import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "")

export async function fetchEBPFEvents({ systemId, startTime, endTime, serviceName, pid, eventType, limit = 500 }) {
  const params = new URLSearchParams({ system_id: String(systemId), start_time: new Date(startTime).toISOString(), end_time: new Date(endTime).toISOString(), limit: String(limit) })
  if (serviceName) params.set("service_name", serviceName)
  if (pid) params.set("pid", String(pid))
  if (eventType) params.set("event_type", eventType)
  const response = await fetch(`${BACKEND_URL}/ebpf/events?${params}`)
  const body = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(body.detail || `Failed to load incident timeline (${response.status})`)
  return body.events || []
}
