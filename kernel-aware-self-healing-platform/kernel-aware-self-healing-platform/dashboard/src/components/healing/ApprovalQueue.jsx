import React from 'react'
import { ListTodo } from 'lucide-react'
import { Panel, PanelHeader, StatusBadge } from '@/components/kit'
import { actionLabel } from '@/services/healing'
import { formatAge, severityTone } from '@/services/overview'
import { cn } from '@/utils/cn'

export default function ApprovalQueue({ queue, failed, selectedId, onSelect }) {
  return (
    <Panel className="flex flex-col overflow-hidden">
      <PanelHeader
        title="Healing Queue"
        icon={ListTodo}
        className="min-h-[46px]"
        action={queue?.length > 0 && <span className="font-mono text-xs text-muted-foreground">{queue.length}</span>}
      />
      {!queue?.length ? (
        <p className="px-4 pb-6 pt-3 text-sm text-muted-foreground">
          {queue
            ? 'No open incident has a healing action. Add one to a rule in Policy & Rules.'
            : failed ? 'Healing queue unavailable.' : 'Loading healing queue…'}
        </p>
      ) : (
        // On wide screens the list takes the height of the operation beside it.
        <div className="relative min-h-0 flex-1 border-t border-border lg:min-h-96">
          <ul className="max-h-80 divide-y divide-border overflow-y-auto lg:absolute lg:inset-0 lg:max-h-none">
            {queue.map(({ key, incident, incidents, rule, actions, runnable }) => {
              const selected = incidents.some(({ id }) => id === selectedId)
              return (
                <li key={key}>
                  <button
                    type="button"
                    aria-pressed={selected}
                    onClick={() => onSelect(incident.id)}
                    className={cn(
                      'block w-full border-l-2 px-4 py-3 text-left transition-colors cursor-pointer focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring',
                      selected ? 'border-l-primary bg-primary-soft' : 'border-l-transparent hover:bg-secondary/40',
                    )}
                  >
                    <span className="flex items-center gap-2">
                      <StatusBadge tone={severityTone(incident.severity)}>{incident.severity}</StatusBadge>
                      {incidents.length > 1 && <span className="font-mono text-xs text-muted-foreground" title={`${incidents.length} open incidents for this rule and target`}>×{incidents.length}</span>}
                      <span className="ml-auto font-mono text-xs text-muted-foreground">{formatAge(incident.opened_at)}</span>
                    </span>
                    <span className="mt-2 block truncate text-sm font-medium text-foreground" title={incident.target}>{incident.target}</span>
                    <span className="mt-0.5 block truncate text-xs text-muted-foreground">{rule.rule.name}</span>
                    <span className={cn('mt-1.5 block text-xs', runnable ? 'text-primary' : 'text-muted-foreground')}>
                      {actions.map(actionLabel).join(', ')}{!runnable && ' · blocked'}
                    </span>
                  </button>
                </li>
              )
            })}
          </ul>
        </div>
      )}
    </Panel>
  )
}
