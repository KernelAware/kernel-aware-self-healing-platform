import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Gauge } from 'lucide-react'
import { Panel, PanelHeader, ProgressBar } from '@/components/kit'
import { thresholds as defaultLimits } from '@/constants/thresholds'
import { getSettings } from '@/services/settings'

function usageTone(value, { warning, critical }) {
  if (value >= critical) return 'danger'
  return value >= warning ? 'warning' : 'success'
}

export default function ResourceSnapshot({ metrics }) {
  const [thresholds, setThresholds] = useState(defaultLimits)

  // The default colours are good enough when the settings are unavailable.
  useEffect(() => {
    getSettings().then(settings => setThresholds(settings.display)).catch(() => {})
  }, [])

  // Old readings would look current, so show none after a failed refresh.
  const data = metrics.error ? null : metrics.data
  const rows = [
    { label: 'CPU', value: data?.cpu, limits: thresholds.cpu, href: '/cpu' },
    { label: 'Memory', value: data?.memory, limits: thresholds.memory, href: '/memory' },
    { label: data?.disk ? `Disk ${data.disk.mount}` : 'Disk', value: data?.disk?.value, limits: thresholds.disk, href: '/memory' },
  ]

  return (
    <Panel>
      <PanelHeader title="Resource Usage" icon={Gauge} />
      <div className="flex flex-col gap-1 px-2 pb-3">
        {rows.map(({ label, value, limits, href }) => {
          const known = value != null
          return (
            <Link key={label} to={href} className="rounded-md px-2 py-2 transition-colors hover:bg-secondary/40">
              <div className="mb-1.5 flex items-center justify-between font-mono text-xs">
                <span className="text-muted-foreground">{label}</span>
                <span className="text-foreground">{known ? `${value.toFixed(1)}%` : 'No data'}</span>
              </div>
              <ProgressBar value={known ? value : 0} tone={known ? usageTone(value, limits) : 'neutral'} />
            </Link>
          )
        })}
      </div>
    </Panel>
  )
}
