import { useState } from "react"
import { ChevronDown, ChevronRight } from "lucide-react"

const tone = { CRITICAL: "text-red-400", ERROR: "text-red-300", WARNING: "text-amber-300", INFO: "text-sky-300" }

export default function IncidentTimeline({ events, loading, error }) {
  const [expanded, setExpanded] = useState(null)
  return <section className="rounded-xl border border-border bg-card/60 p-4" aria-label="Incident Timeline">
    <div className="mb-3 flex items-center justify-between">
      <h2 className="text-sm font-semibold">Incident Timeline</h2>
      {!loading && !error && <span className="text-[11px] text-muted-foreground">{events.length} eBPF event{events.length === 1 ? "" : "s"}</span>}
    </div>
    {loading && <p role="status" className="text-xs text-muted-foreground">Loading eBPF events…</p>}
    {error && <p role="alert" className="text-xs text-destructive">Timeline unavailable: {error}</p>}
    {!loading && !error && !events.length && <p className="text-xs text-muted-foreground">No eBPF events for this incident.</p>}
    <div className="space-y-1">
      {events.map(event => <div key={event.event_id} className="rounded-md border border-border/60 px-2 py-1 text-xs">
        <button className="flex w-full items-center gap-2 text-left" onClick={() => setExpanded(expanded === event.event_id ? null : event.event_id)}>
          {expanded === event.event_id ? <ChevronDown size={13} /> : <ChevronRight size={13} />}
          <time className="font-mono text-muted-foreground">{new Date(event.timestamp).toLocaleTimeString()}</time>
          <span className={tone[event.severity] || "text-foreground"}>{event.event_type}</span>
          <span>{event.process_name || "—"}</span><span className="text-muted-foreground">PID {event.pid || "—"}</span>
          <span className="ml-auto text-muted-foreground">{event.service_name || "—"}</span>
        </button>
        {expanded === event.event_id && <pre className="mt-2 overflow-auto rounded bg-background p-2 text-[11px]">{JSON.stringify(event.event_details || {}, null, 2)}</pre>}
      </div>)}
    </div>
  </section>
}
