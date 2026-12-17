import { useState } from "react"
import {
  Activity,
  AlertTriangle,
  ChevronDown,
  ChevronRight,
  CircleAlert,
  Clock3,
  Cpu,
  FileText,
  GitBranch,
  HardDrive,
  Network,
  Zap,
} from "lucide-react"

const severityStyles = {
  CRITICAL: "border-red-400/50 bg-red-500/20 text-red-300",
  ERROR: "border-red-400/50 bg-red-500/20 text-red-300",
  WARNING: "border-amber-400/50 bg-amber-500/20 text-amber-300",
  INFO: "border-blue-400/50 bg-blue-500/20 text-blue-300",
}

const markerStyles = {
  CRITICAL: "bg-red-400 shadow-[0_0_12px_rgba(248,113,113,0.75)]",
  ERROR: "bg-red-400 shadow-[0_0_12px_rgba(248,113,113,0.75)]",
  WARNING: "bg-amber-400 shadow-[0_0_12px_rgba(251,191,36,0.7)]",
  INFO: "bg-sky-400 shadow-[0_0_12px_rgba(56,189,248,0.7)]",
}

const iconStyles = {
  CRITICAL: "text-red-400",
  ERROR: "text-red-400",
  WARNING: "text-amber-400",
  INFO: "text-sky-400",
}


const eventDescriptions = {
  BLOCK_IO: "Block I/O activity detected.",
  OOM_KILL: "Out of memory condition detected.",
  PAGE_FAULT: "Page fault detected.",
  PROCESS_EXEC: "Process execution detected.",
  PROCESS_EXIT: "Process exited.",
  PROCESS_START: "New process created.",
  SCHED_SWITCH: "Process context switch detected.",
  SIGNAL_SEND: "Signal sent to a process.",
  TCP_CLOSE: "TCP connection closed.",
  TCP_CONNECT: "New TCP connection established.",
  TCP_RESET: "TCP connection reset.",
  TCP_RETRANSMIT: "TCP packet retransmission detected.",
}


function eventDescription(event) {
  if (event.event_details?.description) return event.event_details.description
  return eventDescriptions[String(event.event_type || "").toUpperCase()] || "Kernel event detected."
}

function eventDate(timestamp) {
  const value = Number(timestamp)
  // The agent sends Unix seconds; older records may contain ISO timestamps.
  return Number.isFinite(value) && value < 1e12 ? new Date(value * 1000) : new Date(timestamp)
}

function eventPayload(event) {
  return {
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

export default function IncidentTimeline({ events, loading, error }) {
  const [expanded, setExpanded] = useState(null)
  const orderedEvents = [...(events || [])].reverse()

  return (
    <section
      className="flex min-h-0 flex-col overflow-hidden rounded-xl border border-border bg-card/70 shadow-[0_12px_34px_rgba(0,0,0,0.18)]"
      aria-label="Incident Timeline"
    >
      <div className="flex items-center justify-between border-b border-border/70 px-4 py-3.5">
        <div className="flex items-center gap-2.5">
          <span className="flex size-7 items-center justify-center rounded-lg border border-violet-400/25 bg-violet-400/10">
            <Clock3 size={16} className="text-violet-400" />
          </span>
          <div>
            <h2 className="text-sm font-semibold tracking-tight text-foreground">Incident Timeline</h2>
            <p className="mt-0.5 font-mono text-[9px] uppercase tracking-[0.16em] text-muted-foreground">Kernel event stream</p>
          </div>
        </div>
        {!loading && !error && (
          <span className="flex items-center gap-1.5 rounded-full border border-emerald-400/20 bg-emerald-400/5 px-2 py-1 font-mono text-[10px] font-medium uppercase tracking-wider text-emerald-400">
            <span className="size-1.5 rounded-full bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.8)]" />
            Live
          </span>
        )}
      </div>

      {loading && (
        <p role="status" className="px-4 py-8 text-center font-mono text-xs text-muted-foreground">Loading eBPF events…</p>
      )}
      {error && (
        <p role="alert" className="px-4 py-8 text-center font-mono text-xs text-destructive">Timeline unavailable: {error}</p>
      )}
      {!loading && !error && !orderedEvents.length && (
        <p className="px-4 py-8 text-center font-mono text-xs text-muted-foreground">No eBPF events for this incident.</p>
      )}

      {!loading && !error && orderedEvents.length > 0 && (
        <div className="relative max-h-[520px] overflow-y-auto px-3 py-2 pr-2 [scrollbar-color:theme(colors.border)_transparent] [scrollbar-width:thin] [&::-webkit-scrollbar]:w-1.5 [&::-webkit-scrollbar-thumb]:rounded-full [&::-webkit-scrollbar-thumb]:bg-border [&::-webkit-scrollbar-track]:bg-transparent hover:[&::-webkit-scrollbar-thumb]:bg-muted-foreground/40">
          <div className="relative">
            {orderedEvents.map((event, index) => {
              const isExpanded = expanded === event.event_id
              const severity = String(event.severity || "info").toUpperCase()
              const comm = event.comm || event.process_name || event.service_name
              return (
                <div key={event.event_id} className="group relative pl-9">
                  <div className={`absolute left-[8px] top-[18px] z-10 size-[10px] rounded-full ring-4 ring-card ${markerStyles[severity] || markerStyles.INFO}`} aria-hidden="true" />
                  <button
                    className={`mb-1 w-full rounded-lg border px-3 py-3 text-left transition-all duration-200 ${isExpanded ? "border-sky-400/30 bg-sky-400/[0.045]" : "border-transparent hover:border-border hover:bg-secondary/35"}`}
                    onClick={() => setExpanded(isExpanded ? null : event.event_id)}
                    aria-expanded={isExpanded}
                  >
                    <div className="flex items-start gap-2.5">
                      
                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                          <time className="font-mono text-[10px] tabular-nums text-muted-foreground">{eventDate(event.timestamp).toLocaleTimeString([], { hour: "numeric", minute: "2-digit", second: "2-digit" })}</time>
                          <span className="text-xs font-semibold tracking-tight text-foreground">{event.event_type}</span>
                          <span className={`rounded border px-1.5 py-0.5 text-[9px] font-bold leading-none tracking-wider ${severityStyles[severity] || severityStyles.INFO}`}>{severity}</span>
                        </div>
                        <p className="mt-1.5 truncate text-[11px] font-medium text-foreground/85">{comm || "Kernel event"}{event.pid ? <span className="ml-2 font-mono text-[10px] text-muted-foreground">PID {event.pid}</span> : null}</p>
                        <p className="mt-0.5 line-clamp-2 text-[10px] leading-relaxed text-muted-foreground">{eventDescription(event)}</p>
                      </div>
                      <span className="mt-1 shrink-0 text-muted-foreground transition-colors group-hover:text-foreground">{isExpanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}</span>
                    </div>
                    {isExpanded && <pre className="mt-3 max-h-40 overflow-auto rounded-md border border-border/60 bg-background/80 p-2.5 text-[10px] leading-relaxed text-muted-foreground">{JSON.stringify(eventPayload(event), null, 2)}</pre>}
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
