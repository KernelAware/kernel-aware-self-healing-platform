import React from 'react'
import { SquareTerminal } from 'lucide-react'
import { Dot, Panel, PanelHeader } from '@/components/kit'
import { eventDescription, eventHighlight, eventName } from '@/services/ebpfEventCatalog'

const SERIOUS = new Set(['oom_kill', 'thermal_zone_trip', 'nvme_async_event'])

function eventTime(value) {
  const date = new Date(value)
  const time = date.toLocaleTimeString('en-GB', { hour12: false })
  return date.toDateString() === new Date().toDateString()
    ? time
    : `${date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' })} ${time}`
}

export default function KernelActivity({ kernel }) {
  const { data, error } = kernel
  const events = data?.events || []

  return (
    <Panel className="flex flex-1 flex-col overflow-hidden lg:min-h-80">
      <PanelHeader
        title="Kernel Activity"
        icon={SquareTerminal}
        action={<span className="font-mono text-[11px] uppercase tracking-wider text-muted-foreground">eBPF · last 24h</span>}
      />
      {events.length === 0 ? (
        <p className="flex flex-1 items-center justify-center px-4 pb-10 text-center text-sm text-muted-foreground">
          {data ? 'No notable kernel events in the last 24 hours.' : error ? 'Kernel events unavailable.' : 'Loading kernel events…'}
        </p>
      ) : (
        // On wide screens the list fills whatever height the side column leaves.
        <div className="relative min-h-0 flex-1 border-t border-border">
          <ul className="max-h-[420px] divide-y divide-border overflow-y-auto sm:grid sm:grid-cols-[auto_auto_minmax(0,1fr)_auto] sm:content-start lg:absolute lg:inset-0 lg:max-h-none">
            {events.map(event => {
              const serious = SERIOUS.has(event.event_type)
              const source = event.service_name || event.process_name || event.comm || event.device
              return (
                <li
                  key={event.event_id}
                  className="flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-2.5 font-mono text-xs transition-colors hover:bg-secondary/40 sm:col-span-full sm:grid sm:grid-cols-subgrid"
                >
                  <span className="whitespace-nowrap tabular-nums text-muted-foreground">{eventTime(event.timestamp)}</span>
                  <span
                    title={eventDescription(event)}
                    className={`flex items-center gap-2 whitespace-nowrap ${serious ? 'text-destructive' : 'text-accent'}`}
                  >
                    <Dot tone={serious ? 'danger' : 'info'} className="size-1.5 shrink-0" />
                    {eventName(event)}
                  </span>
                  <span className="flex min-w-0 gap-2 text-foreground/80">
                    <span className="truncate" title={source || undefined}>{source || '—'}</span>
                    {source && event.pid ? <span className="shrink-0 text-muted-foreground">PID {event.pid}</span> : null}
                  </span>
                  <span className="whitespace-nowrap text-right tabular-nums text-foreground">{eventHighlight(event)}</span>
                </li>
              )
            })}
          </ul>
        </div>
      )}
    </Panel>
  )
}
