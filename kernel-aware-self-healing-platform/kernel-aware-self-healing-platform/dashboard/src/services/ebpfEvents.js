const BACKEND_URL = (import.meta.env.VITE_BACKEND_URL || import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "")

// The backend decides which events belong to the incident; do not filter here.
export async function fetchIncidentEBPFEvents(incidentId, { signal } = {}) {
  const response = await fetch(`${BACKEND_URL}/incidents/${encodeURIComponent(incidentId)}/ebpf-events`, { signal })
  const body = await response.json().catch(() => null)
  if (!response.ok) {
    throw new Error(typeof body?.detail === "string" ? body.detail : `Failed to load incident timeline (${response.status})`)
  }
  if (!Array.isArray(body?.events)) throw new Error("The backend returned an unreadable timeline")
  return body
}

// Newest events of one system, optionally of a single type, sorted by time.
export async function fetchEBPFEvents(systemId, { eventType, hours = 24, limit = 100 } = {}) {
  const params = new URLSearchParams({
    system_id: String(systemId),
    start_time: new Date(Date.now() - hours * 3600 * 1000).toISOString(),
    limit: String(limit),
  })
  if (eventType) params.set("event_type", eventType)
  const response = await fetch(`${BACKEND_URL}/ebpf/events?${params}`)
  const body = await response.json().catch(() => null)
  if (!response.ok) {
    throw new Error(typeof body?.detail === "string" ? body.detail : `Failed to load kernel events (${response.status})`)
  }
  return Array.isArray(body?.events) ? body.events : []
}
