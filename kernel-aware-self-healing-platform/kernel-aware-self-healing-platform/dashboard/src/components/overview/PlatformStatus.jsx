import React from 'react'
import { Activity } from 'lucide-react'
import { Dot, Panel, PanelHeader } from '@/components/kit'
import { formatAge } from '@/services/overview'

const FRESH_MS = 5 * 60 * 1000
const LOADING = ['muted', 'Checking…']
const UNKNOWN = ['muted', 'Unknown']

function agentStatus({ data, error }) {
  if (error) return UNKNOWN
  if (!data) return LOADING
  if (data.agentUp === null) return ['muted', 'Not monitored']
  return data.agentUp ? ['success', 'Online'] : ['danger', 'Offline']
}

function backendStatus({ data, error }) {
  if (error) return ['danger', 'Unreachable']
  return data ? ['success', 'Online'] : LOADING
}

function analyticsStatus({ data, error }) {
  if (error) return UNKNOWN
  if (!data) return LOADING
  if (data.ready) return ['success', 'Ready']
  return data.generation ? ['warning', 'Warming up'] : ['warning', 'Not started']
}

const ENGINE_STATUS = {
  online: ['success', 'Online'],
  offline: ['danger', 'Offline'],
  unhealthy: ['danger', 'Unhealthy'],
  unresponsive: ['warning', 'Not responding'],
}

function engineStatus({ data, error }, name) {
  if (error) return UNKNOWN
  if (!data) return LOADING
  return ENGINE_STATUS[data[name]] || UNKNOWN
}

function streamStatus({ data, error }) {
  if (error) return ['danger', 'Unavailable']
  if (!data) return LOADING
  if (!data.lastEventAt) return ['warning', 'No events in 24h']
  const fresh = Date.now() - Date.parse(data.lastEventAt) < FRESH_MS
  return [fresh ? 'success' : 'warning', `Last event ${formatAge(data.lastEventAt)}`]
}

export default function PlatformStatus({ metrics, readiness, engines, kernel }) {
  const rows = [
    ['Monitoring agent', agentStatus(metrics)],
    ['Backend API', backendStatus(readiness)],
    ['Analytics engine', analyticsStatus(readiness)],
    ['Decision engine', engineStatus(engines, 'decision')],
    ['Healing engine', engineStatus(engines, 'healing')],
    // The AI engine does not exist yet; give it a real check once it does.
    ['AI engine', ['muted', 'Not implemented']],
    ['eBPF event stream', streamStatus(kernel)],
  ]

  return (
    <Panel>
      <PanelHeader title="Platform Status" icon={Activity} />
      <ul className="divide-y divide-border px-4 pb-1">
        {rows.map(([label, [tone, text]]) => (
          <li key={label} className="flex items-center gap-3 py-3">
            <Dot tone={tone} />
            <span className="text-sm text-muted-foreground">{label}</span>
            <span className="ml-auto text-right font-mono text-xs text-foreground">{text}</span>
          </li>
        ))}
      </ul>
    </Panel>
  )
}
