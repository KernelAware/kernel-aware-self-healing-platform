import { useState } from "react"
import { ChevronDown, ChevronRight, Clock3 } from "lucide-react"
import { eventDescription, eventHighlight, eventName, matchLabel } from "@/services/ebpfEventCatalog"

const severityStyles = {
  CRITICAL: "border-destructive/50 bg-destructive/20 text-destructive",
  ERROR: "border-destructive/50 bg-destructive/20 text-destructive",
  WARNING: "border-warning/50 bg-warning/20 text-warning",
  INFO: "border-accent/50 bg-accent/20 text-accent",
}

const markerStyles = {
  CRITICAL: "bg-destructive",
  ERROR: "bg-destructive",
  WARNING: "bg-warning",
  INFO: "bg-accent",
}

function eventDate(timestamp) {
  const value = Number(timestamp)
  // The agent sends Unix seconds; older records may contain ISO timestamps.
  return Number.isFinite(value) && value < 1e12 ? new Date(value * 1000) : new Date(timestamp)
}

function eventPayload(event) {
  return {
    event_type: event.event_type,
    pid: event.pid ?? null,
    comm: event.comm ?? event.process_name ?? null,
    device: event.device ?? null,
    latency_ms: event.latency_ms ?? null,
    severity: String(event.severity || "info").toLowerCase(),
    source: event.source ?? "ebpf",
    tgid: event.tgid ?? null,
    service_name: event.service_name ?? null,
    ...event.event_details,
  }
}

function formatTime(value) {
  return eventDate(value).toLocaleTimeString([], { hour: "numeric", minute: "2-digit", second: "2-digit" })
}

function arrivingMessage(response) {
  const newest = response.newest_event_time
    ? `Newest event received: ${formatTime(response.newest_event_time)}.`
    : "No kernel events have been received from this system yet."
  return `Events are still arriving. ${newest}`
}

/** The message shown in place of the list, or null when there are events. */
function timelineStatus({ incident, response, error, hasEvents }) {
  if (!incident) return { text: "Select an alert to see its kernel events." }
  if (!response) {
    return error
      ? { text: `Timeline unavailable: ${error}. Retrying…`, isError: true }
      : { text: "Loading eBPF events…" }
  }
  if (!response.applicable) return { text: response.message || "Kernel events do not apply to this alert type." }
  if (response.reason) return { text: response.message || "The kernel events of this alert cannot be identified." }
  if (hasEvents) return null
  if (!response.window_complete || !response.caught_up) return { text: arrivingMessage(response) }
  if (response.scan_capped) return { text: "No matching events found, but the search stopped before checking every event." }
  return { text: "No matching kernel events within two minutes of this alert." }
}

