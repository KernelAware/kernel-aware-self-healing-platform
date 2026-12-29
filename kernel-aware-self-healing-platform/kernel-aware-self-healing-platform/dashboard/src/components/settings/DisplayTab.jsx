import React, { useEffect, useState } from 'react'
import { Database, Gauge } from 'lucide-react'
import { Message, NumberInput, Row, Section } from '@/components/settings/fields'
import { getStorage } from '@/services/settings'
import { formatBytes } from '@/utils/formatBytes'

const RESOURCES = [['cpu', 'CPU'], ['memory', 'Memory'], ['disk', 'Disk']]

function StorageSection() {
  const [storage, setStorage] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    getStorage().then(setStorage).catch(loadError => setError(loadError.message))
  }, [])

  const count = storage && (storage.min_events_per_type === storage.max_events_per_type
    ? storage.max_events_per_type.toLocaleString()
    : `${storage.min_events_per_type.toLocaleString()} – ${storage.max_events_per_type.toLocaleString()}`)
  const rows = storage && [
    ['Kernel events are kept for', `${storage.retention_days} days`],
    ['Most events kept per type and system', count],
    ['Redis memory in use', storage.redis_used_bytes == null ? 'Unavailable' : formatBytes(storage.redis_used_bytes)],
  ]

  return (
    <Section title="Event Storage" icon={Database} description="Read-only. Change EBPF_EVENT_RETENTION_DAYS or EBPF_MAX_EVENTS_PER_TYPE in the backend’s environment, then restart it.">
      {error && <Message className="text-destructive">{error}</Message>}
      {!error && !storage && <Message>Loading…</Message>}
      {rows?.map(([label, text]) => (
        <Row key={label} label={label}><span className="font-mono text-xs text-foreground">{text}</span></Row>
      ))}
    </Section>
  )
}

export default function DisplayTab({ value, onChange, disabled }) {
  return (
    <div className="space-y-4">
      <Section title="Usage Colours" icon={Gauge} description="When the usage bars on the Overview page turn yellow and red. This does not create alerts; rules do that.">
        {RESOURCES.map(([key, label]) => {
          const limits = value[key]
          const set = changes => onChange({ [key]: { ...limits, ...changes } })
          return (
            <Row key={key} label={label}>
              <span className="text-xs text-warning">Yellow at</span>
              <NumberInput label={`${label} warning percent`} min={1} max={99} value={limits.warning} onChange={warning => set({ warning })} disabled={disabled} />
              <span className="ml-2 text-xs text-destructive">Red at</span>
              <NumberInput label={`${label} critical percent`} min={2} max={100} value={limits.critical} onChange={critical => set({ critical })} disabled={disabled} />
              <span className="text-xs text-muted-foreground">%</span>
            </Row>
          )
        })}
      </Section>
      <StorageSection />
    </div>
  )
}
