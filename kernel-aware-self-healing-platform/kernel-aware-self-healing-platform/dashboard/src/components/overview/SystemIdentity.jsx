import React from 'react'
import { Panel } from '@/components/kit'
import { formatUptime } from '@/utils/formatUptime'

export default function SystemIdentity({ system, metrics }) {
  const os = [system?.os_name, system?.os_version].filter(Boolean).join(' ')
  const fields = [
    ['Hostname', system?.hostname],
    ['IP Address', system?.ip_address],
    ['Operating System', os],
    ['Architecture', system?.architecture],
    ['Kernel', metrics?.kernel],
    // Whole minutes: the agent only refreshes this once a minute.
    ['Uptime', metrics?.uptime != null ? formatUptime(Math.floor(metrics.uptime / 60) * 60) : null],
  ]

  return (
    <Panel className="p-4">
      <dl className="grid grid-cols-2 gap-4 sm:grid-cols-3 xl:grid-cols-6">
        {fields.map(([label, value]) => (
          <div key={label} className="min-w-0">
            <dt className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">{label}</dt>
            <dd className="mt-1 truncate font-mono text-sm text-foreground" title={value || undefined}>{value || '—'}</dd>
          </div>
        ))}
      </dl>
    </Panel>
  )
}
