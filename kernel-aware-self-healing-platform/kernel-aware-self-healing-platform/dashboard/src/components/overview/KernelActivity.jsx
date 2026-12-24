import React from 'react'
import { SquareTerminal } from 'lucide-react'
import { Panel, PanelHeader } from '@/components/kit'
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
    <Panel>
      <PanelHeader
        title="Kernel Activity"
        icon={SquareTerminal}
        action={<span className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">eBPF · last 24h</span>}
      />
      {events.length === 0 ? (
        <p className="px-4 pb-6 pt-3 text-sm text-muted-foreground">
          {data ? 'No notable kernel events in the last 24 hours.' : error ? 'Kernel events unavailable.' : 'Loading kernel events…'}
        </p>
      ) : (
        <ul className="flex max-h-[420px] flex-col gap-2 overflow-y-auto p-4 pt-0">
          {events.map(event => {
            const serious = SERIOUS.has(event.event_type)
            const source = event.service_name || event.process_name || event.comm || event.device
            const highlight = eventHighlight(event)
            return (
              <li
                key={event.event_id}
                title={eventDescription(event)}
                className={`flex flex-wrap items-start gap-x-3 gap-y-1 rounded-md border-l-2 bg-secondary/40 px-3 py-2 font-mono text-xs ${serious ? 'border-destructive' : 'border-accent'}`}
              >
                <span className="text-muted-foreground">[{eventTime(event.timestamp)}]</span>
                <span className={serious ? 'text-destructive' : 'text-accent'}>{eventName(event)}</span>
                {source && <span className="text-foreground/80">{source}{event.pid ? ` (PID ${event.pid})` : ''}</span>}
                {highlight && <span className="ml-auto text-foreground">{highlight}</span>}
              </li>
            )
          })}
        </ul>
      )}
    </Panel>
  )
}
