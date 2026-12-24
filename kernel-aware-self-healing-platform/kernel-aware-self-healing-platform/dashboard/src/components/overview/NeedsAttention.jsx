import React from 'react'
import { Link } from 'react-router-dom'
import { TriangleAlert } from 'lucide-react'
import { Panel, PanelHeader, StatusBadge } from '@/components/kit'
import { conditionText, formatAge, mostUrgent, recommendedAction, severityTone } from '@/services/overview'

export default function NeedsAttention({ openIncidents }) {
  const { data, error } = openIncidents
  const rows = mostUrgent(data || [])

  return (
    <Panel>
      <PanelHeader
        title="Needs Attention"
        icon={TriangleAlert}
        action={
          <Link to="/alerts" className="font-mono text-xs text-accent hover:underline">
            {data?.length > rows.length ? `View all ${data.length}` : 'View alerts'}
          </Link>
        }
      />
      {rows.length === 0 ? (
        <p className="px-4 pb-6 pt-3 text-sm text-muted-foreground">
          {data ? 'No open incidents.' : error ? 'Incidents unavailable.' : 'Loading incidents…'}
        </p>
      ) : (
        <ul className="divide-y divide-border border-t border-border">
          {rows.map(incident => {
            const title = incident.detail?.title || incident.metric || 'Incident'
            const showTarget = incident.target && !title.includes(incident.target)
            const action = recommendedAction(incident)
            return (
              <li key={incident.id} className="flex items-start gap-3 px-4 py-3">
                <StatusBadge tone={severityTone(incident.severity)} className="mt-0.5 w-20 shrink-0 justify-center">
                  {incident.severity}
                </StatusBadge>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium text-foreground">
                    {title}
                    {showTarget && <span className="ml-2 font-mono text-xs font-normal text-muted-foreground">{incident.target}</span>}
                  </p>
                  <p className="mt-0.5 break-words font-mono text-xs text-muted-foreground">{conditionText(incident)}</p>
                  {action && <p className="mt-0.5 text-xs text-primary">Recommended: {action}</p>}
                </div>
                <span className="shrink-0 font-mono text-xs text-muted-foreground">{formatAge(incident.opened_at)}</span>
              </li>
            )
          })}
        </ul>
      )}
    </Panel>
  )
}
