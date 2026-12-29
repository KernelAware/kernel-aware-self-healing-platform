import React from 'react'
import { Link } from 'react-router-dom'
import { Bell, CircleX, FileCode, Play, RotateCw, ShieldCheck, Square, SquareTerminal, Workflow } from 'lucide-react'
import { Panel, PanelHeader, StatusBadge } from '@/components/kit'
import { ACTION_LABELS, normalizeAction } from '@/services/healing'
import { cn } from '@/utils/cn'

const ICONS = {
  'restart-service': RotateCw,
  'start-service': Play,
  'stop-service': Square,
  'kill-process': CircleX,
  'run-script': FileCode,
  'run-command': SquareTerminal,
  'run-automation': Workflow,
  'send-notification': Bell,
}

const usage = count => (count ? `In ${count} ${count === 1 ? 'rule' : 'rules'}` : 'Not in any rule')

/** Which actions the platform allows, and how many enabled rules use each one. */
export default function SupportedActionsList({ settings, rules }) {
  const healing = settings.data
  const enabledRules = rules.data?.filter(({ rule }) => rule.status === 'ENABLED')
  const cooldown = healing && (healing.cooldown_minutes ? `${healing.cooldown_minutes} min cooldown per target` : 'No cooldown between runs')

  return (
    <Panel>
      <PanelHeader
        title="Action Guardrails"
        icon={ShieldCheck}
        action={<Link to="/settings" className="font-mono text-xs text-accent hover:underline">Change in settings</Link>}
      />
      <p className="px-4 pb-3 text-sm text-muted-foreground">
        {cooldown || (settings.error ? `Settings unavailable. ${settings.error}` : 'Loading settings…')}
      </p>
      <ul className="grid grid-cols-1 gap-2 p-4 pt-0 sm:grid-cols-2 xl:grid-cols-4">
        {Object.entries(ACTION_LABELS).map(([id, label]) => {
          const Icon = ICONS[id]
          const allowed = healing && healing.enabled && healing.allowed_actions.includes(id)
          const count = enabledRules?.filter(({ actions }) => actions.some(action => normalizeAction(action.action_type) === id)).length
          return (
            <li key={id} className="flex items-center gap-3 rounded-md border border-border bg-secondary/30 px-3 py-2.5">
              <Icon className={cn('size-4 shrink-0', allowed ? 'text-primary' : 'text-muted-foreground')} />
              <span className="min-w-0">
                <span className="block text-sm text-foreground">{label}</span>
                <span className="block text-xs text-muted-foreground">{enabledRules ? usage(count) : '—'}</span>
              </span>
              {healing && <StatusBadge tone={allowed ? 'success' : 'muted'} className="ml-auto">{allowed ? 'On' : 'Off'}</StatusBadge>}
            </li>
          )
        })}
      </ul>
    </Panel>
  )
}