export default function IncidentTimeline({ incident, response, error, refreshing }) {
  const [expanded, setExpanded] = useState(null)
  const events = response?.events || []
  // The backend returns a limited number of events, so newer ones can push the
  // expanded event out of a refresh. Keep showing it until it is closed.
  const shownEvents = expanded && !events.some(event => event.event_id === expanded.event_id)
    ? [...events, expanded].sort((a, b) => eventDate(a.timestamp) - eventDate(b.timestamp))
    : events
  const orderedEvents = [...shownEvents].reverse()
  const status = timelineStatus({ incident, response, error, hasEvents: orderedEvents.length > 0 })

  return (
    <section
      className="flex min-h-0 flex-col overflow-hidden rounded-xl border border-border bg-card/70 shadow-card"
      aria-label="Incident Timeline"
    >
      <div className="flex items-center justify-between border-b border-border/70 px-4 py-3.5">
        <div className="flex items-center gap-2.5">
          <span className="flex size-7 items-center justify-center rounded-lg border border-violet-400/25 bg-violet-400/10">
            <Clock3 size={16} className="text-violet-700 dark:text-violet-300" />
          </span>
          <div>
            <h2 className="text-sm font-semibold tracking-tight text-foreground">Incident Timeline</h2>
            <p className="mt-0.5 text-[11px] text-muted-foreground">{incident ? matchLabel(incident, response) : "Kernel events"}</p>
          </div>
        </div>
        {refreshing && (
          <span className="flex items-center gap-1.5 rounded-full border border-success/20 bg-success/5 px-2 py-1 font-mono text-[11px] font-medium uppercase tracking-wider text-success">
            <span className="size-1.5 rounded-full bg-success" />
            Live
          </span>
        )}
      </div>

      {status && (
        <p
          role={status.isError ? "alert" : "status"}
          className={`px-4 py-8 text-center font-mono text-xs ${status.isError ? "text-destructive" : "text-muted-foreground"}`}
        >
          {status.text}
        </p>
      )}
      {response && error && (
        <p role="alert" className="border-b border-border/70 px-4 py-2 font-mono text-[11px] text-destructive">Refresh failed: {error}. Retrying…</p>
      )}
      {!status && response.scan_capped && (
        <p className="border-b border-border/70 px-4 py-2 text-[11px] text-muted-foreground">The search stopped early; some matching events may be missing.</p>
      )}

      {!status && (
        <div className="relative max-h-[520px] overflow-y-auto px-3 py-2 pr-2 [scrollbar-color:theme(colors.border)_transparent] [scrollbar-width:thin] [&::-webkit-scrollbar]:w-1.5 [&::-webkit-scrollbar-thumb]:rounded-full [&::-webkit-scrollbar-thumb]:bg-border [&::-webkit-scrollbar-track]:bg-transparent hover:[&::-webkit-scrollbar-thumb]:bg-muted-foreground/40">
          <div className="relative">
            {orderedEvents.map((event, index) => {
              const isExpanded = expanded?.event_id === event.event_id
              const severity = String(event.severity || "info").toUpperCase()
              const highlight = eventHighlight(event)
              const comm = event.comm || event.process_name || event.service_name || event.device
              return (
                <div key={event.event_id} className="group relative pl-9">
                  <div className={`absolute left-[8px] top-[18px] z-10 size-[10px] rounded-full ring-4 ring-card ${markerStyles[severity] || markerStyles.INFO}`} aria-hidden="true" />
                  <button
                    className={`mb-1 w-full rounded-lg border px-3 py-3 text-left transition-all duration-200 ${isExpanded ? "border-accent/30 bg-accent/[0.045]" : "border-transparent hover:border-border hover:bg-secondary/35"}`}
                    onClick={() => setExpanded(isExpanded ? null : event)}
                    aria-expanded={isExpanded}
                  >
                    <div className="flex items-start gap-2.5">
                      
                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                          <time className="font-mono text-[11px] tabular-nums text-muted-foreground">{formatTime(event.timestamp)}</time>
                          <span className="text-xs font-semibold tracking-tight text-foreground" title={event.event_type}>{eventName(event)}</span>
                          <span className={`rounded border px-1.5 py-0.5 text-[9px] font-bold leading-none tracking-wider ${severityStyles[severity] || severityStyles.INFO}`}>{severity}</span>
                          {highlight && <span className="rounded border border-accent/30 bg-accent/10 px-1.5 py-0.5 font-mono text-[11px] font-semibold leading-none text-accent">{highlight}</span>}
                        </div>
                        <p className="mt-1.5 truncate text-[11px] font-medium text-foreground/85">{comm || "Kernel event"}{event.pid ? <span className="ml-2 font-mono text-[11px] text-muted-foreground">PID {event.pid}</span> : null}</p>
                        <p className="mt-0.5 line-clamp-2 text-[11px] leading-relaxed text-muted-foreground">{eventDescription(event)}</p>
                      </div>
                      <span className="mt-1 shrink-0 text-muted-foreground transition-colors group-hover:text-foreground">{isExpanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}</span>
                    </div>
                    {isExpanded && <pre className="mt-3 max-h-40 overflow-auto rounded-md border border-border/60 bg-background/80 p-2.5 text-[11px] leading-relaxed text-muted-foreground">{JSON.stringify(eventPayload(event), null, 2)}</pre>}
                  </button>
                  {index < orderedEvents.length - 1 && <div className="ml-3 border-b border-border/45" aria-hidden="true" />}
                </div>
              )
            })}
          </div>
        </div>
      )}
    </section>
  )
}
