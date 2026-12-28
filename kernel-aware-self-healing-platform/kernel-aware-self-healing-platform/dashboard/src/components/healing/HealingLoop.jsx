import React from 'react'
import { Link } from 'react-router-dom'
import { BadgeCheck, BrainCircuit, Radar, RefreshCw, Zap } from 'lucide-react'
import { Dot, Panel, PanelHeader, StatusBadge } from '@/components/kit'
import { cn } from '@/utils/cn'

const DAY_MS = 24 * 3600 * 1000
const CHECKING = ['muted', 'Checking…']
const UNKNOWN = ['muted', 'Unknown']

const ENGINE_STATUS = {
  online: ['success', 'Online'],
  offline: ['danger', 'Offline'],
  unhealthy: ['danger', 'Unhealthy'],
  unresponsive: ['warning', 'Not responding'],
}

function engineStatus({ data, error }, name) {
  if (error) return UNKNOWN
  return data ? ENGINE_STATUS[data[name]] || UNKNOWN : CHECKING
}

function analyticsStatus({ data, error }) {
  if (error) return UNKNOWN
  if (!data) return CHECKING
  if (data.ready) return ['success', 'Ready']
  return ['warning', data.generation ? 'Warming up' : 'Not started']
}

const STROKE = { success: 'var(--primary)', warning: 'var(--chart-3)', danger: 'var(--destructive)', muted: 'var(--input)' }
const TEXT = { success: 'text-primary', warning: 'text-warning', danger: 'text-destructive', muted: 'text-muted-foreground' }

function overall(settings, tones) {
  if (settings.data && !settings.data.enabled) return ['warning', 'Paused', 'Turned off in settings']
  if (tones[2] === 'danger') return ['danger', 'Offline', 'Healing engine is down']
  if (tones.some(tone => tone === 'danger' || tone === 'warning')) return ['warning', 'Degraded', 'A stage needs a look']
  if (settings.data && tones.every(tone => tone === 'success')) return ['success', 'Ready', 'All stages running']
  return ['muted', 'Checking', 'Some stages unknown']
}

const SIZE = 208
const RADIUS = 92
const LENGTH = 2 * Math.PI * RADIUS
const GAP = 26

/** Four arcs, clockwise from the top: one for each stage of the loop. */
function Ring({ stages, state: [tone, label, note] }) {
  const center = SIZE / 2
  return (
    <div className="relative mx-auto shrink-0" style={{ width: SIZE, height: SIZE }}>
      <svg width={SIZE} height={SIZE} aria-hidden="true">
        <g transform={`rotate(-90 ${center} ${center})`} fill="none">
          {stages.map((stage, index) => (
            <circle
              key={stage.label}
              cx={center}
              cy={center}
              r={RADIUS}
              stroke={STROKE[stage.status[0]]}
              strokeWidth="8"
              strokeLinecap="round"
              strokeDasharray={`${LENGTH / 4 - GAP} ${LENGTH}`}
              strokeDashoffset={-(index * LENGTH / 4 + GAP / 2)}
              className="transition-[stroke] duration-500"
            />
          ))}
          <circle cx={center} cy={center} r={RADIUS - 15} stroke="var(--border)" strokeDasharray="2 6" />
        </g>
        {tone === 'success' && (
          <g className="hidden motion-safe:block motion-safe:animate-spin" style={{ transformOrigin: 'center', animationDuration: '9s' }}>
            <circle cx={center} cy={center - RADIUS + 15} r="4" fill="var(--primary)" />
          </g>
        )}
      </svg>
      {stages.map(({ label: name, icon: Icon, status }, index) => {
        const angle = ((index + 0.5) * Math.PI) / 2
        return (
          <span
            key={name}
            aria-hidden="true"
            className={cn('absolute flex size-8 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full border border-border bg-card shadow-card', TEXT[status[0]])}
            style={{ left: center + RADIUS * Math.sin(angle), top: center - RADIUS * Math.cos(angle) }}
          >
            <Icon className="size-4" />
          </span>
        )
      })}
      <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
        <span className={cn('text-xl font-bold tracking-tight', TEXT[tone])}>{label}</span>
        <span className="mt-0.5 max-w-28 text-[11px] leading-tight text-muted-foreground">{note}</span>
      </div>
    </div>
  )
}

const plural = (count, word) => `${word}${count === 1 ? '' : 's'}`

export default function HealingLoop({ healing }) {
  const { openIncidents, settings, engines, readiness, queue, history } = healing
  const analytics = analyticsStatus(readiness)
  const open = openIncidents.data?.length
  const ready = queue?.filter(group => group.runnable).length
  const recent = history?.filter(row => Date.now() - Date.parse(row.requestedAt) < DAY_MS).length
  const recovered = history?.filter(row => row.outcome === 'recovered').length

  const paused = settings.data && !settings.data.enabled
  const stages = [
    { label: 'Detect', icon: Radar, status: analytics, value: open, text: `open ${plural(open, 'incident')}`, engine: 'Analytics engine' },
    { label: 'Decide', icon: BrainCircuit, status: engineStatus(engines, 'decision'), value: ready, text: `${plural(ready, 'target')} ready for approval`, engine: 'Decision engine' },
    { label: 'Heal', icon: Zap, status: paused ? ['warning', 'Paused'] : engineStatus(engines, 'healing'), value: recent, text: `${plural(recent, 'action')} requested in 24h`, engine: 'Healing engine' },
    { label: 'Verify', icon: BadgeCheck, status: analytics, value: recovered, text: history ? `of ${history.length} recovered after healing` : 'recovered after healing', engine: 'Recovery rules' },
  ]
  const state = overall(settings, stages.map(stage => stage.status[0]))

  return (
    <Panel className="overflow-hidden">
      <PanelHeader title="Healing Loop" icon={RefreshCw} action={<StatusBadge tone="info">Operator approval</StatusBadge>} />
      <div className="flex flex-col gap-6 border-t border-border bg-tint-primary-soft p-5 lg:flex-row lg:items-center xl:gap-10 lg:px-8">
        <Ring stages={stages} state={state} />
        <ol className="grid min-w-0 flex-1 grid-cols-1 gap-3 sm:grid-cols-2">
          {stages.map(({ label, icon: Icon, status: [tone, statusText], value, text, engine }, index) => (
            <li key={label} className="rounded-lg border border-border bg-card p-4">
              <div className="flex items-center gap-2">
                <Icon className={cn('size-4', TEXT[tone])} />
                <span className="font-mono text-[11px] uppercase tracking-widest text-muted-foreground">{index + 1} · {label}</span>
              </div>
              <p className="mt-2 flex flex-wrap items-baseline gap-x-2">
                <span className="text-3xl font-bold tracking-tight tabular-nums text-foreground">{value ?? '—'}</span>
                <span className="text-xs text-muted-foreground">{text}</span>
              </p>
              <p className="mt-3 flex items-center gap-2 border-t border-border pt-2.5 text-xs">
                <Dot tone={tone} />
                <span className="text-muted-foreground">{engine}</span>
                <span className="ml-auto font-mono text-foreground">{statusText}</span>
              </p>
            </li>
          ))}
        </ol>
      </div>
      {paused && (
        <p className="border-t border-border bg-warning-soft px-4 py-3 text-sm text-warning">
          Healing actions are refused while self-healing is off.{' '}
          <Link to="/settings" className="font-medium underline underline-offset-2">Open System Settings</Link>
        </p>
      )}
    </Panel>
  )
}
