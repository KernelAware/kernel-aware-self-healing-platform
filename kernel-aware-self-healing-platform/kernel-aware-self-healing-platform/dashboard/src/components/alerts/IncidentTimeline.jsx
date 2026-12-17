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

  // CPU and performance events. Keep aliases here because collectors and
  // metric exporters may use slightly different names for the same signal.
  CPU_UTILIZATION: "CPU utilization changed.",
  CPU_USAGE: "CPU utilization changed.",
  CPU_SCHEDULING: "CPU scheduler activity detected.",
  SCHEDULER: "CPU scheduler activity detected.",
  CPU_MIGRATION: "A process migrated between CPUs.",
  CPU_MIGRATIONS: "A process migrated between CPUs.",
  PROCESS_MIGRATION: "A process migrated between CPUs.",
  CPU_MIGRATE: "A process migrated between CPUs.",
  RUN_QUEUE_LATENCY: "A task waited in the CPU run queue.",
  RUNQUEUE_LATENCY: "A task waited in the CPU run queue.",
  CPU_RUN_QUEUE_LATENCY: "A task waited in the CPU run queue.",
  CONTEXT_SWITCH: "A CPU context switch was detected.",
  CONTEXT_SWITCHES: "CPU context switches were detected.",
  CPU_CONTEXT_SWITCH: "A CPU context switch was detected.",
  CPU_CTX_SWITCHES: "CPU context switches were detected.",
  CPU_THROTTLING: "CPU bandwidth or thermal throttling detected.",
  CPU_THROTTLE: "CPU bandwidth or thermal throttling detected.",
  THERMAL_THROTTLING: "CPU thermal throttling detected.",
  CPU_BANDWIDTH_THROTTLING: "CPU bandwidth throttling detected.",
  INTERRUPT: "A hardware or software interrupt was detected.",
  INTERRUPTS: "Hardware or software interrupts were detected.",
  HARDWARE_INTERRUPT: "A hardware interrupt was detected.",
  HARDWARE_INTERRUPTS: "Hardware interrupts were detected.",
  SOFTIRQ: "Deferred software interrupt processing detected.",
  SOFTIRQS: "Deferred software interrupt processing detected.",
  SOFT_INTERRUPT: "Deferred software interrupt processing detected.",
  SOFT_INTERRUPTS: "Deferred software interrupt processing detected.",
  CPU_TIME_PER_PROCESS: "CPU time consumed by a process was recorded.",
  PROCESS_CPU_TIME: "CPU time consumed by a process was recorded.",
  CPU_PROCESS_TIME: "CPU time consumed by a process was recorded.",
}

const cpuEventTypes = new Set([
  "CPU_UTILIZATION", "CPU_USAGE", "CPU_SCHEDULING", "SCHEDULER",
  "SCHED_SWITCH", "CPU_MIGRATION", "CPU_MIGRATIONS", "PROCESS_MIGRATION", "CPU_MIGRATE",
  "RUN_QUEUE_LATENCY", "RUNQUEUE_LATENCY", "CPU_RUN_QUEUE_LATENCY",
  "CONTEXT_SWITCH", "CONTEXT_SWITCHES", "CPU_CONTEXT_SWITCH", "CPU_CTX_SWITCHES",
  "CPU_THROTTLING", "CPU_THROTTLE", "THERMAL_THROTTLING", "CPU_BANDWIDTH_THROTTLING",
  "INTERRUPT", "INTERRUPTS", "HARDWARE_INTERRUPT", "HARDWARE_INTERRUPTS",
  "SOFTIRQ", "SOFTIRQS", "SOFT_INTERRUPT", "SOFT_INTERRUPTS",
  "CPU_TIME_PER_PROCESS", "PROCESS_CPU_TIME", "CPU_PROCESS_TIME",
])

function isCpuEvent(event) {
  const type = String(event.event_type || "").toUpperCase()
  const details = event.event_details || {}
  const metric = String(details.metric || details.metric_name || "").toLowerCase()
  return cpuEventTypes.has(type) || String(details.category || "").toLowerCase() === "cpu" || metric.startsWith("cpu_")
}


function eventDescription(event) {
  if (event.event_details?.description) return event.event_details.description
  const metric = String(event.event_details?.metric || event.event_details?.metric_name || "").toLowerCase()
  if (metric.includes("throttl")) return eventDescriptions.CPU_THROTTLING
  if (metric.includes("soft_interrupt") || metric.includes("softirq")) return eventDescriptions.SOFTIRQ
  if (metric.includes("interrupt")) return eventDescriptions.INTERRUPT
  if (metric.includes("ctx_switch") || metric.includes("context_switch")) return eventDescriptions.CONTEXT_SWITCHES
  if (metric.includes("run_queue") || metric.includes("runqueue")) return eventDescriptions.RUN_QUEUE_LATENCY
  if (metric.includes("migration")) return eventDescriptions.CPU_MIGRATION
  if (metric.includes("cpu") && metric.includes("time")) return eventDescriptions.PROCESS_CPU_TIME
  if (metric.startsWith("cpu_")) return eventDescriptions.CPU_UTILIZATION
  return eventDescriptions[event.event_type] || "Kernel event detected."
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
          <div className="absolute bottom-5 left-[25px] top-5 w-px bg-gradient-to-b from-violet-400/70 via-sky-400/60 to-emerald-400/30" aria-hidden="true" />
          <div className="relative">
            {orderedEvents.map((event, index) => {
              const isExpanded = expanded === event.event_id
              const severity = event.severity || "INFO"
              const cpuEvent = isCpuEvent(event)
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
                          <time className="font-mono text-[10px] tabular-nums text-muted-foreground">{new Date(event.timestamp).toLocaleTimeString([], { hour: "numeric", minute: "2-digit", second: "2-digit" })}</time>
                          <span className="text-xs font-semibold tracking-tight text-foreground">{event.event_type}</span>
                          {cpuEvent && <span className="flex items-center gap-1 rounded border border-violet-400/30 bg-violet-400/10 px-1.5 py-0.5 text-[9px] font-bold leading-none tracking-wider text-violet-300"><Cpu size={10} />CPU</span>}
                          <span className={`rounded border px-1.5 py-0.5 text-[9px] font-bold leading-none tracking-wider ${severityStyles[severity] || severityStyles.INFO}`}>{severity}</span>
                        </div>
                        <p className="mt-1.5 truncate text-[11px] font-medium text-foreground/85">{event.process_name || event.service_name || "Kernel event"}{event.pid ? <span className="ml-2 font-mono text-[10px] text-muted-foreground">PID {event.pid}</span> : null}</p>
                        <p className="mt-0.5 line-clamp-2 text-[10px] leading-relaxed text-muted-foreground">{eventDescription(event)}</p>
                      </div>
                      <span className="mt-1 shrink-0 text-muted-foreground transition-colors group-hover:text-foreground">{isExpanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}</span>
                    </div>
                    {isExpanded && <pre className="mt-3 max-h-40 overflow-auto rounded-md border border-border/60 bg-background/80 p-2.5 text-[10px] leading-relaxed text-muted-foreground">{JSON.stringify(event.event_details || {}, null, 2)}</pre>}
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
